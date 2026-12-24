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

The included HTTP server is a local development and single-node operations service. It does not provide authentication, TLS, role-based access, rate limiting, or a production secrets manager. Do not expose it directly to the internet. Put it behind an authenticated TLS reverse proxy and restrict network access before any non-local deployment.

## Reporting

Do not include credentials, private facility data, or personal information in public issue reports. Contact the repository owner through an appropriate private channel for suspected vulnerabilities.

## Environmental integrity

Thresholds and sample telemetry are demonstrations. Operational or legal decisions require verified instruments, approved measurement methods, representative averaging periods, and jurisdiction-specific validation.
