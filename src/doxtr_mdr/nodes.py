"""Custom docutils nodes and HTML, LaTeX, EPUB, and Markdown visitors for doxtr-mdr."""

from __future__ import annotations

import math
import posixpath
from typing import TYPE_CHECKING, Any

from docutils import nodes

from doxtr_mdr.constants import (
    DEFAULT_COLUMNS,
    IMPACT_COLORS,
    IMPACT_ORDER,
    STATUS_COLORS,
    STATUS_ORDER,
)
from doxtr_mdr.enums import LatexLayout, ListFormat
from doxtr_mdr.fields import BY_NAME, DecisionData, sanitize_html_id
from doxtr_mdr.query import DecisionFilter, filter_decisions, sort_decisions, summarize_decisions
from doxtr_mdr.template_loader import render_html_template
from doxtr_mdr.utils import escape_html, escape_latex

if TYPE_CHECKING:
    from doxtr_mdr.collectors import MdrEnvironment

LATEX_COLUMN_SPECS: dict[str, str] = {
    "id": r"l",
    "title": r"p{5cm}",
    "status": r"c",
    "impact": r"c",
    "scope": r"l",
    "decided_on": r"c",
    "revisit_on": r"c",
    "deciders": r"p{3cm}",
    "tags": r"p{3cm}",
    "rationale": r"p{5cm}",
}

_BOX_ENVS: dict[str, str] = {
    "proposed": "mdrboxproposed",
    "accepted": "mdrboxaccepted",
    "superseded": "mdrboxsuperseded",
    "deprecated": "mdrboxdeprecated",
    "rejected": "mdrboxrejected",
}

_COMPACT_BOX_ENVS: dict[str, str] = {
    "proposed": "mdrboxcompactproposed",
    "accepted": "mdrboxcompactaccepted",
    "superseded": "mdrboxcompactsuperseded",
    "deprecated": "mdrboxcompactdeprecated",
    "rejected": "mdrboxcompactrejected",
}


class mdr_node(nodes.General, nodes.Element):  # type: ignore[misc]
    """Node representing an inline ``.. mdr::`` decision directive."""


class mdr_list_node(nodes.General, nodes.Element):  # type: ignore[misc]
    """Node representing a ``.. mdr-list::`` directive."""


class mdr_summary_node(nodes.General, nodes.Element):  # type: ignore[misc]
    """Node representing a ``.. mdr-summary::`` directive."""


class mdr_archive_node(nodes.General, nodes.Element):  # type: ignore[misc]
    """Node representing a ``.. mdr-archive::`` directive."""


class mdr_ref(nodes.Inline, nodes.TextElement):  # type: ignore[misc]
    """Inline cross-reference node for ``:mdr:``."""


def _get_mdr_env_from_translator(translator: Any) -> MdrEnvironment | None:
    from doxtr_mdr.collectors import get_mdr_env

    builder = getattr(translator, "builder", None)
    env = getattr(builder, "env", None)
    if env is None:
        return None
    return get_mdr_env(env)


def _decision_href(translator: Any, source_doc: str, decision: DecisionData) -> str | None:
    anchor = sanitize_html_id(decision.id)
    if not decision.docname:
        return f"#{anchor}"
    builder = getattr(translator, "builder", None)
    if builder is not None and hasattr(builder, "get_relative_uri"):
        try:
            rel = builder.get_relative_uri(source_doc, decision.docname)
            return f"{rel}#{anchor}"
        except Exception:  # noqa: BLE001
            pass
    return f"#{anchor}"


def _format_display_cell(decision: DecisionData, col: str) -> str:
    val = getattr(decision, col, None)
    if val is None or val == "" or val == []:
        return "—"
    if isinstance(val, list):
        return ", ".join(str(x) for x in val)
    return str(val)


