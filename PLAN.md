# EMISSION delivery plan

## Product scope

Build a self-hosted industrial emissions monitoring and optimization foundation: validate stack telemetry, persist measurements, surface operational threshold events, summarize facility performance, and provide a usable local dashboard. The system must not imply regulatory certification.

## Definition of done

- [x] Preserve the original default-branch state before implementation.
- [x] Document purpose, architecture, configuration, API, and operation.
- [x] Provide a dependency-free Python HTTP service and SQLite persistence.
- [x] Validate measurement fields, timestamps, numeric ranges, request sizes, and CSV shape.
- [x] Provide facility, stack, trend, alert, and measurement read models.
- [x] Add robust anomaly screening, EWMA, descriptive trends, telemetry freshness/flatline checks, and pollutant mass-load analytics.
- [x] Provide a responsive, keyboard-usable dashboard with export actions.
- [x] Provide a C++17 mass-emission calculation utility and automated tests.
- [x] Add Python and C++ continuous integration.
- [ ] Run clean-clone setup, Python tests, CMake build, and CTest on a network-enabled runner.
- [ ] Confirm GitHub Actions has completed successfully after the final push.
- [ ] Create a release tag (requires a tag-creation capability not exposed by the connected GitHub tool).

## Prioritized milestones

1. **Foundation and safety** — keep the initial revision, choose a local-first architecture, validate inputs, and avoid hard-coded regulatory claims.
2. **Core monitoring** — implement SQLite persistence, seeded demonstration data, REST endpoints, alert evaluation, and CSV ingestion.
3. **Operations interface** — provide a responsive dashboard, accessible status information, charts, and report exports.
4. **Engineering quality** — add unit/integration tests, C++17 calculation tests, CI, environment template, security notes, and operational documentation.
5. **Verification and release** — run the documented workflow from a fresh checkout, review CI, and tag a release when the GitHub connection supports tag creation.

## Explicit non-goals

- No cloud deployment, paid telemetry provider, or external data connector is configured.
- No credentials, regulatory thresholds, emissions factors, or facility identities are fabricated.
- No public unauthenticated production exposure is recommended.
