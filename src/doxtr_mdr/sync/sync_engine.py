"""Bidirectional RST <-> JSON sync orchestration for Sphinx builds."""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

from sphinx.util import logging

from doxtr_mdr.enums import ConflictAction
from doxtr_mdr.exceptions import MdrSyncConflictError
from doxtr_mdr.fields import DecisionData
from doxtr_mdr.sync.hash import compute_decision_hash
from doxtr_mdr.sync.json_store import JsonStore
from doxtr_mdr.sync.merge import apply_conflict_resolution, sync_decision
from doxtr_mdr.sync.rst_writer import update_mdr_directive

if TYPE_CHECKING:
    from sphinx.application import Sphinx
    from sphinx.environment import BuildEnvironment

logger = logging.getLogger("doxtr_mdr")


def _resolve_json_path(app: Sphinx) -> Path:
    from doxtr_mdr.config import get_config

    raw = str(get_config(app, "json_file") or ".mdr/decisions.json")
    path = Path(raw)
    if path.is_absolute():
        return path
    return Path(app.srcdir) / path


def perform_bidirectional_sync(app: Sphinx, env: BuildEnvironment) -> None:
    """Sync RST-defined ``.. mdr::`` directives with ``.mdr/decisions.json``."""
    from doxtr_mdr.collectors import get_mdr_env
    from doxtr_mdr.config import get_config

    if not get_config(app, "enabled"):
        return

    mdr_env = get_mdr_env(env)
    json_path = _resolve_json_path(app)
    store = JsonStore(json_path)

    if not store.exists():
        if not get_config(app, "auto_create_json"):
            return
        if not get_config(app, "sync_on_build"):
            return

    if not get_config(app, "sync_on_build"):
        # Even when bidirectional sync is disabled, still hydrate JSON-only records if store exists
        if store.exists():
            for did, dec in store.load_all(include_archived=True).items():
                if did not in mdr_env.all_decisions:
                    mdr_env.all_decisions[did] = dec
        return

    raw_store = store._read_raw() if store.exists() else {"version": 1, "decisions": {}}
    raw_decisions = raw_store.get("decisions")
    stored_raw: dict[str, dict[str, Any]] = (
        {str(k): dict(v) for k, v in raw_decisions.items() if isinstance(v, dict)}
        if isinstance(raw_decisions, dict)
        else {}
    )

    action_raw = str(get_config(app, "conflict_action") or ConflictAction.WARN.value).lower()
    try:
        conflict_action = ConflictAction(action_raw)
    except ValueError:
        conflict_action = ConflictAction.WARN

    now_iso = datetime.now().isoformat(timespec="seconds")
    today_iso = date.today().isoformat()
    pending_rst_updates: list[tuple[Path, str, dict[str, Any], int | None]] = []
    recorded_conflicts: list[dict[str, Any]] = []
    store_dirty = False

    rst_decisions = dict(mdr_env.all_decisions)

    # 1. Sync every RST decision against JSON store
    for did, rst_dec in rst_decisions.items():
        if not rst_dec.decided_on:
            rst_dec.decided_on = today_iso
        rst_dict = rst_dec.to_dict(include_id=True)
        json_raw = stored_raw.get(did)
        rst_file = f"{rst_dec.docname}.rst" if rst_dec.docname else None

        result = sync_decision(
            did,
            rst_dict,
            json_raw,
            rst_file=rst_file,
            rst_line=rst_dec.lineno,
        )

        if result.has_conflicts:
            if conflict_action == ConflictAction.ERROR:
                details = "; ".join(c.field for c in result.conflicts)
                raise MdrSyncConflictError(
                    f"Sync conflict on decision '{did}' for fields: {details}"
                )
            if conflict_action == ConflictAction.WARN:
                for c in result.conflicts:
                    logger.warning(
                        f"Sync conflict on decision {did} field '{c.field}' "
                        f"(RST={c.rst_val!r} vs JSON={c.json_val!r}); keeping RST value.",
                        location=f"{rst_dec.docname}:{rst_dec.lineno}" if rst_dec.docname else did,
                        type="mdr",
                        subtype="sync_conflict",
                    )
                recorded_conflicts.extend(c.to_dict() for c in result.conflicts)

            resolved, c_write_rst, c_update_json = apply_conflict_resolution(
                result.merged or dict(rst_dict),
                rst_dict,
                json_raw or {},
                result.conflicts,
                conflict_action,
            )
            result.merged = resolved
            result.write_rst = result.write_rst or c_write_rst
            result.update_json = result.update_json or c_update_json
            result.update_snapshot = True

        merged = result.merged
        if merged is None:
            continue

        if result.create_in_json or result.update_json or result.update_snapshot:
            store_dirty = True
            merged_obj = DecisionData.from_dict(did, merged)
            merged_obj.created = (json_raw or {}).get("created") or rst_dec.created or now_iso
            merged_obj.updated = (
                now_iso
                if (result.create_in_json or result.update_json)
                else ((json_raw or {}).get("updated") or now_iso)
            )
            snapshot = merged_obj.to_sync_dict()
            merged_obj.sync_meta = {
                "rst_file": rst_file,
                "rst_line": rst_dec.lineno,
                "rst_hash": compute_decision_hash(snapshot),
                "snapshot": snapshot,
            }
            stored_raw[did] = merged_obj.to_dict(include_id=False, include_sync=True)
            # Update in-memory decision so lists/tables rendered later reflect merged values
            merged_obj.docname = rst_dec.docname
            merged_obj.lineno = rst_dec.lineno
            merged_obj.content_nodes = rst_dec.content_nodes
            merged_obj.source = "merged"
            mdr_env.all_decisions[did] = merged_obj

        if result.write_rst and rst_dec.docname:
            rst_path = Path(app.srcdir) / f"{rst_dec.docname}.rst"
            pending_rst_updates.append((rst_path, did, dict(merged), rst_dec.lineno))

    # 2. Hydrate JSON-only decisions (authored via CLI/TUI/Web UI) into Sphinx env
    for did, raw_item in stored_raw.items():
        if did not in mdr_env.all_decisions:
            dec = DecisionData.from_dict(did, raw_item)
            dec.source = "json"
            mdr_env.all_decisions[did] = dec

    mdr_env.pending_rst_updates = pending_rst_updates

    if store_dirty or not store.exists():
        decisions_map = {did: DecisionData.from_dict(did, item) for did, item in stored_raw.items()}
        store.save_all(decisions_map, conflicts=recorded_conflicts or None)


def write_rst_updates(app: Sphinx, exception: Exception | None) -> None:
    """Apply queued surgical RST directive updates after a successful Sphinx build."""
    if exception is not None:
        return
    from doxtr_mdr.collectors import get_mdr_env

    mdr_env = get_mdr_env(app.env)
    updates = getattr(mdr_env, "pending_rst_updates", [])
    if not updates:
        return

    for rst_path, did, merged, target_line in updates:
        try:
            update_mdr_directive(rst_path, did, merged, target_line=target_line)
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                f"Failed to write RST update for decision {did} in {rst_path}: {exc}",
                type="mdr",
                subtype="rst_write",
            )
    mdr_env.pending_rst_updates = []
