# Changelog

All notable project changes are recorded here.

## [Unreleased]

### Added
- Transactional ingestion audit trail with canonical SHA-256 payload digests and chained event hashes.
- Bounded audit-event retrieval, audit-chain verification, and SQLite readiness/schema metadata in the health endpoint.
- Additive SQLite schema version 2 initialization that preserves existing readings.
- Process-local sliding-window request throttling with bounded client state, configurable request budgets and HTTP 429 Retry-After responses.

### Added
- Advanced per-stack analytics: robust modified-Z anomaly screening, EWMA smoothing, descriptive trends, stale/future and flatline diagnostics.
- Pollutant mass-load calculations and an explainable sensor-fleet diagnostics dashboard.
- `GET /api/analytics` with configurable freshness window and bounded lookback metadata.

## [1.0.0] - 2026-12-24

### Added
- Local-first Python HTTP API with SQLite telemetry persistence.
- Input validation for timestamps, facility identity, concentrations, temperature, and gas flow.
- CSV ingestion API and command-line import utility.
- Facility and stack summaries, hourly pollutant trends, operational alerts, and inspection prompts.
- Responsive dashboard with telemetry, alerts, facility performance, CSV export, and JSON report download.
- Standalone C++17 mass-emission-rate library and command-line calculator.
- Python unit/API test suite, C++ tests, and GitHub Actions CI.
- Architecture, API, operations, configuration, and security documentation.

### Notes
- Demonstration telemetry and thresholds are explicitly marked as non-regulatory examples.
- No hosted production deployment or external service was provisioned.
