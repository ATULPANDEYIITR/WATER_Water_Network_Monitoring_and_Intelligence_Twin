# WATER - Water Network Monitoring and Intelligence Twin

A read-only, configurable monitoring twin for water distribution networks. It validates network topology and sensor mappings, ingests timestamped telemetry, checks pressure/flow/tank-level/water-quality measurements against operator-defined limits, identifies stale sensors, and screens paired flow/pressure signals for possible leaks.

> **Scope and safety:** This release is a threshold-based monitoring and screening tool, not a calibrated hydraulic solver or a leak-diagnosis system. The bundled network and telemetry are synthetic examples. Do not use sample thresholds for real assets, connect this release to control equipment, or treat an alert as an instruction to operate valves or pumps.

## Features

- JSON network model for reservoirs, tanks, junctions, pipes, and sensors.
- Strict validation of identifiers, pipe dimensions, topology references, metric types, threshold ordering, and leak-rule references.
- Strict JSON parsing rejects duplicate object keys and non-standard numeric constants.
- Timezone-aware JSON and CSV telemetry ingestion with finite-number, sensor-identity, and duplicate-reading checks.
- Freshness checks that report stale sensors and exclude stale observations from value and leak-screen evaluation.
- Configurable hard limits, low/high operating limits, and percentage deviation from a configured baseline.
- Conservative `POSSIBLE_LEAK` screening requiring concurrent fresh high-flow and low-pressure signals.
- Per-sensor status inventory with latest value, unit, last timestamp, freshness age, and alert codes.
- Human-readable and JSON reports, deterministic sample data, unit/integration tests, and GitHub Actions CI.
- Optional C++17 topology checker for node/pipe CSV exports.

## Requirements

- Python 3.11 or newer for the monitoring application.
- CMake 3.20+ and a C++17 compiler only when building the optional topology utility.
- No third-party Python packages are required.

## Quick start

Clone the repository and run the bundled demonstration:

```bash
git clone https://github.com/ATULPANDEYIITR/WATER_Water_Network_Monitoring_and_Intelligence_Twin.git
cd WATER_Water_Network_Monitoring_and_Intelligence_Twin
python main.py validate --network data/network.json
python main.py demo
```

The demo uses synthetic readings with a fixed evaluation time taken from the latest sample reading. It should produce warning-level findings, including a possible-leak screening indicator. The command exits with code `0` for a warning report, `1` for invalid input, and `2` if a critical finding is present.

Run the same application as a module:

```bash
python -m water_twin demo --format json
```

## Usage

Validate a network file:

```bash
python main.py validate --network data/network.json
```

Monitor a telemetry export and write a JSON report:

```bash
python main.py monitor \
  --network data/network.json \
  --telemetry data/telemetry.json \
  --format json \
  --output reports/latest.json
```

For a live export, the evaluation timestamp defaults to current UTC. Supply `--as-of` for reproducible historical evaluation:

```bash
python main.py monitor --network data/network.json --telemetry data/telemetry.json \
  --as-of 2026-12-22T14:00:00+00:00 --format json
```

The report includes network status, asset counts, configured/reporting sensor counts, a per-sensor inventory with the latest value and status, alert counts, and individual findings. `unknown` means no sensor readings were supplied. Partial sensor coverage produces a warning with a `MISSING_SENSOR_DATA` finding; it cannot be reported as healthy. A stale sensor is reported as a warning and its value is not used for threshold or leak screening.

## Configuration

The main example is [`data/network.json`](data/network.json). Its top-level fields are:

| Field | Purpose |
|---|---|
| `name` | Human-readable network name. |
| `max_reading_age_seconds` | Maximum age for a reading to be considered fresh. |
| `nodes` | Unique node IDs, names, and kinds (`reservoir`, `tank`, `junction`). |
| `pipes` | Unique pipe IDs, endpoint node IDs, length in metres, and diameter in millimetres. |
| `sensors` | Sensor IDs, asset mapping, metric, unit, expected baseline, and optional bounds/thresholds. |
| `leak_rules` | Optional paired flow/pressure screening rule IDs, ratios, and maximum timestamp difference. |

Supported metrics: `flow`, `pressure`, `level`, `turbidity`, `chlorine`, and `ph`. Sensor `asset_id` must refer to a configured node or pipe. All numeric values must be finite. Pipe length and diameter must be positive. Timestamps must include a timezone offset.

Sensor threshold fields are optional:

- `min_value` / `max_value`: hard operating bounds; breaches are critical.
- `warning_low` / `critical_low`: low-side operating alerts.
- `warning_high` / `critical_high`: high-side operating alerts.
- `expected`: operator-provided normal baseline.
- `warning_deviation_pct` / `critical_deviation_pct`: absolute percentage deviation from a non-zero baseline.

