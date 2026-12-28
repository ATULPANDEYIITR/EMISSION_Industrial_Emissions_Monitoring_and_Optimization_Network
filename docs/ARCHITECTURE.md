# Architecture

## Runtime components

- `emission/domain.py` validates telemetry and calculates configured-threshold alerts.
- `emission/analytics.py` performs robust per-stack anomaly screening, EWMA smoothing, descriptive trend analysis, telemetry freshness/flatline diagnostics, and pollutant mass-load estimates.
- `emission/store.py` owns the versioned SQLite schema, transactional persistence, ingestion audit chain and dashboard read models.
- `emission/audit.py` provides deterministic JSON serialization and SHA-256 hashing for payload and event integrity.
- `emission/server.py` exposes the HTTP API and serves static dashboard assets.
- `emission/cli.py` validates and imports a CSV file into the local database.
- `web/` contains a dependency-free HTML/CSS/JavaScript dashboard.
- `cpp/` contains an independent C++17 mass-emission calculation library and CLI.

## Data flow

1. A sensor gateway or operator submits a JSON reading or CSV batch.
2. The domain layer validates identity, timestamp, finite numeric values, and physical input ranges.
3. Accepted values are persisted in SQLite using parameterized SQL.
4. The storage transaction appends a payload digest and hash-chained audit event for each successful single or batch ingestion.
5. Read models calculate latest-per-stack status, trend buckets, alert events, network KPIs, and review prompts.
5. The analytics layer evaluates recent per-stack history (up to 10,000 records), including sample sufficiency, modified Z-scores, telemetry age, flatline signals, and pollutant mass flow.
6. The browser retrieves JSON from the same-origin API and renders the dashboard.

## Data model

`readings` is append-only through the API. Each record includes facility, stack, UTC timestamp, CO₂, NOₓ, SO₂, PM2.5, temperature, normalized flow, and source. Indexes support chronological and asset-specific queries. A production deployment should define retention, archival, calibration metadata, provenance, and tamper-evidence requirements.

## Alert evaluation

The SQLite schema is initialized with additive, idempotent DDL and records schema version 2 in `PRAGMA user_version`. The audit table is introduced without dropping existing measurement records. The current rules compare the latest reading per stack with configured threshold values. A threshold crossing is `warning`; a reading at least 1.5 times its threshold is `critical`. The rule set is intentionally transparent and configurable. It does not implement jurisdiction-specific averaging windows or regulatory exceedance calculations.

## C++ calculation utility

The C++ library calculates:

`kg/h = mg/Nm³ × Nm³/h ÷ 1,000,000`

It validates finite inputs and bounds before calculating. It is independent of the HTTP application and can be embedded in future edge-processing workflows.

## Design constraints

- Standard-library Python runtime; no dependency installation required.
- Local-first SQLite for simple installation and reproducibility.
- No external browser assets or third-party JS framework.
- Default loopback-only binding.
