"""Shared Rich / plain-text output rendering for CLI and TUI."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from doxtr_mdr.constants import DEFAULT_COLUMNS, IMPACT_ICONS, STATUS_ICONS
from doxtr_mdr.exporters import export_csv, export_json, export_markdown
from doxtr_mdr.fields import BY_NAME, DecisionData, resolve_column_name
from doxtr_mdr.query import SummaryResult

try:
    from rich.console import Console
    from rich.markup import escape as _rich_escape
    from rich.panel import Panel
    from rich.table import Table

    RICH_AVAILABLE = True
except ImportError:  # pragma: no cover
    Console = None  # type: ignore[assignment,misc]
    Panel = None  # type: ignore[assignment,misc]
    Table = None  # type: ignore[assignment,misc]
    RICH_AVAILABLE = False

    def _fallback_escape(markup: str) -> str:
        return markup

    _rich_escape_fn = _fallback_escape
else:
    _rich_escape_fn = _rich_escape


STATUS_RICH_STYLES: dict[str, str] = {
    "accepted": "bold green",
    "proposed": "bold cyan",
    "superseded": "bold yellow",
    "deprecated": "dim",
    "rejected": "bold red",
}

IMPACT_RICH_STYLES: dict[str, str] = {
    "low": "dim",
    "medium": "blue",
    "high": "yellow",
    "critical": "bold red",
}


def escape_markup(value: Any) -> str:
    """Escape Rich markup brackets safely."""
    return _rich_escape_fn(str(value or ""))


def build_decision_detail_lines(dec: DecisionData) -> list[tuple[str, str]]:
    """Build ordered ``(label, value)`` rows shared between Rich CLI cards and Textual TUI."""
    lines: list[tuple[str, str]] = [
        ("Status", f"{STATUS_ICONS.get(dec.status, '')} {dec.status}".strip()),
        ("Impact", f"{IMPACT_ICONS.get(dec.impact, '')} {dec.impact}".strip()),
        ("Decided On", dec.decided_on or "—"),
    ]
    if dec.scope:
        lines.append(("Scope", dec.scope))
    if dec.deciders:
        lines.append(("Deciders", ", ".join(dec.deciders)))
    if dec.tags:
        lines.append(("Tags", ", ".join(dec.tags)))
    if dec.revisit_on:
        due_flag = " (DUE)" if dec.is_revisit_due() else ""
        lines.append(("Revisit On", f"{dec.revisit_on}{due_flag}"))
    if dec.supersedes:
        lines.append(("Supersedes", ", ".join(dec.supersedes)))
    if dec.superseded_by:
        lines.append(("Superseded By", ", ".join(dec.superseded_by)))
    if dec.related:
        lines.append(("Related", ", ".join(dec.related)))
    if dec.context:
        lines.append(("Context", dec.context))
    if dec.rationale:
        lines.append(("Rationale", dec.rationale))
    if dec.alternatives:
        lines.append(("Alternatives", " | ".join(dec.alternatives)))
    if dec.consequences:
        lines.append(("Consequences", dec.consequences))
    if dec.body:
        lines.append(("Notes", dec.body))
    if dec.archived:
        lines.append(("Archived", dec.archived_on or "yes"))
    return lines


def make_console(color: str = "auto") -> Any:
    """Create a Rich Console honoring ``auto|always|never`` color setting."""
    if not RICH_AVAILABLE or Console is None:
        return None
    if color == "never":
        return Console(no_color=True, highlight=False)
    if color == "always":
        return Console(force_terminal=True, color_system="standard")
    return Console()


def _format_cell(dec: DecisionData, col: str) -> str:
    val = getattr(dec, col, None)
    if val is None or val == "" or val == []:
        return "-"
    if isinstance(val, list):
        return ", ".join(str(x) for x in val)
    return str(val)


def render_decision_card(
    dec: DecisionData,
    *,
    console: Any = None,
    color: str = "auto",
) -> None:
    """Render a single decision as a Rich card (or plain-text box)."""
    con = console or make_console(color)
    lines = build_decision_detail_lines(dec)

    if con is None or Panel is None:
        print(f"=== [{dec.id}] {dec.title} ===")
        for label, val in lines:
            print(f"  {label}: {val}")
        return

    body_parts: list[str] = []
    for label, val in lines:
        if label == "Status":
            st = STATUS_RICH_STYLES.get(dec.status.lower(), "")
            body_parts.append(f"[bold]{label}:[/bold] [{st}]{escape_markup(val)}[/{st}]")
        elif label == "Impact":
            st = IMPACT_RICH_STYLES.get(dec.impact.lower(), "")
            body_parts.append(f"[bold]{label}:[/bold] [{st}]{escape_markup(val)}[/{st}]")
        else:
            body_parts.append(f"[bold]{label}:[/bold] {escape_markup(val)}")

    border_style = {
        "accepted": "green",
        "proposed": "cyan",
        "superseded": "yellow",
        "deprecated": "dim",
        "rejected": "red",
    }.get(dec.status.lower(), "blue")

    panel = Panel(
        "\n".join(body_parts),
        title=f"[bold]{escape_markup(dec.id)}[/bold] - {escape_markup(dec.title)}",
        border_style=border_style,
        expand=True,
    )
    con.print(panel)


def render_decisions(
    decisions: Sequence[DecisionData],
    fmt: str = "table",
    *,
    columns: Sequence[str] | None = None,
    color: str = "auto",
    console: Any = None,
) -> None:
    """Render decisions in ``table``, ``cards``, ``list``, ``json``, ``csv``, or ``markdown``."""
    norm_fmt = fmt.strip().lower()
    if norm_fmt == "json":
        print(export_json(decisions), end="")
        return
    if norm_fmt == "csv":
        print(export_csv(decisions, columns=columns), end="")
        return
    if norm_fmt == "markdown":
        print(export_markdown(decisions, style="table", columns=columns), end="")
        return

    con = console or make_console(color)
    if not decisions:
        if con is not None:
            con.print("[dim]No micro decisions found.[/dim]")
        else:
            print("No micro decisions found.")
        return

    if norm_fmt == "cards":
        for dec in decisions:
            render_decision_card(dec, console=con, color=color)
        return

    if norm_fmt == "list":
        for dec in decisions:
            icon = STATUS_ICONS.get(dec.status.lower(), "•")
            line = f"{icon} [{dec.id}] {dec.title} ({dec.status}, {dec.impact}, {dec.decided_on or '-'})"
            if con is not None:
                st = STATUS_RICH_STYLES.get(dec.status.lower(), "")
                con.print(
                    f"[{st}]{escape_markup(icon)}[/{st}] [bold]{escape_markup(dec.id)}[/bold] "
                    f"{escape_markup(dec.title)} [dim]({escape_markup(dec.status)}, "
                    f"{escape_markup(dec.impact)}, {escape_markup(dec.decided_on or '-')})[/dim]"
                )
            else:
                print(line)
        return

    cols: list[str] = []
    for c in columns or DEFAULT_COLUMNS:
        res = resolve_column_name(c)
        if res and res not in cols:
            cols.append(res)
    if not cols:
        cols = list(DEFAULT_COLUMNS)

    if con is None or Table is None:
        headers = [BY_NAME[c].label if c in BY_NAME else c for c in cols]
        print(" | ".join(headers))
        for dec in decisions:
            print(" | ".join(_format_cell(dec, c) for c in cols))
        return

    table = Table(show_header=True, header_style="bold")
    for c in cols:
        label = BY_NAME[c].label if c in BY_NAME else c
        table.add_column(label, overflow="fold")

    for dec in decisions:
        row: list[str] = []
        for c in cols:
            raw_val = _format_cell(dec, c)
            escaped = escape_markup(raw_val)
            if c == "status":
                st = STATUS_RICH_STYLES.get(dec.status.lower(), "")
                row.append(f"[{st}]{escaped}[/{st}]" if st else escaped)
            elif c == "impact":
                st = IMPACT_RICH_STYLES.get(dec.impact.lower(), "")
                row.append(f"[{st}]{escaped}[/{st}]" if st else escaped)
            elif c == "id":
                row.append(f"[bold]{escaped}[/bold]")
            else:
                row.append(escaped)
        table.add_row(*row)
    con.print(table)
    con.print(f"\n[dim]{len(decisions)} decision(s)[/dim]")


def render_stats(
    summary: SummaryResult,
    *,
    color: str = "auto",
    console: Any = None,
) -> None:
    """Render decision summary counts in Rich table or plain text."""
    con = console or make_console(color)
    if con is None or Table is None:
        print(
            f"Summary by {summary.group_by} (total: {summary.total}, revisit due: {summary.revisit_due_count})"
        )
        for g in summary.groups:
            print(f"  {g.key}: {g.count} ({g.percentage}%)")
        return

    table = Table(title=f"Decisions by {summary.group_by.title()} (Total: {summary.total})")
    table.add_column(summary.group_by.title(), style="bold")
    table.add_column("Count", justify="right")
    table.add_column("Share", justify="right")
    for g in summary.groups:
        table.add_row(escape_markup(g.key), str(g.count), f"{g.percentage}%")
    con.print(table)
    if summary.revisit_due_count:
        con.print(f"[yellow]Revisit due: {summary.revisit_due_count}[/yellow]")
