"""Reusable Textual widgets for doxtr-mdr."""

from __future__ import annotations

from textual.widgets import Static

from doxtr_mdr.cli.output import build_decision_detail_lines, escape_markup
from doxtr_mdr.constants import IMPACT_ICONS, STATUS_ICONS
from doxtr_mdr.fields import DecisionData


class DecisionCardWidget(Static):
    """Compact framed card representing one micro decision inside the Cards grid/list."""

    DEFAULT_CSS = """
    DecisionCardWidget {
        border: solid $accent;
        padding: 1 2;
        margin: 0 0 1 0;
        background: $surface;
        height: auto;
    }
    DecisionCardWidget.is-selected {
        border: heavy $primary;
        background: $panel;
    }
    """

    def __init__(self, decision: DecisionData, *, selected: bool = False) -> None:
        self.decision = decision
        super().__init__(self._format_markup(decision))
        if selected:
            self.add_class("is-selected")

    @staticmethod
    def _format_markup(dec: DecisionData) -> str:
        s_icon = STATUS_ICONS.get(dec.status.lower(), "•")
        i_icon = IMPACT_ICONS.get(dec.impact.lower(), "•")
        meta: list[str] = [
            f"[bold]{escape_markup(dec.id)}[/bold]",
            f"{escape_markup(s_icon)} {escape_markup(dec.status)}",
            f"{escape_markup(i_icon)} {escape_markup(dec.impact)}",
        ]
        if dec.scope:
            meta.append(f"scope:{escape_markup(dec.scope)}")
        if dec.decided_on:
            meta.append(escape_markup(dec.decided_on))
        lines = [
            f"[bold]{escape_markup(dec.title)}[/bold]",
            f"[dim]{'  |  '.join(meta)}[/dim]",
        ]
        if dec.rationale:
            lines.append(escape_markup(dec.rationale))
        if dec.tags:
            lines.append("[dim]Tags: " + escape_markup(", ".join(dec.tags)) + "[/dim]")
        return "\n".join(lines)


class DecisionDetailPane(Static):
    """Right-hand detail preview pane showing full micro-decision context."""

    DEFAULT_CSS = """
    DecisionDetailPane {
        border: solid $panel-lighten-2;
        padding: 1 2;
        background: $surface;
        height: 1fr;
    }
    """

    def update_decision(self, decision: DecisionData | None) -> None:
        """Render details for ``decision`` or an empty placeholder."""
        if decision is None:
            self.update("[dim]Select a decision to view details.[/dim]")
            return
        header = f"[bold]{escape_markup(decision.id)} — {escape_markup(decision.title)}[/bold]\n"
        rows = [
            f"[bold]{escape_markup(label)}:[/bold] {escape_markup(val)}"
            for label, val in build_decision_detail_lines(decision)
        ]
        self.update(header + "\n" + "\n".join(rows))
