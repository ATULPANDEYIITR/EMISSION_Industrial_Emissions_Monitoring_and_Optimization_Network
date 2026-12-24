"""Small operational CLI for validating and importing measurement CSV files."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import sys

from .domain import ValidationError, normalize_reading
from .store import EmissionStore


def main() -> int:
    parser = argparse.ArgumentParser(description="Import industrial emissions readings into the EMISSION SQLite store.")
    parser.add_argument("csv_file", type=Path, help="CSV file containing sensor readings.")
    parser.add_argument("--database", default="data/emission.db", help="SQLite database path.")
    parser.add_argument("--validate-only", action="store_true", help="Validate the input without storing records.")
    args = parser.parse_args()
    try:
        with args.csv_file.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            required = {
                "facility_id", "facility_name", "stack_id", "observed_at", "co2_ppm",
                "nox_mg_nm3", "so2_mg_nm3", "pm25_mg_nm3", "temperature_c", "flow_nm3_h",
            }
            if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
                raise ValidationError("CSV does not contain the required columns.")
            rows = []
            for line_number, row in enumerate(reader, start=2):
                try:
                    rows.append(normalize_reading(row, source="csv-cli"))
                except ValidationError as exc:
                    raise ValidationError(f"CSV row {line_number}: {exc}") from exc
        if not rows:
            raise ValidationError("CSV contains no data rows.")
        if len(rows) > 500:
            raise ValidationError("A single import is limited to 500 rows.")
        if not args.validate_only:
            store = EmissionStore(args.database, seed_demo_data=False)
            for row in rows:
                store.insert_reading(row)
        print(json.dumps({"valid": len(rows), "stored": 0 if args.validate_only else len(rows)}))
        return 0
    except (OSError, ValidationError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
