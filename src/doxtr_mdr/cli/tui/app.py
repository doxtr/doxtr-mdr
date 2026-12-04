"""Main Textual application for doxtr-mdr."""

from __future__ import annotations

from typing import Any

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.widgets import DataTable, Footer, Header, Input, Select, Static

from doxtr_mdr.cli.config import MdrCliConfig
from doxtr_mdr.cli.tui.modals import CardViewerScreen, DecisionEditorScreen, SupersedeScreen
from doxtr_mdr.cli.tui.widgets import DecisionCardWidget, DecisionDetailPane
from doxtr_mdr.constants import DEFAULT_IMPACTS, DEFAULT_STATUSES
from doxtr_mdr.fields import DecisionData
from doxtr_mdr.query import DecisionFilter, filter_decisions, sort_decisions
from doxtr_mdr.sync import JsonStore

SORT_CYCLE: tuple[str, ...] = ("decided_on", "id", "title", "status", "impact", "scope")


class MdrApp(App[None]):
    """Interactive Textual terminal UI for Micro Decision Records."""

    TITLE = "doxtr-mdr — Micro Decision Records"

    CSS = """
    #toolbar {
        height: auto;
        padding: 0 1;
        margin: 1 0 0 0;
    }
    #search-input {
        width: 2fr;
    }
    #status-filter, #impact-filter {
        width: 1fr;
    }
    #status-bar {
        height: 1;
        padding: 0 1;
        color: $text-muted;
    }
    #main-split {
        height: 1fr;
        padding: 0 1;
    }
    #list-pane {
        width: 3fr;
        height: 1fr;
    }
    #decisions-table {
        height: 1fr;
    }
    #cards-scroll {
        height: 1fr;
    }
    #detail-pane {
        width: 2fr;
        margin-left: 1;
    }
    .hidden {
        display: none;
    }
    """

    BINDINGS = [
        Binding("q", "quit", "Quit"),
        Binding("v", "toggle_view", "Table/Cards"),
        Binding("slash", "focus_search", "Search"),
        Binding("s", "cycle_sort", "Sort Field"),
        Binding("S", "reverse_sort", "Sort Order"),
        Binding("j", "cursor_down", "Down", show=False),
        Binding("k", "cursor_up", "Up", show=False),
        Binding("a", "add_decision", "Add"),
        Binding("e", "edit_decision", "Edit"),
        Binding("t", "cycle_status", "Status"),
        Binding("u", "supersede_decision", "Supersede"),
        Binding("x", "archive_decision", "Archive"),
        Binding("enter", "open_viewer", "Open"),
    ]

    def __init__(self, cfg: MdrCliConfig) -> None:
        super().__init__()
        self.cfg = cfg
        self.store = JsonStore(cfg.store_path)
        self.view_mode: str = "table"  # "table" | "cards"
        self.sort_index: int = 0
        self.sort_desc: bool = True
        self.visible_decisions: list[DecisionData] = []
        self.selected_index: int = 0

    def compose(self) -> ComposeResult:
        yield Header()
        with Horizontal(id="toolbar"):
            yield Input(placeholder="Search decisions (/)...", id="search-input")
            yield Select(
                [("All statuses", "")] + [(s, s) for s in DEFAULT_STATUSES],
                value="",
                allow_blank=False,
                id="status-filter",
            )
            yield Select(
                [("All impacts", "")] + [(i, i) for i in DEFAULT_IMPACTS],
                value="",
                allow_blank=False,
                id="impact-filter",
            )
        yield Static("", id="status-bar")
        with Horizontal(id="main-split"):
            with Vertical(id="list-pane"):
                yield DataTable(id="decisions-table", cursor_type="row")
                yield VerticalScroll(id="cards-scroll", classes="hidden")
            yield DecisionDetailPane(id="detail-pane")
        yield Footer()

    def on_mount(self) -> None:
        table = self.query_one("#decisions-table", DataTable)
        table.add_columns("ID", "Title", "Status", "Impact", "Scope", "Date")
        self.refresh_decisions()
        table.focus()

    def _current_filter(self) -> DecisionFilter:
        q = self.query_one("#search-input", Input).value.strip()
        st = self.query_one("#status-filter", Select).value
        imp = self.query_one("#impact-filter", Select).value
        return DecisionFilter(
            search=q or None,
            statuses=[str(st)] if st and st != Select.BLANK else [],
            impacts=[str(imp)] if imp and imp != Select.BLANK else [],
        )

    def refresh_decisions(self, *, select_id: str | None = None) -> None:
        all_decs = self.store.list_all(include_archived=False) if self.store.exists() else []
        filtered = filter_decisions(all_decs, self._current_filter())
        sort_field = SORT_CYCLE[self.sort_index]
        self.visible_decisions = sort_decisions(
            filtered,
            [sort_field, "id"],
            descending=self.sort_desc,
        )

        if select_id:
            for idx, d in enumerate(self.visible_decisions):
                if d.id == select_id:
                    self.selected_index = idx
                    break
        if self.visible_decisions:
            self.selected_index = max(0, min(self.selected_index, len(self.visible_decisions) - 1))
        else:
            self.selected_index = 0

        self._render_table()
        self._render_cards()
        self._update_detail_and_status()

    def _render_table(self) -> None:
        table = self.query_one("#decisions-table", DataTable)
        table.clear()
        for dec in self.visible_decisions:
            table.add_row(
                dec.id,
                dec.title,
                dec.status,
                dec.impact,
                dec.scope or "—",
                dec.decided_on or "—",
                key=dec.id,
            )
        if self.visible_decisions:
            table.move_cursor(row=self.selected_index)

    def _render_cards(self) -> None:
        container = self.query_one("#cards-scroll", VerticalScroll)
        container.remove_children()
        for idx, dec in enumerate(self.visible_decisions):
            container.mount(DecisionCardWidget(dec, selected=(idx == self.selected_index)))

    def _selected_decision(self) -> DecisionData | None:
        if not self.visible_decisions:
            return None
        return self.visible_decisions[self.selected_index]

    def _update_detail_and_status(self) -> None:
        dec = self._selected_decision()
        self.query_one("#detail-pane", DecisionDetailPane).update_decision(dec)
        sort_field = SORT_CYCLE[self.sort_index]
        direction = "desc" if self.sort_desc else "asc"
        bar = self.query_one("#status-bar", Static)
        bar.update(
            f"View: {self.view_mode.upper()}  |  Sort: {sort_field} ({direction})  |  "
            f"Showing: {len(self.visible_decisions)} decision(s)"
        )

    def on_input_changed(self, event: Input.Changed) -> None:
        if event.input.id == "search-input":
            self.refresh_decisions()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id == "search-input":
            if self.view_mode == "table":
                self.query_one("#decisions-table", DataTable).focus()
            else:
                self.query_one("#cards-scroll", VerticalScroll).focus()

    def on_select_changed(self, event: Select.Changed) -> None:
        if event.select.id in {"status-filter", "impact-filter"}:
            self.refresh_decisions()

    def on_data_table_row_highlighted(self, event: DataTable.RowHighlighted) -> None:
        if 0 <= event.cursor_row < len(self.visible_decisions):
            self.selected_index = event.cursor_row
            self._update_detail_and_status()

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        if 0 <= event.cursor_row < len(self.visible_decisions):
            self.selected_index = event.cursor_row
            self.action_open_viewer()

    def action_toggle_view(self) -> None:
        self.view_mode = "cards" if self.view_mode == "table" else "table"
        table = self.query_one("#decisions-table", DataTable)
        cards = self.query_one("#cards-scroll", VerticalScroll)
        if self.view_mode == "cards":
            table.add_class("hidden")
            cards.remove_class("hidden")
            self._render_cards()
        else:
            cards.add_class("hidden")
            table.remove_class("hidden")
            table.focus()
        self._update_detail_and_status()

    def action_focus_search(self) -> None:
        self.query_one("#search-input", Input).focus()

    def action_cycle_sort(self) -> None:
        self.sort_index = (self.sort_index + 1) % len(SORT_CYCLE)
        self.refresh_decisions()

    def action_reverse_sort(self) -> None:
        self.sort_desc = not self.sort_desc
        self.refresh_decisions()

    def action_cursor_down(self) -> None:
        if not self.visible_decisions:
            return
        self.selected_index = min(len(self.visible_decisions) - 1, self.selected_index + 1)
        if self.view_mode == "table":
            self.query_one("#decisions-table", DataTable).move_cursor(row=self.selected_index)
        else:
            self._render_cards()
        self._update_detail_and_status()

    def action_cursor_up(self) -> None:
        if not self.visible_decisions:
            return
        self.selected_index = max(0, self.selected_index - 1)
        if self.view_mode == "table":
            self.query_one("#decisions-table", DataTable).move_cursor(row=self.selected_index)
        else:
            self._render_cards()
        self._update_detail_and_status()

    def action_open_viewer(self) -> None:
        dec = self._selected_decision()
        if dec is not None:
            self.push_screen(CardViewerScreen(dec))

    def action_add_decision(self) -> None:
        def _on_saved(payload: dict[str, Any] | None) -> None:
            if not payload:
                return
            dec = DecisionData(id="", **payload)
            created = self.store.add(
                dec,
                prefix=self.cfg.id_prefix,
                id_format=self.cfg.id_format,
            )
            self.refresh_decisions(select_id=created.id)

        self.push_screen(DecisionEditorScreen(None), callback=_on_saved)

    def action_edit_decision(self) -> None:
        dec = self._selected_decision()
        if dec is None:
            return

        def _on_saved(payload: dict[str, Any] | None) -> None:
            if not payload:
                return
            updated = self.store.update(dec.id, payload)
            self.refresh_decisions(select_id=updated.id)

        self.push_screen(DecisionEditorScreen(dec), callback=_on_saved)

    def action_cycle_status(self) -> None:
        dec = self._selected_decision()
        if dec is None:
            return
        statuses = list(DEFAULT_STATUSES)
        cur = dec.status.lower()
        next_status = (
            statuses[(statuses.index(cur) + 1) % len(statuses)] if cur in statuses else statuses[0]
        )
        self.store.update(dec.id, {"status": next_status})
        self.refresh_decisions(select_id=dec.id)

    def action_supersede_decision(self) -> None:
        dec = self._selected_decision()
        if dec is None:
            return

        def _on_done(target: str | None) -> None:
            if not target:
                return
            _old, new_dec = self.store.supersede(
                dec.id,
                target,
                prefix=self.cfg.id_prefix,
                id_format=self.cfg.id_format,
            )
            self.refresh_decisions(select_id=new_dec.id)

        self.push_screen(SupersedeScreen(dec.id), callback=_on_done)

    def action_archive_decision(self) -> None:
        dec = self._selected_decision()
        if dec is None:
            return
        self.store.archive(dec.id, archived=True)
        self.refresh_decisions()
