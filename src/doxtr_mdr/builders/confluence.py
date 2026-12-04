"""Confluence builder post-transform for doxtr-mdr nodes."""

from __future__ import annotations

from typing import Any

from docutils import nodes
from sphinx.transforms.post_transforms import SphinxPostTransform

from doxtr_mdr.constants import DEFAULT_COLUMNS, DEFAULT_IMPACT, DEFAULT_STATUS
from doxtr_mdr.enums import ListFormat
from doxtr_mdr.fields import BY_NAME, DecisionData, sanitize_html_id
from doxtr_mdr.query import DecisionFilter, filter_decisions, sort_decisions, summarize_decisions

_STATUS_LOZENGE_COLORS: dict[str, str] = {
    "accepted": "Green",
    "proposed": "Blue",
    "superseded": "Yellow",
    "deprecated": "Grey",
    "rejected": "Red",
}

_IMPACT_LOZENGE_COLORS: dict[str, str] = {
    "critical": "Red",
    "high": "Yellow",
    "medium": "Blue",
    "low": "Grey",
}


def _confluence_node_classes() -> tuple[Any, Any, Any]:
    from sphinxcontrib.confluencebuilder.nodes import (
        confluence_expand,
        confluence_panel,
        confluence_status_inline,
    )

    return confluence_panel, confluence_expand, confluence_status_inline


def _status_badge(label: str, color: str, *, subtle: bool = False) -> nodes.Node:
    _, _, confluence_status_inline = _confluence_node_classes()
    badge = confluence_status_inline(rawsource=label, text=label)
    badge.params["title"] = label
    if color:
        badge.params["color"] = color
    if subtle:
        badge.params["subtle"] = "true"
    return badge


def _decision_reference_or_text(
    builder: Any,
    source_doc: str,
    dec: DecisionData,
    label: str,
) -> nodes.Node:
    anchor = sanitize_html_id(dec.id)
    if dec.docname and builder is not None and hasattr(builder, "get_relative_uri"):
        try:
            rel = builder.get_relative_uri(source_doc, dec.docname)
            return nodes.reference(label, label, internal=True, refuri=f"{rel}#{anchor}")
        except Exception:  # noqa: BLE001
            pass
    return nodes.reference(label, label, internal=True, refuri=f"#{anchor}")


