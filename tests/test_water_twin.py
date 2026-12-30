"""Unit and integration tests for the water network monitoring twin."""

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import tempfile
import unittest

from water_twin import ConfigurationError, MonitoringEngine, TelemetryError, load_network_config, parse_readings
from water_twin.cli import main

ROOT = Path(__file__).resolve().parents[1]
NETWORK_PATH = ROOT / "data" / "network.json"
TELEMETRY_PATH = ROOT / "data" / "telemetry.json"


class NetworkConfigTests(unittest.TestCase):
    def test_sample_network_loads(self):
        config = load_network_config(NETWORK_PATH)
        self.assertEqual(len(config.nodes), 4)
        self.assertEqual(len(config.pipes), 3)
        self.assertEqual(len(config.sensors), 5)
        self.assertEqual(len(config.leak_rules), 1)

    def test_unknown_pipe_endpoint_is_rejected(self):
        payload = json.loads(NETWORK_PATH.read_text(encoding="utf-8"))
        payload["pipes"][0]["to_node"] = "missing-node"
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "network.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaisesRegex(ConfigurationError, "unknown endpoint"):
                load_network_config(path)

    def test_non_positive_pipe_length_is_rejected(self):
        payload = json.loads(NETWORK_PATH.read_text(encoding="utf-8"))
        payload["pipes"][0]["length_m"] = 0
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "network.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaisesRegex(ConfigurationError, "greater than"):
                load_network_config(path)

    def test_duplicate_sensor_id_is_rejected(self):
        payload = json.loads(NETWORK_PATH.read_text(encoding="utf-8"))
        payload["sensors"].append(dict(payload["sensors"][0]))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "network.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaisesRegex(ConfigurationError, "Duplicate id"):
                load_network_config(path)

    def test_invalid_leak_sensor_metric_is_rejected(self):
        payload = json.loads(NETWORK_PATH.read_text(encoding="utf-8"))
        payload["leak_rules"][0]["flow_sensor_id"] = "pressure-north"
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "network.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaisesRegex(ConfigurationError, "flow sensor"):
                load_network_config(path)

    def test_leak_pair_time_skew_must_be_positive_integer(self):
        payload = json.loads(NETWORK_PATH.read_text(encoding="utf-8"))
        payload["leak_rules"][0]["max_time_skew_seconds"] = 0
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "network.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaisesRegex(ConfigurationError, "at least 1"):
                load_network_config(path)

    def test_leak_pair_time_skew_rejects_fractional_seconds(self):
        payload = json.loads(NETWORK_PATH.read_text(encoding="utf-8"))
        payload["leak_rules"][0]["max_time_skew_seconds"] = 1.5
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "network.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaisesRegex(ConfigurationError, "whole number"):
                load_network_config(path)

    def test_percentage_deviation_requires_nonzero_baseline(self):
        payload = json.loads(NETWORK_PATH.read_text(encoding="utf-8"))
        payload["sensors"][0]["expected"] = 0
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "network.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaisesRegex(ConfigurationError, "non-zero expected baseline"):
                load_network_config(path)

    def test_inconsistent_high_thresholds_are_rejected(self):
        payload = json.loads(NETWORK_PATH.read_text(encoding="utf-8"))
        payload["sensors"][3]["warning_high"] = 5.0
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "network.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaisesRegex(ConfigurationError, "warning_high must be <= critical_high"):
                load_network_config(path)

    def test_expected_baseline_outside_hard_range_is_rejected(self):
        payload = json.loads(NETWORK_PATH.read_text(encoding="utf-8"))
        payload["sensors"][0]["expected"] = 250.0
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "network.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaisesRegex(ConfigurationError, "expected must be <= max_value"):
                load_network_config(path)

    def test_duplicate_json_object_keys_are_rejected(self):
        raw = NETWORK_PATH.read_text(encoding="utf-8").replace(
            '"name": "Demo Municipal Water Distribution Network",',
            '"name": "First name", "name": "Second name",',
            1,
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "network.json"
            path.write_text(raw, encoding="utf-8")
            with self.assertRaisesRegex(ConfigurationError, "duplicate JSON object key"):
                load_network_config(path)

    def test_non_standard_json_nan_is_rejected(self):
        raw = NETWORK_PATH.read_text(encoding="utf-8").replace('"expected": 85.0', '"expected": NaN', 1)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "network.json"
            path.write_text(raw, encoding="utf-8")
            with self.assertRaisesRegex(ConfigurationError, "non-standard JSON constant"):
                load_network_config(path)


class TelemetryParsingTests(unittest.TestCase):
    def setUp(self):
        self.config = load_network_config(NETWORK_PATH)
        self.valid_ids = set(self.config.sensor_by_id)

    def test_timestamp_timezone_is_required(self):
        payload = [{"sensor_id": "flow-west-main", "timestamp": "2026-12-22T13:55:00", "value": 10}]
        with self.assertRaisesRegex(TelemetryError, "timezone"):
            parse_readings(payload, self.valid_ids)

    def test_unknown_sensor_is_rejected(self):
        payload = [{"sensor_id": "unknown", "timestamp": "2026-12-22T13:55:00Z", "value": 10}]
        with self.assertRaisesRegex(TelemetryError, "unknown sensor"):
            parse_readings(payload, self.valid_ids)

    def test_nan_is_rejected(self):
        payload = [{"sensor_id": "flow-west-main", "timestamp": "2026-12-22T13:55:00Z", "value": float("nan")}]
        with self.assertRaisesRegex(TelemetryError, "finite"):
            parse_readings(payload, self.valid_ids)

    def test_duplicate_sensor_timestamp_is_rejected(self):
        timestamp = "2026-12-22T13:55:00Z"
        payload = [
            {"sensor_id": "flow-west-main", "timestamp": timestamp, "value": 10},
            {"sensor_id": "flow-west-main", "timestamp": timestamp, "value": 11},
        ]
        with self.assertRaisesRegex(TelemetryError, "duplicate"):
            parse_readings(payload, self.valid_ids)

    def test_readings_are_sorted(self):
        payload = [
            {"sensor_id": "flow-west-main", "timestamp": "2026-12-22T13:56:00Z", "value": 10},
            {"sensor_id": "pressure-north", "timestamp": "2026-12-22T13:55:00Z", "value": 20},
        ]
        readings = parse_readings(payload, self.valid_ids)
        self.assertLessEqual(readings[0].timestamp, readings[1].timestamp)


class MonitoringEngineTests(unittest.TestCase):
    def setUp(self):
        self.config = load_network_config(NETWORK_PATH)
        self.engine = MonitoringEngine(self.config)
        payload = json.loads(TELEMETRY_PATH.read_text(encoding="utf-8"))
        self.readings = parse_readings(payload, set(self.config.sensor_by_id))
        self.as_of = datetime.fromisoformat("2026-12-22T13:56:00+00:00")

    def test_sample_telemetry_detects_high_flow_low_pressure_and_quality_alert(self):
        report = self.engine.evaluate(self.readings, as_of=self.as_of)
        codes = {alert.code for alert in report.alerts}
        self.assertEqual(report.status, "warning")
        self.assertIn("BASELINE_DEVIATION_WARNING", codes)
        self.assertIn("LOW_READING_WARNING", codes)
        self.assertIn("HIGH_READING_WARNING", codes)
        self.assertIn("POSSIBLE_LEAK", codes)

    def test_empty_telemetry_is_unknown_not_healthy(self):
        report = self.engine.evaluate([], as_of=self.as_of)
        self.assertEqual(report.status, "unknown")
        self.assertEqual(report.sensors_reporting, 0)
        self.assertIn("MISSING_SENSOR_DATA", {alert.code for alert in report.alerts})
        self.assertTrue(all(item.status == "missing" for item in report.sensor_states))

    def test_partial_sensor_coverage_cannot_be_healthy(self):
        from water_twin.models import Reading
        report = self.engine.evaluate(
            [Reading("flow-west-main", self.as_of, 85.0)],
            as_of=self.as_of,
        )
        self.assertEqual(report.status, "warning")
        missing = next(alert for alert in report.alerts if alert.code == "MISSING_SENSOR_DATA")
        self.assertIn("pressure-north", missing.message)
        self.assertEqual(report.sensors_reporting, 1)
        sensor_states = {item.sensor_id: item for item in report.sensor_states}
        self.assertEqual(sensor_states["flow-west-main"].status, "healthy")
        self.assertEqual(sensor_states["pressure-north"].status, "missing")

    def test_stale_reading_is_flagged_and_not_used_for_value_rules(self):
        old = datetime.now(timezone.utc) - timedelta(hours=1)
        from water_twin.models import Reading
        report = self.engine.evaluate([Reading("flow-west-main", old, 125.0)], as_of=datetime.now(timezone.utc))
        codes = {alert.code for alert in report.alerts}
        self.assertIn("STALE_SENSOR_DATA", codes)
        self.assertIn("MISSING_SENSOR_DATA", codes)
        self.assertEqual(report.sensors_reporting, 0)
        self.assertEqual(report.sensors_with_readings, 1)
        flow_state = next(item for item in report.sensor_states if item.sensor_id == "flow-west-main")
        self.assertEqual(flow_state.status, "stale")
        self.assertEqual(flow_state.latest_value, 125.0)

    def test_future_reading_is_rejected(self):
        from water_twin.models import Reading
        future = self.as_of + timedelta(seconds=1)
        with self.assertRaisesRegex(TelemetryError, "later than as_of"):
            self.engine.evaluate([Reading("flow-west-main", future, 80.0)], as_of=self.as_of)

    def test_hard_limit_is_critical(self):
        from water_twin.models import Reading
        report = self.engine.evaluate(
            [Reading("turbidity-east-outlet", self.as_of, 6.0)], as_of=self.as_of
        )
        self.assertEqual(report.status, "critical")
        self.assertEqual(report.alerts[0].code, "ABOVE_HARD_LIMIT")
        state = next(item for item in report.sensor_states if item.sensor_id == "turbidity-east-outlet")
        self.assertEqual(state.status, "critical")
        self.assertEqual(state.latest_value, 6.0)

    def test_normal_values_produce_healthy_status(self):
        from water_twin.models import Reading
        readings = [
            Reading("flow-west-main", self.as_of, 85.0),
            Reading("pressure-north", self.as_of, 32.0),
            Reading("level-central-tank", self.as_of, 6.5),
            Reading("turbidity-east-outlet", self.as_of, 0.5),
            Reading("chlorine-east-outlet", self.as_of, 0.5),
        ]
        report = self.engine.evaluate(readings, as_of=self.as_of)
        self.assertEqual(report.status, "healthy")
        self.assertEqual(report.alerts, ())
        sensors = report.to_dict()["sensors"]
        self.assertEqual(len(sensors), 5)
        self.assertTrue(all(item["status"] == "healthy" for item in sensors))
        flow_state = next(item for item in sensors if item["sensor_id"] == "flow-west-main")
        self.assertEqual(flow_state["latest_value"], 85.0)
        self.assertEqual(flow_state["unit"], "L/s")

    def test_leak_rule_requires_both_fresh_signals(self):
        from water_twin.models import Reading
        readings = [
            Reading("flow-west-main", self.as_of, 125.0),
            Reading("pressure-north", self.as_of - timedelta(hours=1), 15.0),
        ]
        report = self.engine.evaluate(readings, as_of=self.as_of)
        self.assertNotIn("POSSIBLE_LEAK", {alert.code for alert in report.alerts})

    def test_leak_screen_rejects_fresh_but_time_skewed_pairs(self):
        from water_twin.models import Reading
        readings = [
            Reading("flow-west-main", self.as_of, 125.0),
            Reading("pressure-north", self.as_of - timedelta(seconds=120), 15.0),
        ]
        report = self.engine.evaluate(readings, as_of=self.as_of)
        codes = {alert.code for alert in report.alerts}
        self.assertNotIn("POSSIBLE_LEAK", codes)
        self.assertIn("LEAK_SCREEN_TIME_SKEW", codes)
        skew_alert = next(alert for alert in report.alerts if alert.code == "LEAK_SCREEN_TIME_SKEW")
        self.assertEqual(skew_alert.observed_value, 120.0)
        self.assertEqual(skew_alert.threshold, 60.0)

    def test_leak_screen_accepts_paired_readings_within_time_skew(self):
        from water_twin.models import Reading
        readings = [
            Reading("flow-west-main", self.as_of, 125.0),
            Reading("pressure-north", self.as_of - timedelta(seconds=30), 15.0),
        ]
        report = self.engine.evaluate(readings, as_of=self.as_of)
        self.assertIn("POSSIBLE_LEAK", {alert.code for alert in report.alerts})

    def test_duplicate_readings_are_rejected_by_engine(self):
        from water_twin.models import Reading
        reading = Reading("flow-west-main", self.as_of, 85.0)
        with self.assertRaisesRegex(TelemetryError, "duplicate"):
            self.engine.evaluate([reading, reading], as_of=self.as_of)


class CliTests(unittest.TestCase):
    def test_validate_command(self):
        self.assertEqual(main(["validate", "--network", str(NETWORK_PATH)]), 0)

    def test_demo_json_output(self):
        import contextlib
        import io
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            status = main(["demo", "--format", "json"])
        self.assertEqual(status, 0)
        parsed = json.loads(output.getvalue())
        self.assertEqual(parsed["network"], "Demo Municipal Water Distribution Network")
        self.assertIn("POSSIBLE_LEAK", {item["code"] for item in parsed["alerts"]})
        self.assertEqual(len(parsed["sensors"]), 5)
        self.assertIn("status", parsed["sensors"][0])

    def test_telemetry_duplicate_json_keys_are_rejected(self):
        from water_twin.cli import _load_telemetry
        from water_twin.errors import WaterTwinError
        raw = '[{"sensor_id":"flow-west-main","sensor_id":"pressure-north","timestamp":"2026-12-22T13:55:00Z","value":20}]'
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "telemetry.json"
            path.write_text(raw, encoding="utf-8")
            with self.assertRaisesRegex(WaterTwinError, "duplicate JSON object key"):
                _load_telemetry(path, set(load_network_config(NETWORK_PATH).sensor_by_id))

    def test_output_write_error_returns_clean_cli_error(self):
        import contextlib
        import io
        with tempfile.TemporaryDirectory() as directory:
            parent_file = Path(directory) / "not-a-directory"
            parent_file.write_text("x", encoding="utf-8")
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                status = main(["demo", "--output", str(parent_file / "report.json")])
        self.assertEqual(status, 1)
        self.assertIn("error:", stderr.getvalue())


    def test_csv_telemetry_accepts_utf8_bom_and_reordered_columns(self):
        from water_twin.cli import _load_telemetry
        from water_twin.errors import WaterTwinError
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "telemetry.csv"
            path.write_text(
                "\ufeffvalue,timestamp,sensor_id\n"
                "85.0,2026-12-22T13:55:00Z,flow-west-main\n",
                encoding="utf-8",
            )
            readings = _load_telemetry(path, self._valid_sensor_ids(), "csv")
        self.assertEqual(len(readings), 1)
        self.assertEqual(readings[0].sensor_id, "flow-west-main")
        self.assertEqual(readings[0].value, 85.0)

    def _valid_sensor_ids(self):
        return set(load_network_config(NETWORK_PATH).sensor_by_id)

    def test_csv_telemetry_rejects_duplicate_headers(self):
        from water_twin.cli import _load_telemetry
        from water_twin.errors import WaterTwinError
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "telemetry.csv"
            path.write_text(
                "sensor_id,sensor_id,value\n"
                "flow-west-main,pressure-north,12\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(WaterTwinError, "duplicate column names"):
                _load_telemetry(path, self._valid_sensor_ids(), "csv")

    def test_csv_telemetry_rejects_wrong_row_width(self):
        from water_twin.cli import _load_telemetry
        from water_twin.errors import WaterTwinError
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "telemetry.csv"
            path.write_text(
                "sensor_id,timestamp,value\n"
                "flow-west-main,2026-12-22T13:55:00Z\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(WaterTwinError, "row 2 has 2 columns"):
                _load_telemetry(path, self._valid_sensor_ids(), "csv")

    def test_csv_telemetry_rejects_non_numeric_values(self):
        from water_twin.cli import _load_telemetry
        from water_twin.errors import WaterTwinError
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "telemetry.csv"
            path.write_text(
                "sensor_id,timestamp,value\n"
                "flow-west-main,2026-12-22T13:55:00Z,not-a-number\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(WaterTwinError, "row 2: value must be a finite number"):
                _load_telemetry(path, self._valid_sensor_ids(), "csv")

    def test_monitor_command_accepts_csv_telemetry(self):
        import contextlib
        import io
        timestamp = "2026-12-22T13:56:00+00:00"
        rows = [
            ("flow-west-main", 85.0),
            ("pressure-north", 32.0),
            ("level-central-tank", 6.5),
            ("turbidity-east-outlet", 0.5),
            ("chlorine-east-outlet", 0.5),
        ]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "telemetry.csv"
            path.write_text(
                "sensor_id,timestamp,value\n" +
                "".join(f"{sensor_id},{timestamp},{value}\n" for sensor_id, value in rows),
                encoding="utf-8",
            )
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                status = main([
                    "monitor",
                    "--network", str(NETWORK_PATH),
                    "--telemetry", str(path),
                    "--telemetry-format", "csv",
                    "--as-of", timestamp,
                    "--format", "json",
                ])
        parsed = json.loads(output.getvalue())
        self.assertEqual(status, 0)
        self.assertEqual(parsed["status"], "healthy")
        self.assertEqual(parsed["telemetry"]["readings_received"], 5)


if __name__ == "__main__":
    unittest.main()
