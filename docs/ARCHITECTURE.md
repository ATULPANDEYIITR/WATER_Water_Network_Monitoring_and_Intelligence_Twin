# Architecture

## Runtime components

- **Network configuration loader (`water_twin.config`)** reads the JSON network model and validates node kinds, pipe geometry, asset references, sensor metrics, threshold ordering, and leak-rule references.
- **Telemetry parser (`water_twin.models`)** accepts timezone-aware ISO 8601 readings, finite numeric values, configured sensor identifiers, and unique sensor/timestamp pairs.
- **Monitoring engine (`water_twin.engine`)** selects the latest observation per sensor, checks freshness, evaluates configured limits, applies time-aligned paired flow/pressure leak screening, and assembles a status snapshot for every configured sensor.
- **CLI (`water_twin.cli`)** exposes configuration validation and monitoring reports in text or JSON. It has no write path to field equipment.
- **Native topology checker (`main.cpp`)** validates a CSV representation of node and pipe connectivity and reports connected components. It is a supporting topology utility, not a second telemetry engine.

## Data flow

1. An operator supplies a network JSON file containing nodes, pipes, sensors, thresholds, and optional leak-screen rules.
2. A telemetry export supplies sensor identifiers, ISO 8601 timestamps with offsets, and numeric values as JSON or strict CSV. CSV headers are validated before rows are passed to the shared telemetry parser.
3. The parser rejects invalid, ambiguous, or unknown measurements. JSON and CSV inputs converge on the same domain validation, so input format does not change sensor identity, timestamp, duplicate-reading, or finite-number rules.
4. The engine evaluates the newest reading from each sensor against the configured freshness window and rules.
5. The CLI emits a structured report. Critical status returns exit code `2`; input/configuration errors return exit code `1`; warning/healthy/unknown reports return exit code `0`.

## Important boundaries

This release implements a threshold-based monitoring twin. It does not solve hydraulic equations, estimate pipe roughness, infer demand, calibrate sensors, or prove a leak. A `POSSIBLE_LEAK` finding means only that a configured fresh flow reading is high while its paired pressure reading is low. The operator must verify the event with independent measurements and field procedures.

The bundled network and telemetry are synthetic. They are safe examples and must not be used as operating thresholds for a real distribution system. The application is read-only and has no PLC, pump, valve, SCADA, or actuator integration.

## Additional input and telemetry safeguards

Duplicate JSON object keys and non-standard JSON numeric constants are rejected before domain validation. Missing configured sensors generate an explicit warning, and partial sensor coverage is never classified as healthy.

A paired flow/pressure rule with measurements outside its configured time window emits `LEAK_SCREEN_TIME_SKEW` and does not emit a `POSSIBLE_LEAK` result for that pair.

The report includes a complete per-sensor inventory. Each snapshot records status (`healthy`, `warning`, `critical`, `stale`, or `missing`), latest value and unit, last reading timestamp, age at evaluation time, and associated alert codes.
