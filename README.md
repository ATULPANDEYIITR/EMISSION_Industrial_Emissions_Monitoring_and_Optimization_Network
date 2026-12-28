# EMISSION
### Industrial Emissions Monitoring & Optimization Network

EMISSION is a local-first industrial stack-monitoring foundation. It validates incoming telemetry, stores measurements in SQLite, evaluates configured operational thresholds, and presents trends, facility status, alerts, and inspection prompts in a responsive dashboard. A standalone C++17 utility calculates mass-emission rates.

> **Environmental and regulatory notice:** Bundled telemetry and threshold values are demonstrations only. They are not statutory limits, permits, compliance determinations, or a certified continuous emissions monitoring system (CEMS). Validate instruments, methods, reference conditions, averaging periods, and site-approved limits before operational reliance.

## Capabilities

- Python HTTP API for health, overview, readings, individual measurements, and CSV ingestion.
- Strict validation for required fields, facility/stack identity, timestamps, finite numeric values, physical ranges, request size, and CSV batch size.
- Indexed SQLite persistence and dashboard read models for facilities, stacks, hourly trends, and latest threshold alerts.
- Transactional ingestion audit records with SHA-256 payload digests, chained event hashes, and integrity verification.
- Bounded in-process sliding-window request throttling with HTTP 429 and Retry-After responses.
- Advanced per-stack diagnostics using robust Modified Z-scores, EWMA smoothing, descriptive trends, telemetry freshness and sensor flatline screening.
- NOₓ, SO₂ and PM2.5 mass-load estimates in kg/h from measured concentrations and normalized stack flow.
- Rule-based inspection recommendations tied to active signals. Recommendations are informational and require human review.
- Responsive dashboard with KPI cards, pollutant trend chart, facility table, alerts, latest readings, CSV export, and JSON report export.
- CSV import command with validate-only mode.
- C++17 calculation library and CLI for concentration × normalized gas flow → kg/h.
- Standard-library Python tests, C++ tests, and GitHub Actions CI.

## Architecture

```text
Sensors / CSV → validation → SQLite → thresholds and read models → web dashboard
                                     ↘ C++17 calculation utility (standalone)
```

Python, SQLite, HTML, CSS, and JavaScript use only built-in/runtime platform features. There is no frontend build step and no third-party Python package requirement.

## Requirements

- Python 3.11 or newer
- CMake 3.20+ and a C++17 compiler for the optional calculator
- Linux, macOS, or Windows

## Quick start

```bash
python -m emission.server
```

Open `http://127.0.0.1:8080`. On first launch the app creates `data/emission.db` and inserts clearly labelled demonstration readings.

To disable the seed data in PowerShell:

```powershell
$env:SEED_DEMO_DATA = "false"
python -m emission.server
```

On macOS/Linux:

```bash
SEED_DEMO_DATA=false python -m emission.server
```

The app reads process environment variables. `.env.example` documents configuration; `.env` is not loaded automatically.

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `APP_HOST` | `127.0.0.1` | Bind address; loopback is the safe default |
| `APP_PORT` | `8080` | HTTP port |
| `DATABASE_PATH` | `data/emission.db` | SQLite file path |
| `SEED_DEMO_DATA` | `true` | Seed an empty database with labelled sample readings |
| `THRESHOLDS_PATH` | `config/emission_thresholds.json` | Operational alert settings |
| `LOG_LEVEL` | `INFO` | Server log level |
| `RATE_LIMIT_REQUESTS_PER_MINUTE` | `120` | Maximum requests per observed client IP in a 60-second window |

Edit `config/emission_thresholds.json` or set `THRESHOLDS_PATH` to a site-approved configuration. Thresholds must be positive numbers. The supplied values are examples only.

## API

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health` | Service and SQLite readiness, schema version |
| GET | `/api/audit?limit=50` | Latest 1–200 ingestion audit events |
| GET | `/api/audit/verify` | Verify the complete audit hash chain |
| GET | `/api/overview` | KPIs, facility/stack status, trend, alerts, recommendations |
| GET | `/api/analytics?stale_after_minutes=90` | Robust anomaly screening, telemetry diagnostics and pollutant mass loads |
| GET | `/api/readings?limit=100` | Latest 1–500 readings |
| POST | `/api/readings` | Ingest one JSON measurement |
| POST | `/api/ingest/csv` | Ingest a CSV string in a JSON body |

Required measurement fields: `facility_id`, `facility_name`, `stack_id`, `observed_at`, `co2_ppm`, `nox_mg_nm3`, `so2_mg_nm3`, `pm25_mg_nm3`, `temperature_c`, and `flow_nm3_h`. Timestamps are ISO-8601; naive timestamps are interpreted as UTC. Concentrations cannot be negative, values must be finite, and flow must be positive. Request bodies are limited to 1 MB; CSV imports are limited to 500 rows and validated completely before insertion. See [API reference](docs/API.md).

Example ingestion:

```bash
curl -X POST http://127.0.0.1:8080/api/readings -H "Content-Type: application/json" -d '{"facility_id":"FAC-01","facility_name":"North Works","stack_id":"STACK-01","observed_at":"2026-12-24T02:30:00Z","co2_ppm":760,"nox_mg_nm3":35,"so2_mg_nm3":22,"pm25_mg_nm3":14,"temperature_c":125,"flow_nm3_h":98000}'
```

CSV CLI:

```bash
python -m emission.cli data/sample_readings.csv --validate-only
python -m emission.cli data/sample_readings.csv
```

## C++17 calculator

```bash
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --parallel
ctest --test-dir build --output-on-failure
./build/emission-calculator --concentration 50 --flow 100000 --limit 50
```

Expected CLI result: `{"mass_emission_kg_h":5.0000,"within_limit":true}`. The formula is `kg/h = mg/Nm³ × Nm³/h ÷ 1,000,000`.

## Tests

```bash
python -m unittest discover -s tests -v
python -m compileall -q emission tests main.py
```

GitHub Actions runs Python 3.11, 3.12, and 3.13, plus a C++17 build and CTest.

## Deployment and security

The default is a local single-node service bound to `127.0.0.1`. The included server does not provide authentication, TLS or RBAC. Its process-local rate limiter is a basic single-node safeguard, not a substitute for gateway security. Do not expose it directly to the public internet. Before network deployment, use an authenticated TLS reverse proxy, firewall allow-lists, service credentials, monitoring, backups, and an approved sensor gateway. See [Security](SECURITY.md) and [Operations](docs/OPERATIONS.md). No cloud infrastructure or paid service is provisioned by this repository.

## Documentation

- [Architecture](docs/ARCHITECTURE.md)
- [API reference](docs/API.md)
- [Advanced analytics methodology](docs/ANALYTICS.md)
- [Operations guide](docs/OPERATIONS.md)
- [Security policy](SECURITY.md)
- [Delivery plan](PLAN.md)
- [Current progress](PROGRESS.md)
- [Changelog](CHANGELOG.md)

## Limitations

This is an extensible monitoring foundation, not a regulatory reporting product. It does not establish legal compliance, verify calibration, infer missing data, or automatically control process equipment. Recommendations are review prompts only. Production deployment requires site-specific engineering, cybersecurity, measurement, and regulatory validation.
