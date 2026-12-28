# Operations guide

## Local operation

Start with `python -m emission.server`. The application binds to loopback by default and creates its SQLite file on first launch. Monitor standard output for request and startup logs.

## Configuration lifecycle

Use environment variables from `.env.example` through the OS service manager. Do not assume `.env` is loaded by the application. Store the SQLite database on persistent storage with restrictive filesystem permissions. Keep threshold configuration under change control.

## Production deployment boundary

This repository supplies an application process, not a full production platform. Before connecting real equipment or exposing the service across a network, add:
- authenticated users or service-to-service authentication;
- HTTPS via a maintained reverse proxy;
- firewall and network allow-listing;
- authenticated sensor gateways, replay protection, and source identity;
- database backup/restore testing and retention policy;
- monitoring, audit logs, time synchronization, and alert delivery;
- calibration and measurement provenance;
- site-approved operating and jurisdiction-specific regulatory rules.

Do not use demonstration defaults as emissions permits or statutory limits.

## CSV operations

Validate first with `python -m emission.cli PATH --validate-only`. Import only after reviewing the result. Keep source records and import manifests according to site policy.

## Recovery

Stop the process before restoring a database backup. Restore the database and threshold file from a consistent backup set, verify file permissions, then start the service and check `/api/health` and `/api/overview`.

## Resource use

SQLite is suitable for a compact single-node deployment and moderate write rates. For high-frequency multi-site ingestion, partitioned retention, multi-user writes, or high availability, move persistence and ingestion behind a transactional database and queue architecture after load testing.


## Request-rate limit

Set `RATE_LIMIT_REQUESTS_PER_MINUTE` to a positive integer to change the process-local per-client request budget (default: 120 requests per 60 seconds). The service returns HTTP 429 with `Retry-After` when the client exceeds its budget. This protects a single local process against bursts; use a shared gateway limiter when running multiple workers or instances. Do not treat this control as authentication.
