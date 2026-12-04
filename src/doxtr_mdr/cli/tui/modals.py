"""Textual modal screens for viewing, creating, editing, and superseding decisions."""

from __future__ import annotations

from typing import Any

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Button, Input, Label, Select, Static, TextArea

from doxtr_mdr.cli.output import build_decision_detail_lines, escape_markup
from doxtr_mdr.constants import DEFAULT_IMPACT, DEFAULT_IMPACTS, DEFAULT_STATUS, DEFAULT_STATUSES
from doxtr_mdr.fields import DecisionData, parse_csv_list


class CardViewerScreen(ModalScreen[None]):
    """Full-screen/modal card viewer for a single decision."""

    BINDINGS = [("escape", "dismiss_modal", "Close"), ("q", "dismiss_modal", "Close")]

    DEFAULT_CSS = """
    CardViewerScreen {
        align: center middle;
    }
    #card-viewer-dialog {
        width: 80%;
        max-width: 96;
        height: 80%;
        border: thick $primary;
        background: $surface;
        padding: 1 2;
    }
    #card-viewer-scroll {
        height: 1fr;
        margin: 1 0;
    }
    """

    def __init__(self, decision: DecisionData) -> None:
        super().__init__()
        self.decision = decision

    def compose(self) -> ComposeResult:
        lines = [
            f"[bold]{escape_markup(k)}:[/bold] {escape_markup(v)}"
            for k, v in build_decision_detail_lines(self.decision)
        ]
        with Vertical(id="card-viewer-dialog"):
            yield Label(
                f"[bold]{escape_markup(self.decision.id)} — {escape_markup(self.decision.title)}[/bold]"
            )
            with VerticalScroll(id="card-viewer-scroll"):
                yield Static("\n".join(lines))
            yield Button("Close", id="btn-close-viewer", variant="primary")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn-close-viewer":
            self.dismiss(None)

    def action_dismiss_modal(self) -> None:
        self.dismiss(None)


