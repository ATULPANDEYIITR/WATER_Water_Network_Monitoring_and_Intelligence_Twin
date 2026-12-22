"""Network configuration loading and domain validation."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Mapping

from .errors import ConfigurationError
from .models import LeakRule, NetworkConfig, Node, Pipe, Sensor
from .json_utils import load_json_file

SUPPORTED_METRICS = {"flow", "pressure", "level", "turbidity", "chlorine", "ph"}
NODE_KINDS = {"reservoir", "tank", "junction"}


def _object(value: Any, context: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise ConfigurationError(f"{context} must be a JSON object")
    return value


def _array(value: Any, context: str) -> list[Any]:
    if not isinstance(value, list):
        raise ConfigurationError(f"{context} must be a JSON array")
    return value


def _text(value: Any, context: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ConfigurationError(f"{context} must be a non-empty string")
    return value.strip()


def _number(value: Any, context: str, *, minimum: float | None = None, exclusive: bool = False) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ConfigurationError(f"{context} must be a number")
    try:
        result = float(value)
    except OverflowError as exc:
        raise ConfigurationError(f"{context} is outside the supported numeric range") from exc
    if not math.isfinite(result):
        raise ConfigurationError(f"{context} must be finite")
    if minimum is not None and (result <= minimum if exclusive else result < minimum):
        operator = "greater than" if exclusive else "at least"
        raise ConfigurationError(f"{context} must be {operator} {minimum}")
    return result


def _optional_number(item: Mapping[str, Any], key: str, context: str, *, minimum: float | None = None, exclusive: bool = False) -> float | None:
    if key not in item or item[key] is None:
        return None
    return _number(item[key], f"{context}.{key}", minimum=minimum, exclusive=exclusive)


def _unique(items: list[Any], context: str, field: str = "id") -> None:
    values: set[str] = set()
    for index, item in enumerate(items):
        obj = _object(item, f"{context}[{index}]")
        value = _text(obj.get(field), f"{context}[{index}].{field}")
        if value in values:
            raise ConfigurationError(f"Duplicate {field} {value!r} in {context}")
        values.add(value)


def load_network_config(path: str | Path) -> NetworkConfig:
    """Load and validate a water network JSON configuration file."""
    source = Path(path)
    payload = load_json_file(source, error_type=ConfigurationError, description="network configuration")

    root = _object(payload, "network configuration")
    name = _text(root.get("name"), "network configuration.name")
    max_age_raw = root.get("max_reading_age_seconds", 900)
    max_age = int(_number(max_age_raw, "max_reading_age_seconds", minimum=1))
    if max_age != max_age_raw:
        raise ConfigurationError("max_reading_age_seconds must be a whole number")

    nodes_raw = _array(root.get("nodes"), "nodes")
    pipes_raw = _array(root.get("pipes"), "pipes")
    sensors_raw = _array(root.get("sensors"), "sensors")
    leak_raw = _array(root.get("leak_rules", []), "leak_rules")
    if not nodes_raw:
        raise ConfigurationError("The network must define at least one node")
    _unique(nodes_raw, "nodes")
    _unique(pipes_raw, "pipes")
    _unique(sensors_raw, "sensors")
    _unique(leak_raw, "leak_rules")

    nodes: list[Node] = []
    for index, raw in enumerate(nodes_raw):
        item = _object(raw, f"nodes[{index}]")
        kind = _text(item.get("kind"), f"nodes[{index}].kind").lower()
        if kind not in NODE_KINDS:
            raise ConfigurationError(f"nodes[{index}].kind must be one of {sorted(NODE_KINDS)}")
        nodes.append(Node(
            id=_text(item.get("id"), f"nodes[{index}].id"),
            name=_text(item.get("name"), f"nodes[{index}].name"),
            kind=kind,
        ))
    node_ids = {node.id for node in nodes}

    pipes: list[Pipe] = []
    for index, raw in enumerate(pipes_raw):
        item = _object(raw, f"pipes[{index}]")
        start = _text(item.get("from_node"), f"pipes[{index}].from_node")
        end = _text(item.get("to_node"), f"pipes[{index}].to_node")
        if start not in node_ids or end not in node_ids:
            raise ConfigurationError(f"pipes[{index}] references an unknown endpoint")
        if start == end:
            raise ConfigurationError(f"pipes[{index}] cannot connect a node to itself")
        pipes.append(Pipe(
            id=_text(item.get("id"), f"pipes[{index}].id"),
            name=_text(item.get("name"), f"pipes[{index}].name"),
            from_node=start,
            to_node=end,
            length_m=_number(item.get("length_m"), f"pipes[{index}].length_m", minimum=0, exclusive=True),
            diameter_mm=_number(item.get("diameter_mm"), f"pipes[{index}].diameter_mm", minimum=0, exclusive=True),
        ))
    asset_ids = node_ids | {pipe.id for pipe in pipes}

    sensors: list[Sensor] = []
    for index, raw in enumerate(sensors_raw):
        item = _object(raw, f"sensors[{index}]")
        metric = _text(item.get("metric"), f"sensors[{index}].metric").lower()
        if metric not in SUPPORTED_METRICS:
            raise ConfigurationError(f"sensors[{index}].metric must be one of {sorted(SUPPORTED_METRICS)}")
        asset_id = _text(item.get("asset_id"), f"sensors[{index}].asset_id")
        if asset_id not in asset_ids:
            raise ConfigurationError(f"sensors[{index}] references unknown asset {asset_id!r}")
        expected = _optional_number(item, "expected", f"sensors[{index}]")
        min_value = _optional_number(item, "min_value", f"sensors[{index}]")
        max_value = _optional_number(item, "max_value", f"sensors[{index}]")
        warning_low = _optional_number(item, "warning_low", f"sensors[{index}]")
        critical_low = _optional_number(item, "critical_low", f"sensors[{index}]")
        warning_high = _optional_number(item, "warning_high", f"sensors[{index}]")
        critical_high = _optional_number(item, "critical_high", f"sensors[{index}]")
        warning_deviation = _optional_number(item, "warning_deviation_pct", f"sensors[{index}]", minimum=0, exclusive=True)
        critical_deviation = _optional_number(item, "critical_deviation_pct", f"sensors[{index}]", minimum=0, exclusive=True)
        if min_value is not None and max_value is not None and min_value >= max_value:
            raise ConfigurationError(f"sensors[{index}] min_value must be lower than max_value")
        if warning_deviation is not None and critical_deviation is not None and critical_deviation < warning_deviation:
            raise ConfigurationError(f"sensors[{index}] critical_deviation_pct must be >= warning_deviation_pct")
        if (warning_deviation is not None or critical_deviation is not None) and (expected is None or expected == 0):
            raise ConfigurationError(f"sensors[{index}] percentage deviation thresholds require a non-zero expected baseline")
        if critical_low is not None and warning_low is not None and critical_low > warning_low:
            raise ConfigurationError(f"sensors[{index}] critical_low must be <= warning_low")
        if warning_high is not None and critical_high is not None and warning_high > critical_high:
            raise ConfigurationError(f"sensors[{index}] warning_high must be <= critical_high")
        if expected is not None and min_value is not None and expected < min_value:
            raise ConfigurationError(f"sensors[{index}] expected must be >= min_value")
        if expected is not None and max_value is not None and expected > max_value:
            raise ConfigurationError(f"sensors[{index}] expected must be <= max_value")
        for threshold_name, threshold_value in (
            ("warning_low", warning_low),
            ("critical_low", critical_low),
            ("warning_high", warning_high),
            ("critical_high", critical_high),
        ):
            if threshold_value is None:
                continue
            if min_value is not None and threshold_value < min_value:
                raise ConfigurationError(f"sensors[{index}] {threshold_name} must be >= min_value")
            if max_value is not None and threshold_value > max_value:
                raise ConfigurationError(f"sensors[{index}] {threshold_name} must be <= max_value")
        sensors.append(Sensor(
            id=_text(item.get("id"), f"sensors[{index}].id"),
            name=_text(item.get("name"), f"sensors[{index}].name"),
            asset_id=asset_id,
            metric=metric,
            unit=_text(item.get("unit"), f"sensors[{index}].unit"),
            expected=expected,
            min_value=min_value,
            max_value=max_value,
            warning_low=warning_low,
            critical_low=critical_low,
            warning_high=warning_high,
            critical_high=critical_high,
            warning_deviation_pct=warning_deviation,
            critical_deviation_pct=critical_deviation,
        ))

    sensor_by_id = {sensor.id: sensor for sensor in sensors}
    leak_rules: list[LeakRule] = []
    for index, raw in enumerate(leak_raw):
        item = _object(raw, f"leak_rules[{index}]")
        flow_id = _text(item.get("flow_sensor_id"), f"leak_rules[{index}].flow_sensor_id")
        pressure_id = _text(item.get("pressure_sensor_id"), f"leak_rules[{index}].pressure_sensor_id")
        if flow_id not in sensor_by_id or sensor_by_id[flow_id].metric != "flow":
            raise ConfigurationError(f"leak_rules[{index}] must reference a configured flow sensor")
        if pressure_id not in sensor_by_id or sensor_by_id[pressure_id].metric != "pressure":
            raise ConfigurationError(f"leak_rules[{index}] must reference a configured pressure sensor")
        if (sensor_by_id[flow_id].expected is None or sensor_by_id[flow_id].expected <= 0
                or sensor_by_id[pressure_id].expected is None or sensor_by_id[pressure_id].expected <= 0):
            raise ConfigurationError(f"leak_rules[{index}] sensors must have positive expected baseline values")
        max_skew_raw = item.get("max_time_skew_seconds", 60)
        max_skew_value = _number(max_skew_raw, f"leak_rules[{index}].max_time_skew_seconds", minimum=1)
        max_skew = int(max_skew_value)
        if max_skew != max_skew_value:
            raise ConfigurationError(f"leak_rules[{index}].max_time_skew_seconds must be a whole number")
        leak_rules.append(LeakRule(
            id=_text(item.get("id"), f"leak_rules[{index}].id"),
            name=_text(item.get("name"), f"leak_rules[{index}].name"),
            flow_sensor_id=flow_id,
            pressure_sensor_id=pressure_id,
            high_flow_ratio=_number(item.get("high_flow_ratio"), f"leak_rules[{index}].high_flow_ratio", minimum=1, exclusive=True),
            low_pressure_ratio=_number(item.get("low_pressure_ratio"), f"leak_rules[{index}].low_pressure_ratio", minimum=0, exclusive=True),
            max_time_skew_seconds=max_skew,
        ))

    return NetworkConfig(
        name=name,
        max_reading_age_seconds=max_age,
        nodes=tuple(nodes),
        pipes=tuple(pipes),
        sensors=tuple(sensors),
        leak_rules=tuple(leak_rules),
    )
