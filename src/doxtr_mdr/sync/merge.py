"""3-way field-level merge for bidirectional RST <-> JSON decision sync."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from doxtr_mdr.enums import ConflictAction
from doxtr_mdr.fields import MERGE_FIELDS
from doxtr_mdr.sync.hash import canonical_sync_payload


@dataclass
class FieldConflict:
    """Represents a conflicting field edit between RST and JSON."""

    decision_id: str
    field: str
    snapshot_val: Any
    rst_val: Any
    json_val: Any
    rst_file: str | None = None
    rst_line: int | None = None

    def to_dict(self) -> dict[str, Any]:
        """Serialize conflict details for logging or storage."""
        return {
            "decision_id": self.decision_id,
            "field": self.field,
            "snapshot": self.snapshot_val,
            "rst": self.rst_val,
            "json": self.json_val,
            "rst_file": self.rst_file,
            "rst_line": self.rst_line,
        }


@dataclass
class MergeResult:
    """Outcome of a 3-way merge for a single decision."""

    merged: dict[str, Any] | None = None
    conflicts: list[FieldConflict] = field(default_factory=list)
    write_rst: bool = False
    update_json: bool = False
    update_snapshot: bool = False
    create_in_json: bool = False

    @property
    def has_conflicts(self) -> bool:
        """Return True when one or more fields conflict."""
        return len(self.conflicts) > 0


def sync_decision(
    decision_id: str,
    rst_current: Mapping[str, Any] | None,
    json_decision: Mapping[str, Any] | None,
    *,
    rst_file: str | None = None,
    rst_line: int | None = None,
) -> MergeResult:
    """Perform 3-way field-level merge between RST directive and JSON store record."""
    if json_decision is None:
        if rst_current is None:
            return MergeResult()
        return MergeResult(
            merged=dict(rst_current),
            create_in_json=True,
            update_snapshot=True,
        )

    if rst_current is None:
        # JSON-only decision (authored via CLI/TUI/Web or archived) stays in JSON.
        return MergeResult(merged=dict(json_decision))

    sync_meta = json_decision.get("_sync")
    snapshot_raw = sync_meta.get("snapshot") if isinstance(sync_meta, Mapping) else None
    has_snapshot = isinstance(snapshot_raw, Mapping)

    rst_norm = canonical_sync_payload(rst_current)
    json_norm = canonical_sync_payload(json_decision)
    snap_norm = (
        canonical_sync_payload(snapshot_raw) if isinstance(snapshot_raw, Mapping) else rst_norm
    )

    merged = dict(json_decision)
    conflicts: list[FieldConflict] = []
    write_rst = False
    update_json = not has_snapshot

    for fdef in MERGE_FIELDS:
        key = fdef.json_key
        s_val = snap_norm.get(key)
        r_val = rst_norm.get(key)
        j_val = json_norm.get(key)

        if r_val == j_val:
            merged[key] = rst_current.get(key, r_val)
            continue

        if not has_snapshot:
            # First-time sync without prior snapshot: prefer RST directive if both differ,
            # or flag conflict if json was explicitly edited? Without snapshot, RST is initial source
            # if json matches defaults; otherwise raise conflict for explicit handling.
            conflicts.append(
                FieldConflict(
                    decision_id=decision_id,
                    field=key,
                    snapshot_val=None,
                    rst_val=r_val,
                    json_val=j_val,
                    rst_file=rst_file,
                    rst_line=rst_line,
                )
            )
            continue

        rst_changed = r_val != s_val
        json_changed = j_val != s_val

        if rst_changed and not json_changed:
            merged[key] = rst_current.get(key, r_val)
            update_json = True
        elif json_changed and not rst_changed:
            merged[key] = json_decision.get(key, j_val)
            write_rst = True
        elif rst_changed and json_changed:
            conflicts.append(
                FieldConflict(
                    decision_id=decision_id,
                    field=key,
                    snapshot_val=s_val,
                    rst_val=r_val,
                    json_val=j_val,
                    rst_file=rst_file,
                    rst_line=rst_line,
                )
            )

    return MergeResult(
        merged=merged,
        conflicts=conflicts,
        write_rst=write_rst,
        update_json=update_json,
        update_snapshot=bool(update_json or write_rst or not has_snapshot),
    )


def apply_conflict_resolution(
    base_merged: dict[str, Any],
    rst_current: Mapping[str, Any],
    json_decision: Mapping[str, Any],
    conflicts: list[FieldConflict],
    action: ConflictAction,
) -> tuple[dict[str, Any], bool, bool]:
    """Resolve field conflicts according to ``ConflictAction``.

    Returns:
        ``(resolved_dict, write_rst, update_json)``.
    """
    resolved = dict(base_merged)
    write_rst = False
    update_json = False

    for conflict in conflicts:
        key = conflict.field
        if action in (ConflictAction.PREFER_RST, ConflictAction.WARN):
            resolved[key] = rst_current.get(key, conflict.rst_val)
            update_json = True
        elif action == ConflictAction.PREFER_JSON:
            resolved[key] = json_decision.get(key, conflict.json_val)
            write_rst = True

    return resolved, write_rst, update_json