def _build_list_context(
    translator: Any,
    node: mdr_list_node,
    decisions: list[DecisionData],
) -> dict[str, Any]:
    columns_raw: list[str] = list(node.get("columns") or DEFAULT_COLUMNS)
    source_doc = str(
        node.get("source_doc") or getattr(translator.builder, "current_docname", "") or ""
    )
    cols_meta = [
        {"key": c, "label": BY_NAME[c].label if c in BY_NAME else c.replace("_", " ").title()}
        for c in columns_raw
    ]

    rows: list[dict[str, Any]] = []
    status_opts: set[str] = set()
    impact_opts: set[str] = set()

    for dec in decisions:
        status_opts.add(dec.status)
        impact_opts.add(dec.impact)
        href = _decision_href(translator, source_doc, dec)
        cells: list[dict[str, Any]] = []
        for c in columns_raw:
            if c in {"id", "title"}:
                cells.append(
                    {
                        "key": c,
                        "text": str(getattr(dec, c, "") or ""),
                        "href": href,
                        "badge_kind": None,
                        "tags": None,
                        "raw": "",
                    }
                )
            elif c == "status":
                cells.append(
                    {
                        "key": c,
                        "text": dec.status,
                        "href": None,
                        "badge_kind": "status",
                        "tags": None,
                        "raw": dec.status.lower(),
                    }
                )
            elif c == "impact":
                cells.append(
                    {
                        "key": c,
                        "text": dec.impact,
                        "href": None,
                        "badge_kind": "impact",
                        "tags": None,
                        "raw": dec.impact.lower(),
                    }
                )
            elif c == "tags":
                cells.append(
                    {
                        "key": c,
                        "text": ", ".join(dec.tags),
                        "href": None,
                        "badge_kind": None,
                        "tags": list(dec.tags),
                        "raw": "",
                    }
                )
            else:
                cells.append(
                    {
                        "key": c,
                        "text": _format_display_cell(dec, c),
                        "href": None,
                        "badge_kind": None,
                        "tags": None,
                        "raw": "",
                    }
                )

        search_blob = " ".join(
            [
                dec.id,
                dec.title,
                dec.status,
                dec.impact,
                dec.scope or "",
                dec.rationale,
                dec.context,
                dec.consequences,
                " ".join(dec.tags),
                " ".join(dec.deciders),
                " ".join(dec.alternatives),
                dec.body,
            ]
        ).lower()

        rows.append(
            {
                "id": dec.id,
                "title": dec.title,
                "status": dec.status,
                "impact": dec.impact,
                "status_rank": STATUS_ORDER.get(dec.status.lower(), -1),
                "impact_rank": IMPACT_ORDER.get(dec.impact.lower(), -1),
                "scope": dec.scope,
                "decided_on": dec.decided_on,
                "revisit_on": dec.revisit_on,
                "deciders": list(dec.deciders),
                "tags": list(dec.tags),
                "rationale": dec.rationale,
                "href": href,
                "cells": cells,
                "search_blob": search_blob,
            }
        )

    csv_href: str | None = None
    if node.get("export_csv"):
        doc_dir = posixpath.dirname(source_doc) or "."
        csv_href = posixpath.relpath("_static/mdr-decisions.csv", doc_dir)

    return {
        "view_mode": str(node.get("format") or ListFormat.TABLE.value),
        "searchable": bool(node.get("searchable", True)),
        "columns": cols_meta,
        "rows": rows,
        "status_options": sorted(status_opts),
        "impact_options": sorted(impact_opts, key=lambda x: IMPACT_ORDER.get(x, -1), reverse=True),
        "csv_href": csv_href,
    }


def _render_card_html_fallback(dec: DecisionData) -> str:
    """Pure-Python fallback HTML renderer for a single decision card."""
    is_due = dec.is_revisit_due()
    parts: list[str] = [
        f'<div class="mdr-card mdr-card-inline mdr-status-{escape_html(dec.status)} mdr-impact-{escape_html(dec.impact)}">',
        '<div class="mdr-card-header">',
        f'<span class="mdr-card-id">{escape_html(dec.id)}</span>',
        f'<span class="mdr-card-title-inline">{escape_html(dec.title)}</span>',
        '<span class="mdr-card-badges">',
        f'<span class="mdr-badge mdr-status-{escape_html(dec.status)}">{escape_html(dec.status)}</span>',
        f'<span class="mdr-badge mdr-impact-{escape_html(dec.impact)}">{escape_html(dec.impact)}</span>',
        "</span></div>",
        '<div class="mdr-card-meta">',
    ]
    if dec.decided_on:
        parts.append(
            f'<span class="mdr-meta-item"><strong>Decided:</strong> {escape_html(dec.decided_on)}</span>'
        )
    if dec.scope:
        parts.append(
            f'<span class="mdr-meta-item"><strong>Scope:</strong> {escape_html(dec.scope)}</span>'
        )
    if dec.deciders:
        parts.append(
            f'<span class="mdr-meta-item"><strong>Deciders:</strong> {escape_html(", ".join(dec.deciders))}</span>'
        )
    if dec.revisit_on:
        cls = "mdr-meta-item mdr-revisit-due" if is_due else "mdr-meta-item"
        parts.append(
            f'<span class="{cls}"><strong>Revisit:</strong> {escape_html(dec.revisit_on)}</span>'
        )
    if dec.supersedes:
        parts.append(
            f'<span class="mdr-meta-item"><strong>Supersedes:</strong> {escape_html(", ".join(dec.supersedes))}</span>'
        )
    if dec.superseded_by:
        parts.append(
            f'<span class="mdr-meta-item"><strong>Superseded by:</strong> {escape_html(", ".join(dec.superseded_by))}</span>'
        )
    if dec.related:
        parts.append(
            f'<span class="mdr-meta-item"><strong>Related:</strong> {escape_html(", ".join(dec.related))}</span>'
        )
    parts.append("</div>")
    if dec.tags:
        tags_html = "".join(f'<span class="mdr-tag">{escape_html(t)}</span>' for t in dec.tags)
        parts.append(f'<div class="mdr-tags">{tags_html}</div>')
    if dec.context:
        parts.append(
            f'<div class="mdr-section"><strong>Context:</strong> {escape_html(dec.context)}</div>'
        )
    if dec.rationale:
        parts.append(
            f'<div class="mdr-section"><strong>Rationale:</strong> {escape_html(dec.rationale)}</div>'
        )
    if dec.alternatives:
        alts = "".join(f"<li>{escape_html(a)}</li>" for a in dec.alternatives)
        parts.append(
            f'<div class="mdr-section"><strong>Alternatives considered:</strong><ul>{alts}</ul></div>'
        )
    if dec.consequences:
        parts.append(
            f'<div class="mdr-section"><strong>Consequences:</strong> {escape_html(dec.consequences)}</div>'
        )
    parts.append("</div>")
    return "".join(parts)


