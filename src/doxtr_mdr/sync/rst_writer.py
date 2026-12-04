"""Surgical RST directive generator and updater for bidirectional sync."""

from __future__ import annotations

import os
import re
import tempfile
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from doxtr_mdr.constants import DEFAULT_IMPACT, DEFAULT_STATUS
from doxtr_mdr.exceptions import MdrRstWriteError
from doxtr_mdr.fields import DecisionData

_DIRECTIVE_START_RE = re.compile(r"^([ \t]*)\.\.\s+mdr::(?:\s+(.*))?$")
_OPTION_LINE_RE = re.compile(r"^([ \t]+):([a-zA-Z0-9_-]+):\s*(.*)$")

# Ordered option list written when updating/generating directives
_ORDERED_OPTIONS: tuple[tuple[str, str, str], ...] = (
    ("id", "id", "str"),
    ("status", "status", "str"),
    ("impact", "impact", "str"),
    ("decided_on", "decided-on", "str"),
    ("scope", "scope", "str"),
    ("deciders", "deciders", "list"),
    ("tags", "tags", "list"),
    ("rationale", "rationale", "str"),
    ("context", "context", "str"),
    ("alternatives", "alternatives", "alternatives"),
    ("consequences", "consequences", "str"),
    ("supersedes", "supersedes", "list"),
    ("superseded_by", "superseded-by", "list"),
    ("related", "related", "list"),
    ("revisit_on", "revisit-on", "str"),
    ("created", "created", "str"),
    ("updated", "updated", "str"),
)


def _format_option_value(val: Any, kind: str) -> str | None:
    if val is None:
        return None
    if kind == "alternatives":
        items = [str(x).strip() for x in val if str(x).strip()] if isinstance(val, list) else []
        return "; ".join(items) if items else None
    if kind == "list":
        items = [str(x).strip() for x in val if str(x).strip()] if isinstance(val, list) else []
        return ", ".join(items) if items else None
    text = str(val).strip()
    return text if text else None


def generate_directive_text(
    decision: DecisionData | Mapping[str, Any],
    *,
    decision_id: str | None = None,
    indent: str = "",
    option_indent: str = "   ",
) -> str:
    """Format a decision as an RST ``.. mdr::`` directive block."""
    data = (
        decision.to_dict(include_id=True) if isinstance(decision, DecisionData) else dict(decision)
    )
    if decision_id:
        data["id"] = decision_id
    title = str(data.get("title") or "").strip()

    lines: list[str] = [f"{indent}.. mdr:: {title}".rstrip()]
    inner = indent + option_indent

    for attr, rst_opt, kind in _ORDERED_OPTIONS:
        formatted = _format_option_value(data.get(attr), kind)
        if formatted is None:
            continue
        # Omit default status/impact only if user omitted? Keep explicit for clarity when present.
        if attr == "status" and not formatted:
            formatted = DEFAULT_STATUS
        if attr == "impact" and not formatted:
            formatted = DEFAULT_IMPACT
        lines.append(f"{inner}:{rst_opt}: {formatted}")

    body = str(data.get("body") or "").strip()
    if body:
        lines.append("")
        for body_line in body.splitlines():
            lines.append(f"{inner}{body_line}" if body_line.strip() else "")

    return "\n".join(lines) + "\n"


