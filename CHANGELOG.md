# Changelog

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
