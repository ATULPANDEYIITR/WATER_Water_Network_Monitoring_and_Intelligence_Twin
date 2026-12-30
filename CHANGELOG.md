# Changelog

## Unreleased

- Add strict CSV telemetry ingestion with explicit format selection, flexible required-column ordering, UTF-8 BOM support, and shared domain validation.
- Add regression and CLI integration coverage for CSV headers, row widths, numeric values, and end-to-end monitoring.

## 1.0.0 - 2026-12-22

- Replaced the initialization-only Python entry point with a validated water-network monitoring CLI.
- Added network configuration, telemetry parsing, freshness checks, threshold alerts, and paired flow/pressure leak screening.
- Added synthetic network and telemetry examples with text and JSON reports.
- Added a C++17 node/pipe topology validation utility.
- Added unit and CLI integration tests, CTest coverage, and GitHub Actions CI.
- Added project plan, architecture, operations, container setup, and deployment documentation.

## 1.0.1 - 2026-12-22

- Improved telemetry completeness reporting so partial sensor coverage cannot be marked healthy.
- Reject duplicate JSON object keys, non-standard numeric constants, and invalid threshold/baseline ranges.
- Improved CLI file-write error handling and native topology checks for isolated nodes.
- Added negative topology tests alongside the connected-network smoke test.

## 1.0.2 - 2026-12-22

- Require paired leak-screen readings to be fresh and within a configurable timestamp difference (60 seconds by default).
- Report `LEAK_SCREEN_TIME_SKEW` and skip leak screening when paired readings are too far apart.
- Add regression tests for both valid and invalid paired timestamp windows.

## 1.0.3 - 2026-12-22

- Add per-sensor status snapshots to console and JSON monitoring reports.
- Include each sensor's latest value, timestamp, age, unit, state, and associated alert codes.
- Align the package version with the release version.