def _find_directive_span(
    lines: list[str],
    *,
    decision_id: str,
    target_line: int | None = None,
) -> tuple[int, int, str, str] | None:
    """Locate a ``.. mdr::`` directive block by ``:id:`` or 1-based line number.

    Returns:
        ``(start_idx, end_idx_exclusive, base_indent, option_indent)`` or ``None``.
    """
    candidates: list[tuple[int, int, str, str, str | None]] = []
    i = 0
    total = len(lines)

    while i < total:
        match = _DIRECTIVE_START_RE.match(lines[i])
        if not match:
            i += 1
            continue

        base_indent = match.group(1)
        base_len = len(base_indent)
        opt_indent = "   "
        found_id: str | None = None
        j = i + 1

        while j < total:
            line = lines[j]
            stripped = line.strip()
            if not stripped:
                j += 1
                continue
            lead_len = len(line) - len(line.lstrip(" \t"))
            if lead_len <= base_len:
                break
            opt_match = _OPTION_LINE_RE.match(line)
            if opt_match and found_id is None and opt_match.group(2) == "id":
                found_id = opt_match.group(3).strip()
            if opt_match and opt_indent == "   ":
                rel = opt_match.group(1)[base_len:]
                if rel:
                    opt_indent = rel
            j += 1

        # Trim trailing blank lines out of the directive span so spacing around the
        # directive in the file stays intact.
        end_idx = j
        while end_idx > i + 1 and not lines[end_idx - 1].strip():
            end_idx -= 1

        candidates.append((i, end_idx, base_indent, opt_indent, found_id))
        i = j

    for start_idx, end_idx, base_indent, opt_indent, found_id in candidates:
        if found_id == decision_id:
            return start_idx, end_idx, base_indent, opt_indent

    if target_line is not None:
        target_idx = target_line - 1
        for start_idx, end_idx, base_indent, opt_indent, _ in candidates:
            if start_idx == target_idx:
                return start_idx, end_idx, base_indent, opt_indent

    return None


def _atomic_write_text(path: Path, text: str) -> None:
    fd, tmp_name = tempfile.mkstemp(
        dir=str(path.parent),
        prefix=f".{path.name}.",
        suffix=".tmp",
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, path)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def insert_id_into_directive_at_line(
    rst_path: Path,
    lineno: int,
    decision_id: str,
) -> bool:
    """Insert ``:id: <decision_id>`` into an RST directive located at 1-based ``lineno``."""
    if not rst_path.exists():
        raise MdrRstWriteError(f"RST file not found: {rst_path}")
    text = rst_path.read_text(encoding="utf-8")
    lines = text.splitlines(keepends=True)
    idx = lineno - 1
    if idx < 0 or idx >= len(lines):
        return False

    match = _DIRECTIVE_START_RE.match(lines[idx].rstrip("\r\n"))
    if not match:
        return False

    base_indent = match.group(1)
    option_indent = base_indent + "   "
    # Detect existing option indent if present on next line
    if idx + 1 < len(lines):
        opt_match = _OPTION_LINE_RE.match(lines[idx + 1].rstrip("\r\n"))
        if opt_match:
            if opt_match.group(2) == "id":
                return False
            option_indent = opt_match.group(1)

    eol = "\r\n" if lines[idx].endswith("\r\n") else "\n"
    lines.insert(idx + 1, f"{option_indent}:id: {decision_id}{eol}")
    _atomic_write_text(rst_path, "".join(lines))
    return True


def update_mdr_directive(
    rst_path: Path,
    decision_id: str,
    merged: Mapping[str, Any],
    *,
    target_line: int | None = None,
) -> bool:
    """Surgically replace an existing ``.. mdr::`` directive in ``rst_path``."""
    if not rst_path.exists():
        raise MdrRstWriteError(f"RST file not found: {rst_path}")

    raw_text = rst_path.read_text(encoding="utf-8")
    lines = raw_text.splitlines()
    span = _find_directive_span(lines, decision_id=decision_id, target_line=target_line)
    if span is None:
        return False

    start_idx, end_idx, base_indent, opt_indent = span
    replacement_block = generate_directive_text(
        merged,
        decision_id=decision_id,
        indent=base_indent,
        option_indent=opt_indent,
    ).rstrip("\n")
    replacement_lines = replacement_block.splitlines()

    new_lines = lines[:start_idx] + replacement_lines + lines[end_idx:]
    trailing_nl = "\n" if raw_text.endswith("\n") or not raw_text else ""
    _atomic_write_text(rst_path, "\n".join(new_lines) + trailing_nl)
    return True
