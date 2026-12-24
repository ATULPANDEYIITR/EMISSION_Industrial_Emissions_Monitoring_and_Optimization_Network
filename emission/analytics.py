"""Advanced, explainable analytics for per-stack emissions telemetry.

The analytics are decision-support signals. They are not regulatory determinations.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
import math
from statistics import median
from typing import Any

from .domain import METRICS, utc_now


POLLUTANTS = ("nox_mg_nm3", "so2_mg_nm3", "pm25_mg_nm3")
ANALYZED_METRICS = ("co2_ppm", *POLLUTANTS)


def _timestamp(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _trend(values: list[float]) -> dict[str, Any]:
    """Return a small linear-trend summary without extrapolating a forecast."""
    if len(values) < 3:
        return {"direction": "insufficient_history", "slope_per_reading": None, "change_pct_per_reading": None}
    count = len(values)
    x_mean = (count - 1) / 2
    y_mean = sum(values) / count
    denominator = sum((index - x_mean) ** 2 for index in range(count))
    slope = sum((index - x_mean) * (value - y_mean) for index, value in enumerate(values)) / denominator
    change_pct = slope / max(abs(y_mean), 1e-9) * 100
    direction = "rising" if change_pct >= 2.0 else "falling" if change_pct <= -2.0 else "stable"
    return {
        "direction": direction,
        "slope_per_reading": round(slope, 5),
        "change_pct_per_reading": round(change_pct, 3),
    }


def _anomaly(values: list[float], minimum_baseline: int = 8) -> tuple[float | None, bool, str]:
    """Score the latest value against its preceding values using modified Z.

    The latest observation is deliberately excluded from the baseline. The
    median absolute deviation is robust to isolated spikes. A small scale floor
    handles flat baselines without dividing by zero.
    """
    if len(values) <= minimum_baseline:
        return None, False, "insufficient_history"
    baseline = values[:-1][-24:]
    center = median(baseline)
    deviation = median([abs(value - center) for value in baseline])
    latest = values[-1]
    if deviation > 1e-12:
        score = 0.6745 * (latest - center) / deviation
    else:
        scale_floor = max(abs(center) * 0.02, 1.0)
        score = (latest - center) / scale_floor
    flagged = abs(score) >= 3.5
    return round(score, 3), flagged, "anomaly" if flagged else "within_baseline"


def _ewma(values: list[float], alpha: float = 0.3) -> float | None:
    if not values:
        return None
    value = values[0]
    for current in values[1:]:
        value = alpha * current + (1 - alpha) * value
    return round(value, 4)


def analyze_readings(
    readings: list[dict[str, Any]],
    thresholds: dict[str, float],
    now: datetime | None = None,
    stale_after_minutes: int = 90,
) -> dict[str, Any]:
    """Compute transparent fleet diagnostics and latest mass-load estimates."""
    current_time = (now or utc_now()).astimezone(timezone.utc)
    if stale_after_minutes < 1 or stale_after_minutes > 1440:
        raise ValueError("stale_after_minutes must be between 1 and 1440")

    grouped: dict[tuple[str, str], list[tuple[datetime, dict[str, Any]]]] = defaultdict(list)
    invalid_timestamps = 0
    for row in readings:
        observed = _timestamp(row.get("observed_at"))
        if observed is None:
            invalid_timestamps += 1
            continue
        grouped[(str(row["facility_id"]), str(row["stack_id"]))].append((observed, row))

    assets: list[dict[str, Any]] = []
    fleet_loads = {metric: 0.0 for metric in POLLUTANTS}
    fresh_assets = stale_assets = anomalous_assets = quality_flag_count = 0
    for (facility_id, stack_id), samples in grouped.items():
        samples.sort(key=lambda item: (item[0], int(item[1].get("id", 0) or 0)))
        rows = [item[1] for item in samples]
        latest_time, latest = samples[-1]
        age_minutes = max(0.0, (current_time - latest_time).total_seconds() / 60)
        future_minutes = (latest_time - current_time).total_seconds() / 60
        telemetry_state = "future_timestamp" if future_minutes > 5 else (
            "stale" if age_minutes > stale_after_minutes else "fresh"
        )
        quality_flags: list[dict[str, str]] = []
        if telemetry_state == "future_timestamp":
            quality_flags.append({"code": "future_timestamp", "severity": "warning", "message": "Latest reading is more than five minutes in the future."})
        elif telemetry_state == "stale":
            quality_flags.append({"code": "stale_telemetry", "severity": "warning", "message": f"No new reading within {stale_after_minutes} minutes."})

        metric_results: dict[str, Any] = {}
        asset_has_anomaly = False
        for metric in ANALYZED_METRICS:
            values = [float(row[metric]) for row in rows if row.get(metric) is not None]
            if not values:
                continue
            score, flagged, anomaly_state = _anomaly(values)
            if flagged:
                asset_has_anomaly = True
            metric_results[metric] = {
                "value": round(values[-1], 4),
                "ewma": _ewma(values[-24:]),
                "threshold": thresholds.get(metric),
                "threshold_utilization_pct": round(values[-1] / thresholds[metric] * 100, 1) if metric in thresholds and thresholds[metric] > 0 else None,
                "anomaly_score": score,
                "anomaly": flagged,
                "anomaly_state": anomaly_state,
                "trend": _trend(values[-6:]),
                "sample_count": len(values),
            }

        # Repeated identical values can indicate a frozen instrument or gateway.
        for metric in ANALYZED_METRICS:
            tail = [row.get(metric) for row in rows[-8:]]
            if len(tail) == 8 and all(value is not None for value in tail) and len(set(tail)) == 1:
                quality_flags.append({
                    "code": "flatline_" + metric,
                    "severity": "warning",
                    "message": f"{metric} has not changed across eight consecutive readings.",
                })

        flow = float(latest["flow_nm3_h"])
        mass_loads = {
            metric: round(float(latest[metric]) * flow / 1_000_000, 6)
            for metric in POLLUTANTS
        }
        for metric, load in mass_loads.items():
            fleet_loads[metric] += load

        if telemetry_state == "fresh":
            fresh_assets += 1
        else:
            stale_assets += 1
        if asset_has_anomaly:
            anomalous_assets += 1
        quality_flag_count += len(quality_flags)
        assets.append({
            "facility_id": facility_id,
            "facility_name": latest["facility_name"],
            "stack_id": stack_id,
            "last_observed_at": latest["observed_at"],
            "age_minutes": round(age_minutes, 1),
            "telemetry_state": telemetry_state,
            "sample_count": len(rows),
            "anomaly_detected": asset_has_anomaly,
            "quality_flags": quality_flags,
            "metrics": metric_results,
            "mass_emission_kg_h": mass_loads,
        })

    assets.sort(key=lambda item: (
        not item["anomaly_detected"],
        item["telemetry_state"] == "fresh",
        item["facility_name"],
        item["stack_id"],
    ))
    total_assets = len(assets)
    return {
        "generated_at": current_time.isoformat(timespec="seconds"),
        "methodology": {
            "anomaly": "Modified Z-score using preceding 8–24 observations; absolute score >= 3.5 is flagged.",
            "smoothing": "Exponentially weighted moving average with alpha 0.30.",
            "trend": "Descriptive least-squares slope over up to six readings; not a forecast.",
            "freshness": f"Stale after {stale_after_minutes} minutes.",
            "mass_rate": "concentration (mg/Nm3) × normalized flow (Nm3/h) ÷ 1,000,000.",
        },
        "summary": {
            "assets_analyzed": total_assets,
            "fresh_assets": fresh_assets,
            "stale_or_future_assets": stale_assets,
            "anomalous_assets": anomalous_assets,
            "quality_flags": quality_flag_count + invalid_timestamps,
            "invalid_timestamps": invalid_timestamps,
            "freshness_pct": round(fresh_assets / total_assets * 100, 1) if total_assets else None,
            "mass_emission_kg_h": {metric: round(value, 6) for metric, value in fleet_loads.items()},
        },
        "assets": assets,
    }
