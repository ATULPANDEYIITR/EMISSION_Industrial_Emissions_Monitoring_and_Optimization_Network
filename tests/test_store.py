import tempfile
import unittest
from pathlib import Path

from emission.domain import normalize_reading
from emission.store import EmissionStore
from tests.test_domain import sample


class StoreTests(unittest.TestCase):
    def test_persists_reading_and_builds_overview(self):
        with tempfile.TemporaryDirectory() as directory:
            store = EmissionStore(Path(directory) / "test.db", seed_demo_data=False)
            saved = store.insert_reading(normalize_reading(sample()))
            self.assertEqual(saved["facility_id"], "FAC-01")
            self.assertEqual(store.count_readings(), 1)
            summary = store.overview()
            self.assertEqual(summary["kpis"]["facilities"], 1)
            self.assertEqual(summary["kpis"]["stacks"], 1)
            self.assertEqual(len(summary["trend"]), 24)

    def test_seed_populates_demo_data(self):
        with tempfile.TemporaryDirectory() as directory:
            store = EmissionStore(Path(directory) / "seed.db", seed_demo_data=True)
            self.assertEqual(store.count_readings(), 144)
            summary = store.overview()
            self.assertEqual(summary["kpis"]["facilities"], 3)
            self.assertGreater(summary["kpis"]["active_alerts"], 0)
            self.assertGreater(len(summary["recommendations"]), 0)

    def test_empty_store_has_no_compliance_percentage(self):
        with tempfile.TemporaryDirectory() as directory:
            store = EmissionStore(Path(directory) / "empty.db", seed_demo_data=False)
            self.assertIsNone(store.overview()["kpis"]["compliance_rate"])

    def test_read_limit_is_bounded(self):
        with tempfile.TemporaryDirectory() as directory:
            store = EmissionStore(Path(directory) / "limit.db", seed_demo_data=False)
            self.assertEqual(store.list_readings(0), [])


if __name__ == "__main__": unittest.main()
