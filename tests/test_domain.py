import unittest

from emission.domain import (
    DEFAULT_THRESHOLDS,
    ValidationError,
    assess_reading,
    mass_emission_kg_h,
    normalize_reading,
)


def sample():
    return {
        "facility_id": "FAC-01", "facility_name": "North Works", "stack_id": "STACK-01",
        "observed_at": "2026-12-24T08:00:00+05:30", "co2_ppm": "800",
        "nox_mg_nm3": 40, "so2_mg_nm3": 20, "pm25_mg_nm3": 10,
        "temperature_c": 120, "flow_nm3_h": 100000,
    }


class DomainTests(unittest.TestCase):
    def test_normalizes_timestamp_and_numbers(self):
        result = normalize_reading(sample())
        self.assertTrue(result["observed_at"].endswith("+00:00"))
        self.assertEqual(result["co2_ppm"], 800.0)
        self.assertEqual(result["source"], "api")

    def test_rejects_missing_identity(self):
        payload = sample(); payload["facility_id"] = " "
        with self.assertRaises(ValidationError): normalize_reading(payload)

    def test_rejects_nan_and_out_of_range(self):
        payload = sample(); payload["nox_mg_nm3"] = float("nan")
        with self.assertRaises(ValidationError): normalize_reading(payload)
        payload["nox_mg_nm3"] = 100001
        with self.assertRaises(ValidationError): normalize_reading(payload)

    def test_alert_threshold_and_critical_severity(self):
        payload = normalize_reading(sample()); payload["nox_mg_nm3"] = 80
        alerts = assess_reading(payload, DEFAULT_THRESHOLDS)
        nox = next(item for item in alerts if item["metric"] == "nox_mg_nm3")
        self.assertEqual(nox["severity"], "critical")

    def test_mass_emission_conversion(self):
        self.assertAlmostEqual(mass_emission_kg_h(50, 100000), 5.0)

    def test_rejects_invalid_mass_flow(self):
        with self.assertRaises(ValidationError): mass_emission_kg_h(10, 0)


if __name__ == "__main__": unittest.main()
