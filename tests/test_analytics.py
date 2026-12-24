import unittest
from datetime import datetime, timedelta, timezone

from emission.analytics import analyze_readings


class AnalyticsTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 24, 8, 0, tzinfo=timezone.utc)

    def rows(self, values, *, age_minutes=0, flow=100000):
        rows = []
        for index, value in enumerate(values):
            observed = self.now - timedelta(minutes=(len(values) - index - 1) * 5 + age_minutes)
            rows.append({
                "id": index + 1,
                "facility_id": "FAC-01",
                "facility_name": "North Works",
                "stack_id": "STACK-01",
                "observed_at": observed.isoformat(timespec="seconds"),
                "co2_ppm": 800.0,
                "nox_mg_nm3": float(value),
                "so2_mg_nm3": 20.0,
                "pm25_mg_nm3": 10.0,
                "temperature_c": 120.0,
                "flow_nm3_h": float(flow),
                "source": "test",
            })
        return rows

    def test_flags_isolated_spike_against_prior_baseline(self):
        result = analyze_readings(
            self.rows([40, 41, 39, 40, 41, 40, 39, 40, 120]),
            {"nox_mg_nm3": 50.0},
            now=self.now,
        )
        asset = result["assets"][0]
        self.assertTrue(asset["anomaly_detected"])
        self.assertTrue(asset["metrics"]["nox_mg_nm3"]["anomaly"])
        self.assertGreaterEqual(abs(asset["metrics"]["nox_mg_nm3"]["anomaly_score"]), 3.5)

    def test_mass_rates_use_concentration_and_normalized_flow(self):
        result = analyze_readings(self.rows([40], flow=100000), {}, now=self.now)
        loads = result["summary"]["mass_emission_kg_h"]
        self.assertAlmostEqual(loads["nox_mg_nm3"], 4.0)
        self.assertAlmostEqual(loads["so2_mg_nm3"], 2.0)
        self.assertAlmostEqual(loads["pm25_mg_nm3"], 1.0)

    def test_marks_old_telemetry_stale(self):
        result = analyze_readings(self.rows([40, 41], age_minutes=180), {}, now=self.now)
        asset = result["assets"][0]
        self.assertEqual(asset["telemetry_state"], "stale")
        self.assertEqual(result["summary"]["stale_or_future_assets"], 1)
        self.assertIn("stale_telemetry", [flag["code"] for flag in asset["quality_flags"]])

    def test_flatline_detects_repeated_sensor_values(self):
        result = analyze_readings(self.rows([40] * 8), {}, now=self.now)
        codes = [flag["code"] for flag in result["assets"][0]["quality_flags"]]
        self.assertIn("flatline_nox_mg_nm3", codes)

    def test_insufficient_history_does_not_claim_anomaly(self):
        result = analyze_readings(self.rows([40, 41, 39, 40, 41, 40, 39, 40]), {}, now=self.now)
        metric = result["assets"][0]["metrics"]["nox_mg_nm3"]
        self.assertFalse(metric["anomaly"])
        self.assertIsNone(metric["anomaly_score"])
        self.assertEqual(metric["anomaly_state"], "insufficient_history")

    def test_empty_history_has_unknown_freshness(self):
        result = analyze_readings([], {}, now=self.now)
        self.assertEqual(result["summary"]["assets_analyzed"], 0)
        self.assertIsNone(result["summary"]["freshness_pct"])

    def test_flags_future_timestamps(self):
        rows = self.rows([40])
        rows[0]["observed_at"] = (self.now + timedelta(minutes=10)).isoformat()
        result = analyze_readings(rows, {}, now=self.now)
        asset = result["assets"][0]
        self.assertEqual(asset["telemetry_state"], "future_timestamp")
        self.assertIn("future_timestamp", [flag["code"] for flag in asset["quality_flags"]])

    def test_reports_direction_without_calling_it_a_forecast(self):
        result = analyze_readings(self.rows([10, 20, 30, 40, 50, 60]), {}, now=self.now)
        self.assertEqual(result["assets"][0]["metrics"]["nox_mg_nm3"]["trend"]["direction"], "rising")
        self.assertIn("not a forecast", result["methodology"]["trend"])

    def test_rejects_invalid_freshness_window(self):
        with self.assertRaises(ValueError):
            analyze_readings([], {}, now=self.now, stale_after_minutes=0)


if __name__ == "__main__":
    unittest.main()
