"""Storage and bidirectional RST <-> JSON sync package for doxtr-mdr."""

from __future__ import annotations

from doxtr_mdr.sync.hash import canonical_sync_payload, compute_decision_hash
from doxtr_mdr.sync.json_store import SCHEMA_VERSION, JsonStore
from doxtr_mdr.sync.merge import (
    FieldConflict,
    MergeResult,
    apply_conflict_resolution,
    sync_decision,
)
from doxtr_mdr.sync.rst_writer import (
    generate_directive_text,
    insert_id_into_directive_at_line,
    update_mdr_directive,
)
from doxtr_mdr.sync.sync_engine import perform_bidirectional_sync, write_rst_updates

__all__ = [
    "SCHEMA_VERSION",
    "JsonStore",
    "canonical_sync_payload",
    "compute_decision_hash",
    "FieldConflict",
    "MergeResult",
    "apply_conflict_resolution",
    "sync_decision",
    "generate_directive_text",
    "insert_id_into_directive_at_line",
    "update_mdr_directive",
    "perform_bidirectional_sync",
    "write_rst_updates",
]
