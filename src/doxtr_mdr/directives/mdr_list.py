"""Directive ``.. mdr-list::`` for rendering filtered, sorted decision views."""

from __future__ import annotations

from typing import Any, ClassVar

from docutils import nodes
from docutils.parsers.rst import directives
from sphinx.util import logging
from sphinx.util.docutils import SphinxDirective

from doxtr_mdr.constants import DEFAULT_COLUMNS, VALID_SORT_FIELDS
from doxtr_mdr.enums import ListFormat
from doxtr_mdr.fields import parse_csv_list, parse_date_safe, resolve_column_name
from doxtr_mdr.query import DecisionFilter

logger = logging.getLogger("doxtr_mdr")


def _parse_bool(raw: str | None, *, default: bool = False) -> bool:
    if raw is None:
        return default
    val = str(raw).strip().lower()
    if val in {"", "1", "true", "yes", "on"}:
        return True
    if val in {"0", "false", "no", "off"}:
        return False
    return default


class MdrListDirective(SphinxDirective):
    """Render a filtered and sorted table, card grid, or bullet list of decisions."""

    has_content = False
    required_arguments = 0
    optional_arguments = 0

    option_spec: ClassVar[dict[str, Any]] = {
        "status": directives.unchanged,
        "exclude-status": directives.unchanged,
        "impact": directives.unchanged,
        "scope": directives.unchanged,
        "decider": directives.unchanged,
        "tags": directives.unchanged,
        "decided-before": directives.unchanged,
        "decided-after": directives.unchanged,
        "revisit-before": directives.unchanged,
        "revisit-due": directives.unchanged,
        "search": directives.unchanged,
        "regex": directives.unchanged,
        "show-archived": directives.unchanged,
        "format": directives.unchanged,
        "sort": directives.unchanged,
        "order": directives.unchanged,
        "limit": directives.nonnegative_int,
        "columns": directives.unchanged,
        "searchable": directives.unchanged,
        "export-csv": directives.unchanged,
    }

    def run(self) -> list[nodes.Node]:
        from doxtr_mdr.config import get_config
        from doxtr_mdr.nodes import mdr_list_node

        cfg = self.config
        if not get_config(cfg, "enabled"):
            return []

        fmt_raw = str(self.options.get("format", ListFormat.TABLE.value)).strip().lower()
        if fmt_raw not in {f.value for f in ListFormat}:
            logger.warning(
                f"Invalid mdr-list :format: '{fmt_raw}', falling back to 'table'.",
                location=(self.env.docname, self.lineno),
                type="mdr",
                subtype="option",
            )
            fmt_raw = ListFormat.TABLE.value

        sort_fields: list[str] = []
        for s in parse_csv_list(self.options.get("sort", "decided_on")):
            norm_s = s.lower().replace("-", "_")
            if norm_s in VALID_SORT_FIELDS:
                sort_fields.append(norm_s)
            else:
                logger.warning(
                    f"Unknown mdr-list :sort: field '{s}', ignoring.",
                    location=(self.env.docname, self.lineno),
                    type="mdr",
                    subtype="option",
                )
        if not sort_fields:
            sort_fields = ["decided_on"]

        order_raw = str(self.options.get("order", "desc")).strip().lower()
        descending = order_raw != "asc"

        default_cols = list(get_config(cfg, "default_columns") or DEFAULT_COLUMNS)
        raw_cols = parse_csv_list(self.options.get("columns"))
        columns: list[str] = []
        for c in raw_cols or default_cols:
            resolved = resolve_column_name(c)
            if resolved and resolved not in columns:
                columns.append(resolved)
        if not columns:
            columns = list(DEFAULT_COLUMNS)

        regex_query = self.options.get("regex")
        search_query = regex_query or self.options.get("search")
        use_regex = bool(regex_query)

        flt = DecisionFilter(
            statuses=parse_csv_list(self.options.get("status")),
            exclude_statuses=parse_csv_list(self.options.get("exclude-status")),
            impacts=parse_csv_list(self.options.get("impact")),
            scopes=parse_csv_list(self.options.get("scope")),
            deciders=parse_csv_list(self.options.get("decider")),
            tags=parse_csv_list(self.options.get("tags")),
            decided_before=parse_date_safe(self.options.get("decided-before")),
            decided_after=parse_date_safe(self.options.get("decided-after")),
            revisit_before=parse_date_safe(self.options.get("revisit-before")),
            revisit_due_only=_parse_bool(self.options.get("revisit-due"), default=False),
            include_archived=_parse_bool(self.options.get("show-archived"), default=False),
            search=search_query,
            regex=use_regex,
        )

        searchable_default = bool(get_config(cfg, "searchable_lists"))
        searchable = _parse_bool(self.options.get("searchable"), default=searchable_default)
        export_csv_flag = _parse_bool(self.options.get("export-csv"), default=False)

        node = mdr_list_node()
        node["filter"] = flt
        node["format"] = fmt_raw
        node["sort"] = sort_fields
        node["descending"] = descending
        node["limit"] = self.options.get("limit")
        node["columns"] = columns
        node["searchable"] = searchable
        node["export_csv"] = export_csv_flag
        node["source_doc"] = self.env.docname
        node.line = self.lineno
        return [node]
