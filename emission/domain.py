"""Domain validation and emissions calculations.

All concentration thresholds shipped with the project are demonstration alert
settings. They are not legal emission limits or regulatory advice.
"""
from __future__ import annotations

from datetime import datetime, timezone
import math
from typing import Any


DEFAULT_THRESHOLDS: dict[str, float] = {
    "co2_ppm": 1000.0,
    "nox_mg_nm3": 50.0,
    "so2_mg_nm3": 50.0,
    "pm25_mg_nm3": 30.0,
}

METRICS: dict[str, tuple[str, float, float]] = {
    "co2_ppm": ("CO₂", 0.0, 100_000.0),
    "nox_mg_nm3": ("NOₓ", 0.0, 100_000.0),
    "so2_mg_nm3": ("SO₂", 0.0, 100_000.0),
    "pm25_mg_nm3": ("PM2.5", 0.0, 100_000.0),
    "temperature_c": ("Temperature", -100.0, 250.0),
    "flow_nm3_h": ("Gas flow", 0.001, 1_000_000_000.0),
}


class ValidationError(ValueError):
    """Raised when an incoming measurement is invalid."""


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def parse_timestamp(value: Any) -> str:
    if value is None or not isinstance(value, str) or not value.strip():
        raise ValidationError("observed_at must be an ISO-8601 timestamp.")
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValidationError("observed_at must be a valid ISO-8601 timestamp.") from exc
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc).isoformat(timespec="seconds")


def _bounded_text(value: Any, field: str, maximum: int) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{field} is required.")
    result = value.strip()
    if len(result) > maximum:
        raise ValidationError(f"{field} must be at most {maximum} characters.")
    if any(ord(char) < 32 for char in result):
        raise ValidationError(f"{field} contains an unsupported control character.")
    return result


def _number(value: Any, field: str, minimum: float, maximum: float) -> float:
    if isinstance(value, bool):
        raise ValidationError(f"{field} must be a number.")
    try:
        result = float(value)
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"{field} must be a number.") from exc
    if not math.isfinite(result):
        raise ValidationError(f"{field} must be finite.")
    if not minimum <= result <= maximum:
        raise ValidationError(f"{field} must be between {minimum:g} and {maximum:g}.")
    return result


def normalize_reading(payload: Any, source: str = "api") -> dict[str, Any]:
    """Validate and normalize one sensor reading."""
    if not isinstance(payload, dict):
        raise ValidationError("A reading must be a JSON object.")
    reading: dict[str, Any] = {
        "facility_id": _bounded_text(payload.get("facility_id"), "facility_id", 64),
        "facility_name": _bounded_text(payload.get("facility_name"), "facility_name", 120),
        "stack_id": _bounded_text(payload.get("stack_id"), "stack_id", 64),
        "observed_at": parse_timestamp(payload.get("observed_at")),
    }
    for field, (_label, minimum, maximum) in METRICS.items():
        reading[field] = _number(payload.get(field), field, minimum, maximum)
    reading["source"] = _bounded_text(source, "source", 40)
    return reading


def assess_reading(
    reading: dict[str, Any],
    thresholds: dict[str, float] | None = None,
) -> list[dict[str, Any]]:
    """Return operational alerts for metrics at or above configured thresholds."""
    limits = thresholds or DEFAULT_THRESHOLDS
    alerts: list[dict[str, Any]] = []
    for metric, limit in limits.items():
        if metric not in METRICS or isinstance(limit, bool):
            continue
        try:
            safe_limit = float(limit)
            value = float(reading[metric])
        except (KeyError, TypeError, ValueError):
            continue
        if not math.isfinite(safe_limit) or safe_limit <= 0 or not math.isfinite(value):
            continue
        if value >= safe_limit:
            alerts.append({
                "metric": metric,
                "label": METRICS[metric][0],
                "value": value,
                "limit": safe_limit,
                "unit": "ppm" if metric == "co2_ppm" else "mg/Nm³",
                "severity": "critical" if value >= safe_limit * 1.5 else "warning",
                "message": f"{METRICS[metric][0]} is above its configured operating threshold.",
            })
    return alerts


def mass_emission_kg_h(concentration_mg_nm3: float, flow_nm3_h: float) -> float:
    """Convert concentration (mg/Nm³) and normalized flow (Nm³/h) to kg/h."""
    concentration = _number(concentration_mg_nm3, "concentration_mg_nm3", 0, 100_000)
    flow = _number(flow_nm3_h, "flow_nm3_h", 0.001, 1_000_000_000)
    return concentration * flow / 1_000_000
