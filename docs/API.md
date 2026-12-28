# API reference

Base URL: `http://127.0.0.1:8080`

All request and response bodies use UTF-8 JSON, except the CSV text nested in the CSV-import JSON field.

## Health

`GET /api/health`

Returns service status, SQLite readiness, runtime SQLite version and database schema version. A storage readiness failure returns `503 Service Unavailable`.

## Ingestion audit

- `GET /api/audit?limit=50` returns the latest 1–200 audit events. The response includes event timestamp, type, record count, payload digest, previous hash and event hash.
- `GET /api/audit/verify` verifies the complete chain from the genesis marker and reports the first invalid event, if found.
- A successful single-reading write or CSV batch write is audited in the same SQLite transaction as the measurement insert. Rejected writes do not create events.

The SHA-256 chain is tamper-evident, not tamper-proof. A database administrator able to rewrite the full database can recompute it. Production evidence requires an external immutable or access-controlled audit sink and independent hash anchoring.

## Overview

`GET /api/overview`

Returns:
- `kpis`: facility count, stack count, readings in the recent window, operational compliance rate, average CO₂, and active alert count.
- `facilities`: latest status and measurements for each facility.
- `alerts`: latest-per-stack threshold crossings.
- `recommendations`: rule-based inspection prompts associated with current threshold signals.
- `trend`: 24 hourly buckets for CO₂, NOₓ, SO₂, and PM2.5.
- `pollutants`: latest per-stack average for NOₓ, SO₂, and PM2.5.
- `thresholds`: active operational configuration.

## Advanced analytics

`GET /api/analytics?stale_after_minutes=90`

Returns per-stack telemetry assurance and measured mass-load estimates. The stale window must be 1–1,440 minutes (default 90). The result includes freshness, stale/future assets, quality flags, per-metric Modified Z-scores, EWMA, descriptive trends, and pollutant mass-rate estimates. At least eight prior observations are required to screen for anomalies. The analytics history is bounded to the latest 10,000 records, with truncation metadata. See [analytics methodology](ANALYTICS.md).

## Readings

`GET /api/readings?limit=100`

`limit` must be an integer from 1 to 500. Response contains `items` and the overall `count`.

## Ingest one reading

`POST /api/readings`

Required fields:
- `facility_id`, `facility_name`, `stack_id`, `observed_at`
- `co2_ppm`, `nox_mg_nm3`, `so2_mg_nm3`, `pm25_mg_nm3`
- `temperature_c`, `flow_nm3_h`

All measurement values must be numeric and finite. Concentrations cannot be negative. Flow must be greater than zero. Timestamps must be ISO-8601; timezone-naive values are interpreted as UTC. Request body maximum is 1 MB.

Successful response is `201 Created` with the stored item and current alert summary.

## Import CSV

`POST /api/ingest/csv`

Body:

```json
{"csv":"facility_id,facility_name,stack_id,observed_at,co2_ppm,nox_mg_nm3,so2_mg_nm3,pm25_mg_nm3,temperature_c,flow_nm3_h\nFAC-01,North Works,STACK-01,2026-12-24T00:00:00Z,700,25,10,5,100,50000"}
```

The CSV header must include all required measurement columns. The entire batch is validated before insertion. Maximum payload is 1 MB and maximum batch size is 500 rows.

## Request throttling

GET and POST requests are throttled per client address by a process-local sliding window. The default limit is 120 requests per 60 seconds and is configured by `RATE_LIMIT_REQUESTS_PER_MINUTE`. A rejected request returns `429 Too Many Requests`, a JSON `retry_after_seconds` value and the standard `Retry-After` header. The limiter is intentionally single-process and is not a replacement for a gateway, authentication or a shared distributed rate limiter.

## Status codes

- `200`: successful read
- `201`: successful ingestion
- `400`: invalid body, field, timestamp, query parameter, or CSV
- `404`: unknown route or asset
- `413`: request body too large
- `429`: request rate limit exceeded; inspect the `Retry-After` header
- `500`: unexpected storage or server error

Internal exception details are logged server-side and are not returned to clients.
