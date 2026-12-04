"""Async Textual Pilot tests for ``mdr tui``."""

from __future__ import annotations

import asyncio
from pathlib import Path

from doxtr_mdr.cli.config import MdrCliConfig
from doxtr_mdr.cli.tui.app import MdrApp
from doxtr_mdr.cli.tui.modals import CardViewerScreen, DecisionEditorScreen, SupersedeScreen
from doxtr_mdr.sync import JsonStore


def test_tui_navigation_views_search_sort_and_actions(
    populated_store: JsonStore, tmp_path: Path
) -> None:
    cfg = MdrCliConfig(project_root=tmp_path, store_path=populated_store.path)

    async def _run() -> None:
        app = MdrApp(cfg)
        async with app.run_test() as pilot:
            await pilot.pause()
            assert len(app.visible_decisions) == 4
            assert app.view_mode == "table"

            # Cursor navigation
            await pilot.press("j")
            assert app.selected_index == 1
            await pilot.press("k")
            assert app.selected_index == 0

            # Toggle Table -> Cards -> Table
            await pilot.press("v")
            assert app.view_mode == "cards"
            await pilot.press("v")
            assert app.view_mode == "table"

            # Cycle sort field and order
            await pilot.press("s")
            assert app.sort_index == 1
            await pilot.press("S")
            assert app.sort_desc is False

            # Focus search, filter, and submit to return focus to table
            await pilot.press("slash")
            await pilot.press("a", "t", "o", "m", "i", "c", "enter")
            await pilot.pause()
            assert [d.id for d in app.visible_decisions] == ["MDR-001"]

            # Open card viewer modal
            await pilot.press("enter")
            await pilot.pause()
            assert isinstance(app.screen, CardViewerScreen)
            await pilot.press("escape")
            await pilot.pause()

            # Cycle status with 't'
            before_status = app.visible_decisions[0].status
            await pilot.press("t")
            await pilot.pause()
            assert populated_store.get("MDR-001").status != before_status

            # Clear search input
            search_inp = app.query_one("#search-input")
            search_inp.value = ""  # type: ignore[attr-defined]
            await pilot.pause()

            # Edit modal
            await pilot.press("e")
            await pilot.pause()
            assert isinstance(app.screen, DecisionEditorScreen)
            await pilot.click("#btn-save")
            await pilot.pause()

            # Add modal
            await pilot.press("a")
            await pilot.pause()
            assert isinstance(app.screen, DecisionEditorScreen)
            app.screen.query_one("#inp-title").value = "TUI Added Decision"  # type: ignore[attr-defined]
            await pilot.click("#btn-save")
            await pilot.pause()
            assert any(d.title == "TUI Added Decision" for d in populated_store.list_all())

            # Supersede modal
            await pilot.press("u")
            await pilot.pause()
            assert isinstance(app.screen, SupersedeScreen)
            await pilot.press("escape")
            await pilot.pause()

    asyncio.run(_run())