def _render_list_html_fallback(ctx: dict[str, Any]) -> str:
    """Pure-Python fallback HTML renderer for ``mdr-list``."""
    view_mode = ctx["view_mode"]
    rows = ctx["rows"]
    columns = ctx["columns"]

    searchable_str = "true" if ctx["searchable"] else "false"
    parts: list[str] = [
        (
            f'<div class="mdr-list-wrapper" data-mdr-list="true" data-mdr-default-view="{escape_html(view_mode)}" '
            f'data-mdr-searchable="{searchable_str}">'
        )
    ]
    if ctx["searchable"]:
        s_opts = "".join(
            f'<option value="{escape_html(s)}">{escape_html(s)}</option>'
            for s in ctx["status_options"]
        )
        i_opts = "".join(
            f'<option value="{escape_html(i)}">{escape_html(i)}</option>'
            for i in ctx["impact_options"]
        )
        t_active = " is-active" if view_mode == "table" else ""
        c_active = " is-active" if view_mode == "cards" else ""
        csv_link = (
            f'<a class="mdr-btn-export" href="{escape_html(ctx["csv_href"])}" download="mdr-decisions.csv">CSV</a>'
            if ctx["csv_href"]
            else ""
        )
        parts.append(
            '<div class="mdr-list-toolbar">'
            '<input type="search" class="mdr-search-input" placeholder="Search decisions..." aria-label="Search decisions" />'
            f'<select class="mdr-filter-status" aria-label="Filter by status"><option value="">All statuses</option>{s_opts}</select>'
            f'<select class="mdr-filter-impact" aria-label="Filter by impact"><option value="">All impacts</option>{i_opts}</select>'
            '<div class="mdr-view-switch" role="group" aria-label="View mode">'
            f'<button type="button" class="mdr-btn-view{t_active}" data-view="table">Table</button>'
            f'<button type="button" class="mdr-btn-view{c_active}" data-view="cards">Cards</button>'
            "</div>"
            f"{csv_link}"
            f'<span class="mdr-list-count">{len(rows)} decisions</span>'
            "</div>"
        )

    t_hidden = "" if view_mode == "table" else " hidden"
    parts.append(
        f'<div class="mdr-view-panel mdr-panel-table"{t_hidden}><div class="mdr-table-scroll">'
    )
    parts.append('<table class="mdr-table docutils align-default"><thead><tr>')
    for col in columns:
        parts.append(
            f'<th class="mdr-th-sortable" data-sort-col="{escape_html(col["key"])}">{escape_html(col["label"])}</th>'
        )
    parts.append("</tr></thead><tbody>")
    for row in rows:
        parts.append(
            f'<tr class="mdr-row mdr-status-{escape_html(row["status"])} mdr-impact-{escape_html(row["impact"])}" '
            f'data-status="{escape_html(row["status"])}" data-impact="{escape_html(row["impact"])}" '
            f'data-search="{escape_html(row["search_blob"])}" '
            f'data-sort-id="{escape_html(row["id"])}" data-sort-title="{escape_html(row["title"])}" '
            f'data-sort-status="{row["status_rank"]}" data-sort-impact="{row["impact_rank"]}" '
            f'data-sort-scope="{escape_html(row["scope"] or "")}" '
            f'data-sort-decided_on="{escape_html(row["decided_on"] or "")}" '
            f'data-sort-revisit_on="{escape_html(row["revisit_on"] or "")}">'
        )
        for cell in row["cells"]:
            if cell["href"]:
                inner = f'<a class="mdr-link" href="{escape_html(cell["href"])}">{escape_html(cell["text"])}</a>'
            elif cell["badge_kind"]:
                inner = (
                    f'<span class="mdr-badge mdr-{escape_html(cell["badge_kind"])}-{escape_html(cell["raw"])}">'
                    f"{escape_html(cell['text'])}</span>"
                )
            elif cell["tags"]:
                inner = (
                    '<span class="mdr-tags">'
                    + "".join(
                        f'<span class="mdr-tag">{escape_html(t)}</span>' for t in cell["tags"]
                    )
                    + "</span>"
                )
            else:
                inner = escape_html(cell["text"])
            parts.append(f'<td class="mdr-col-{escape_html(cell["key"])}">{inner}</td>')
        parts.append("</tr>")
    parts.append("</tbody></table></div></div>")

    c_hidden = "" if view_mode == "cards" else " hidden"
    parts.append(
        f'<div class="mdr-view-panel mdr-panel-cards"{c_hidden}><div class="mdr-cards-grid">'
    )
    for row in rows:
        id_html = (
            f'<a href="{escape_html(row["href"])}">{escape_html(row["id"])}</a>'
            if row["href"]
            else escape_html(row["id"])
        )
        title_html = (
            f'<a href="{escape_html(row["href"])}">{escape_html(row["title"])}</a>'
            if row["href"]
            else escape_html(row["title"])
        )
        meta: list[str] = []
        if row["scope"]:
            meta.append(
                f'<span class="mdr-meta-item"><strong>Scope:</strong> {escape_html(row["scope"])}</span>'
            )
        if row["decided_on"]:
            meta.append(
                f'<span class="mdr-meta-item"><strong>Decided:</strong> {escape_html(row["decided_on"])}</span>'
            )
        if row["deciders"]:
            meta.append(
                f'<span class="mdr-meta-item"><strong>Deciders:</strong> {escape_html(", ".join(row["deciders"]))}</span>'
            )
        if row["revisit_on"]:
            meta.append(
                f'<span class="mdr-meta-item"><strong>Revisit:</strong> {escape_html(row["revisit_on"])}</span>'
            )
        rat_html = (
            f'<p class="mdr-card-rationale">{escape_html(row["rationale"])}</p>'
            if row["rationale"]
            else ""
        )
        tags_html = (
            '<div class="mdr-tags">'
            + "".join(f'<span class="mdr-tag">{escape_html(t)}</span>' for t in row["tags"])
            + "</div>"
            if row["tags"]
            else ""
        )
        parts.append(
            f'<article class="mdr-card mdr-status-{escape_html(row["status"])} mdr-impact-{escape_html(row["impact"])}" '
            f'data-status="{escape_html(row["status"])}" data-impact="{escape_html(row["impact"])}" '
            f'data-search="{escape_html(row["search_blob"])}">'
            f'<header class="mdr-card-header"><span class="mdr-card-id">{id_html}</span>'
            f'<span class="mdr-card-badges"><span class="mdr-badge mdr-status-{escape_html(row["status"])}">{escape_html(row["status"])}</span>'
            f'<span class="mdr-badge mdr-impact-{escape_html(row["impact"])}">{escape_html(row["impact"])}</span></span></header>'
            f'<h4 class="mdr-card-title">{title_html}</h4>'
            f'<div class="mdr-card-meta">{"".join(meta)}</div>'
            f"{rat_html}{tags_html}</article>"
        )
    parts.append("</div></div></div>")
    return "".join(parts)


