"""Deterministic telemetry checks for a water network digital twin."""

from __future__ import annotations

from datetime import datetime, timezone
import math

from .errors import TelemetryError
from .models import Alert, MonitoringReport, NetworkConfig, Reading, Sensor, SensorSnapshot


class MonitoringEngine:
    """Evaluate the latest sensor values against configured operating rules.

    This is a monitoring and screening engine, not a hydraulic solver. Baselines
    and thresholds must be calibrated by the network operator before operational use.
    """

    def __init__(self, network: NetworkConfig) -> None:
        self.network = network
        self._sensors = network.sensor_by_id

    def evaluate(self, readings: tuple[Reading, ...] | list[Reading], *, as_of: datetime | None = None) -> MonitoringReport:
        evaluation_time = as_of or datetime.now(timezone.utc)
        if evaluation_time.tzinfo is None or evaluation_time.utcoffset() is None:
            raise TelemetryError("as_of must include a timezone offset")

        latest: dict[str, Reading] = {}
        seen: set[tuple[str, datetime]] = set()
        normalized: list[Reading] = []
        for index, reading in enumerate(readings):
            if not isinstance(reading, Reading):
                raise TelemetryError(f"readings[{index}]: expected a Reading instance")
            if reading.sensor_id not in self._sensors:
                raise TelemetryError(f"readings[{index}]: unknown sensor_id {reading.sensor_id!r}")
            if reading.timestamp.tzinfo is None or reading.timestamp.utcoffset() is None:
                raise TelemetryError(f"readings[{index}]: timestamp must include a timezone offset")
            if isinstance(reading.value, bool) or not isinstance(reading.value, (int, float)):
                raise TelemetryError(f"readings[{index}]: value must be a finite number")
            try:
                finite_value = math.isfinite(float(reading.value))
            except OverflowError:
                finite_value = False
            if not finite_value:
                raise TelemetryError(f"readings[{index}]: value must be a finite number")
            identity = (reading.sensor_id, reading.timestamp)
            if identity in seen:
                raise TelemetryError(f"readings[{index}]: duplicate sensor timestamp")
            seen.add(identity)
            normalized.append(reading)
            current = latest.get(reading.sensor_id)
            if current is None or reading.timestamp > current.timestamp:
                latest[reading.sensor_id] = reading

        alerts: list[Alert] = []
        fresh_sensor_ids: set[str] = set()
        for sensor_id, reading in latest.items():
            sensor = self._sensors[sensor_id]
            age_seconds = (evaluation_time - reading.timestamp).total_seconds()
            if age_seconds < 0:
                raise TelemetryError(f"Sensor {sensor_id!r} has a reading later than as_of")
            if age_seconds > self.network.max_reading_age_seconds:
                alerts.append(Alert(
                    code="STALE_SENSOR_DATA",
                    severity="warning",
                    message=(f"{sensor.name} has not reported within the configured "
                             f"{self.network.max_reading_age_seconds}-second freshness window"),
                    sensor_id=sensor.id,
                    asset_id=sensor.asset_id,
                    observed_value=round(age_seconds, 2),
                    threshold=float(self.network.max_reading_age_seconds),
                    unit="seconds old",
                ))
                continue
            fresh_sensor_ids.add(sensor_id)
            alert = self._evaluate_sensor(sensor, reading.value)
            if alert is not None:
                alerts.append(alert)

        missing_sensor_ids = sorted(set(self._sensors) - set(latest))
        if missing_sensor_ids:
            alerts.append(Alert(
                code="MISSING_SENSOR_DATA",
                severity="warning",
                message=(
                    f"{len(missing_sensor_ids)} configured sensor(s) supplied no readings: "
                    + ", ".join(missing_sensor_ids)
                ),
            ))

        for rule in self.network.leak_rules:
            if rule.flow_sensor_id not in fresh_sensor_ids or rule.pressure_sensor_id not in fresh_sensor_ids:
                continue
            flow_sensor = self._sensors[rule.flow_sensor_id]
            pressure_sensor = self._sensors[rule.pressure_sensor_id]
            flow_reading = latest[rule.flow_sensor_id]
            pressure_reading = latest[rule.pressure_sensor_id]
            assert flow_sensor.expected is not None
            assert pressure_sensor.expected is not None
            time_skew_seconds = abs((flow_reading.timestamp - pressure_reading.timestamp).total_seconds())
            if time_skew_seconds > rule.max_time_skew_seconds:
                alerts.append(Alert(
                    code="LEAK_SCREEN_TIME_SKEW",
                    severity="warning",
                    message=(
                        f"{rule.name}: paired flow and pressure readings are "
                        f"{time_skew_seconds:.1f} seconds apart; leak screening was skipped"
                    ),
                    sensor_id=flow_sensor.id,
                    asset_id=flow_sensor.asset_id,
                    observed_value=round(time_skew_seconds, 2),
                    threshold=float(rule.max_time_skew_seconds),
                    unit="seconds",
                ))
                continue
            high_flow = flow_reading.value >= flow_sensor.expected * rule.high_flow_ratio
            low_pressure = pressure_reading.value <= pressure_sensor.expected * rule.low_pressure_ratio
            if high_flow and low_pressure:
                alerts.append(Alert(
                    code="POSSIBLE_LEAK",
                    severity="warning",
                    message=(f"{rule.name}: elevated flow and reduced pressure coincide; "
                             "investigate the sector before attributing a cause"),
                    sensor_id=flow_sensor.id,
                    asset_id=flow_sensor.asset_id,
                    observed_value=flow_reading.value,
                    threshold=flow_sensor.expected * rule.high_flow_ratio,
                    unit=flow_sensor.unit,
                ))

        severity_rank = {"critical": 0, "warning": 1, "info": 2}
        alerts.sort(key=lambda alert: (severity_rank.get(alert.severity, 9), alert.code, alert.sensor_id or ""))
        if any(alert.severity == "critical" for alert in alerts):
            status = "critical"
        elif not latest:
            status = "unknown"
        elif alerts or len(fresh_sensor_ids) < len(self._sensors):
            status = "warning"
        else:
            status = "healthy"

        alerts_by_sensor: dict[str, list[Alert]] = {}
        for item in alerts:
            if item.sensor_id is not None:
                alerts_by_sensor.setdefault(item.sensor_id, []).append(item)

        sensor_states: list[SensorSnapshot] = []
        for sensor in self.network.sensors:
            reading = latest.get(sensor.id)
            sensor_alerts = alerts_by_sensor.get(sensor.id, [])
            if reading is None:
                sensor_status = "missing"
                latest_value = None
                last_reading_at = None
                age_seconds = None
                alert_codes = ("MISSING_SENSOR_DATA",)
            else:
                latest_value = reading.value
                last_reading_at = reading.timestamp
                age_seconds = round((evaluation_time - reading.timestamp).total_seconds(), 2)
                alert_codes = tuple(sorted({item.code for item in sensor_alerts}))
                if sensor.id not in fresh_sensor_ids:
                    sensor_status = "stale"
                elif any(item.severity == "critical" for item in sensor_alerts):
                    sensor_status = "critical"
                elif sensor_alerts:
                    sensor_status = "warning"
                else:
                    sensor_status = "healthy"
            sensor_states.append(SensorSnapshot(
                sensor_id=sensor.id,
                name=sensor.name,
                asset_id=sensor.asset_id,
                metric=sensor.metric,
                unit=sensor.unit,
                status=sensor_status,
                latest_value=latest_value,
                last_reading_at=last_reading_at,
                age_seconds=age_seconds,
                alert_codes=alert_codes,
            ))

        return MonitoringReport(
            network_name=self.network.name,
            generated_at=evaluation_time,
            status=status,
            nodes_monitored=len(self.network.nodes),
            pipes_monitored=len(self.network.pipes),
            sensors_configured=len(self.network.sensors),
            sensors_reporting=len(fresh_sensor_ids),
            sensors_with_readings=len(latest),
            readings_received=len(normalized),
            alerts=tuple(alerts),
            sensor_states=tuple(sensor_states),
        )

    @staticmethod
    def _evaluate_sensor(sensor: Sensor, value: float) -> Alert | None:
        def alert(code: str, severity: str, message: str, threshold: float | None) -> Alert:
            return Alert(
                code=code,
                severity=severity,
                message=message,
                sensor_id=sensor.id,
                asset_id=sensor.asset_id,
                observed_value=value,
                threshold=threshold,
                unit=sensor.unit,
            )

        if sensor.min_value is not None and value < sensor.min_value:
            return alert("BELOW_HARD_LIMIT", "critical", f"{sensor.name} is below its configured minimum", sensor.min_value)
        if sensor.max_value is not None and value > sensor.max_value:
            return alert("ABOVE_HARD_LIMIT", "critical", f"{sensor.name} is above its configured maximum", sensor.max_value)
        if sensor.critical_low is not None and value <= sensor.critical_low:
            return alert("LOW_READING_CRITICAL", "critical", f"{sensor.name} is at or below its critical low threshold", sensor.critical_low)
        if sensor.warning_low is not None and value < sensor.warning_low:
            return alert("LOW_READING_WARNING", "warning", f"{sensor.name} is below its warning threshold", sensor.warning_low)
        if sensor.critical_high is not None and value >= sensor.critical_high:
            return alert("HIGH_READING_CRITICAL", "critical", f"{sensor.name} is at or above its critical high threshold", sensor.critical_high)
        if sensor.warning_high is not None and value > sensor.warning_high:
            return alert("HIGH_READING_WARNING", "warning", f"{sensor.name} is above its warning threshold", sensor.warning_high)

        if sensor.expected is not None and sensor.expected != 0:
            deviation_pct = abs(value - sensor.expected) / abs(sensor.expected) * 100.0
            if sensor.critical_deviation_pct is not None and deviation_pct >= sensor.critical_deviation_pct:
                return alert("BASELINE_DEVIATION_CRITICAL", "critical", f"{sensor.name} differs materially from its configured baseline", sensor.critical_deviation_pct)
            if sensor.warning_deviation_pct is not None and deviation_pct >= sensor.warning_deviation_pct:
                return alert("BASELINE_DEVIATION_WARNING", "warning", f"{sensor.name} differs from its configured baseline", sensor.warning_deviation_pct)
        return None
