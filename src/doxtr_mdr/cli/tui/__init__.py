"""Optional Textual TUI package for doxtr-mdr."""

from __future__ import annotations

import importlib.util
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from doxtr_mdr.cli.config import MdrCliConfig

TEXTUAL_AVAILABLE: bool = importlib.util.find_spec("textual") is not None


def launch_tui(cfg: MdrCliConfig) -> None:
    """Launch the interactive Textual application."""
    from doxtr_mdr.cli.tui.app import MdrApp

    app = MdrApp(cfg)
    app.run()


__all__ = ["TEXTUAL_AVAILABLE", "launch_tui"]