# ============================================================================
# HTML Visitors
# ============================================================================


def visit_mdr_node_html(self: Any, node: mdr_node) -> None:
    dec: DecisionData | None = node.get("decision")
    if dec is None:
        return
    anchor = sanitize_html_id(dec.id)
    srcdir = getattr(self.builder, "srcdir", None)
    rendered = render_html_template(
        "mdr-card.html",
        {"d": dec, "is_revisit_due": dec.is_revisit_due()},
        srcdir=srcdir,
    )
    if rendered is None:
        rendered = _render_card_html_fallback(dec)

    self.body.append(f'<div id="{escape_html(anchor)}" class="mdr-decision-anchor">')
    # Inject body inside card before closing </div> if present
    if node.children and rendered.rstrip().endswith("</div>"):
        head = rendered.rstrip()[:-6]
        self.body.append(head)
        self.body.append('<div class="mdr-body">')
    else:
        self.body.append(rendered)
        if node.children:
            self.body.append('<div class="mdr-body">')


def depart_mdr_node_html(self: Any, node: mdr_node) -> None:
    if node.children:
        self.body.append("</div></div>")
    self.body.append("</div>")


def visit_mdr_list_node_html(self: Any, node: mdr_list_node) -> None:
    mdr_env = _get_mdr_env_from_translator(self)
    all_decs = list(mdr_env.all_decisions.values()) if mdr_env else []
    flt: DecisionFilter | None = node.get("filter")
    filtered = filter_decisions(all_decs, flt)
    ordered = sort_decisions(
        filtered,
        node.get("sort") or ["decided_on"],
        descending=bool(node.get("descending", True)),
    )
    limit = node.get("limit")
    if isinstance(limit, int) and limit >= 0:
        ordered = ordered[:limit]

    if not ordered:
        self.body.append(
            '<p class="mdr-empty">No micro decisions match the specified criteria.</p>'
        )
        raise nodes.SkipNode

    fmt = str(node.get("format") or ListFormat.TABLE.value)
    if fmt == ListFormat.LIST.value:
        source_doc = str(
            node.get("source_doc") or getattr(self.builder, "current_docname", "") or ""
        )
        self.body.append('<ul class="mdr-simple-list">')
        for dec in ordered:
            href = _decision_href(self, source_doc, dec)
            link = f'<a href="{escape_html(href)}"><strong>{escape_html(dec.id)}</strong>: {escape_html(dec.title)}</a>'
            date_html = (
                f' <span class="mdr-muted">({escape_html(dec.decided_on)})</span>'
                if dec.decided_on
                else ""
            )
            self.body.append(
                f'<li class="mdr-list-item">{link} '
                f'<span class="mdr-badge mdr-status-{escape_html(dec.status)}">{escape_html(dec.status)}</span> '
                f'<span class="mdr-badge mdr-impact-{escape_html(dec.impact)}">{escape_html(dec.impact)}</span>'
                f"{date_html}"
                "</li>"
            )
        self.body.append("</ul>")
        raise nodes.SkipNode

    ctx = _build_list_context(self, node, ordered)
    srcdir = getattr(self.builder, "srcdir", None)
    rendered = render_html_template("mdr-list.html", ctx, srcdir=srcdir)
    if rendered is None:
        rendered = _render_list_html_fallback(ctx)
    self.body.append(rendered)
    raise nodes.SkipNode


def depart_mdr_list_node_html(self: Any, node: mdr_list_node) -> None:
    pass


