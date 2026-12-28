# EMISSION engineering roadmap

**Basis:** `docs/ASSESSMENT.md`  
**Strategy:** preserve the existing Python/SQLite/browser/C++17 architecture and evolve it through independently reviewable milestones.

## Prioritized opportunities

| ID | Priority | Area | Development | Acceptance outcome |
|---|---|---|---|---|
| EM-01 | P0 | Data integrity | Append-only ingestion audit records | Successful writes record timestamp, event type, count and payload digest |
| EM-02 | P0 | Data integrity | Hash-chain verification | Audit history can be checked for accidental or unauthorized alteration |
| EM-03 | P0 | Database | Schema version tracking and additive upgrades | Existing SQLite databases upgrade without destructive recreation |
| EM-04 | P0 | API security | Per-client request throttling | Excess traffic receives HTTP 429 and retry guidance |
| EM-05 | P0 | Operations | Database readiness probe | Health endpoint detects storage unavailability |
| EM-06 | P1 | Device management | Sensor and instrument registry | Facility/stack assets have stable device identity and lifecycle state |
| EM-07 | P1 | Measurement assurance | Calibration metadata | Calibration dates, methods and due status are traceable |
| EM-08 | P1 | Data governance | Provenance metadata | Source, import batch and device provenance are preserved |
| EM-09 | P1 | Ingestion reliability | Idempotency keys | Client retries do not duplicate accepted batches |
| EM-10 | P1 | Alert management | Persisted alert lifecycle | Alerts can be opened, acknowledged and resolved with timestamps |
| EM-11 | P1 | Alert management | Ownership and notes | Operators can assign responsibility and record review context |
| EM-12 | P1 | API scalability | Cursor pagination | Reading history can be traversed deterministically beyond a single page |
| EM-13 | P1 | Data quality | Configurable quality scoring | Missing, stale, out-of-range and suspicious samples have explicit quality state |
| EM-14 | P1 | Analytics | Facility period comparisons | Comparable time windows expose measured pollutant and mass-load movement |
| EM-15 | P1 | Reporting | Reproducible report service | Reports include query window, generation time and methodology |
| EM-16 | P1 | Notifications | Provider-neutral notification interface | Alert delivery can be connected without coupling the domain layer to a vendor |
| EM-17 | P2 | Access control | Authentication boundary | User identity is verified before protected operations |
| EM-18 | P2 | Access control | Role-based permissions | Read, ingest, acknowledge and configuration rights are distinct |
| EM-19 | P2 | Edge integration | Authenticated sensor gateway | Device credentials and rotation can be managed independently of operators |
| EM-20 | P2 | Database | PostgreSQL deployment profile | Multi-user production storage can replace SQLite through a defined repository boundary |
| EM-21 | P2 | Data governance | Retention and archival workflow | Data lifecycle is configurable and auditable |
| EM-22 | P2 | Observability | Structured logs and metrics | Request outcomes, latency and storage health can be measured |
| EM-23 | P2 | Resilience | Backup and restore verification | Backup jobs and recovery drills have repeatable checks |
| EM-24 | P2 | DevOps and QA | Security, dependency and load checks | CI covers secret scanning, dependency advisories and controlled load tests |

## Delivery sequence

### Milestone A — Auditability foundation
Implement a SQLite audit table, canonical payload hashing, chained event hashes, bounded audit retrieval and chain verification. Record ingestion events in the same database transaction as measurement writes. Add API and tampering tests. Document the limits of hash chains: a database administrator able to rewrite the entire database can recompute the chain, so production evidence needs an externally anchored or immutable audit sink.

### Milestone B — Operational request controls
Add bounded per-client throttling, explicit 429 behavior, database readiness checks and security regression tests. Keep the loopback default and do not imply that throttling replaces authentication or a reverse proxy.

### Milestone C — Database lifecycle
Introduce explicit schema version tracking and additive migration discipline. Add migration tests using a database created by the prior release. Preserve all existing measurement rows.

### Milestone D — Sensor assurance and ingestion reliability
Add instrument identity, calibration records, provenance and idempotency. Define uniqueness and retry semantics before changing ingestion behavior. Include tests for duplicate and conflicting requests.

### Milestone E — Alert workflow and operator reporting
Persist alert state and operator actions; add pagination, report generation and provider-neutral notification contracts. Keep recommendation outputs advisory.

### Milestone F — Production access and scale
Design authentication, RBAC, sensor credentials and PostgreSQL support. Complete security review, deployment automation, backup/restore exercises, monitoring and load testing before any internet-facing deployment.

## Cross-cutting engineering requirements

- Keep commits focused and independently reviewable.
- Preserve the existing standard-library runtime unless a dependency is justified.
- Keep all new writes transactional and use parameterized SQL.
- Validate externally supplied values at the domain boundary.
- Do not commit credentials or real facility telemetry.
- Add unit and API tests for every new behavior.
- Retain the explicit distinction between operational thresholds and regulatory limits.
- Never claim a test, scan, deployment or remote push without its observed result.

## Immediate implementation scope

The first implementation slice is Milestone A: auditability foundation. Follow-on work will be added only after its behavior and CI results are verified. The larger P0/P1/P2 roadmap remains planned work until each item has an implementation and test result.
