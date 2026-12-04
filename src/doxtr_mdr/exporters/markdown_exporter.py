"""Markdown exporter for doxtr-mdr supporting table, cards, and ADR styles."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from pathlib import Path

from doxtr_mdr.constants import DEFAULT_COLUMNS
from doxtr_mdr.fields import BY_NAME, DecisionData, resolve_column_name, sanitize_html_id


def _escape_md_cell(value: str) -> str:
    """Escape pipe characters and collapse newlines for Markdown table cells."""
    return value.replace("\\", "\\\\").replace("|", "\\|").replace("\r\n", " ").replace("\n", " ")


def _format_cell(decision: DecisionData, column: str) -> str:
    val = getattr(decision, column, None)
    if val is None or val == "" or val == []:
        return "—"
    if isinstance(val, list):
        return ", ".join(str(x) for x in val)
    if isinstance(val, bool):
        return "Yes" if val else "No"
    return str(val)


def _render_md_table(
    decisions: Sequence[DecisionData],
    columns: Sequence[str],
) -> str:
    headers = [BY_NAME[c].label if c in BY_NAME else c for c in columns]
    lines: list[str] = [
        "| " + " | ".join(_escape_md_cell(h) for h in headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    for dec in decisions:
        row = [_escape_md_cell(_format_cell(dec, c)) for c in columns]
        lines.append("| " + " | ".join(row) + " |")
    return "\n".join(lines) + "\n"


def _render_md_card(decision: DecisionData) -> str:
    lines: list[str] = [f"### [{decision.id}] {decision.title}", ""]
    meta_pairs = [
        ("Status", f"`{decision.status}`"),
        ("Impact", f"`{decision.impact}`"),
        ("Decided On", decision.decided_on or "—"),
        ("Scope", decision.scope or "—"),
        ("Deciders", ", ".join(decision.deciders) or "—"),
        ("Tags", ", ".join(f"`{t}`" for t in decision.tags) or "—"),
    ]
    if decision.revisit_on:
        meta_pairs.append(("Revisit On", decision.revisit_on))
    if decision.supersedes:
        meta_pairs.append(("Supersedes", ", ".join(decision.supersedes)))
    if decision.superseded_by:
        meta_pairs.append(("Superseded By", ", ".join(decision.superseded_by)))
    if decision.related:
        meta_pairs.append(("Related", ", ".join(decision.related)))

    lines.append("| Field | Value |")
    lines.append("| --- | --- |")
    for k, v in meta_pairs:
        lines.append(f"| {k} | {_escape_md_cell(v)} |")
    lines.append("")

    if decision.context:
        lines.extend(["**Context**", "", decision.context, ""])
    if decision.rationale:
        lines.extend(["**Rationale**", "", decision.rationale, ""])
    if decision.alternatives:
        lines.append("**Alternatives Considered**")
        lines.append("")
        for alt in decision.alternatives:
            lines.append(f"- {alt}")
        lines.append("")
    if decision.consequences:
        lines.extend(["**Consequences**", "", decision.consequences, ""])
    if decision.body:
        lines.extend(["**Notes**", "", decision.body, ""])
    return "\n".join(lines).rstrip() + "\n"


def _render_md_adr(decision: DecisionData) -> str:
    lines: list[str] = [
        f"# {decision.id}: {decision.title}",
        "",
        f"- **Status:** {decision.status}",
        f"- **Impact:** {decision.impact}",
        f"- **Decided On:** {decision.decided_on or '—'}",
    ]
    if decision.scope:
        lines.append(f"- **Scope:** {decision.scope}")
    if decision.deciders:
        lines.append(f"- **Deciders:** {', '.join(decision.deciders)}")
    if decision.tags:
        lines.append(f"- **Tags:** {', '.join(decision.tags)}")
    if decision.revisit_on:
        lines.append(f"- **Revisit On:** {decision.revisit_on}")
    if decision.supersedes:
        lines.append(f"- **Supersedes:** {', '.join(decision.supersedes)}")
    if decision.superseded_by:
        lines.append(f"- **Superseded By:** {', '.join(decision.superseded_by)}")
    if decision.related:
        lines.append(f"- **Related:** {', '.join(decision.related)}")
    lines.append("")

    if decision.context:
        lines.extend(["## Context and Problem Statement", "", decision.context, ""])
    if decision.alternatives:
        lines.extend(["## Considered Options", ""])
        for alt in decision.alternatives:
            lines.append(f"- {alt}")
        lines.append("")
    if decision.rationale:
        lines.extend(["## Decision Outcome", "", decision.rationale, ""])
    if decision.consequences:
        lines.extend(["## Consequences", "", decision.consequences, ""])
    if decision.body:
        lines.extend(["## More Information", "", decision.body, ""])
    return "\n".join(lines).rstrip() + "\n"


def export_markdown(
    decisions: Iterable[DecisionData],
    *,
    style: str = "table",
    columns: Sequence[str] | None = None,
    title: str = "Micro Decision Records",
) -> str:
    """Export decisions as Markdown (``table``, ``cards``, or ``adr``)."""
    items = list(decisions)
    cols: list[str] = []
    for col in columns or DEFAULT_COLUMNS:
        resolved = resolve_column_name(col)
        if resolved and resolved not in cols:
            cols.append(resolved)
    if not cols:
        cols = list(DEFAULT_COLUMNS)

    parts: list[str] = [f"# {title}", ""]
    if not items:
        parts.append("_No micro decisions found._")
        return "\n".join(parts) + "\n"

    norm_style = style.strip().lower()
    if norm_style == "cards":
        for dec in items:
            parts.append(_render_md_card(dec).rstrip())
            parts.append("")
            parts.append("---")
            parts.append("")
        return "\n".join(parts).rstrip() + "\n"

    if norm_style == "adr":
        for dec in items:
            parts.append(_render_md_adr(dec).rstrip())
            parts.append("")
            parts.append("---")
            parts.append("")
        return "\n".join(parts).rstrip() + "\n"

    parts.append(_render_md_table(items, cols).rstrip())
    return "\n".join(parts) + "\n"


def export_markdown_dir(
    decisions: Iterable[DecisionData],
    out_dir: Path | str,
    *,
    title: str = "Micro Decision Records",
) -> list[Path]:
    """Export each decision to its own ADR Markdown file plus an ``index.md``."""
    target = Path(out_dir)
    target.mkdir(parents=True, exist_ok=True)
    items = list(decisions)
    written: list[Path] = []

    index_lines = [
        f"# {title}",
        "",
        "| ID | Title | Status | Impact | Scope | Decided On |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for dec in items:
        filename = f"{sanitize_html_id(dec.id)}.md"
        file_path = target / filename
        file_path.write_text(_render_md_adr(dec), encoding="utf-8")
        written.append(file_path)
        index_lines.append(
            f"| [{_escape_md_cell(dec.id)}](./{filename}) | {_escape_md_cell(dec.title)} | "
            f"{_escape_md_cell(dec.status)} | {_escape_md_cell(dec.impact)} | "
            f"{_escape_md_cell(dec.scope or '—')} | {_escape_md_cell(dec.decided_on or '—')} |"
        )

    index_path = target / "index.md"
    index_path.write_text("\n".join(index_lines) + "\n", encoding="utf-8")
    written.insert(0, index_path)
    return written