def _build_table(headers: list[str], body_rows: list[list[nodes.Node]]) -> nodes.table:
    table = nodes.table()
    tgroup = nodes.tgroup(cols=len(headers))
    table += tgroup
    colwidth = max(1, 100 // max(1, len(headers)))
    for _ in headers:
        tgroup += nodes.colspec(colwidth=colwidth)

    thead = nodes.thead()
    tgroup += thead
    head_row = nodes.row()
    thead += head_row
    for header in headers:
        entry = nodes.entry()
        entry += nodes.paragraph("", header)
        head_row += entry

    tbody = nodes.tbody()
    tgroup += tbody
    for row_cells in body_rows:
        row = nodes.row()
        tbody += row
        for cell in row_cells:
            entry = nodes.entry()
            if isinstance(cell, nodes.paragraph):
                entry += cell
            else:
                p = nodes.paragraph()
                p += cell
                entry += p
            row += entry
    return table


class MdrConfluenceTransform(SphinxPostTransform):
    """Transform custom ``mdr_*`` nodes into Confluence storage-friendly nodes."""

    default_priority = 500
    builders = ("confluence", "singleconfluence")

    def run(self, **kwargs: Any) -> None:
        from doxtr_mdr.nodes import (
            mdr_archive_node,
            mdr_list_node,
            mdr_node,
            mdr_ref,
            mdr_summary_node,
        )

        for node in reversed(list(self.document.findall(mdr_node))):
            node.replace_self(self._transform_decision_node(node))

        for node in list(self.document.findall(mdr_list_node)):
            node.replace_self(self._transform_list_node(node))

        for node in list(self.document.findall(mdr_summary_node)):
            node.replace_self(self._transform_summary_node(node))

        for node in list(self.document.findall(mdr_archive_node)):
            node.replace_self(self._transform_archive_node(node))

        for node in list(self.document.findall(mdr_ref)):
            node.replace_self(self._transform_ref_node(node))

    def _transform_decision_node(self, node: Any) -> nodes.Element:
        confluence_panel, confluence_expand, _ = _confluence_node_classes()
        dec: DecisionData | None = node.get("decision")
        if dec is None:
            return nodes.container()

        panel = confluence_panel("", ids=list(node.get("ids", [])))
        panel.params["title"] = f"[{dec.id}] {dec.title}".strip()

        badges = nodes.paragraph()
        badges += _status_badge(
            dec.status.upper(),
            _STATUS_LOZENGE_COLORS.get(dec.status.lower(), "Grey"),
        )
        badges += nodes.Text("  ")
        badges += _status_badge(
            dec.impact.upper(),
            _IMPACT_LOZENGE_COLORS.get(dec.impact.lower(), "Grey"),
            subtle=True,
        )
        panel += badges

        meta: list[str] = []
        if dec.decided_on:
            meta.append(f"Decided: {dec.decided_on}")
        if dec.scope:
            meta.append(f"Scope: {dec.scope}")
        if dec.deciders:
            meta.append("Deciders: " + ", ".join(dec.deciders))
        if dec.revisit_on:
            meta.append(f"Revisit: {dec.revisit_on}")
        if dec.tags:
            meta.append("Tags: " + ", ".join(dec.tags))
        if meta:
            panel += nodes.paragraph("", "  |  ".join(meta))

        if dec.context:
            panel += nodes.paragraph("", f"Context: {dec.context}")
        if dec.rationale:
            panel += nodes.paragraph("", f"Rationale: {dec.rationale}")
        if dec.alternatives:
            expand = confluence_expand(title="Alternatives considered")
            bullets = nodes.bullet_list()
            for alt in dec.alternatives:
                li = nodes.list_item()
                li += nodes.paragraph("", alt)
                bullets += li
            expand += bullets
            panel += expand
        if dec.consequences:
            panel += nodes.paragraph("", f"Consequences: {dec.consequences}")

        for child in list(node.children):
            panel += child
        return panel

    def _transform_list_node(self, node: Any) -> list[nodes.Node]:
        from doxtr_mdr.collectors import get_mdr_env

        mdr_env = get_mdr_env(self.env)
        ordered = sort_decisions(
            filter_decisions(mdr_env.all_decisions.values(), node.get("filter")),
            node.get("sort") or ["decided_on"],
            descending=bool(node.get("descending", True)),
        )
        limit = node.get("limit")
        if isinstance(limit, int) and limit >= 0:
            ordered = ordered[:limit]

        if not ordered:
            return [nodes.paragraph("", "No micro decisions match the specified criteria.")]

        source_doc = str(self.env.docname or "")
        builder = getattr(self.app, "builder", None)
        fmt = str(node.get("format") or ListFormat.TABLE.value)

        if fmt == ListFormat.LIST.value:
            bullets = nodes.bullet_list()
            for dec in ordered:
                li = nodes.list_item()
                p = nodes.paragraph()
                p += _decision_reference_or_text(builder, source_doc, dec, f"{dec.id}: {dec.title}")
                p += nodes.Text("  ")
                p += _status_badge(
                    dec.status.upper(),
                    _STATUS_LOZENGE_COLORS.get(dec.status.lower(), "Grey"),
                )
                p += nodes.Text("  ")
                p += _status_badge(
                    dec.impact.upper(),
                    _IMPACT_LOZENGE_COLORS.get(dec.impact.lower(), "Grey"),
                    subtle=True,
                )
                li += p
                bullets += li
            return [bullets]

        cols = list(node.get("columns") or DEFAULT_COLUMNS)
        headers = [BY_NAME[c].label if c in BY_NAME else c.replace("_", " ").title() for c in cols]
        rows: list[list[nodes.Node]] = []
        for dec in ordered:
            row_cells: list[nodes.Node] = []
            for col in cols:
                if col == "id":
                    row_cells.append(_decision_reference_or_text(builder, source_doc, dec, dec.id))
                elif col == "title":
                    row_cells.append(
                        _decision_reference_or_text(builder, source_doc, dec, dec.title)
                    )
                elif col == "status":
                    st = dec.status or DEFAULT_STATUS
                    row_cells.append(
                        _status_badge(st.upper(), _STATUS_LOZENGE_COLORS.get(st.lower(), "Grey"))
                    )
                elif col == "impact":
                    imp = dec.impact or DEFAULT_IMPACT
                    row_cells.append(
                        _status_badge(
                            imp.upper(),
                            _IMPACT_LOZENGE_COLORS.get(imp.lower(), "Grey"),
                            subtle=True,
                        )
                    )
                else:
                    val = getattr(dec, col, None)
                    text = (
                        ", ".join(str(x) for x in val) if isinstance(val, list) else str(val or "")
                    )
                    row_cells.append(nodes.Text(text))
            rows.append(row_cells)
        return [_build_table(headers, rows)]

    def _transform_summary_node(self, node: Any) -> list[nodes.Node]:
        from doxtr_mdr.collectors import get_mdr_env

        confluence_panel, _, _ = _confluence_node_classes()
        mdr_env = get_mdr_env(self.env)
        filtered = filter_decisions(mdr_env.all_decisions.values(), node.get("filter"))
        if not filtered:
            return [nodes.paragraph("", "No micro decisions found.")]

        panel = confluence_panel()
        panel.params["title"] = f"Decision Summary ({len(filtered)} total)"
        for gb in list(node.get("group_by") or ["status"]):
            summary = summarize_decisions(filtered, group_by=gb)
            rows = [
                [nodes.Text(g.key), nodes.Text(str(g.count)), nodes.Text(f"{g.percentage}%")]
                for g in summary.groups
            ]
            panel += _build_table([gb.replace("_", " ").title(), "Count", "Share"], rows)
        return [panel]

    def _transform_archive_node(self, node: Any) -> list[nodes.Node]:
        from doxtr_mdr.collectors import get_mdr_env

        _, confluence_expand, _ = _confluence_node_classes()
        mdr_env = get_mdr_env(self.env)
        archived = sort_decisions(
            filter_decisions(mdr_env.all_decisions.values(), DecisionFilter(only_archived=True)),
            node.get("sort") or "decided_on",
            descending=bool(node.get("descending", True)),
        )
        if not archived:
            return [nodes.paragraph("", "No archived micro decisions.")]
        expand = confluence_expand(title=f"Archived Decisions ({len(archived)})")
        rows = [
            [
                nodes.Text(d.id),
                nodes.Text(d.title),
                _status_badge(
                    d.status.upper(), _STATUS_LOZENGE_COLORS.get(d.status.lower(), "Grey")
                ),
                _status_badge(
                    d.impact.upper(),
                    _IMPACT_LOZENGE_COLORS.get(d.impact.lower(), "Grey"),
                    subtle=True,
                ),
                nodes.Text(d.archived_on or ""),
            ]
            for d in archived
        ]
        expand += _build_table(["ID", "Title", "Status", "Impact", "Archived On"], rows)
        return [expand]

    def _transform_ref_node(self, node: Any) -> nodes.Node:
        target = str(node.get("decision_id") or node.astext())
        anchor = sanitize_html_id(target)
        ref = nodes.reference("", "", internal=True, refuri=f"#{anchor}", classes=["mdr-ref"])
        ref += nodes.Text(node.astext() or target)
        return ref
