"""Dependency-free HTTP API and static dashboard server."""
from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
import os
from pathlib import Path
import csv
import io
from urllib.parse import urlparse, parse_qs

from . import __version__
from .security import SlidingWindowRateLimiter
from .domain import ValidationError, normalize_reading
from .store import EmissionStore


ROOT = Path(__file__).resolve().parents[1]
WEB_ROOT = ROOT / "web"
CONFIG_PATH = ROOT / "config" / "emission_thresholds.json"
MAX_BODY_BYTES = 1_000_000
LOGGER = logging.getLogger("emission.server")


def _json_bytes(value: object) -> bytes:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


class EmissionHandler(BaseHTTPRequestHandler):
    server_version = "EMISSION/1.0"
    sys_version = ""

    @property
    def store(self) -> EmissionStore:
        return self.server.store  # type: ignore[attr-defined]

    def log_message(self, fmt: str, *args: object) -> None:
        LOGGER.info("%s - %s", self.address_string(), fmt % args)

    def _send(
        self, status: int, body: bytes, content_type: str,
        headers: dict[str, str] | None = None,
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cache-Control", "no-store" if content_type.startswith("application/json") else "public, max-age=300")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def _send_json(
        self, status: int, value: object, headers: dict[str, str] | None = None
    ) -> None:
        self._send(status, _json_bytes(value), "application/json; charset=utf-8", headers)

    def _enforce_rate_limit(self) -> bool:
        limiter = getattr(self.server, "rate_limiter", None)
        if limiter is None:
            return True
        allowed, retry_after = limiter.allow(self.client_address[0])
        if not allowed:
            self._send_json(
                429,
                {"error": "Request rate limit exceeded.", "retry_after_seconds": retry_after},
                headers={"Retry-After": str(retry_after)},
            )
            return False
        return True

    def _read_json(self) -> object:
        raw_length = self.headers.get("Content-Length", "0")
        try:
            length = int(raw_length)
        except ValueError as exc:
            raise ValidationError("Content-Length must be an integer.") from exc
        if length <= 0:
            raise ValidationError("A request body is required.")
        if length > MAX_BODY_BYTES:
            raise OverflowError("Request body exceeds the 1 MB limit.")
        raw = self.rfile.read(length)
        try:
            return json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValidationError("Request body must contain valid UTF-8 JSON.") from exc

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self.send_header("Allow", "GET, POST, OPTIONS")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self) -> None:
        if not self._enforce_rate_limit():
            return
        request = urlparse(self.path)
        if request.path == "/api/health":
            try:
                database = self.store.database_health()
            except Exception:
                LOGGER.exception("Database readiness check failed")
                self._send_json(503, {
                    "status": "degraded", "service": "EMISSION",
                    "version": __version__, "database": {"status": "unavailable"},
                })
                return
            self._send_json(200, {
                "status": "ok", "service": "EMISSION",
                "version": __version__, "database": database,
            })
            return
        if request.path == "/api/audit/verify":
            try:
                self._send_json(200, self.store.verify_audit_chain())
            except Exception:
                LOGGER.exception("Audit chain verification failed")
                self._send_json(500, {"error": "Audit verification is temporarily unavailable."})
            return
        if request.path == "/api/audit":
            try:
                limit = int(parse_qs(request.query).get("limit", ["50"])[0])
                if limit < 1 or limit > 200:
                    raise ValueError
            except ValueError:
                self._send_json(400, {"error": "limit must be an integer from 1 to 200."})
                return
            try:
                self._send_json(200, {
                    "items": self.store.list_audit_events(limit),
                    "count": self.store.count_audit_events(),
                })
            except Exception:
                LOGGER.exception("Audit event retrieval failed")
                self._send_json(500, {"error": "Audit events are temporarily unavailable."})
            return
        if request.path == "/api/overview":
            self._send_json(200, self.store.overview())
            return
        if request.path == "/api/analytics":
            try:
                stale_after = int(parse_qs(request.query).get("stale_after_minutes", ["90"])[0])
                if stale_after < 1 or stale_after > 1440:
                    raise ValueError
            except ValueError:
                self._send_json(400, {"error": "stale_after_minutes must be an integer from 1 to 1440."})
                return
            try:
                self._send_json(200, self.store.analytics(stale_after_minutes=stale_after))
            except Exception:
                LOGGER.exception("Advanced analytics calculation failed")
                self._send_json(500, {"error": "Advanced analytics are temporarily unavailable."})
            return
        if request.path == "/api/readings":
            try:
                limit = int(parse_qs(request.query).get("limit", ["100"])[0])
                if limit < 1 or limit > 500:
                    raise ValueError
            except ValueError:
                self._send_json(400, {"error": "limit must be an integer from 1 to 500."})
                return
            self._send_json(200, {"items": self.store.list_readings(limit), "count": self.store.count_readings()})
            return
        if request.path == "/":
            self._send_static("index.html")
            return
        if request.path.startswith("/assets/"):
            relative = request.path.removeprefix("/assets/")
            if not relative or any(part in ("", ".", "..") for part in relative.split("/")):
                self._send_json(404, {"error": "Asset not found."})
                return
            self._send_static(relative)
            return
        self._send_json(404, {"error": "Not found."})

    def _send_static(self, relative: str) -> None:
        candidate = (WEB_ROOT / relative).resolve()
        try:
            candidate.relative_to(WEB_ROOT.resolve())
        except ValueError:
            self._send_json(404, {"error": "Asset not found."})
            return
        if not candidate.is_file():
            self._send_json(404, {"error": "Asset not found."})
            return
        content_types = {
            ".html": "text/html; charset=utf-8",
            ".css": "text/css; charset=utf-8",
            ".js": "text/javascript; charset=utf-8",
            ".svg": "image/svg+xml",
        }
        self._send(200, candidate.read_bytes(), content_types.get(candidate.suffix, "application/octet-stream"))

    def do_POST(self) -> None:
        if not self._enforce_rate_limit():
            return
        request = urlparse(self.path)
        if request.path == "/api/readings":
            try:
                payload = self._read_json()
                reading = normalize_reading(payload)
                saved = self.store.insert_reading(reading)
                self._send_json(201, {"item": saved, "alerts": self.store.overview()["alerts"]})
            except OverflowError as exc:
                self._send_json(413, {"error": str(exc)})
            except ValidationError as exc:
                self._send_json(400, {"error": str(exc)})
            except Exception:
                LOGGER.exception("Failed to persist incoming reading")
                self._send_json(500, {"error": "The reading could not be stored."})
            return
        if request.path == "/api/ingest/csv":
            try:
                payload = self._read_json()
                if not isinstance(payload, dict) or not isinstance(payload.get("csv"), str):
                    raise ValidationError("Body must contain a csv string.")
                content = payload["csv"]
                if len(content.encode("utf-8")) > MAX_BODY_BYTES:
                    self._send_json(413, {"error": "CSV payload exceeds the 1 MB limit."})
                    return
                reader = csv.DictReader(io.StringIO(content))
                required = {
                    "facility_id", "facility_name", "stack_id", "observed_at",
                    "co2_ppm", "nox_mg_nm3", "so2_mg_nm3", "pm25_mg_nm3",
                    "temperature_c", "flow_nm3_h",
                }
                if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
                    raise ValidationError("CSV is missing one or more required columns.")
                validated = []
                for line_number, row in enumerate(reader, start=2):
                    if len(validated) >= 500:
                        raise ValidationError("A single CSV import is limited to 500 rows.")
                    try:
                        validated.append(normalize_reading(row, source="csv-import"))
                    except ValidationError as exc:
                        raise ValidationError(f"CSV row {line_number}: {exc}") from exc
                if not validated:
                    raise ValidationError("CSV contains no data rows.")
                self.store.insert_readings(validated)
                self._send_json(201, {"inserted": len(validated)})
            except OverflowError as exc:
                self._send_json(413, {"error": str(exc)})
            except ValidationError as exc:
                self._send_json(400, {"error": str(exc)})
            except Exception:
                LOGGER.exception("CSV import failed")
                self._send_json(500, {"error": "The CSV import could not be completed."})
            return
        self._send_json(404, {"error": "Not found."})


class EmissionHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def create_server(
    host: str | None = None,
    port: int | None = None,
    database_path: str | None = None,
    rate_limit_requests_per_minute: int | None = None,
) -> EmissionHTTPServer:
    bind_host = host or os.getenv("APP_HOST", "127.0.0.1")
    bind_port = port if port is not None else int(os.getenv("APP_PORT", "8080"))
    db_path = database_path or os.getenv("DATABASE_PATH", str(ROOT / "data" / "emission.db"))
    if not 0 <= bind_port <= 65535:
        raise ValueError("APP_PORT must be between 0 and 65535.")
    rate_limit = (
        int(os.getenv("RATE_LIMIT_REQUESTS_PER_MINUTE", "120"))
        if rate_limit_requests_per_minute is None
        else rate_limit_requests_per_minute
    )
    if isinstance(rate_limit, bool) or not isinstance(rate_limit, int) or rate_limit < 1:
        raise ValueError("RATE_LIMIT_REQUESTS_PER_MINUTE must be a positive integer.")
    store = EmissionStore(
        db_path,
        thresholds_path=os.getenv("THRESHOLDS_PATH", str(CONFIG_PATH)),
        seed_demo_data=os.getenv("SEED_DEMO_DATA", "true").lower() in {"1", "true", "yes"},
    )
    server = EmissionHTTPServer((bind_host, bind_port), EmissionHandler)
    server.store = store  # type: ignore[attr-defined]
    server.rate_limiter = SlidingWindowRateLimiter(rate_limit)  # type: ignore[attr-defined]
    return server


def main() -> None:
    logging.basicConfig(
        level=os.getenv("LOG_LEVEL", "INFO").upper(),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    server = create_server()
    host, port = server.server_address[:2]
    if host not in {"127.0.0.1", "::1", "localhost"}:
        LOGGER.warning("Binding beyond loopback: put this service behind authenticated TLS before exposure.")
    LOGGER.info("EMISSION dashboard available at http://%s:%s", host, port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        LOGGER.info("Shutdown requested.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
