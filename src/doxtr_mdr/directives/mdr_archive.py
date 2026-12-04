"""Directive ``.. mdr-archive::`` for rendering archived decisions."""

from __future__ import annotations

from typing import Any, ClassVar

from docutils import nodes
from docutils.parsers.rst import directives
from sphinx.util.docutils import SphinxDirective


class MdrArchiveDirective(SphinxDirective):
    """Render archived micro decision records."""

    has_content = False
    required_arguments = 0
    optional_arguments = 0
    option_spec: ClassVar[dict[str, Any]] = {
        "sort": directives.unchanged,
        "order": directives.unchanged,
    }

    def run(self) -> list[nodes.Node]:
        from doxtr_mdr.config import get_config
        from doxtr_mdr.nodes import mdr_archive_node

        if not get_config(self.config, "enabled"):
            return []

        node = mdr_archive_node()
        node["sort"] = self.options.get("sort", "decided_on")
        node["descending"] = str(self.options.get("order", "desc")).strip().lower() != "asc"
        node.line = self.lineno
        return [node]
