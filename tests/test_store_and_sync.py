"""Tests for JSON store persistence, ID generation, supersession, and 3-way RST sync."""

from __future__ import annotations

from pathlib import Path

import pytest

from doxtr_mdr.enums import ConflictAction, IdFormat
from doxtr_mdr.exceptions import MdrCycleError, MdrNotFoundError, MdrValidationError
from doxtr_mdr.fields import DecisionData
from doxtr_mdr.sync import (
    JsonStore,
    apply_conflict_resolution,
    compute_decision_hash,
    generate_directive_text,
    insert_id_into_directive_at_line,
    sync_decision,
    update_mdr_directive,
)


def test_json_store_crud_and_ids(tmp_path: Path) -> None:
    store = JsonStore(tmp_path / ".mdr" / "decisions.json")
    store.ensure_initialized()
    assert store.exists()

    d1 = store.add(DecisionData(id="", title="First decision"))
    assert d1.id == "MDR-001"

    d2 = store.add(
        DecisionData(id="", title="Hashed decision"),
        id_format=IdFormat.HASH.value,
        prefix="DEC",
    )
    assert d2.id.startswith("DEC-")
    assert len(d2.id) == 10

    updated = store.update("MDR-001", {"impact": "critical", "rationale": "Big impact"})
    assert updated.impact == "critical"
    assert store.get("MDR-001").rationale == "Big impact"

    store.archive("MDR-001", archived=True)
    assert store.get("MDR-001").archived is True
    assert len(store.list_all(include_archived=False)) == 1

    store.archive("MDR-001", archived=False)
    assert len(store.list_all(include_archived=False)) == 2

    store.delete(d2.id)
    with pytest.raises(MdrNotFoundError):
        store.get(d2.id)


def test_json_store_supersede_and_cycles(tmp_path: Path) -> None:
    store = JsonStore(tmp_path / "decisions.json")
    d1 = store.add(DecisionData(id="", title="Original approach"))
    old, new = store.supersede(d1.id, "Better approach")
    assert old.status == "superseded"
    assert new.id in old.superseded_by
    assert old.id in new.supersedes

    # Linking existing IDs that would cycle must fail
    with pytest.raises(MdrCycleError):
        store.supersede(new.id, old.id)

    with pytest.raises(MdrValidationError):
        store.add(DecisionData(id=old.id, title="Duplicate"))


def test_three_way_merge_and_conflict_resolution() -> None:
    base = DecisionData(
        id="MDR-1",
        title="Original",
        status="proposed",
        impact="medium",
        rationale="Initial reason",
    ).to_sync_dict()
    json_rec = dict(base)
    json_rec["_sync"] = {"snapshot": dict(base), "rst_hash": compute_decision_hash(base)}

    # RST changed status only
    rst_only = dict(base, status="accepted")
    res1 = sync_decision("MDR-1", rst_only, json_rec)
    assert res1.update_json is True
    assert res1.write_rst is False
    assert res1.merged is not None and res1.merged["status"] == "accepted"

    # JSON changed rationale only
    json_edited = dict(json_rec, rationale="Edited in Web UI")
    res2 = sync_decision("MDR-1", dict(base), json_edited)
    assert res2.write_rst is True
    assert res2.merged is not None and res2.merged["rationale"] == "Edited in Web UI"

    # Both changed status -> conflict
    rst_conflict = dict(base, status="rejected")
    json_conflict = dict(json_rec, status="accepted")
    res3 = sync_decision("MDR-1", rst_conflict, json_conflict)
    assert res3.has_conflicts
    resolved_json, write_rst, _ = apply_conflict_resolution(
        res3.merged or {},
        rst_conflict,
        json_conflict,
        res3.conflicts,
        ConflictAction.PREFER_JSON,
    )
    assert resolved_json["status"] == "accepted"
    assert write_rst is True


def test_rst_writer_surgical_updates(tmp_path: Path) -> None:
    rst_file = tmp_path / "decisions.rst"
    rst_file.write_text(
        "Decisions\n"
        "=========\n\n"
        ".. mdr:: Choose store format\n"
        "   :status: proposed\n"
        "   :impact: high\n\n"
        "   Initial body note.\n\n"
        "Trailing paragraph.\n",
        encoding="utf-8",
    )

    assert insert_id_into_directive_at_line(rst_file, 4, "MDR-001") is True
    content_after_id = rst_file.read_text(encoding="utf-8")
    assert ":id: MDR-001" in content_after_id

    merged = DecisionData(
        id="MDR-001",
        title="Choose JSON store format",
        status="accepted",
        impact="high",
        rationale="Simple and fast",
        body="Updated body note.",
    )
    assert update_mdr_directive(rst_file, "MDR-001", merged.to_dict(include_id=True)) is True
    updated_text = rst_file.read_text(encoding="utf-8")
    assert ".. mdr:: Choose JSON store format" in updated_text
    assert ":status: accepted" in updated_text
    assert ":rationale: Simple and fast" in updated_text
    assert "Trailing paragraph." in updated_text

    generated = generate_directive_text(merged)
    assert ".. mdr:: Choose JSON store format" in generated
