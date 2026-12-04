"""Directive ``.. mdr-summary::`` for rendering decision statistics and SVG charts."""

from __future__ import annotations

from typing import Any, ClassVar

from docutils import nodes
from docutils.parsers.rst import directives
from sphinx.util import logging
from sphinx.util.docutils import SphinxDirective

from doxtr_mdr.fields import parse_csv_list
from doxtr_mdr.query import DecisionFilter

logger = logging.getLogger("doxtr_mdr")

VALID_GROUP_BY = {"status", "impact", "scope", "deciders", "tags"}
VALID_CHART_TYPES = {"bar", "pie"}


class MdrSummaryDirective(SphinxDirective):
    """Render aggregated micro-decision counts and optional inline SVG charts."""

    has_content = False
    required_arguments = 0
    optional_arguments = 0

    option_spec: ClassVar[dict[str, Any]] = {
        "group-by": directives.unchanged,
        "show-chart": directives.unchanged,
        "chart-type": directives.unchanged,
        "status": directives.unchanged,
        "impact": directives.unchanged,
        "scope": directives.unchanged,
        "tags": directives.unchanged,
    }

    def run(self) -> list[nodes.Node]:
        from doxtr_mdr.config import get_config
        from doxtr_mdr.nodes import mdr_summary_node

        cfg = self.config
        if not get_config(cfg, "enabled"):
            return []

        raw_groups = parse_csv_list(self.options.get("group-by", "status"))
        group_by: list[str] = []
        for g in raw_groups:
            norm = g.lower().replace("-", "_")
            if norm in VALID_GROUP_BY:
                group_by.append(norm)
            else:
                logger.warning(
                    f"Unknown mdr-summary :group-by: '{g}', ignoring.",
                    location=(self.env.docname, self.lineno),
                    type="mdr",
                    subtype="option",
                )
        if not group_by:
            group_by = ["status"]

        show_chart_raw = str(self.options.get("show-chart", "false")).strip().lower()
        show_chart = show_chart_raw in {"", "1", "true", "yes", "on"}

        chart_type = str(self.options.get("chart-type", "bar")).strip().lower()
        if chart_type not in VALID_CHART_TYPES:
            chart_type = "bar"

        flt = DecisionFilter(
            statuses=parse_csv_list(self.options.get("status")),
            impacts=parse_csv_list(self.options.get("impact")),
            scopes=parse_csv_list(self.options.get("scope")),
            tags=parse_csv_list(self.options.get("tags")),
        )

        node = mdr_summary_node()
        node["group_by"] = group_by
        node["show_chart"] = show_chart
        node["chart_type"] = chart_type
        node["filter"] = flt
        node.line = self.lineno
        return [node]