def _render_summary_svg(
    groups: list[Any],
    group_by: str,
    chart_type: str,
    *,
    theme_ctx: Any = None,
) -> str:
    """Render an accessible zero-dependency inline SVG bar or pie chart."""
    if not groups:
        return ""

    palette = ["#0a58ca", "#157347", "#b45309", "#c82333", "#6f42c1", "#59636e", "#0dcaf0"]
    adapt_fn = None
    if theme_ctx is not None:
        try:
            from doxtr_theme_core import adapt_series_colors

            adapt_fn = adapt_series_colors
        except ImportError:
            adapt_fn = None

    def _color_for(key: str, idx: int) -> str:
        low = key.lower()
        if group_by == "status" and low in STATUS_COLORS:
            base = STATUS_COLORS[low]
        elif group_by == "impact" and low in IMPACT_COLORS:
            base = IMPACT_COLORS[low]
        else:
            base = palette[idx % len(palette)]
        if adapt_fn is not None and theme_ctx is not None:
            try:
                return str(adapt_fn([base], theme_ctx, min_contrast=3.0)[0])
            except Exception:
                return base
        return base

    if chart_type == "pie":
        total = sum(g.count for g in groups) or 1
        cx, cy, r = 90, 90, 72
        angle = -math.pi / 2
        slices: list[str] = []
        legend: list[str] = []
        for idx, g in enumerate(groups):
            color = _color_for(g.key, idx)
            frac = g.count / total
            sweep = frac * 2 * math.pi
            if frac >= 0.9999:
                slices.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{color}" />')
            else:
                x1 = cx + r * math.cos(angle)
                y1 = cy + r * math.sin(angle)
                angle2 = angle + sweep
                x2 = cx + r * math.cos(angle2)
                y2 = cy + r * math.sin(angle2)
                large = 1 if sweep > math.pi else 0
                d_attr = (
                    f"M {cx} {cy} L {x1:.2f} {y1:.2f} A {r} {r} 0 {large} 1 {x2:.2f} {y2:.2f} Z"
                )
                slices.append(f'<path d="{d_attr}" fill="{color}" />')
                angle = angle2
            ly = 24 + idx * 22
            legend.append(
                f'<rect x="190" y="{ly - 10}" width="12" height="12" rx="2" fill="{color}" />'
                f'<text x="208" y="{ly}" font-size="12" fill="currentColor">{escape_html(g.key)} ({g.count})</text>'
            )
        height = max(185, 32 + len(groups) * 22)
        return (
            f'<svg class="mdr-chart-svg" viewBox="0 0 380 {height}" width="380" height="{height}" role="img" '
            f'aria-label="Decisions by {escape_html(group_by)}">{"".join(slices)}{"".join(legend)}</svg>'
        )

    max_count = max(g.count for g in groups) or 1
    bar_w_max = 220
    row_h = 28
    height = 20 + len(groups) * row_h
    bars: list[str] = []
    for idx, g in enumerate(groups):
        y = 14 + idx * row_h
        w = max(4, int((g.count / max_count) * bar_w_max))
        color = _color_for(g.key, idx)
        bars.append(
            f'<text x="4" y="{y + 13}" font-size="12" fill="currentColor">{escape_html(g.key)}</text>'
            f'<rect x="115" y="{y}" width="{w}" height="18" rx="3" fill="{color}" />'
            f'<text x="{122 + w}" y="{y + 13}" font-size="12" fill="currentColor">{g.count} ({g.percentage}%)</text>'
        )
    return (
        f'<svg class="mdr-chart-svg" viewBox="0 0 420 {height}" width="420" height="{height}" role="img" '
        f'aria-label="Decisions by {escape_html(group_by)}">{"".join(bars)}</svg>'
    )


def visit_mdr_summary_node_html(self: Any, node: mdr_summary_node) -> None:
    mdr_env = _get_mdr_env_from_translator(self)
    all_decs = list(mdr_env.all_decisions.values()) if mdr_env else []
    filtered = filter_decisions(all_decs, node.get("filter"))
    group_by_list: list[str] = list(node.get("group_by") or ["status"])
    show_chart = bool(node.get("show_chart", False))
    chart_type = str(node.get("chart_type") or "bar")

    builder = getattr(self, "builder", None)
    cfg = getattr(builder, "config", None) if builder is not None else None
    dual = False
    light_ctx = dark_ctx = active_ctx = None
    try:
        from doxtr_theme_core import (
            resolve_active_image_theme_context,
            resolve_image_theme_contexts,
            should_emit_dual_theme_images,
        )

        if cfg is not None and builder is not None and should_emit_dual_theme_images(builder, cfg):
            dual = True
            light_ctx, dark_ctx = resolve_image_theme_contexts(cfg)
        elif cfg is not None:
            active_ctx = resolve_active_image_theme_context(cfg)
    except ImportError:
        pass

    parts: list[str] = ['<div class="mdr-summary">']
    for gb in group_by_list:
        summary = summarize_decisions(filtered, group_by=gb)
        parts.append(
            f'<div class="mdr-summary-block"><h4>Decisions by {escape_html(gb.title())} (Total: {summary.total})</h4>'
        )
        if summary.revisit_due_count:
            parts.append(
                f'<p class="mdr-revisit-alert"><strong>Revisit due:</strong> {summary.revisit_due_count}</p>'
            )
        if show_chart and summary.groups:
            if dual and light_ctx is not None and dark_ctx is not None:
                svg_l = _render_summary_svg(summary.groups, gb, chart_type, theme_ctx=light_ctx)
                svg_d = _render_summary_svg(summary.groups, gb, chart_type, theme_ctx=dark_ctx)
                parts.append(
                    f'<div class="mdr-chart">'
                    f'<div class="doxtr-img-light">{svg_l}</div>'
                    f'<div class="doxtr-img-dark">{svg_d}</div>'
                    f"</div>"
                )
            else:
                parts.append(
                    f'<div class="mdr-chart">{_render_summary_svg(summary.groups, gb, chart_type, theme_ctx=active_ctx)}</div>'
                )
        parts.append(
            '<table class="mdr-table mdr-summary-table docutils align-default"><thead><tr>'
        )
        parts.append(f"<th>{escape_html(gb.title())}</th><th>Count</th><th>Share</th>")
        parts.append("</tr></thead><tbody>")
        for g in summary.groups:
            parts.append(
                f"<tr><td>{escape_html(g.key)}</td><td>{g.count}</td><td>{g.percentage}%</td></tr>"
            )
        parts.append("</tbody></table></div>")
    parts.append("</div>")
    self.body.append("".join(parts))
    raise nodes.SkipNode


