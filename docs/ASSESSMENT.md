# Repository assessment

**Assessment date:** 2026-12-28  
**Default branch inspected:** `main`  
**Inspected head:** `443ad64670448fffdf5b6eb8af347e50cd91313e`

## Executive summary

EMISSION is an existing, local-first industrial stack-monitoring application. It is not a blank starter repository. The implementation combines a dependency-free Python HTTP service, SQLite storage, a browser dashboard, telemetry analytics, CSV ingestion, and a standalone C++17 mass-emission calculator. The current design is deliberately constrained: it is useful for local operations and engineering evaluation, but it is not an authenticated, certified, internet-facing CEMS product.

The current implementation should be extended in place. The existing technology choices are suitable for the next increments and do not justify a wholesale rewrite.

## Repository inventory

| Path | Observed responsibility |
|---|---|
| `emission/domain.py` | Reading validation, threshold assessment, mass-rate calculation |
| `emission/analytics.py` | Modified Z-score, EWMA, trends, freshness, flatline and mass-load analysis |
| `emission/store.py` | SQLite schema, persistence, queries and dashboard read models |
| `emission/server.py` | Standard-library HTTP API and static-file serving |
| `emission/cli.py` | CSV validation and import command |
| `web/index.html` | Dashboard structure and navigation |
| `web/assets/app.js` | API client, rendering, chart and report export |
| `web/assets/styles.css` | Responsive dashboard styling |
| `cpp/include/emission/engine.hpp` | C++ calculation interface |
| `cpp/src/engine.cpp` | C++ mass-emission calculation and validation |
| `cpp/tests/test_engine.cpp` | C++ executable tests |
| `tests/` | Domain, storage, API and analytics tests |
| `.github/workflows/ci.yml` | Python matrix, C++ build/CTest and dashboard asset validation |
| `config/emission_thresholds.json` | Demonstration operational alert thresholds |
| `docs/` | API, architecture, analytics and operations guidance |

The root also contains `main.py`, `main.cpp`, `CMakeLists.txt`, `requirements.txt`, `.env.example`, `.gitignore`, `README.md`, `SECURITY.md`, `PLAN.md`, `PROGRESS.md` and `CHANGELOG.md`. A sample CSV is in `data/`.

## Existing capabilities confirmed from source

- JSON ingestion and bounded CSV batch ingestion with validation before batch persistence.
- SQLite persistence with chronological and facility/stack indexes.
- Facility and stack summaries, 24-hour trend read models, operational alerts and review prompts.
- Advanced per-stack anomaly and telemetry-quality diagnostics, bounded to 10,000 readings.
- Pollutant mass-load estimates from measured concentration and normalized flow.
- A responsive, same-origin dashboard with CSV and JSON exports.
- A C++17 calculation library and command-line executable.
- Standard-library Python tests, C++ tests and GitHub Actions CI.

## Findings and limitations

### Security and deployment
- The HTTP service has no authentication, authorization, RBAC, TLS termination or request rate limiting.
- The default bind is loopback, and the security guide explicitly warns against direct public exposure.
- There is no sensor-gateway identity or per-device credential model.
- There is no configured production host, secret manager or deployment environment.

### Data governance and integrity
- The SQLite schema is created with `CREATE TABLE IF NOT EXISTS`; no formal versioned migration mechanism is present.
- Successful ingestion is not written to an audit trail, and there is no integrity-chain verification.
- Ingestion has no idempotency key, so retries may create duplicate measurements.
- Calibration, instrument identity, reference-condition metadata, provenance and retention policy are not modeled.

### API and operations
- Reading retrieval uses a bounded limit rather than cursor pagination.
- Analytics uses a bounded 10,000-row lookback and reports truncation.
- Health reports service status but does not fully probe database readiness or expose operational diagnostics.
- Alert conditions are calculated from the latest reading per stack; acknowledgement, ownership and resolution are not persisted.
- Notification delivery and scheduled reporting are not implemented.

### Quality and maintainability
- The current test suite covers core domain, store, API and analytics behavior, with CI checks for Python, C++ and dashboard assets.
- Dedicated tests for audit integrity, throttling, authentication, migration paths, restore procedures and sustained-load behavior are absent.
- The application is intentionally dependency-light, but future database, authentication and notification integrations need explicit interface boundaries.

### Environmental and regulatory integrity
- Thresholds and bundled telemetry are explicitly identified as examples.
- Threshold adherence must not be presented as statutory compliance.
- Calculated mass rates are not permit determinations or annual emissions inventories.
- Operational decisions require approved instrumentation, methods, site-specific reference conditions and qualified review.

## GitHub baseline

- Repository access and push permission were confirmed for the connected account.
- `main` is the default branch and was reported unprotected.
- `backup-before-agent` exists as a separate preservation branch.
- No pull requests were returned by the repository PR query at assessment time.
- The latest inspected commit was `443ad646`.
- GitHub Actions run `51503448403` for that commit completed with conclusion `success`.
- The workflow's Python matrix, C++ build/tests and dashboard validation are configured in `.github/workflows/ci.yml`.

## Assessment boundary

This assessment is based on the repository tree, relevant source files, tests, documentation, branch metadata, recent commit history and the latest reported workflow run. The connected GitHub interface does not provide a local clone or shell execution of the application. Therefore, no new local runtime, dependency vulnerability, database migration, performance or production deployment test is claimed by this report. New changes must be validated through repository CI and explicitly reported with their actual results.
