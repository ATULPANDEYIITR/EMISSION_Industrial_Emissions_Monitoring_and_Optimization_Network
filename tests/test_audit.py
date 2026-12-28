"""Tests for transactionally recorded, hash-chained ingestion audit events."""
from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from emission.domain import normalize_reading
from emission.store import EmissionStore
from tests.test_domain import sample


class AuditStoreTests(unittest.TestCase):
    def test_single_ingestion_is_audited_and_chain_verifies(self):
        with tempfile.TemporaryDirectory() as directory:
            store = EmissionStore(Path(directory) / "audit.db", seed_demo_data=False)
            store.insert_reading(normalize_reading(sample()))
            events = store.list_audit_events()
            self.assertEqual(len(events), 1)
            self.assertEqual(events[0]["event_type"], "measurement.ingested")
            self.assertEqual(events[0]["record_count"], 1)
            self.assertEqual(len(events[0]["payload_sha256"]), 64)
            self.assertTrue(store.verify_audit_chain()["valid"])

    def test_batch_ingestion_creates_one_audit_event(self):
        with tempfile.TemporaryDirectory() as directory:
            store = EmissionStore(Path(directory) / "batch.db", seed_demo_data=False)
            first = normalize_reading(sample(), source="test")
            second = dict(first, stack_id="STACK-02", observed_at="2026-12-24T03:00:00+00:00")
            self.assertEqual(store.insert_readings([first, second]), 2)
            events = store.list_audit_events()
            self.assertEqual(len(events), 1)
            self.assertEqual(events[0]["event_type"], "measurements.batch_ingested")
            self.assertEqual(events[0]["record_count"], 2)
            self.assertTrue(store.verify_audit_chain()["valid"])

    def test_audit_hash_links_each_event_to_its_predecessor(self):
        with tempfile.TemporaryDirectory() as directory:
            store = EmissionStore(Path(directory) / "chain.db", seed_demo_data=False)
            first = normalize_reading(sample())
            store.insert_reading(first)
            second = dict(first, stack_id="STACK-02")
            store.insert_reading(second)
            events = store.list_audit_events(limit=10)
            self.assertEqual(len(events), 2)
            self.assertEqual(events[0]["previous_hash"], events[1]["event_hash"])
            self.assertTrue(store.verify_audit_chain()["valid"])

    def test_measurement_write_rolls_back_when_audit_write_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "atomic.db"
            store = EmissionStore(path, seed_demo_data=False)
            with sqlite3.connect(path) as connection:
                connection.execute(
                    """
                    CREATE TRIGGER reject_audit_insert
                    BEFORE INSERT ON ingestion_audit
                    BEGIN
                        SELECT RAISE(ABORT, 'forced audit failure');
                    END
                    """
                )
            with self.assertRaises(sqlite3.IntegrityError):
                store.insert_reading(normalize_reading(sample()))
            self.assertEqual(store.count_readings(), 0)
            self.assertEqual(store.count_audit_events(), 0)

    def test_tampered_event_is_detected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "tamper.db"
            store = EmissionStore(path, seed_demo_data=False)
            store.insert_reading(normalize_reading(sample()))
            with sqlite3.connect(path) as connection:
                connection.execute(
                    "UPDATE ingestion_audit SET event_type = ? WHERE id = 1",
                    ("measurement.rewritten",),
                )
            result = store.verify_audit_chain()
            self.assertFalse(result["valid"])
            self.assertEqual(result["first_invalid_event_id"], 1)
            self.assertEqual(result["reason"], "event_hash_mismatch")

    def test_additive_schema_upgrade_preserves_existing_measurements(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "legacy.db"
            reading = normalize_reading(sample())
            with sqlite3.connect(path) as connection:
                connection.execute(
                    """
                    CREATE TABLE readings (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        facility_id TEXT NOT NULL,
                        facility_name TEXT NOT NULL,
                        stack_id TEXT NOT NULL,
                        observed_at TEXT NOT NULL,
                        co2_ppm REAL NOT NULL CHECK(co2_ppm >= 0),
                        nox_mg_nm3 REAL NOT NULL CHECK(nox_mg_nm3 >= 0),
                        so2_mg_nm3 REAL NOT NULL CHECK(so2_mg_nm3 >= 0),
                        pm25_mg_nm3 REAL NOT NULL CHECK(pm25_mg_nm3 >= 0),
                        temperature_c REAL NOT NULL,
                        flow_nm3_h REAL NOT NULL CHECK(flow_nm3_h > 0),
                        source TEXT NOT NULL
                    )
                    """
                )
                fields = (
                    "facility_id", "facility_name", "stack_id", "observed_at", "co2_ppm",
                    "nox_mg_nm3", "so2_mg_nm3", "pm25_mg_nm3", "temperature_c",
                    "flow_nm3_h", "source",
                )
                connection.execute(
                    f"INSERT INTO readings ({','.join(fields)}) VALUES ({','.join('?' for _ in fields)})",
                    tuple(reading[field] for field in fields),
                )
                connection.execute("PRAGMA user_version = 1")
            upgraded = EmissionStore(path, seed_demo_data=False)
            self.assertEqual(upgraded.count_readings(), 1)
            self.assertEqual(upgraded.schema_version(), 2)
            self.assertEqual(upgraded.count_audit_events(), 0)

    def test_empty_audit_chain_is_valid(self):
        with tempfile.TemporaryDirectory() as directory:
            store = EmissionStore(Path(directory) / "empty.db", seed_demo_data=False)
            result = store.verify_audit_chain()
            self.assertTrue(result["valid"])
            self.assertEqual(result["events_checked"], 0)


if __name__ == "__main__":
    unittest.main()
