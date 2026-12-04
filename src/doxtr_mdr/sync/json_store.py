"""Atomic JSON storage and ID generation for doxtr-mdr."""

from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
import uuid
from collections.abc import Mapping
from datetime import date, datetime
from pathlib import Path
from typing import Any

from doxtr_mdr.constants import DEFAULT_ID_PREFIX, DEFAULT_IMPACT, DEFAULT_STATUS
from doxtr_mdr.enums import IdFormat
from doxtr_mdr.exceptions import MdrNotFoundError, MdrValidationError
from doxtr_mdr.fields import DecisionData, assert_no_supersedes_cycle

SCHEMA_VERSION = 1


def _now_iso() -> str:
    """Return local ISO timestamp truncated to seconds."""
    return datetime.now().isoformat(timespec="seconds")


class JsonStore:
    """Persistent atomic JSON store backed by ``.mdr/decisions.json``."""

    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)

    def exists(self) -> bool:
        """Return True if the JSON store file already exists."""
        return self.path.exists()

    def ensure_initialized(self) -> None:
        """Create an empty store file if it does not exist yet."""
        if not self.path.exists():
            self._write_raw({"version": SCHEMA_VERSION, "updated": _now_iso(), "decisions": {}})

    def _read_raw(self) -> dict[str, Any]:
        if not self.path.exists():
            return {"version": SCHEMA_VERSION, "updated": _now_iso(), "decisions": {}}
        text = self.path.read_text(encoding="utf-8")
        if not text.strip():
            return {"version": SCHEMA_VERSION, "updated": _now_iso(), "decisions": {}}
        data = json.loads(text)
        if not isinstance(data, dict):
            raise MdrValidationError(f"Corrupt decision store at {self.path}: root must be object.")
        data.setdefault("version", SCHEMA_VERSION)
        data.setdefault("decisions", {})
        return data

    def _write_raw(self, payload: Mapping[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        serialized = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
        fd, tmp_name = tempfile.mkstemp(
            dir=str(self.path.parent),
            prefix=f".{self.path.name}.",
            suffix=".tmp",
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(serialized)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp_name, self.path)
        except Exception:
            if os.path.exists(tmp_name):
                os.unlink(tmp_name)
            raise

    def load_all(self, *, include_archived: bool = True) -> dict[str, DecisionData]:
        """Load all decisions keyed by ID."""
        raw = self._read_raw()
        decisions_raw = raw.get("decisions", {})
        result: dict[str, DecisionData] = {}
        for decision_id, item in decisions_raw.items():
            if not isinstance(item, Mapping):
                continue
            decision = DecisionData.from_dict(str(decision_id), item)
            if not include_archived and decision.archived:
                continue
            result[decision.id] = decision
        return result

    def list_all(self, *, include_archived: bool = True) -> list[DecisionData]:
        """Return all stored decisions as a list."""
        return list(self.load_all(include_archived=include_archived).values())

    def get(self, decision_id: str) -> DecisionData:
        """Fetch a single decision by ID or raise ``MdrNotFoundError``."""
        decisions = self.load_all(include_archived=True)
        if decision_id not in decisions:
            raise MdrNotFoundError(f"Decision '{decision_id}' not found.")
        return decisions[decision_id]

    def save_all(
        self,
        decisions: Mapping[str, DecisionData],
        *,
        conflicts: list[dict[str, Any]] | None = None,
    ) -> None:
        """Persist the full map of decisions atomically."""
        payload: dict[str, Any] = {
            "version": SCHEMA_VERSION,
            "updated": _now_iso(),
            "decisions": {
                did: dec.to_dict(include_id=False, include_sync=True)
                for did, dec in decisions.items()
            },
        }
        if conflicts:
            payload["_conflicts"] = conflicts
        self._write_raw(payload)

    def generate_id(
        self,
        existing_ids: set[str] | None = None,
        *,
        prefix: str = DEFAULT_ID_PREFIX,
        id_format: str = IdFormat.SEQUENTIAL.value,
        title: str = "",
    ) -> str:
        """Generate a unique decision ID in sequential or hash format."""
        ids = existing_ids if existing_ids is not None else set(self.load_all().keys())
        clean_prefix = (prefix or DEFAULT_ID_PREFIX).strip().rstrip("-")

        if id_format == IdFormat.HASH.value:
            while True:
                seed = f"{title}:{_now_iso()}:{uuid.uuid4().hex}".encode()
                digest = hashlib.sha256(seed).hexdigest()[:6]
                candidate = f"{clean_prefix}-{digest}" if clean_prefix else digest
                if candidate not in ids:
                    return candidate

        pattern = (
            re.compile(rf"^{re.escape(clean_prefix)}-(\d+)$", re.IGNORECASE)
            if clean_prefix
            else re.compile(r"^(\d+)$")
        )
        max_num = 0
        for did in ids:
            match = pattern.match(did)
            if match:
                max_num = max(max_num, int(match.group(1)))

        next_num = max_num + 1
        while True:
            candidate = f"{clean_prefix}-{next_num:03d}" if clean_prefix else f"{next_num:03d}"
            if candidate not in ids:
                return candidate
            next_num += 1

    def add(
        self,
        decision: DecisionData,
        *,
        auto_id: bool = True,
        prefix: str = DEFAULT_ID_PREFIX,
        id_format: str = IdFormat.SEQUENTIAL.value,
        allowed_statuses: tuple[str, ...] | list[str] | None = None,
        allowed_impacts: tuple[str, ...] | list[str] | None = None,
    ) -> DecisionData:
        """Add a new decision to the store, optionally generating an ID."""
        decisions = self.load_all(include_archived=True)
        if not decision.id:
            if not auto_id:
                raise MdrValidationError("Decision ID is required when auto_id is disabled.")
            decision.id = self.generate_id(
                set(decisions.keys()),
                prefix=prefix,
                id_format=id_format,
                title=decision.title,
            )
        elif decision.id in decisions:
            raise MdrValidationError(f"Decision '{decision.id}' already exists.")

        if not decision.decided_on:
            decision.decided_on = date.today().isoformat()
        now = _now_iso()
        if not decision.created:
            decision.created = now
        decision.updated = now

        kwargs: dict[str, Any] = {}
        if allowed_statuses is not None:
            kwargs["allowed_statuses"] = allowed_statuses
        if allowed_impacts is not None:
            kwargs["allowed_impacts"] = allowed_impacts
        decision.normalize()
        decision.validate(**kwargs)

        for old_id in decision.supersedes:
            assert_no_supersedes_cycle(decisions, decision.id, old_id)

        decisions[decision.id] = decision
        # Maintain reciprocal superseded_by link if referenced target exists
        for old_id in decision.supersedes:
            if old_id in decisions:
                old_dec = decisions[old_id]
                if decision.id not in old_dec.superseded_by:
                    old_dec.superseded_by.append(decision.id)
                if old_dec.status != "superseded":
                    old_dec.status = "superseded"
                old_dec.updated = now

        self.save_all(decisions)
        return decision

    def update(
        self,
        decision_id: str,
        updates: Mapping[str, Any],
        *,
        allowed_statuses: tuple[str, ...] | list[str] | None = None,
        allowed_impacts: tuple[str, ...] | list[str] | None = None,
    ) -> DecisionData:
        """Update fields on an existing decision atomically."""
        decisions = self.load_all(include_archived=True)
        if decision_id not in decisions:
            raise MdrNotFoundError(f"Decision '{decision_id}' not found.")

        dec = decisions[decision_id]
        for key, value in updates.items():
            attr = key.strip().replace("-", "_")
            if attr in {"id", "created"}:
                continue
            if hasattr(dec, attr):
                setattr(dec, attr, value)

        dec.updated = _now_iso()
        dec.normalize()

        kwargs: dict[str, Any] = {}
        if allowed_statuses is not None:
            kwargs["allowed_statuses"] = allowed_statuses
        if allowed_impacts is not None:
            kwargs["allowed_impacts"] = allowed_impacts
        dec.validate(**kwargs)

        for old_id in dec.supersedes:
            assert_no_supersedes_cycle(decisions, dec.id, old_id)

        decisions[decision_id] = dec
        self.save_all(decisions)
        return dec

    def delete(self, decision_id: str) -> DecisionData:
        """Permanently delete a decision from the store."""
        decisions = self.load_all(include_archived=True)
        if decision_id not in decisions:
            raise MdrNotFoundError(f"Decision '{decision_id}' not found.")
        removed = decisions.pop(decision_id)
        for other in decisions.values():
            if decision_id in other.supersedes:
                other.supersedes = [x for x in other.supersedes if x != decision_id]
            if decision_id in other.superseded_by:
                other.superseded_by = [x for x in other.superseded_by if x != decision_id]
            if decision_id in other.related:
                other.related = [x for x in other.related if x != decision_id]
        self.save_all(decisions)
        return removed

    def archive(self, decision_id: str, *, archived: bool = True) -> DecisionData:
        """Archive or unarchive a decision."""
        now = _now_iso()
        return self.update(
            decision_id,
            {
                "archived": archived,
                "archived_on": now if archived else None,
            },
        )

    def supersede(
        self,
        old_id: str,
        new_decision_or_id: DecisionData | str,
        *,
        prefix: str = DEFAULT_ID_PREFIX,
        id_format: str = IdFormat.SEQUENTIAL.value,
    ) -> tuple[DecisionData, DecisionData]:
        """Mark ``old_id`` superseded by either an existing ID or a new decision/title.

        Returns:
            Tuple of ``(old_decision, new_decision)``.
        """
        decisions = self.load_all(include_archived=True)
        if old_id not in decisions:
            raise MdrNotFoundError(f"Decision '{old_id}' not found.")

        old_dec = decisions[old_id]
        now = _now_iso()

        if isinstance(new_decision_or_id, str) and new_decision_or_id in decisions:
            new_dec = decisions[new_decision_or_id]
            assert_no_supersedes_cycle(decisions, new_dec.id, old_id)
            if old_id not in new_dec.supersedes:
                new_dec.supersedes.append(old_id)
            new_dec.updated = now
        else:
            if isinstance(new_decision_or_id, DecisionData):
                new_dec = new_decision_or_id
            else:
                new_dec = DecisionData(
                    id="",
                    title=str(new_decision_or_id),
                    status=DEFAULT_STATUS,
                    impact=old_dec.impact or DEFAULT_IMPACT,
                    scope=old_dec.scope,
                    tags=list(old_dec.tags),
                    deciders=list(old_dec.deciders),
                    decided_on=date.today().isoformat(),
                )
            if not new_dec.id:
                new_dec.id = self.generate_id(
                    set(decisions.keys()),
                    prefix=prefix,
                    id_format=id_format,
                    title=new_dec.title,
                )
            elif new_dec.id in decisions:
                raise MdrValidationError(f"Decision '{new_dec.id}' already exists.")
            if not new_dec.decided_on:
                new_dec.decided_on = date.today().isoformat()
            new_dec.created = new_dec.created or now
            new_dec.updated = now
            if old_id not in new_dec.supersedes:
                new_dec.supersedes.append(old_id)
            new_dec.normalize()
            new_dec.validate()
            assert_no_supersedes_cycle(decisions, new_dec.id, old_id)
            decisions[new_dec.id] = new_dec

        old_dec.status = "superseded"
        if new_dec.id not in old_dec.superseded_by:
            old_dec.superseded_by.append(new_dec.id)
        old_dec.updated = now
        decisions[old_id] = old_dec
        decisions[new_dec.id] = new_dec

        self.save_all(decisions)
        return old_dec, new_dec