A leak rule must reference one configured `flow` sensor and one configured `pressure` sensor, both with expected baselines. `high_flow_ratio` must exceed `1`; `low_pressure_ratio` must be between `0` and `1`. `max_time_skew_seconds` defaults to `60` and must be a positive whole number. Both latest readings must be fresh, within this timestamp difference, and cross their respective ratios. When both readings are fresh but too far apart, the report emits `LEAK_SCREEN_TIME_SKEW` and skips the paired leak screen rather than suggesting that no leak condition was observed.

Telemetry can be supplied as a JSON array (the default) or as a CSV file selected with `--telemetry-format csv`. Both formats use the same strict sensor, timestamp, and numeric validation. JSON records must include the following fields; additional JSON fields are ignored:

```json
[
  {
    "sensor_id": "flow-west-main",
    "timestamp": "2026-12-22T13:55:00+00:00",
    "value": 85.0
  }
]
```

For CSV input, provide exactly these columns in the header: `sensor_id,timestamp,value`. The columns may appear in any order. Duplicate, missing, or unexpected columns and rows with the wrong number of fields are rejected. UTF-8 files with or without a byte-order mark are supported. Every value must be numeric and every timestamp must include a timezone offset.

```bash
python main.py monitor \
  --network data/network.json \
  --telemetry exports/telemetry.csv \
  --telemetry-format csv \
  --format json
```

JSON remains the default input format, so existing commands do not need to change.

## Native topology checker (optional)

The C++17 utility validates node and pipe CSV exports and counts connected components. It does not ingest telemetry or calculate hydraulic conditions.

```bash
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --parallel
./build/water_topology_check data/topology_nodes.csv data/topology_pipes.csv
ctest --test-dir build --output-on-failure

# CTest also verifies that disconnected/isolated nodes are rejected.

```

CSV files must use the exact headers `id,name,kind` for nodes and `id,from_node,to_node,length_m,diameter_mm` for pipes. Keep fields comma-free; the utility intentionally uses a simple CSV format. Node kinds are `reservoir`, `tank`, or `junction`.

## Container deployment

The monitoring CLI can run as a non-root container. The image contains only the Python application and bundled sample data; it exposes no network port and does not connect to control equipment.

```bash
docker build -t water-network-twin:local .
docker run --rm water-network-twin:local demo
docker run --rm -v "$PWD/data:/data:ro" water-network-twin:local \
  monitor --network /data/network.json --telemetry /data/telemetry.json --format json
```

For production use, mount reviewed configuration and telemetry as read-only files, store generated reports in a separately mounted output directory, and apply the organization's image scanning, signing, access, and retention policies. No registry push or hosted deployment is configured by this repository.

## Tests and CI

Run all Python unit and CLI integration tests:

```bash
python -m unittest discover -s tests -v
```

GitHub Actions runs the test suite on Python 3.11, 3.12, and 3.13, validates the sample network, runs the synthetic demo, builds the C++17 utility, and runs its CTest checks. It also builds and smoke-tests the non-root container image. A separate guarded release workflow creates the versioned tag and GitHub release only after CI succeeds for the exact current `main` commit.

## Architecture and operations

- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md): components, data flow, and system boundaries.
- [`docs/OPERATIONS.md`](docs/OPERATIONS.md): operator workflow, exit codes, and safeguards.
- [`PLAN.md`](PLAN.md): milestones, assumptions, and definition of done.
- [`PROGRESS.md`](PROGRESS.md): completed work and outstanding verification.
- [`CHANGELOG.md`](CHANGELOG.md): release history.

## Configuration environment

No environment variables are required for the monitoring application. `.env.example` documents that fact. Do not put credentials or private telemetry in source control.

## Troubleshooting

- **`unknown sensor_id`:** add the sensor to the network configuration or correct the telemetry ID.
- **`timestamp must include a timezone offset`:** use an ISO 8601 timestamp ending in `Z` or containing an explicit offset such as `+00:00`.
- **`STALE_SENSOR_DATA`:** check telemetry delivery, clock synchronization, and `max_reading_age_seconds`.
- **`unknown asset`:** verify every sensor points to a configured node or pipe ID.
- **No `POSSIBLE_LEAK` finding:** confirm the paired sensors have expected baselines and both readings are fresh; both configured ratios must be crossed at the same evaluation time.
- **CMake cannot find a compiler:** install a C++17-capable compiler and CMake 3.20 or later, or use the Python monitoring application without the optional native utility.

## License

No license was added or changed. All rights and distribution terms remain as currently established by the repository owner.
