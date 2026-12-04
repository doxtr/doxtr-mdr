"""JSON exporter for doxtr-mdr."""

from __future__ import annotations

import json
from collections.abc import Iterable
from datetime import datetime
from typing import Any

from doxtr_mdr.fields import DecisionData


def export_json(decisions: Iterable[DecisionData], *, pretty: bool = True) -> str:
    """Export decisions as structured JSON."""
    items = list(decisions)
    payload: dict[str, Any] = {
        "version": 1,
        "exported_at": datetime.now().isoformat(timespec="seconds"),
        "count": len(items),
        "decisions": [dec.to_dict(include_id=True) for dec in items],
    }
    if pretty:
        return json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    return json.dumps(payload, separators=(",", ":"), ensure_ascii=False) + "\n"
