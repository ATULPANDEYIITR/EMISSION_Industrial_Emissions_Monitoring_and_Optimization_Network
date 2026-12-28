"""SQLite persistence and dashboard read models."""
from __future__ import annotations

from collections import defaultdict
from datetime import timedelta
import json
from pathlib import Path
import sqlite3
from contextlib import closing
import math
from typing import Any

from .audit import GENESIS_HASH, event_hash, payload_digest
from .domain import DEFAULT_THRESHOLDS, assess_reading, utc_now


class EmissionStore:
    def __init__(
        self,
        database_path: str | Path,
        thresholds_path: str | Path | None = None,
        seed_demo_data: bool = True,
    ) -> None:
        self.database_path = str(database_path)
        if self.database_path != ":memory:":
            Path(self.database_path).parent.mkdir(parents=True, exist_ok=True)
        self.thresholds = self._load_thresholds(thresholds_path)
        self._initialize()
        if seed_demo_data and self.count_readings() == 0:
            self.seed_demo_data()

    @staticmethod
    def _load_thresholds(path: str | Path | None) -> dict[str, float]:
        limits = dict(DEFAULT_THRESHOLDS)
        if path and Path(path).is_file():
            try:
                data = json.loads(Path(path).read_text(encoding="utf-8"))
                for key, value in data.get("thresholds", {}).items():
                    if isinstance(value, bool):
                        raise ValueError("thresholds must be numeric")
                    number = float(value)
                    if key in limits and math.isfinite(number) and number > 0:
                        limits[key] = number
            except (OSError, ValueError, TypeError, json.JSONDecodeError):
                raise ValueError(f"Invalid threshold configuration: {path}")
        return limits

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def _initialize(self) -> None:
        with closing(self._connect()) as connection:
            with connection:
                current_version = int(connection.execute("PRAGMA user_version").fetchone()[0])
                if current_version > 2:
                    raise RuntimeError(
                        f"Database schema version {current_version} is newer than this application supports."
                    )
                connection.execute("PRAGMA journal_mode = WAL")
                connection.execute(
                    """
                    CREATE TABLE IF NOT EXISTS readings (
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
                connection.execute(
                    "CREATE INDEX IF NOT EXISTS idx_readings_observed ON readings(observed_at DESC)"
                )
                connection.execute(
                    "CREATE INDEX IF NOT EXISTS idx_readings_asset ON readings(facility_id, stack_id, observed_at DESC)"
                )
                connection.execute(
                    """
                    CREATE TABLE IF NOT EXISTS ingestion_audit (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        occurred_at TEXT NOT NULL,
                        event_type TEXT NOT NULL,
                        record_count INTEGER NOT NULL CHECK(record_count > 0),
                        payload_sha256 TEXT NOT NULL,
                        previous_hash TEXT NOT NULL,
                        event_hash TEXT NOT NULL
                    )
                    """
                )
                connection.execute(
                    "CREATE INDEX IF NOT EXISTS idx_ingestion_audit_occurred "
                    "ON ingestion_audit(occurred_at DESC, id DESC)"
                )
                connection.execute("PRAGMA user_version = 2")

    def schema_version(self) -> int:
        with closing(self._connect()) as connection:
            return int(connection.execute("PRAGMA user_version").fetchone()[0])

    def database_health(self) -> dict[str, Any]:
        """Probe SQLite availability and report non-sensitive runtime metadata."""
        with closing(self._connect()) as connection:
            connection.execute("SELECT 1").fetchone()
            version = int(connection.execute("PRAGMA user_version").fetchone()[0])
        return {"status": "ok", "schema_version": version, "sqlite_version": sqlite3.sqlite_version}

    def count_readings(self) -> int:
        with closing(self._connect()) as connection:
            return int(connection.execute("SELECT COUNT(*) FROM readings").fetchone()[0])

    def count_recent_readings(self, since_iso: str) -> int:
        with closing(self._connect()) as connection:
            return int(connection.execute(
                "SELECT COUNT(*) FROM readings WHERE observed_at >= ?", (since_iso,)
            ).fetchone()[0])

    @staticmethod
    def _append_audit_event(connection: sqlite3.Connection, event_type: str, readings: list[dict[str, Any]]) -> int:
        """Append one audit event in the same transaction as its measurement writes."""
        if not readings:
            return 0
        previous_row = connection.execute(
            "SELECT event_hash FROM ingestion_audit ORDER BY id DESC LIMIT 1"
        ).fetchone()
        previous_hash = previous_row["event_hash"] if previous_row else GENESIS_HASH
        occurred_at = utc_now().isoformat(timespec="seconds")
        record_count = len(readings)
        digest = payload_digest(readings)
        cursor = connection.execute(
            """INSERT INTO ingestion_audit (
                occurred_at, event_type, record_count, payload_sha256, previous_hash, event_hash
            ) VALUES (?, ?, ?, ?, ?, ?)""",
            (occurred_at, event_type, record_count, digest, previous_hash, ""),
        )
        event = {
            "id": int(cursor.lastrowid), "occurred_at": occurred_at,
            "event_type": event_type, "record_count": record_count,
            "payload_sha256": digest, "previous_hash": previous_hash,
        }
        calculated_hash = event_hash(event)
        connection.execute(
            "UPDATE ingestion_audit SET event_hash = ? WHERE id = ?",
            (calculated_hash, cursor.lastrowid),
        )
        return int(cursor.lastrowid)

    def count_audit_events(self) -> int:
        with closing(self._connect()) as connection:
            return int(connection.execute("SELECT COUNT(*) FROM ingestion_audit").fetchone()[0])

    def list_audit_events(self, limit: int = 50) -> list[dict[str, Any]]:
        if isinstance(limit, bool) or int(limit) < 1 or int(limit) > 200:
            raise ValueError("Audit event limit must be an integer from 1 to 200.")
        with closing(self._connect()) as connection:
            rows = connection.execute(
                """SELECT id, occurred_at, event_type, record_count, payload_sha256,
                          previous_hash, event_hash FROM ingestion_audit
                   ORDER BY id DESC LIMIT ?""", (int(limit),)
            ).fetchall()
        return [dict(row) for row in rows]

    def verify_audit_chain(self) -> dict[str, Any]:
        """Verify the complete event chain from its genesis marker."""
        import hmac
        expected_previous = GENESIS_HASH
        checked = 0
        with closing(self._connect()) as connection:
            cursor = connection.execute(
                """SELECT id, occurred_at, event_type, record_count, payload_sha256,
                          previous_hash, event_hash FROM ingestion_audit ORDER BY id ASC"""
            )
            for row in cursor:
                event = dict(row)
                if event["previous_hash"] != expected_previous:
                    return {"valid": False, "events_checked": checked,
                            "first_invalid_event_id": event["id"],
                            "reason": "previous_hash_mismatch",
                            "latest_verified_hash": expected_previous}
                calculated = event_hash(event)
                if not hmac.compare_digest(str(event["event_hash"]), calculated):
                    return {"valid": False, "events_checked": checked,
                            "first_invalid_event_id": event["id"],
                            "reason": "event_hash_mismatch",
                            "latest_verified_hash": expected_previous}
                expected_previous = str(event["event_hash"])
                checked += 1
        return {"valid": True, "events_checked": checked, "latest_verified_hash": expected_previous}

    def insert_readings(self, readings: list[dict[str, Any]]) -> int:
        if not readings:
            return 0
        fields = (
            "facility_id", "facility_name", "stack_id", "observed_at", "co2_ppm",
            "nox_mg_nm3", "so2_mg_nm3", "pm25_mg_nm3", "temperature_c",
            "flow_nm3_h", "source",
        )
        placeholders = ",".join("?" for _ in fields)
        sql = f"INSERT INTO readings ({','.join(fields)}) VALUES ({placeholders})"
        values = [tuple(reading[field] for field in fields) for reading in readings]
        with closing(self._connect()) as connection:
            with connection:
                connection.executemany(sql, values)
                self._append_audit_event(connection, "measurements.batch_ingested", readings)
        return len(readings)

    def insert_reading(self, reading: dict[str, Any]) -> dict[str, Any]:
        fields = (
            "facility_id", "facility_name", "stack_id", "observed_at", "co2_ppm",
            "nox_mg_nm3", "so2_mg_nm3", "pm25_mg_nm3", "temperature_c",
            "flow_nm3_h", "source",
        )
        with closing(self._connect()) as connection:
            with connection:
                cursor = connection.execute(
                    f"INSERT INTO readings ({','.join(fields)}) VALUES ({','.join('?' for _ in fields)})",
                    tuple(reading[field] for field in fields),
                )
                row = connection.execute(
                    "SELECT * FROM readings WHERE id = ?", (cursor.lastrowid,)
                ).fetchone()
                self._append_audit_event(connection, "measurement.ingested", [reading])
        return dict(row)

    def list_readings(self, limit: int = 100) -> list[dict[str, Any]]:
        if int(limit) <= 0:
            return []
        bounded = min(int(limit), 500)
        with closing(self._connect()) as connection:
            rows = connection.execute(
                "SELECT * FROM readings ORDER BY observed_at DESC, id DESC LIMIT ?",
                (bounded,),
            ).fetchall()
        return [dict(row) for row in rows]

    def _latest_by_asset(self) -> list[dict[str, Any]]:
        # A window function keeps the selected record and its values from the same row.
        with closing(self._connect()) as connection:
            rows = connection.execute(
                """
                SELECT * FROM (
                    SELECT readings.*,
                        ROW_NUMBER() OVER (
                            PARTITION BY facility_id, stack_id
                            ORDER BY observed_at DESC, id DESC
                        ) AS rank
                    FROM readings
                ) WHERE rank = 1
                ORDER BY facility_name, stack_id
                """
            ).fetchall()
        return [dict(row) for row in rows]

    def overview(self) -> dict[str, Any]:
        latest = self._latest_by_asset()
        readings = self.list_readings(500)
        facilities: dict[str, dict[str, Any]] = {}
        for row in latest:
            item = facilities.setdefault(row["facility_id"], {
                "facility_id": row["facility_id"],
                "facility_name": row["facility_name"],
                "stacks": 0,
                "latest_at": row["observed_at"],
                "alerts": 0,
                "status": "normal",
                "_co2_sum": 0.0,
                "_nox_sum": 0.0,
            })
            item["stacks"] += 1
            item["_co2_sum"] += row["co2_ppm"]
            item["_nox_sum"] += row["nox_mg_nm3"]
            item["latest_at"] = max(item["latest_at"], row["observed_at"])
            alerts = assess_reading(row, self.thresholds)
            item["alerts"] += len(alerts)
            if any(alert["severity"] == "critical" for alert in alerts):
                item["status"] = "critical"
            elif alerts and item["status"] == "normal":
                item["status"] = "warning"
        for item in facilities.values():
            count = item["stacks"]
            item["co2_ppm"] = round(item.pop("_co2_sum") / count, 1) if count else 0.0
            item["nox_mg_nm3"] = round(item.pop("_nox_sum") / count, 1) if count else 0.0

        recent_alerts: list[dict[str, Any]] = []
        for row in latest:
            for alert in assess_reading(row, self.thresholds):
                recent_alerts.append({
                    **alert,
                    "facility_id": row["facility_id"],
                    "facility_name": row["facility_name"],
                    "stack_id": row["stack_id"],
                    "observed_at": row["observed_at"],
                })
        recent_alerts.sort(key=lambda item: item["observed_at"], reverse=True)
        recent_alerts.sort(key=lambda item: item["severity"] != "critical")

        recommendation_specs = {
            "nox_mg_nm3": (
                "Review combustion and NOₓ controls",
                "Check burner balance, combustion records, and SCR/SNCR system condition with the site process team.",
            ),
            "so2_mg_nm3": (
                "Review fuel sulfur and gas treatment",
                "Verify fuel-quality records and inspect scrubber operation, reagent supply, and pressure-drop trends.",
            ),
            "pm25_mg_nm3": (
                "Review particulate-control equipment",
                "Inspect baghouse or filter differential pressure, cleaning cycles, and dust-handling records.",
            ),
            "co2_ppm": (
                "Review process efficiency and analyzer health",
                "Check process-load context, fuel/air records, and analyzer calibration before considering process changes.",
            ),
        }
        recommendations = []
        for metric, (title, action) in recommendation_specs.items():
            matching = [item for item in recent_alerts if item["metric"] == metric]
            if matching:
                recommendations.append({
                    "metric": metric,
                    "title": title,
                    "action": action,
                    "affected_stacks": len(matching),
                    "priority": "critical" if any(item["severity"] == "critical" for item in matching) else "review",
                })

        now = utc_now()
        start = now.replace(minute=0, second=0, microsecond=0) - timedelta(hours=23)
        recent_count = self.count_recent_readings((now - timedelta(hours=24)).isoformat(timespec="seconds"))
        hourly: dict[str, list[dict[str, float]]] = defaultdict(list)
        for row in readings:
            try:
                from datetime import datetime
                observed = datetime.fromisoformat(row["observed_at"])
            except ValueError:
                continue
            if observed >= start:
                key = observed.astimezone(now.tzinfo).replace(
                    minute=0, second=0, microsecond=0
                ).isoformat()
                hourly[key].append(row)
        trend: list[dict[str, Any]] = []
        for offset in range(23, -1, -1):
            bucket = (now - timedelta(hours=offset)).replace(
                minute=0, second=0, microsecond=0
            ).isoformat()
            values = hourly.get(bucket, [])
            trend.append({
                "hour": bucket,
                "co2_ppm": round(sum(row["co2_ppm"] for row in values) / len(values), 1) if values else None,
                "nox_mg_nm3": round(sum(row["nox_mg_nm3"] for row in values) / len(values), 1) if values else None,
                "so2_mg_nm3": round(sum(row["so2_mg_nm3"] for row in values) / len(values), 1) if values else None,
                "pm25_mg_nm3": round(sum(row["pm25_mg_nm3"] for row in values) / len(values), 1) if values else None,
            })

        pollutant_totals = {
            "nox_mg_nm3": round(sum(row["nox_mg_nm3"] for row in latest) / len(latest), 1) if latest else 0,
            "so2_mg_nm3": round(sum(row["so2_mg_nm3"] for row in latest) / len(latest), 1) if latest else 0,
            "pm25_mg_nm3": round(sum(row["pm25_mg_nm3"] for row in latest) / len(latest), 1) if latest else 0,
        }
        total_assets = len(latest)
        compliant_assets = sum(1 for row in latest if not assess_reading(row, self.thresholds))
        avg_co2 = round(sum(row["co2_ppm"] for row in latest) / total_assets, 1) if total_assets else 0
        return {
            "generated_at": now.isoformat(timespec="seconds"),
            "kpis": {
                "facilities": len(facilities),
                "stacks": total_assets,
                "readings_24h": recent_count,
                "compliance_rate": round(100 * compliant_assets / total_assets, 1) if total_assets else None,
                "avg_co2_ppm": avg_co2,
                "active_alerts": len(recent_alerts),
            },
            "facilities": sorted(facilities.values(), key=lambda item: item["facility_name"]),
            "alerts": recent_alerts[:20],
            "recommendations": recommendations,
            "trend": trend,
            "pollutants": pollutant_totals,
            "thresholds": self.thresholds,
        }

    def analytics(self, stale_after_minutes: int = 90) -> dict[str, Any]:
        """Return advanced telemetry diagnostics from a bounded recent history."""
        from .analytics import analyze_readings

        with closing(self._connect()) as connection:
            total = int(connection.execute("SELECT COUNT(*) FROM readings").fetchone()[0])
            rows = connection.execute(
                """
                SELECT * FROM readings
                ORDER BY observed_at DESC, id DESC
                LIMIT 10000
                """
            ).fetchall()
        result = analyze_readings(
            [dict(row) for row in rows],
            self.thresholds,
            stale_after_minutes=stale_after_minutes,
        )
        result["history_window"] = {
            "rows_analyzed": len(rows),
            "total_readings": total,
            "truncated": total > len(rows),
        }
        return result

    def seed_demo_data(self) -> None:
        """Seed a deterministic, clearly labelled sample dataset for first launch."""
        from datetime import timedelta
        now = utc_now().replace(minute=0, second=0, microsecond=0)
        sites = [
            ("FAC-NORTH", "North Works", [("STACK-01", 710, 32, 24, 18), ("STACK-02", 920, 47, 42, 29)]),
            ("FAC-RIVER", "River Plant", [("STACK-01", 840, 54, 38, 21), ("STACK-02", 760, 36, 28, 16)]),
            ("FAC-CENTRAL", "Central Unit", [("STACK-01", 690, 28, 19, 14), ("STACK-02", 1080, 82, 66, 39)]),
        ]
        batch = []
        for hour in range(24):
            stamp = (now - timedelta(hours=23 - hour)).isoformat(timespec="seconds")
            for site_index, (facility_id, name, stacks) in enumerate(sites):
                for stack_index, (stack_id, co2, nox, so2, pm25) in enumerate(stacks):
                    wave = ((hour + site_index * 3 + stack_index) % 9) - 4
                    batch.append({
                        "facility_id": facility_id,
                        "facility_name": name,
                        "stack_id": stack_id,
                        "observed_at": stamp,
                        "co2_ppm": max(0, co2 + wave * 9),
                        "nox_mg_nm3": max(0, nox + wave * 1.8),
                        "so2_mg_nm3": max(0, so2 + wave * 1.5),
                        "pm25_mg_nm3": max(0, pm25 + wave * 1.2),
                        "temperature_c": 124 + site_index * 3 + stack_index * 2 + wave,
                        "flow_nm3_h": 95000 + site_index * 8000 + stack_index * 4500 + wave * 500,
                        "source": "demo-seed",
                    })
        self.insert_readings(batch)