class DecisionEditorScreen(ModalScreen[dict[str, Any] | None]):
    """Modal form for creating or editing a micro decision."""

    BINDINGS = [("escape", "cancel", "Cancel")]

    DEFAULT_CSS = """
    DecisionEditorScreen {
        align: center middle;
    }
    #editor-dialog {
        width: 86%;
        max-width: 96;
        height: 88%;
        border: thick $primary;
        background: $surface;
        padding: 1 2;
    }
    #editor-scroll {
        height: 1fr;
        margin: 1 0;
    }
    .field-row {
        height: auto;
        margin-bottom: 1;
    }
    #editor-buttons {
        height: auto;
        align: right middle;
    }
    """

    def __init__(self, decision: DecisionData | None = None) -> None:
        super().__init__()
        self.decision = decision

    def compose(self) -> ComposeResult:
        dec = self.decision
        title_label = f"Edit {dec.id}" if dec else "New Micro Decision"
        status_opts = [(s, s) for s in DEFAULT_STATUSES]
        impact_opts = [(i, i) for i in DEFAULT_IMPACTS]

        with Vertical(id="editor-dialog"):
            yield Label(f"[bold]{escape_markup(title_label)}[/bold]")
            with VerticalScroll(id="editor-scroll"):
                yield Label("Title *")
                yield Input(
                    value=dec.title if dec else "", id="inp-title", placeholder="Decision title"
                )
                with Horizontal(classes="field-row"):
                    with Vertical():
                        yield Label("Status")
                        yield Select(
                            status_opts,
                            value=dec.status if dec else DEFAULT_STATUS,
                            allow_blank=False,
                            id="sel-status",
                        )
                    with Vertical():
                        yield Label("Impact")
                        yield Select(
                            impact_opts,
                            value=dec.impact if dec else DEFAULT_IMPACT,
                            allow_blank=False,
                            id="sel-impact",
                        )
                yield Label("Scope")
                yield Input(
                    value=(dec.scope or "") if dec else "",
                    id="inp-scope",
                    placeholder="e.g. architecture, cli",
                )
                yield Label("Decided On (YYYY-MM-DD)")
                yield Input(
                    value=(dec.decided_on or "") if dec else "",
                    id="inp-decided-on",
                    placeholder="YYYY-MM-DD",
                )
                yield Label("Tags (comma-separated)")
                yield Input(value=", ".join(dec.tags) if dec else "", id="inp-tags")
                yield Label("Deciders (comma-separated)")
                yield Input(value=", ".join(dec.deciders) if dec else "", id="inp-deciders")
                yield Label("Rationale")
                yield TextArea(text=dec.rationale if dec else "", id="txt-rationale")
                yield Label("Context")
                yield TextArea(text=dec.context if dec else "", id="txt-context")
                yield Label("Alternatives (semicolon-separated)")
                yield Input(value="; ".join(dec.alternatives) if dec else "", id="inp-alternatives")
                yield Label("Consequences")
                yield Input(value=dec.consequences if dec else "", id="inp-consequences")
                yield Label("Revisit On (YYYY-MM-DD)")
                yield Input(value=(dec.revisit_on or "") if dec else "", id="inp-revisit-on")
            with Horizontal(id="editor-buttons"):
                yield Button("Cancel", id="btn-cancel")
                yield Button("Save", id="btn-save", variant="primary")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn-cancel":
            self.dismiss(None)
            return
        if event.button.id == "btn-save":
            title = self.query_one("#inp-title", Input).value.strip()
            if not title:
                return
            status_val = self.query_one("#sel-status", Select).value
            impact_val = self.query_one("#sel-impact", Select).value
            payload: dict[str, Any] = {
                "title": title,
                "status": str(status_val) if status_val != Select.BLANK else DEFAULT_STATUS,
                "impact": str(impact_val) if impact_val != Select.BLANK else DEFAULT_IMPACT,
                "scope": self.query_one("#inp-scope", Input).value.strip() or None,
                "decided_on": self.query_one("#inp-decided-on", Input).value.strip() or None,
                "tags": parse_csv_list(self.query_one("#inp-tags", Input).value),
                "deciders": parse_csv_list(self.query_one("#inp-deciders", Input).value),
                "rationale": self.query_one("#txt-rationale", TextArea).text.strip(),
                "context": self.query_one("#txt-context", TextArea).text.strip(),
                "alternatives": parse_csv_list(
                    self.query_one("#inp-alternatives", Input).value, sep=";"
                ),
                "consequences": self.query_one("#inp-consequences", Input).value.strip(),
                "revisit_on": self.query_one("#inp-revisit-on", Input).value.strip() or None,
            }
            self.dismiss(payload)

    def action_cancel(self) -> None:
        self.dismiss(None)


class SupersedeScreen(ModalScreen[str | None]):
    """Modal prompting for the replacement decision title or existing ID."""

    BINDINGS = [("escape", "cancel", "Cancel")]

    DEFAULT_CSS = """
    SupersedeScreen {
        align: center middle;
    }
    #supersede-dialog {
        width: 70%;
        max-width: 72;
        height: auto;
        border: thick $warning;
        background: $surface;
        padding: 1 2;
    }
    """

    def __init__(self, old_id: str) -> None:
        super().__init__()
        self.old_id = old_id

    def compose(self) -> ComposeResult:
        with Vertical(id="supersede-dialog"):
            yield Label(f"[bold]Supersede {escape_markup(self.old_id)}[/bold]")
            yield Label("Enter existing Decision ID or a title for the new decision:")
            yield Input(id="inp-supersede-target", placeholder="e.g. MDR-009 or New Decision Title")
            with Horizontal():
                yield Button("Cancel", id="btn-sup-cancel")
                yield Button("Supersede", id="btn-sup-ok", variant="warning")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn-sup-cancel":
            self.dismiss(None)
        elif event.button.id == "btn-sup-ok":
            val = self.query_one("#inp-supersede-target", Input).value.strip()
            if val:
                self.dismiss(val)

    def action_cancel(self) -> None:
        self.dismiss(None)
