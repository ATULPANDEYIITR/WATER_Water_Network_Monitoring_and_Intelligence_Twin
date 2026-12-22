# Project plan and definition of done

## Purpose

Build a practical, auditable monitoring twin for water distribution networks. This release focuses on network configuration validation, timestamped telemetry ingestion, threshold-based pressure/flow/level/water-quality monitoring, and conservative leak-suspicion screening. It is not a calibrated hydraulic solver or a replacement for supervisory control systems.

## Definition of done

- [x] Document system scope, assumptions, operating limits, and operator workflow.
- [x] Validate network nodes, pipes, sensors, operating limits, and cross-references.
- [x] Parse timezone-aware telemetry and reject unknown sensors, duplicate timestamps, invalid numbers, duplicate JSON keys, and malformed input.
- [x] Evaluate fresh sensor readings against hard limits and configured operating thresholds.
- [x] Flag stale telemetry and avoid treating stale values as current operating conditions.
- [x] Ensure partial sensor coverage produces a warning and cannot be reported as healthy.
- [x] Require paired flow/pressure leak-screen readings to fall within a configurable time window.
- [x] Include a per-sensor status inventory in text and JSON monitoring reports.
- [x] Publish v1.0.3 after successful CI and verify its tag points to the exact tested main commit.
- [x] Screen for a possible leak only when high flow and low pressure are both present and fresh.
- [x] Provide deterministic bundled sample data and text/JSON command-line reports.
- [x] Add 32 Python unit and CLI integration tests covering normal, alert, invalid, stale, partial-coverage, timestamp-alignment, per-sensor inventory, and edge cases.
- [x] Add CI for Python 3.11-3.13, native C++ compilation, topology checks, and container build/run.
- [x] Add positive and negative topology tests, including disconnected and isolated nodes.
- [x] Document setup, commands, configuration, architecture, container deployment, and troubleshooting.
- [x] Add a non-root container build and CI smoke test.
- [x] Perform clean GitHub-hosted checkout and README-equivalent verification.
- [x] Publish GitHub release `v1.0.1` after successful CI.
- [x] Tag the original repository state as `backup-before-agent` and preserve it on a backup branch.
- [x] Verify final CI run 51086363679; all five jobs passed.

## Prioritized milestones

1. **M1 - Core monitoring:** configuration, telemetry validation, monitoring engine, deterministic demonstration.
2. **M2 - Quality gates:** unit/integration tests, native topology checks, multi-version CI, container smoke test.
3. **M3 - Operations:** README, architecture, operating limits, changelog, environment example, ignore rules, container packaging, and progress log.
4. **M4 - Release verification:** v1.0.1, v1.0.2, and v1.0.3 published after CI; the latest release tag matches the tested main commit and the original-state branch/tag are verified.

## Assumptions

- Python 3.11+ is the primary runtime and the standard library is sufficient for the initial monitoring baseline.
- JSON configuration is the source of network topology and calibrated thresholds.
- Sensor baselines and thresholds are operator-supplied, not inferred by the software.
- The included network and telemetry are synthetic demonstration data only.
- The application is read-only and does not connect to pumps, valves, PLCs, SCADA, or treatment controls.

## Deployment boundary

The delivered Docker image is the deployment package. This repository does not include an HTTP service or dashboard, and no live URL was configured. Publishing a registry image or deploying to a paid/externally hosted environment was intentionally not attempted because no existing approved target was available.
