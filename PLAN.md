# Project plan and definition of done

## Purpose

Build a practical, auditable monitoring twin for water distribution networks. This release focuses on network configuration validation, timestamped telemetry ingestion, threshold-based pressure/flow/level/water-quality monitoring, and conservative leak-suspicion screening. It is not a calibrated hydraulic solver or a replacement for supervisory control systems.

## Definition of done

- [x] Document the system scope, assumptions, operating limits, and operator workflow.
- [x] Validate network nodes, pipes, sensors, operating limits, and cross-references.
- [x] Parse timezone-aware telemetry and reject unknown sensors, duplicate timestamps, invalid numbers, duplicate JSON keys, and malformed input.
- [x] Evaluate fresh sensor readings against hard limits and configured operating thresholds.
- [x] Flag stale telemetry and avoid treating stale values as current operating conditions.
- [x] Ensure partial sensor coverage produces a warning and cannot be reported as healthy.
- [x] Screen for a possible leak only when high flow and low pressure are both present and fresh.
- [x] Provide deterministic bundled sample data and text/JSON command-line reports.
- [x] Add unit and CLI integration tests for normal, alert, invalid, stale, partial-coverage, and edge cases.
- [x] Add CI for Python 3.11-3.13, native C++ compilation, and container build/run.
- [x] Add positive and negative topology tests, including disconnected and isolated nodes.
- [x] Document setup, commands, configuration, architecture, deployment packaging, and troubleshooting.
- [x] Add a non-root container build and CI smoke test.
- [x] Verify the latest clean GitHub-hosted checkout and complete CI run (51085729846; all five jobs passed).
- [x] Add guarded release automation that only releases the exact current `main` commit after CI succeeds.
- [x] Publish release `v1.0.1` and verify its tag points to the tested release commit.
- [x] Preserve the original repository state on the backup branch.
- [ ] Create and verify the `backup-before-agent` tag at the original commit.

## Prioritized milestones

1. **M1 - Core monitoring:** configuration schema, telemetry validation, monitoring engine, deterministic demo.
2. **M2 - Quality gates:** unit/integration tests, native topology checks, multi-version CI, container smoke test.
3. **M3 - Operations:** README, architecture, operational limits, changelog, environment example, ignore rules, container packaging, and progress log.
4. **M4 - Release verification:** create `v1.0.1` only after successful CI for the current `main` commit and verify the resulting tag/release.

## Assumptions

- Python 3.11+ is the primary runtime and the standard library is sufficient for the initial monitoring baseline.
- The JSON configuration is the source of network topology and calibrated thresholds.
- Sensor expected values and thresholds are operator-supplied configuration, not values inferred by the software.
- The included network and telemetry are synthetic demonstration data only.
- The system is read-only: it does not connect to pumps, valves, PLCs, SCADA, or treatment controls.