def depart_mdr_summary_node_html(self: Any, node: mdr_summary_node) -> None:
    pass


def visit_mdr_archive_node_html(self: Any, node: mdr_archive_node) -> None:
    mdr_env = _get_mdr_env_from_translator(self)
    all_decs = list(mdr_env.all_decisions.values()) if mdr_env else []
    archived = filter_decisions(all_decs, DecisionFilter(only_archived=True))
    ordered = sort_decisions(
        archived,
        node.get("sort") or "decided_on",
        descending=bool(node.get("descending", True)),
    )
    if not ordered:
        self.body.append('<p class="mdr-empty">No archived micro decisions.</p>')
        raise nodes.SkipNode

    rows_html = "".join(
        f"<tr><td>{escape_html(d.id)}</td><td>{escape_html(d.title)}</td>"
        f'<td><span class="mdr-badge mdr-status-{escape_html(d.status)}">{escape_html(d.status)}</span></td>'
        f"<td>{escape_html(d.impact)}</td><td>{escape_html(d.archived_on or '—')}</td></tr>"
        for d in ordered
    )
    self.body.append(
        '<table class="mdr-table mdr-archive-table docutils align-default">'
        "<thead><tr><th>ID</th><th>Title</th><th>Status</th><th>Impact</th><th>Archived On</th></tr></thead>"
        f"<tbody>{rows_html}</tbody></table>"
    )
    raise nodes.SkipNode


def depart_mdr_archive_node_html(self: Any, node: mdr_archive_node) -> None:
    pass


def visit_mdr_ref_html(self: Any, node: mdr_ref) -> None:
    self.body.append('<span class="mdr-ref-inline">')


def depart_mdr_ref_html(self: Any, node: mdr_ref) -> None:
    self.body.append("</span>")


# ============================================================================
# EPUB Visitors (EPUB3-safe: static HTML, no scripts or interactive toolbars)
# ============================================================================


def visit_mdr_list_node_epub(self: Any, node: mdr_list_node) -> None:
    mdr_env = _get_mdr_env_from_translator(self)
    all_decs = list(mdr_env.all_decisions.values()) if mdr_env else []
    ordered = sort_decisions(
        filter_decisions(all_decs, node.get("filter")),
        node.get("sort") or ["decided_on"],
        descending=bool(node.get("descending", True)),
    )
    limit = node.get("limit")
    if isinstance(limit, int) and limit >= 0:
        ordered = ordered[:limit]

    if not ordered:
        self.body.append(
            '<p class="mdr-empty">No micro decisions match the specified criteria.</p>'
        )
        raise nodes.SkipNode

    fmt = str(node.get("format") or ListFormat.TABLE.value)
    if fmt == ListFormat.CARDS.value:
        self.body.append('<div class="mdr-cards-grid">')
        for dec in ordered:
            self.body.append(_render_card_html_fallback(dec))
        self.body.append("</div>")
        raise nodes.SkipNode

    if fmt == ListFormat.LIST.value:
        self.body.append('<ul class="mdr-simple-list">')
        for dec in ordered:
            self.body.append(
                f"<li><strong>{escape_html(dec.id)}</strong>: {escape_html(dec.title)} "
                f"({escape_html(dec.status)}, {escape_html(dec.impact)})</li>"
            )
        self.body.append("</ul>")
        raise nodes.SkipNode

    cols = list(node.get("columns") or DEFAULT_COLUMNS)
    headers = "".join(
        f"<th>{escape_html(BY_NAME[c].label if c in BY_NAME else c)}</th>" for c in cols
    )
    body_rows = []
    for dec in ordered:
        cells = "".join(f"<td>{escape_html(_format_display_cell(dec, c))}</td>" for c in cols)
        body_rows.append(f"<tr>{cells}</tr>")
    self.body.append(
        f'<table class="mdr-table"><thead><tr>{headers}</tr></thead><tbody>{"".join(body_rows)}</tbody></table>'
    )
    raise nodes.SkipNode


# ============================================================================
# LaTeX Visitors
# ============================================================================


def _resolve_latex_box_env(status: str, layout: str) -> str:
    low_status = status.lower()
    if layout == LatexLayout.COMPACT.value:
        return _COMPACT_BOX_ENVS.get(low_status, "mdrboxcompact")
    return _BOX_ENVS.get(low_status, "mdrbox")


