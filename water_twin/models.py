"""Typed domain models and strict JSON telemetry parsing."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import math
from typing import Any, Mapping

from .errors import TelemetryError


@dataclass(frozen=True)
class Node:
    id: str
    name: str
    kind: str


@dataclass(frozen=True)
class Pipe:
    id: str
    name: str
    from_node: str
    to_node: str
    length_m: float
    diameter_mm: float


@dataclass(frozen=True)
class Sensor:
    id: str
    name: str
    asset_id: str
    metric: str
    unit: str
    expected: float | None
    min_value: float | None
    max_value: float | None
    warning_low: float | None
    critical_low: float | None
    warning_high: float | None
    critical_high: float | None
    warning_deviation_pct: float | None
    critical_deviation_pct: float | None


@dataclass(frozen=True)
class LeakRule:
    id: str
    name: str
    flow_sensor_id: str
    pressure_sensor_id: str
    high_flow_ratio: float
    low_pressure_ratio: float
    max_time_skew_seconds: int


@dataclass(frozen=True)
class NetworkConfig:
    name: str
    max_reading_age_seconds: int
    nodes: tuple[Node, ...]
    pipes: tuple[Pipe, ...]
    sensors: tuple[Sensor, ...]
    leak_rules: tuple[LeakRule, ...]

    @property
    def sensor_by_id(self) -> dict[str, Sensor]:
        return {sensor.id: sensor for sensor in self.sensors}

    @property
    def node_by_id(self) -> dict[str, Node]:
        return {node.id: node for node in self.nodes}

    @property
    def pipe_by_id(self) -> dict[str, Pipe]:
        return {pipe.id: pipe for pipe in self.pipes}


@dataclass(frozen=True)
class Reading:
    sensor_id: str
    timestamp: datetime
    value: float


@dataclass(frozen=True)
class Alert:
    code: str
    severity: str
    message: str
    sensor_id: str | None = None
    asset_id: str | None = None
    observed_value: float | None = None
    threshold: float | None = None
    unit: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "severity": self.severity,
            "message": self.message,
            "sensor_id": self.sensor_id,
            "asset_id": self.asset_id,
            "observed_value": self.observed_value,
            "threshold": self.threshold,
            "unit": self.unit,
        }


@dataclass(frozen=True)
class SensorSnapshot:
    sensor_id: str
    name: str
    asset_id: str
    metric: str
    unit: str
    status: str
    latest_value: float | None
    last_reading_at: datetime | None
    age_seconds: float | None
    alert_codes: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "sensor_id": self.sensor_id,
            "name": self.name,
            "asset_id": self.asset_id,
            "metric": self.metric,
            "unit": self.unit,
            "status": self.status,
            "latest_value": self.latest_value,
            "last_reading_at": self.last_reading_at.isoformat() if self.last_reading_at else None,
            "age_seconds": self.age_seconds,
            "alert_codes": list(self.alert_codes),
        }


@dataclass(frozen=True)
class MonitoringReport:
    network_name: str
    generated_at: datetime
    status: str
    nodes_monitored: int
    pipes_monitored: int
    sensors_configured: int
    sensors_reporting: int
    sensors_with_readings: int
    readings_received: int
    alerts: tuple[Alert, ...]
    sensor_states: tuple[SensorSnapshot, ...]

    def to_dict(self) -> dict[str, Any]:
        counts = {
            "critical": sum(alert.severity == "critical" for alert in self.alerts),
            "warning": sum(alert.severity == "warning" for alert in self.alerts),
            "info": sum(alert.severity == "info" for alert in self.alerts),
        }
        return {
            "network": self.network_name,
            "generated_at": self.generated_at.isoformat(),
            "status": self.status,
            "assets": {"nodes": self.nodes_monitored, "pipes": self.pipes_monitored},
            "telemetry": {
                "sensors_configured": self.sensors_configured,
                "sensors_reporting": self.sensors_reporting,
                "sensors_with_readings": self.sensors_with_readings,
                "readings_received": self.readings_received,
            },
            "alert_counts": counts,
            "sensors": [sensor.to_dict() for sensor in self.sensor_states],
            "alerts": [alert.to_dict() for alert in self.alerts],
        }


def parse_timestamp(value: Any, *, context: str) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise TelemetryError(f"{context}: timestamp must be a non-empty ISO 8601 string")
    normalized = value.strip()
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise TelemetryError(f"{context}: invalid ISO 8601 timestamp {value!r}") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise TelemetryError(f"{context}: timestamp must include a timezone offset")
    return parsed


def parse_readings(payload: Any, valid_sensor_ids: set[str]) -> tuple[Reading, ...]:
    """Parse a JSON array of readings, rejecting ambiguous or unsafe values."""
    if not isinstance(payload, list):
        raise TelemetryError("Telemetry document must be a JSON array")

    readings: list[Reading] = []
    seen: set[tuple[str, datetime]] = set()
    for index, item in enumerate(payload):
        context = f"telemetry[{index}]"
        if not isinstance(item, Mapping):
            raise TelemetryError(f"{context}: each reading must be a JSON object")
        sensor_id = item.get("sensor_id")
        if not isinstance(sensor_id, str) or not sensor_id.strip():
            raise TelemetryError(f"{context}: sensor_id must be a non-empty string")
        sensor_id = sensor_id.strip()
        if sensor_id not in valid_sensor_ids:
            raise TelemetryError(f"{context}: unknown sensor_id {sensor_id!r}")
        timestamp = parse_timestamp(item.get("timestamp"), context=context)
        raw_value = item.get("value")
        if isinstance(raw_value, bool) or not isinstance(raw_value, (int, float)):
            raise TelemetryError(f"{context}: value must be a finite number")
        try:
            value = float(raw_value)
        except OverflowError as exc:
            raise TelemetryError(f"{context}: value is outside the supported numeric range") from exc
        if not math.isfinite(value):
            raise TelemetryError(f"{context}: value must be a finite number")
        identity = (sensor_id, timestamp)
        if identity in seen:
            raise TelemetryError(f"{context}: duplicate reading for {sensor_id!r} at {timestamp.isoformat()}")
        seen.add(identity)
        readings.append(Reading(sensor_id=sensor_id, timestamp=timestamp, value=value))
    return tuple(sorted(readings, key=lambda reading: reading.timestamp))
