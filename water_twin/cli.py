"""Command-line interface for validating and monitoring water networks."""

from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from typing import Any

from .config import load_network_config
from .engine import MonitoringEngine
from .errors import WaterTwinError
from .models import parse_readings, parse_timestamp
from .json_utils import load_json_file

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_NETWORK = ROOT / "data" / "network.json"
DEFAULT_TELEMETRY = ROOT / "data" / "telemetry.json"


def _load_csv_telemetry(path: str | Path) -> list[dict[str, Any]]:
    """Load strict CSV telemetry with the same domain validation as JSON input."""
    source = Path(path)
    expected_columns = ("sensor_id", "timestamp", "value")
    payload: list[dict[str, Any]] = []

    try:
        with source.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.reader(handle, strict=True)
            try:
                headers = next(reader)
            except StopIteration as exc:
                raise WaterTwinError(
                    f"Telemetry CSV file {source} is empty; expected a header row"
                ) from exc

            headers = [header.strip() for header in headers]
            if len(headers) != len(set(headers)):
                raise WaterTwinError(f"Telemetry CSV file {source} has duplicate column names")

            missing = sorted(set(expected_columns) - set(headers))
            unexpected = sorted(set(headers) - set(expected_columns))
            if missing or unexpected:
                details = []
                if missing:
                    details.append("missing columns: " + ", ".join(missing))
                if unexpected:
                    details.append("unexpected columns: " + ", ".join(unexpected))
                raise WaterTwinError(
                    f"Telemetry CSV file {source} has an invalid header ({'; '.join(details)}); "
                    "expected sensor_id, timestamp, value"
                )

            positions = {name: headers.index(name) for name in expected_columns}
            for row_number, row in enumerate(reader, start=2):
                if not row:
                    continue
                if len(row) != len(headers):
                    raise WaterTwinError(
                        f"Telemetry CSV row {row_number} has {len(row)} columns; "
                        f"expected {len(headers)}"
                    )

                values = [value.strip() for value in row]
                try:
                    numeric_value = float(values[positions["value"]])
                except ValueError as exc:
                    raise WaterTwinError(
                        f"Telemetry CSV row {row_number}: value must be a finite number"
                    ) from exc
                payload.append({
                    "sensor_id": values[positions["sensor_id"]],
                    "timestamp": values[positions["timestamp"]],
                    "value": numeric_value,
                })
    except (OSError, UnicodeError, csv.Error) as exc:
        raise WaterTwinError(f"Cannot read telemetry CSV file {source}: {exc}") from exc

    return payload


def _load_telemetry(
    path: str | Path,
    sensor_ids: set[str],
    telemetry_format: str = "json",
):
    """Load JSON or CSV telemetry and validate it through the shared parser."""
    source = Path(path)
    if telemetry_format == "json":
        payload = load_json_file(source, error_type=WaterTwinError, description="telemetry file")
    elif telemetry_format == "csv":
        payload = _load_csv_telemetry(source)
    else:
        raise WaterTwinError(f"Unsupported telemetry format: {telemetry_format}")
    return parse_readings(payload, sensor_ids)


def _render_text(report) -> str:
    data = report.to_dict()
    lines = [
        f"Water network: {report.network_name}",
        f"Status: {report.status.upper()}",
        f"Generated at: {report.generated_at.isoformat()}",
        f"Assets: {report.nodes_monitored} nodes, {report.pipes_monitored} pipes",
        (f"Telemetry: {report.sensors_reporting}/{report.sensors_configured} sensors fresh; "
         f"{report.sensors_with_readings} sensors have readings, {report.readings_received} readings received"),
        (f"Alerts: {data['alert_counts']['critical']} critical, "
         f"{data['alert_counts']['warning']} warning"),
    ]
    lines.append("Sensor status:")
    for sensor in report.sensor_states:
        value_text = (
            f"{sensor.latest_value:g} {sensor.unit}"
            if sensor.latest_value is not None else "no reading"
        )
        age_text = f", {sensor.age_seconds:g}s old" if sensor.age_seconds is not None else ""
        lines.append(f"  [{sensor.status.upper()}] {sensor.sensor_id}: {value_text}{age_text}")

    if report.alerts:
        lines.append("Findings:")
        for item in report.alerts:
            suffix = f" ({item.observed_value:g} {item.unit})" if item.observed_value is not None and item.unit else ""
            lines.append(f"  [{item.severity.upper()}] {item.code}: {item.message}{suffix}")
    else:
        lines.append("Findings: no configured rules were breached by the supplied fresh readings")
    lines.append("Note: this is a threshold-based monitoring screen, not a calibrated hydraulic simulation.")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="water-twin",
        description="Validate and monitor a water distribution network using timestamped sensor data.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    validate = subparsers.add_parser("validate", help="validate a network configuration")
    validate.add_argument("--network", default=str(DEFAULT_NETWORK), help="path to network JSON")

    monitor = subparsers.add_parser("monitor", help="evaluate telemetry against network rules")
    monitor.add_argument("--network", default=str(DEFAULT_NETWORK), help="path to network JSON")
    monitor.add_argument("--telemetry", default=str(DEFAULT_TELEMETRY), help="path to telemetry input")
    monitor.add_argument(
        "--telemetry-format", choices=("json", "csv"), default="json",
        help="telemetry input format (default: json)",
    )
    monitor.add_argument("--as-of", help="evaluation timestamp (ISO 8601 with timezone); defaults to current UTC")
    monitor.add_argument("--format", choices=("text", "json"), default="text", help="report format")
    monitor.add_argument("--output", help="optional path to write the report")

    demo = subparsers.add_parser("demo", help="run the bundled simulated network and telemetry")
    demo.add_argument("--format", choices=("text", "json"), default="text", help="report format")
    demo.add_argument("--output", help="optional path to write the report")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        network_path = DEFAULT_NETWORK if args.command == "demo" else args.network
        network = load_network_config(network_path)
        if args.command == "validate":
            print(f"Valid network configuration: {network.name} ({len(network.nodes)} nodes, {len(network.pipes)} pipes, {len(network.sensors)} sensors)")
            return 0

        telemetry_path = DEFAULT_TELEMETRY if args.command == "demo" else args.telemetry
        telemetry_format = "json" if args.command == "demo" else args.telemetry_format
        readings = _load_telemetry(telemetry_path, set(network.sensor_by_id), telemetry_format)
        if args.command == "demo":
            as_of = max((item.timestamp for item in readings), default=datetime.now(timezone.utc))
        elif args.as_of:
            as_of = parse_timestamp(args.as_of, context="--as-of")
        else:
            as_of = datetime.now(timezone.utc)
        report = MonitoringEngine(network).evaluate(readings, as_of=as_of)
        rendered = json.dumps(report.to_dict(), indent=2, sort_keys=True) if args.format == "json" else _render_text(report)
        if args.output:
            destination = Path(args.output)
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_text(rendered + "\n", encoding="utf-8")
        print(rendered)
        return 2 if report.status == "critical" else 0
    except (WaterTwinError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
