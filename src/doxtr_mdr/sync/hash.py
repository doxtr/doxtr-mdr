"""Content hashing helpers for 3-way RST <-> JSON decision sync."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from typing import Any

from doxtr_mdr.fields import MERGE_FIELDS


def canonical_sync_payload(fields: Mapping[str, Any]) -> dict[str, Any]:
    """Extract canonical mergeable field values for hashing and snapshot comparison."""
    payload: dict[str, Any] = {}
    for fdef in MERGE_FIELDS:
        val = fields.get(fdef.json_key)
        if fdef.field_type == "list":
            payload[fdef.json_key] = [
                str(item).strip() for item in (val or []) if str(item).strip()
            ]
        elif val is None:
            payload[fdef.json_key] = "" if fdef.field_type == "str" else None
        else:
            payload[fdef.json_key] = str(val).strip()
    return payload


def compute_decision_hash(fields: Mapping[str, Any]) -> str:
    """Compute deterministic SHA-256 hex digest for a decision's mergeable fields."""
    canonical = canonical_sync_payload(fields)
    encoded = json.dumps(canonical, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()
