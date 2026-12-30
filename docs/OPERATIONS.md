# Operations guide

## Routine workflow

1. Maintain a reviewed network JSON file with unique node, pipe, and sensor identifiers.
2. Set units and thresholds using approved site engineering procedures. Keep the source and review date for each threshold with the operator's asset records.
3. Export telemetry with sensor identifiers, ISO 8601 timestamps including a timezone, and numeric values.
4. Run `python main.py validate --network <network.json>` after configuration changes.
5. Run `python main.py monitor --network <network.json> --telemetry <telemetry.json> --format json --output reports/latest.json` for a monitoring cycle. For CSV exports, add `--telemetry-format csv`; the required header is `sensor_id,timestamp,value` (column order is flexible).
6. Investigate stale sensors and warnings. Treat possible-leak findings as leads for verification, not confirmed faults.

## Exit codes

- Python CLI `0`: report generated; status is healthy, warning, or unknown.
- Partial sensor coverage produces a warning. No sensor readings produce an unknown report with a missing-data finding.
- Python CLI `1`: input, configuration, or telemetry error.
- Python CLI `2`: report generated with at least one critical finding.
- Native topology checker: `0` for a connected topology, `1` for invalid input, `2` for a disconnected topology, and `64` for invalid command-line arguments.

## Operational safeguards

- Start in shadow mode with synthetic or historical telemetry.
- Validate units, timestamp synchronization, sensor mapping, and threshold provenance before interpreting alerts.
- Investigate `LEAK_SCREEN_TIME_SKEW` findings. The paired readings exceeded the configured timestamp window, so the leak screen was skipped.
- Review alert rates and false positives with water-network operators before production monitoring.
- Keep telemetry exports and generated reports under the organization's data retention and access controls.
- Do not connect this version to control systems. It has no actuator interface or automated remediation.

## Sensor inventory

Every monitoring report includes one entry per configured sensor. Review `status`, `latest_value`, `last_reading_at`, and `age_seconds` before interpreting aggregate network status. A `missing` sensor has supplied no reading; a `stale` sensor has a reading outside the configured freshness window. Alert codes attached to a sensor explain why its state is `warning` or `critical`.
