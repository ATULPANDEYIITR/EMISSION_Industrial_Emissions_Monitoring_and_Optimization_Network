import json
import tempfile
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from pathlib import Path

from emission.server import create_server
from tests.test_domain import sample


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.server = create_server("127.0.0.1", 0, str(Path(self.temp.name) / "api.db"))
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        self.temp.cleanup()

    def get_json(self, path):
        with urlopen(self.base + path, timeout=3) as response:
            return response.status, json.loads(response.read())

    def post_json(self, path, payload):
        request = Request(self.base + path, data=json.dumps(payload).encode(),
                          headers={"Content-Type": "application/json"}, method="POST")
        with urlopen(request, timeout=3) as response:
            return response.status, json.loads(response.read())

    def test_health_and_dashboard(self):
        status, health = self.get_json("/api/health")
        self.assertEqual(status, 200); self.assertEqual(health["status"], "ok")
        self.assertEqual(health["database"]["status"], "ok")
        self.assertEqual(health["database"]["schema_version"], 2)
        status, overview = self.get_json("/api/overview")
        self.assertEqual(status, 200); self.assertEqual(overview["kpis"]["facilities"], 3)

    def test_audit_endpoints_expose_metadata_and_valid_chain(self):
        status, events = self.get_json("/api/audit")
        self.assertEqual(status, 200)
        self.assertEqual(events["count"], 1)
        self.assertEqual(events["items"][0]["record_count"], 144)
        status, verification = self.get_json("/api/audit/verify")
        self.assertEqual(status, 200)
        self.assertTrue(verification["valid"])
        self.assertEqual(verification["events_checked"], 1)

    def test_audit_endpoint_rejects_invalid_limit(self):
        with self.assertRaises(HTTPError) as error:
            urlopen(self.base + "/api/audit?limit=201", timeout=3)
        self.assertEqual(error.exception.code, 400)

    def test_request_rate_limit_returns_429_and_retry_after(self):
        limited = create_server(
            "127.0.0.1", 0, str(Path(self.temp.name) / "limited.db"),
            rate_limit_requests_per_minute=2,
        )
        worker = threading.Thread(target=limited.serve_forever, daemon=True)
        worker.start()
        base = f"http://127.0.0.1:{limited.server_address[1]}"
        try:
            for _ in range(2):
                with urlopen(base + "/api/health", timeout=3) as response:
                    self.assertEqual(response.status, 200)
            with self.assertRaises(HTTPError) as error:
                urlopen(base + "/api/health", timeout=3)
            self.assertEqual(error.exception.code, 429)
            self.assertGreaterEqual(int(error.exception.headers["Retry-After"]), 1)
        finally:
            limited.shutdown()
            limited.server_close()
            worker.join(timeout=2)

    def test_advanced_analytics_endpoint(self):
        status, analytics = self.get_json("/api/analytics")
        self.assertEqual(status, 200)
        self.assertEqual(analytics["summary"]["assets_analyzed"], 6)
        self.assertEqual(len(analytics["assets"]), 6)
        self.assertIn("nox_mg_nm3", analytics["summary"]["mass_emission_kg_h"])
        self.assertIn("methodology", analytics)

    def test_advanced_analytics_rejects_invalid_stale_window(self):
        with self.assertRaises(HTTPError) as error:
            urlopen(self.base + "/api/analytics?stale_after_minutes=0", timeout=3)
        self.assertEqual(error.exception.code, 400)

    def test_ingests_valid_reading(self):
        status, result = self.post_json("/api/readings", sample())
        self.assertEqual(status, 201); self.assertEqual(result["item"]["facility_id"], "FAC-01")
        _, events = self.get_json("/api/audit")
        self.assertEqual(events["count"], 2)

    def test_rejects_invalid_json_shape(self):
        with self.assertRaises(HTTPError) as error: self.post_json("/api/readings", ["not", "an", "object"])
        self.assertEqual(error.exception.code, 400)

    def test_csv_import(self):
        headers = "facility_id,facility_name,stack_id,observed_at,co2_ppm,nox_mg_nm3,so2_mg_nm3,pm25_mg_nm3,temperature_c,flow_nm3_h"
        row = "FAC-CSV,CSV Plant,STACK-CSV,2026-12-24T00:00:00Z,700,25,10,5,100,50000"
        status, result = self.post_json("/api/ingest/csv", {"csv": headers + "\n" + row})
        self.assertEqual(status, 201); self.assertEqual(result["inserted"], 1)

    def test_csv_batch_is_validated_before_any_rows_are_saved(self):
        headers = "facility_id,facility_name,stack_id,observed_at,co2_ppm,nox_mg_nm3,so2_mg_nm3,pm25_mg_nm3,temperature_c,flow_nm3_h"
        valid = "FAC-CSV,CSV Plant,STACK-CSV,2026-12-24T00:00:00Z,700,25,10,5,100,50000"
        invalid = "FAC-BAD,Bad Plant,STACK-BAD,not-a-date,700,25,10,5,100,50000"
        with self.assertRaises(HTTPError) as error:
            self.post_json("/api/ingest/csv", {"csv": headers + "\n" + valid + "\n" + invalid})
        self.assertEqual(error.exception.code, 400)
        _, response = self.get_json("/api/readings?limit=10")
        self.assertEqual(response["count"], 144)

    def test_dashboard_serves_static_html(self):
        with urlopen(self.base + "/", timeout=3) as response:
            self.assertEqual(response.status, 200)
            body = response.read()
            self.assertIn(b"Industrial Intelligence", body)
            self.assertIn(b"Pollutant mass load", body)
            self.assertIn(b"Advanced analytics", body)

    def test_invalid_reading_limit_returns_400(self):
        with self.assertRaises(HTTPError) as error: urlopen(self.base + "/api/readings?limit=0", timeout=3)
        self.assertEqual(error.exception.code, 400)

    def test_unknown_route_returns_404(self):
        with self.assertRaises(HTTPError) as error: urlopen(self.base + "/no-such-route", timeout=3)
        self.assertEqual(error.exception.code, 404)


if __name__ == "__main__": unittest.main()
