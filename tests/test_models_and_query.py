"""Tests for core data models, field registry, validation, and query engine."""

from __future__ import annotations

from datetime import date

import pytest

from doxtr_mdr.exceptions import MdrCycleError, MdrValidationError
from doxtr_mdr.fields import (
    DECISION_FIELDS,
    DecisionData,
    assert_no_supersedes_cycle,
    parse_alternatives,
    parse_csv_list,
    resolve_column_name,
    sanitize_html_id,
)
from doxtr_mdr.query import DecisionFilter, filter_decisions, sort_decisions, summarize_decisions


def test_field_registry_and_column_resolution() -> None:
    assert len(DECISION_FIELDS) >= 15
    assert resolve_column_name("decided-on") == "decided_on"
    assert resolve_column_name("decided_on") == "decided_on"
    assert resolve_column_name("body") is None  # not displayable
    assert resolve_column_name("unknown-col") is None


def test_decision_validation_and_normalization() -> None:
    dec = DecisionData(
        id=" MDR-001 ",
        title=" Use SQLite? ",
        status="ACCEPTED",
        impact="HIGH",
        decided_on="2026-03-15T10:20:00",
        tags=[" db ", "db", "cli"],
        alternatives="Postgres; DuckDB",
    )
    assert dec.id == "MDR-001"
    assert dec.status == "accepted"
    assert dec.impact == "high"
    assert dec.decided_on == "2026-03-15"
    assert dec.tags == ["db", "cli"]
    assert dec.alternatives == ["Postgres", "DuckDB"]
    assert dec.validate() == []

    with pytest.raises(MdrValidationError):
        DecisionData(id="MDR-1", title="").validate()

    with pytest.raises(MdrValidationError):
        DecisionData(id="MDR-1", title="Valid", status="bogus").validate()

    with pytest.raises(MdrValidationError):
        DecisionData(id="MDR-1", title="Valid", impact="extreme").validate()

    with pytest.raises(MdrValidationError):
        DecisionData(id="MDR-1", title="Valid", decided_on="2026-02-30").validate()

    with pytest.raises(MdrValidationError):
        DecisionData(id="MDR-1", title="Valid", supersedes=["MDR-1"]).validate()

    with pytest.raises(MdrValidationError):
        DecisionData(id="MDR-1", title="Valid").validate(required_fields=["rationale"])


def test_revisit_due_and_cycle_detection() -> None:
    dec = DecisionData(id="MDR-1", title="Review", status="accepted", revisit_on="2026-03-01")
    assert dec.is_revisit_due(today=date(2026, 3, 1))
    assert not dec.is_revisit_due(today=date(2026, 2, 28))

    sup = DecisionData(id="MDR-2", title="Old", status="superseded", revisit_on="2026-01-01")
    assert not sup.is_revisit_due(today=date(2026, 3, 1))

    decisions = {
        "MDR-1": DecisionData(id="MDR-1", title="One"),
        "MDR-2": DecisionData(id="MDR-2", title="Two", supersedes=["MDR-1"]),
    }
    with pytest.raises(MdrCycleError):
        assert_no_supersedes_cycle(decisions, "MDR-1", "MDR-2")


def test_helpers() -> None:
    assert sanitize_html_id("MDR/001: a") == "mdr-MDR-001-a"
    assert parse_csv_list("a, b, a, ") == ["a", "b"]
    assert parse_alternatives("opt1 | opt2 | opt1") == ["opt1", "opt2"]


def test_filter_and_regex_search(sample_decisions: list[DecisionData]) -> None:
    # Default excludes archived only
    assert len(filter_decisions(sample_decisions)) == 4

    accepted = filter_decisions(sample_decisions, DecisionFilter(statuses=["accepted"]))
    assert [d.id for d in accepted] == ["MDR-001", "MDR-004"]

    no_sup = filter_decisions(sample_decisions, DecisionFilter(exclude_statuses=["superseded"]))
    assert "MDR-003" not in {d.id for d in no_sup}

    high_crit = filter_decisions(sample_decisions, DecisionFilter(impacts=["high", "critical"]))
    assert {d.id for d in high_crit} == {"MDR-001", "MDR-004"}

    by_tag_all = filter_decisions(sample_decisions, DecisionFilter(tags_all=["security", "web"]))
    assert [d.id for d in by_tag_all] == ["MDR-004"]

    due = filter_decisions(
        sample_decisions, DecisionFilter(revisit_due_only=True), today=date(2026, 3, 1)
    )
    assert [d.id for d in due] == ["MDR-002"]

    text_hits = filter_decisions(sample_decisions, DecisionFilter(search="atomic"))
    assert [d.id for d in text_hits] == ["MDR-001"]

    regex_hits = filter_decisions(
        sample_decisions, DecisionFilter(search=r"^Require\s+TLS", regex=True)
    )
    assert [d.id for d in regex_hits] == ["MDR-004"]

    with pytest.raises(MdrValidationError):
        filter_decisions(sample_decisions, DecisionFilter(search="[unclosed", regex=True))


def test_sort_and_summarize(sample_decisions: list[DecisionData]) -> None:
    by_impact_desc = sort_decisions(sample_decisions, "impact", descending=True)
    assert [d.id for d in by_impact_desc] == ["MDR-004", "MDR-001", "MDR-002", "MDR-003"]

    by_date_asc = sort_decisions(sample_decisions, "decided_on", descending=False)
    assert [d.id for d in by_date_asc] == ["MDR-003", "MDR-001", "MDR-002", "MDR-004"]

    summary = summarize_decisions(sample_decisions, group_by="status", today=date(2026, 3, 1))
    assert summary.total == 4
    assert summary.revisit_due_count == 1
    counts = {g.key: g.count for g in summary.groups}
    assert counts == {"accepted": 2, "proposed": 1, "superseded": 1}

    tag_summary = summarize_decisions(sample_decisions, group_by="tags")
    assert any(g.key == "web" and g.count == 2 for g in tag_summary.groups)
