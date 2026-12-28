"""Canonical hashing primitives for ingestion audit events."""
from __future__ import annotations
import hashlib
import json
from typing import Any, Mapping, Sequence

GENESIS_HASH = "GENESIS"

def canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)

def payload_digest(readings: Sequence[Mapping[str, Any]]) -> str:
    encoded = canonical_json(list(readings)).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()

def event_hash(event: Mapping[str, Any]) -> str:
    fields = {
        "id": int(event["id"]),
        "occurred_at": str(event["occurred_at"]),
        "event_type": str(event["event_type"]),
        "record_count": int(event["record_count"]),
        "payload_sha256": str(event["payload_sha256"]),
        "previous_hash": str(event["previous_hash"]),
    }
    return hashlib.sha256(canonical_json(fields).encode("utf-8")).hexdigest()
