"""Unified search, filtering, sorting, and summary engine for doxtr-mdr."""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from doxtr_mdr.constants import IMPACT_ORDER, STATUS_ORDER
from doxtr_mdr.exceptions import MdrValidationError
from doxtr_mdr.fields import DecisionData, parse_csv_list, parse_date_safe


@dataclass
class DecisionFilter:
    """Filter criteria shared across CLI, TUI, Web UI, exporters, and Sphinx directives."""

    statuses: list[str] = field(default_factory=list)
    exclude_statuses: list[str] = field(default_factory=list)
    impacts: list[str] = field(default_factory=list)
    scopes: list[str] = field(default_factory=list)
    deciders: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    tags_all: list[str] = field(default_factory=list)
    decided_after: date | None = None
    decided_before: date | None = None
    revisit_after: date | None = None
    revisit_before: date | None = None
    revisit_due_only: bool = False
    supersedes: str | None = None
    related: str | None = None
    include_archived: bool = False
    only_archived: bool = False
    search: str | None = None
    regex: bool = False
    search_fields: list[str] | None = None


def _matches_search(
    decision: DecisionData,
    query: str,
    *,
    use_regex: bool,
    compiled_re: re.Pattern[str] | None,
    search_fields: list[str] | None,
) -> bool:
    """Return True if ``decision`` matches the text or regex search query."""
    default_fields = [
        "id",
        "title",
        "rationale",
        "context",
        "alternatives",
        "consequences",
        "body",
        "tags",
        "scope",
        "deciders",
        "status",
        "impact",
    ]
    fields_to_check = search_fields or default_fields
    chunks: list[str] = []
    for fname in fields_to_check:
        key = fname.strip().lower().replace("-", "_")
        val = getattr(decision, key, None)
        if val is None:
            continue
        if isinstance(val, list):
            chunks.extend(str(item) for item in val)
        else:
            chunks.append(str(val))
    haystack = "\n".join(chunks)
    if use_regex and compiled_re is not None:
        return compiled_re.search(haystack) is not None
    return query.lower() in haystack.lower()


def filter_decisions(
    decisions: Iterable[DecisionData],
    flt: DecisionFilter | None = None,
    *,
    today: date | None = None,
) -> list[DecisionData]:
    """Filter decisions according to ``DecisionFilter``."""
    items = list(decisions)
    if flt is None:
        return [d for d in items if not d.archived]

    compiled_re: re.Pattern[str] | None = None
    if flt.search and flt.regex:
        try:
            compiled_re = re.compile(flt.search, re.IGNORECASE | re.MULTILINE)
        except re.error as exc:
            raise MdrValidationError(f"Invalid search regular expression: {exc}") from exc

    status_set = {s.strip().lower() for s in flt.statuses if s.strip()}
    exclude_set = {s.strip().lower() for s in flt.exclude_statuses if s.strip()}
    impact_set = {i.strip().lower() for i in flt.impacts if i.strip()}
    scope_set = {s.strip().lower() for s in flt.scopes if s.strip()}
    decider_set = {d.strip().lower() for d in flt.deciders if d.strip()}
    tags_any = {t.strip().lower() for t in flt.tags if t.strip()}
    tags_all = {t.strip().lower() for t in flt.tags_all if t.strip()}

    ref_today = today or date.today()
    results: list[DecisionData] = []

    for decision in items:
        if flt.only_archived:
            if not decision.archived:
                continue
        elif not flt.include_archived and decision.archived:
            continue

        d_status = decision.status.lower()
        if status_set and d_status not in status_set:
            continue
        if exclude_set and d_status in exclude_set:
            continue

        if impact_set and decision.impact.lower() not in impact_set:
            continue

        if scope_set:
            d_scope = (decision.scope or "").lower()
            if d_scope not in scope_set:
                continue

        if decider_set:
            d_deciders = {x.lower() for x in decision.deciders}
            if not (d_deciders & decider_set):
                continue

        d_tags = {t.lower() for t in decision.tags}
        if tags_any and not (d_tags & tags_any):
            continue
        if tags_all and not tags_all.issubset(d_tags):
            continue

        dec_date = parse_date_safe(decision.decided_on)
        if flt.decided_after is not None:
            if dec_date is None or dec_date < flt.decided_after:
                continue
        if flt.decided_before is not None:
            if dec_date is None or dec_date > flt.decided_before:
                continue

        rev_date = parse_date_safe(decision.revisit_on)
        if flt.revisit_after is not None:
            if rev_date is None or rev_date < flt.revisit_after:
                continue
        if flt.revisit_before is not None:
            if rev_date is None or rev_date > flt.revisit_before:
                continue
        if flt.revisit_due_only and not decision.is_revisit_due(ref_today):
            continue

        if flt.supersedes and flt.supersedes not in decision.supersedes:
            continue
        if flt.related and flt.related not in decision.related:
            continue

        if flt.search and not _matches_search(
            decision,
            flt.search,
            use_regex=flt.regex,
            compiled_re=compiled_re,
            search_fields=flt.search_fields,
        ):
            continue

        results.append(decision)

    return results


