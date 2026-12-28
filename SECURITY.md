# Security policy

## Supported security baseline

- The server binds to `127.0.0.1` by default.
- Incoming JSON is size-limited and schema-validated.
- CSV batches are bounded and fully validated before insertion.
- SQL values are passed as parameters.
- Static asset paths are resolved and constrained to the web root.
- Responses include `X-Content-Type-Options`, a restrictive content security policy, and `Referrer-Policy`.
- Unexpected server errors return generic messages; internal details remain in server logs.
- `.env`, local databases, build output, and generated files are ignored by Git.

## Production requirements

The included HTTP server is a local development and single-node operations service. It does not provide authentication, TLS, role-based access or a production secrets manager. A process-local request limiter is provided as a basic burst-control safeguard, not as a substitute for a distributed gateway limiter. Do not expose it directly to the internet. Put it behind an authenticated TLS reverse proxy and restrict network access before any non-local deployment.

## Reporting

Do not include credentials, private facility data, or personal information in public issue reports. Contact the repository owner through an appropriate private channel for suspected vulnerabilities.

## Environmental integrity

Thresholds and sample telemetry are demonstrations. Operational or legal decisions require verified instruments, approved measurement methods, representative averaging periods, and jurisdiction-specific validation.


## Ingestion audit integrity

Successful measurement writes create an audit event in the same SQLite transaction. Each event contains a timestamp, event type, record count, canonical payload SHA-256 digest, previous event hash and current event hash. The `/api/audit` and `/api/audit/verify` endpoints expose bounded metadata and chain verification.

This hash chain detects many accidental or partial unauthorized changes, but it is not a tamper-proof ledger: a person able to rewrite the entire SQLite database can recompute the chain. For evidentiary or regulated environments, periodically anchor hashes outside the host and forward events to an access-controlled, append-only or immutable audit service. Audit endpoints inherit the application's local-only deployment boundary and are not a substitute for authentication.


## Request throttling

The service applies a process-local sliding-window request limit to GET and POST requests, keyed by the client address observed by the HTTP server. The default is 120 requests per client per 60 seconds and can be changed with `RATE_LIMIT_REQUESTS_PER_MINUTE`. Excess requests receive `429 Too Many Requests` and a `Retry-After` header. The client table is bounded to limit memory growth.

The limiter does not trust caller-supplied forwarding headers. Behind a reverse proxy, the observed client may therefore be the proxy address unless the network topology is designed accordingly. Multiple application processes do not share counters; production deployments need a gateway or distributed limiter. Throttling does not provide identity, authentication or authorization.
