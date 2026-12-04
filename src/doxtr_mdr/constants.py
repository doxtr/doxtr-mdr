"""Single source of truth constants for doxtr-mdr."""

from __future__ import annotations

from doxtr_mdr.enums import DecisionImpact, DecisionStatus

DEFAULT_STATUS: str = DecisionStatus.ACCEPTED.value
DEFAULT_IMPACT: str = DecisionImpact.MEDIUM.value
DEFAULT_ID_PREFIX: str = "MDR"
DEFAULT_JSON_FILE: str = ".mdr/decisions.json"

DEFAULT_STATUSES: tuple[str, ...] = tuple(s.value for s in DecisionStatus)
DEFAULT_IMPACTS: tuple[str, ...] = tuple(i.value for i in DecisionImpact)

DEFAULT_COLUMNS: tuple[str, ...] = (
    "id",
    "title",
    "status",
    "impact",
    "scope",
    "decided_on",
    "tags",
)

STATUS_ORDER: dict[str, int] = {
    "accepted": 4,
    "proposed": 3,
    "superseded": 2,
    "deprecated": 1,
    "rejected": 0,
}

IMPACT_ORDER: dict[str, int] = {
    "critical": 3,
    "high": 2,
    "medium": 1,
    "low": 0,
}

# Hex colors shared across standalone CSS/LaTeX/HTML exports
STATUS_COLORS: dict[str, str] = {
    "accepted": "#157347",
    "proposed": "#0a58ca",
    "superseded": "#b45309",
    "deprecated": "#59636e",
    "rejected": "#c82333",
}

IMPACT_COLORS: dict[str, str] = {
    "low": "#59636e",
    "medium": "#0a58ca",
    "high": "#b45309",
    "critical": "#c82333",
}

STATUS_ICONS: dict[str, str] = {
    "accepted": "✓",
    "proposed": "?",
    "superseded": "↻",
    "deprecated": "⊘",
    "rejected": "✗",
}

IMPACT_ICONS: dict[str, str] = {
    "low": "▽",
    "medium": "◇",
    "high": "△",
    "critical": "▲",
}

VALID_SORT_FIELDS: tuple[str, ...] = (
    "decided_on",
    "id",
    "title",
    "status",
    "impact",
    "scope",
    "revisit_on",
    "created",
    "updated",
)