def _natural_id_key(value: str) -> tuple[Any, ...]:
    """Produce a natural sort key splitting numeric chunks (e.g. MDR-2 < MDR-10)."""
    parts = re.split(r"(\d+)", value.lower())
    return tuple((0, int(p)) if p.isdigit() else (1, p) for p in parts)


def _sort_value(decision: DecisionData, field_name: str, descending: bool) -> Any:
    """Compute a comparable tuple key for one field so missing values sort consistently last."""
    key = field_name.strip().lower().replace("-", "_")
    if key == "status":
        rank = STATUS_ORDER.get(decision.status.lower(), -1)
        return (0, rank)
    if key == "impact":
        rank = IMPACT_ORDER.get(decision.impact.lower(), -1)
        return (0, rank)
    if key == "id":
        return (0, _natural_id_key(decision.id))
    if key in {"decided_on", "revisit_on", "created", "updated"}:
        val = getattr(decision, key, None)
        if not val:
            # Missing dates always sink to the end regardless of direction
            return (1 if not descending else -1, "")
        return (0, str(val))
    raw = getattr(decision, key, None)
    if raw is None or raw == "":
        return (1 if not descending else -1, "")
    if isinstance(raw, list):
        return (0, ", ".join(str(x).lower() for x in raw))
    return (0, str(raw).lower())


def sort_decisions(
    decisions: Iterable[DecisionData],
    sort_by: str | Iterable[str] | None = None,
    *,
    descending: bool = True,
) -> list[DecisionData]:
    """Sort decisions by one or more fields with stable ID tie-breaking."""
    items = list(decisions)
    if sort_by is None:
        fields = ["decided_on", "id"]
    elif isinstance(sort_by, str):
        fields = parse_csv_list(sort_by) or ["decided_on", "id"]
    else:
        fields = [str(f).strip() for f in sort_by if str(f).strip()] or ["decided_on", "id"]

    # Apply Python's Timsort from least-significant key to most-significant key
    # so per-key direction (e.g. tie-breaker id asc when primary is desc) stays clean.
    ordered = list(items)
    ordered.sort(key=lambda d: _natural_id_key(d.id))
    for fname in reversed(fields):
        ordered.sort(
            key=lambda d, fn=fname: _sort_value(d, fn, descending),  # type: ignore[misc]
            reverse=descending,
        )
    return ordered


@dataclass
class SummaryGroup:
    """Single bucket in a decision summary."""

    key: str
    count: int
    percentage: float


@dataclass
class SummaryResult:
    """Aggregated summary counts over a set of decisions."""

    group_by: str
    total: int
    revisit_due_count: int
    groups: list[SummaryGroup]


def summarize_decisions(
    decisions: Iterable[DecisionData],
    *,
    group_by: str = "status",
    today: date | None = None,
) -> SummaryResult:
    """Summarize decisions grouped by ``status``, ``impact``, ``scope``, ``deciders``, or ``tags``."""
    items = list(decisions)
    key_name = group_by.strip().lower().replace("-", "_")
    counts: dict[str, int] = {}
    revisit_due = 0
    ref_today = today or date.today()

    for decision in items:
        if decision.is_revisit_due(ref_today):
            revisit_due += 1

        if key_name in {"tags", "deciders"}:
            vals = getattr(decision, key_name, []) or ["(none)"]
            for v in vals:
                label = str(v)
                counts[label] = counts.get(label, 0) + 1
        else:
            raw = getattr(decision, key_name, None)
            label = str(raw) if raw else "(none)"
            counts[label] = counts.get(label, 0) + 1

    total = len(items)
    denom = sum(counts.values()) if key_name in {"tags", "deciders"} else total

    def _bucket_sort_key(item: tuple[str, int]) -> tuple[int, int, str]:
        k, cnt = item
        if key_name == "status":
            return (0, -STATUS_ORDER.get(k.lower(), -1), k)
        if key_name == "impact":
            return (0, -IMPACT_ORDER.get(k.lower(), -1), k)
        return (0, -cnt, k.lower())

    groups = [
        SummaryGroup(
            key=k,
            count=cnt,
            percentage=round((cnt / denom) * 100.0, 1) if denom > 0 else 0.0,
        )
        for k, cnt in sorted(counts.items(), key=_bucket_sort_key)
    ]

    return SummaryResult(
        group_by=key_name,
        total=total,
        revisit_due_count=revisit_due,
        groups=groups,
    )