def visit_mdr_node_latex(self: Any, node: mdr_node) -> None:
    from doxtr_mdr.config import get_config

    dec: DecisionData | None = node.get("decision")
    if dec is None:
        return

    cfg = getattr(getattr(self, "builder", None), "config", None)
    global_layout = (
        str(get_config(cfg, "latex_layout") or LatexLayout.DEFAULT.value)
        if cfg is not None
        else LatexLayout.DEFAULT.value
    )
    layout = str(node.get("latex_layout") or global_layout).lower()
    box_env = _resolve_latex_box_env(dec.status, layout)
    anchor = sanitize_html_id(dec.id)
    title_tex = f"\\mdrid{{{escape_latex(dec.id)}}}~---~{escape_latex(dec.title)}"

    self.body.append(f"\n\\hypertarget{{{anchor}}}{{}}\n\\begin{{{box_env}}}[{title_tex}]\n")
    if layout == LatexLayout.COMPACT.value:
        self.body.append(f"\\textbf{{{escape_latex(dec.id)} --- {escape_latex(dec.title)}}}\\\\\n")

    meta_items: list[str] = [
        f"\\textbf{{Status:}} \\mdrstatus{{{escape_latex(dec.status)}}}",
        f"\\textbf{{Impact:}} \\mdrimpact{{{escape_latex(dec.impact)}}}",
    ]
    if dec.decided_on:
        meta_items.append(f"\\textbf{{Decided:}} {escape_latex(dec.decided_on)}")
    if dec.scope:
        meta_items.append(f"\\textbf{{Scope:}} {escape_latex(dec.scope)}")
    if dec.deciders:
        meta_items.append(f"\\textbf{{Deciders:}} {escape_latex(', '.join(dec.deciders))}")
    if dec.revisit_on:
        meta_items.append(f"\\textbf{{Revisit:}} {escape_latex(dec.revisit_on)}")
    if dec.tags:
        meta_items.append(f"\\textbf{{Tags:}} {escape_latex(', '.join(dec.tags))}")
    if dec.supersedes:
        meta_items.append(f"\\textbf{{Supersedes:}} {escape_latex(', '.join(dec.supersedes))}")
    if dec.superseded_by:
        meta_items.append(
            f"\\textbf{{Superseded by:}} {escape_latex(', '.join(dec.superseded_by))}"
        )
    if dec.related:
        meta_items.append(f"\\textbf{{Related:}} {escape_latex(', '.join(dec.related))}")

    self.body.append("{\\small " + " \\quad ".join(meta_items) + "}\\par\\medskip\n")

    if dec.context:
        self.body.append(
            f"\\noindent\\textbf{{Context:}} {escape_latex(dec.context)}\\par\\smallskip\n"
        )
    if dec.rationale:
        self.body.append(
            f"\\noindent\\textbf{{Rationale:}} {escape_latex(dec.rationale)}\\par\\smallskip\n"
        )
    if dec.alternatives:
        self.body.append("\\noindent\\textbf{Alternatives considered:}\n\\begin{itemize}\n")
        for alt in dec.alternatives:
            self.body.append(f"\\item {escape_latex(alt)}\n")
        self.body.append("\\end{itemize}\n")
    if dec.consequences:
        self.body.append(
            f"\\noindent\\textbf{{Consequences:}} {escape_latex(dec.consequences)}\\par\\smallskip\n"
        )


def depart_mdr_node_latex(self: Any, node: mdr_node) -> None:
    from doxtr_mdr.config import get_config

    dec: DecisionData | None = node.get("decision")
    if dec is None:
        return
    cfg = getattr(getattr(self, "builder", None), "config", None)
    global_layout = (
        str(get_config(cfg, "latex_layout") or LatexLayout.DEFAULT.value)
        if cfg is not None
        else LatexLayout.DEFAULT.value
    )
    layout = str(node.get("latex_layout") or global_layout).lower()
    box_env = _resolve_latex_box_env(dec.status, layout)
    self.body.append(f"\\end{{{box_env}}}\n")


