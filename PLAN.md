# Project plan and definition of done

## Purpose

Build a practical, auditable monitoring twin for water distribution networks. The first production baseline focuses on network configuration validation, timestamped telemetry ingestion, threshold-based pressure/flow/level/water-quality monitoring, and conservative leak-suspicion screening. It does not claim to be a calibrated hydraulic solver or a replacement for supervisory control systems.

## Definition of done

- [x] Document the system scope, assumptions, limits, and operator workflow.
- [x] Validate network nodes, pipes, sensors, operating limits, and cross-references.
- [x] Parse timezone-aware telemetry and reject unknown sensors, duplicate timestamps, invalid numbers, and malformed input.
- [x] Evaluate fresh sensor readings against hard limits and configured operating thresholds.
- [x] Flag stale telemetry and avoid treating stale values as current operating conditions.
- [x] Screen for a possible leak only when high flow and low pressure are both present and fresh.
- [x] Provide deterministic bundled sample data and text/JSON command-line reports.
- [x] Add unit and CLI integration tests for normal, alert, invalid, stale, and edge cases.
- [x] Add CI for supported Python runtimes and the native C++ build.
- [x] Document setup, commands, configuration, architecture, operational limits, and troubleshooting.
- [x] Add a non-root container build and CI smoke test.
- [x] Ensure partial sensor coverage is never reported as healthy and report missing telemetry explicitly.
- [x] Reject ambiguous strict-JSON input and validate baseline/threshold ranges.
- [x] Test disconnected and isolated native topology data.
- [ ] Confirm the pushed GitHub Actions workflow passes.
- [ ] Perform a clean clone and README-only verification in an environment with repository network access.
- [ ] Tag a release after all verification gates pass.

## Prioritized milestones

1. **M1 - Core monitoring:** configuration schema, telemetry validation, monitoring engine, deterministic demo.
2. **M2 - Quality gates:** unit/integration tests, CLI validation, C++ build check, CI workflow.
3. **M3 - Operations:** README, architecture, operational limits, changelog, environment example, ignore rules, container build, and progress log.
4. **M4 - Release verification:** remote CI confirmation, clean-clone verification, and release tag when the available tooling supports it.

## Assumptions

- Python 3.11+ is the primary runtime and the standard library is sufficient for the initial monitoring baseline.
- The JSON configuration is the source of network topology and calibrated thresholds.
- Sensor expected values and thresholds are operator-supplied configuration, not values inferred by the software.
- The included network and telemetry are synthetic demonstration data only.
- The system is read-only: it does not connect to pumps, valves, PLCs, SCADA, or treatment controls.