def visit_mdr_list_node_latex(self: Any, node: mdr_list_node) -> None:
    from doxtr_mdr.integration.doxtr import get_landscape_min_columns, wrap_longtable_in_landscape

    mdr_env = _get_mdr_env_from_translator(self)
    all_decs = list(mdr_env.all_decisions.values()) if mdr_env else []
    ordered = sort_decisions(
        filter_decisions(all_decs, node.get("filter")),
        node.get("sort") or ["decided_on"],
        descending=bool(node.get("descending", True)),
    )
    limit = node.get("limit")
    if isinstance(limit, int) and limit >= 0:
        ordered = ordered[:limit]

    if not ordered:
        self.body.append("\nNo micro decisions match the specified criteria.\n")
        raise nodes.SkipNode

    fmt = str(node.get("format") or ListFormat.TABLE.value)
    if fmt == ListFormat.LIST.value:
        self.body.append("\n\\begin{mdrlist}\n")
        for dec in ordered:
            anchor = sanitize_html_id(dec.id)
            self.body.append(
                f"\\item \\hyperlink{{{anchor}}}{{\\textbf{{{escape_latex(dec.id)}}}}}: "
                f"{escape_latex(dec.title)} "
                f"(\\mdrstatus{{{escape_latex(dec.status)}}}, \\mdrimpact{{{escape_latex(dec.impact)}}})\n"
            )
        self.body.append("\\end{mdrlist}\n")
        raise nodes.SkipNode

    if fmt == ListFormat.CARDS.value:
        for dec in ordered:
            anchor = sanitize_html_id(dec.id)
            box_env = _resolve_latex_box_env(dec.status, LatexLayout.COMPACT.value)
            self.body.append(f"\n\\begin{{{box_env}}}[{escape_latex(dec.id)}]\n")
            self.body.append(
                f"\\hyperlink{{{anchor}}}{{\\textbf{{{escape_latex(dec.id)} --- {escape_latex(dec.title)}}}}} "
                f"({escape_latex(dec.status)}, {escape_latex(dec.impact)})\\\\\n"
            )
            if dec.rationale:
                self.body.append(f"{escape_latex(dec.rationale)}\n")
            self.body.append(f"\\end{{{box_env}}}\n")
        raise nodes.SkipNode

    cols = list(node.get("columns") or DEFAULT_COLUMNS)
    cfg = getattr(getattr(self, "builder", None), "config", None)
    custom_specs: dict[str, str] = {}
    if cfg is not None:
        from doxtr_mdr.config import get_config

        custom_specs = dict(get_config(cfg, "latex_column_specs") or {})

    col_spec = "".join(custom_specs.get(c, LATEX_COLUMN_SPECS.get(c, "l")) for c in cols)
    headers = " & ".join(
        f"\\textbf{{{escape_latex(BY_NAME[c].label if c in BY_NAME else c)}}}" for c in cols
    )
    lines: list[str] = [
        f"\\begin{{longtable}}{{{col_spec}}}",
        f"{headers} \\\\ \\hline \\endhead",
    ]
    for dec in ordered:
        anchor = sanitize_html_id(dec.id)
        row_cells: list[str] = []
        for c in cols:
            text = escape_latex(_format_display_cell(dec, c))
            if c == "id":
                row_cells.append(f"\\hyperlink{{{anchor}}}{{\\texttt{{{text}}}}}")
            elif c == "title":
                row_cells.append(f"\\hyperlink{{{anchor}}}{{{text}}}")
            else:
                row_cells.append(text)
        lines.append(" & ".join(row_cells) + r" \\")
    lines.append(r"\end{longtable}")
    table_tex = "\n".join(lines) + "\n"

    if cfg is not None and "doxtr_pdf_layout_core" in getattr(cfg, "extensions", ()):
        min_cols = get_landscape_min_columns(cfg)
        if len(cols) >= min_cols:
            table_tex = wrap_longtable_in_landscape(table_tex, len(cols))

    self.body.append("\n" + table_tex)
    raise nodes.SkipNode


def depart_mdr_list_node_latex(self: Any, node: mdr_list_node) -> None:
    pass


def visit_mdr_summary_node_latex(self: Any, node: mdr_summary_node) -> None:
    mdr_env = _get_mdr_env_from_translator(self)
    all_decs = list(mdr_env.all_decisions.values()) if mdr_env else []
    filtered = filter_decisions(all_decs, node.get("filter"))
    for gb in list(node.get("group_by") or ["status"]):
        summary = summarize_decisions(filtered, group_by=gb)
        self.body.append(
            f"\n\\paragraph*{{Decisions by {escape_latex(gb.title())} (Total: {summary.total})}}\n"
            "\\begin{tabular}{lrr}\\hline\n"
            f"\\textbf{{{escape_latex(gb.title())}}} & \\textbf{{Count}} & \\textbf{{Share}} \\\\ \\hline\n"
        )
        for g in summary.groups:
            self.body.append(f"{escape_latex(g.key)} & {g.count} & {g.percentage}\\% \\\\\n")
        self.body.append("\\hline\n\\end{tabular}\n")
    raise nodes.SkipNode


def depart_mdr_summary_node_latex(self: Any, node: mdr_summary_node) -> None:
    pass


def visit_mdr_archive_node_latex(self: Any, node: mdr_archive_node) -> None:
    mdr_env = _get_mdr_env_from_translator(self)
    all_decs = list(mdr_env.all_decisions.values()) if mdr_env else []
    archived = sort_decisions(
        filter_decisions(all_decs, DecisionFilter(only_archived=True)),
        node.get("sort") or "decided_on",
        descending=bool(node.get("descending", True)),
    )
    if not archived:
        self.body.append("\nNo archived micro decisions.\n")
        raise nodes.SkipNode
    self.body.append(
        "\n\\begin{longtable}{lp{6cm}ccc}\n"
        "\\textbf{ID} & \\textbf{Title} & \\textbf{Status} & \\textbf{Impact} & \\textbf{Archived On} \\\\ \\hline \\endhead\n"
    )
    for d in archived:
        self.body.append(
            f"{escape_latex(d.id)} & {escape_latex(d.title)} & {escape_latex(d.status)} & "
            f"{escape_latex(d.impact)} & {escape_latex(d.archived_on or '—')} \\\\\n"
        )
    self.body.append("\\end{longtable}\n")
    raise nodes.SkipNode


def depart_mdr_archive_node_latex(self: Any, node: mdr_archive_node) -> None:
    pass


def visit_mdr_ref_latex(self: Any, node: mdr_ref) -> None:
    pass


def depart_mdr_ref_latex(self: Any, node: mdr_ref) -> None:
    pass
