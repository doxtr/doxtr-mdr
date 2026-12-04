"""Sphinx Markdown builder and node translator for doxtr-mdr."""

from __future__ import annotations

from collections.abc import Iterator
from collections.abc import Set as AbstractSet
from pathlib import Path
from typing import Any, cast

from docutils import nodes
from sphinx.builders import Builder
from sphinx.util import logging
from sphinx.util.osutil import ensuredir

from doxtr_mdr.constants import DEFAULT_COLUMNS
from doxtr_mdr.enums import ListFormat
from doxtr_mdr.fields import DecisionData
from doxtr_mdr.query import DecisionFilter, filter_decisions, sort_decisions, summarize_decisions

logger = logging.getLogger("doxtr_mdr")


class MdrMarkdownTranslator(nodes.NodeVisitor):  # type: ignore[misc]
    """Docutils translator rendering Sphinx doctrees and MDR nodes as GitHub-Flavored Markdown."""

    def __init__(self, document: nodes.document, builder: Builder) -> None:
        super().__init__(document)
        self.builder = builder
        self._chunks: list[str] = []
        self._section_level = 0
        self._list_stack: list[tuple[str, int]] = []
        self._in_title = False
        self._table_rows: list[list[str]] = []
        self._current_row: list[str] = []
        self._current_cell: list[str] = []
        self._in_table = False
        self._in_header = False
        self._header_row_count = 0

    def astext(self) -> str:
        text = "".join(self._chunks).strip()
        return text + "\n" if text else ""

    def _emit(self, text: str) -> None:
        if self._in_table:
            self._current_cell.append(text)
        else:
            self._chunks.append(text)

    # ---- MDR Nodes ----
    def visit_mdr_node(self, node: Any) -> None:
        dec: DecisionData | None = node.get("decision")
        if dec is None:
            return
        from doxtr_mdr.exporters.markdown_exporter import _render_md_card

        self._emit("\n" + _render_md_card(dec) + "\n")

    def depart_mdr_node(self, node: Any) -> None:
        self._emit("\n")

    def visit_mdr_list_node(self, node: Any) -> None:
        from doxtr_mdr.collectors import get_mdr_env

        mdr_env = get_mdr_env(self.builder.env)
        ordered = sort_decisions(
            filter_decisions(mdr_env.all_decisions.values(), node.get("filter")),
            node.get("sort") or ["decided_on"],
            descending=bool(node.get("descending", True)),
        )
        limit = node.get("limit")
        if isinstance(limit, int) and limit >= 0:
            ordered = ordered[:limit]

        if not ordered:
            self._emit("\n_No micro decisions match the specified criteria._\n\n")
            raise nodes.SkipNode

        fmt = str(node.get("format") or ListFormat.TABLE.value)
        if fmt == ListFormat.LIST.value:
            lines = [f"- **{d.id}** {d.title} (`{d.status}`, `{d.impact}`)" for d in ordered]
            self._emit("\n" + "\n".join(lines) + "\n\n")
            raise nodes.SkipNode

        cols = list(node.get("columns") or DEFAULT_COLUMNS)
        if fmt == ListFormat.CARDS.value:
            from doxtr_mdr.exporters.markdown_exporter import _render_md_card

            cards = "\n---\n\n".join(_render_md_card(d).rstrip() for d in ordered)
            self._emit("\n" + cards + "\n\n")
            raise nodes.SkipNode

        from doxtr_mdr.exporters.markdown_exporter import _render_md_table

        self._emit("\n" + _render_md_table(ordered, cols) + "\n")
        raise nodes.SkipNode

    def depart_mdr_list_node(self, node: Any) -> None:
        pass

    def visit_mdr_summary_node(self, node: Any) -> None:
        from doxtr_mdr.collectors import get_mdr_env

        mdr_env = get_mdr_env(self.builder.env)
        filtered = filter_decisions(mdr_env.all_decisions.values(), node.get("filter"))
        for gb in list(node.get("group_by") or ["status"]):
            summary = summarize_decisions(filtered, group_by=gb)
            lines = [
                f"**Decisions by {gb.title()} (Total: {summary.total})**",
                "",
                f"| {gb.title()} | Count | Share |",
                "| --- | --- | --- |",
            ]
            for g in summary.groups:
                lines.append(f"| {g.key} | {g.count} | {g.percentage}% |")
            self._emit("\n" + "\n".join(lines) + "\n\n")
        raise nodes.SkipNode

    def depart_mdr_summary_node(self, node: Any) -> None:
        pass

    def visit_mdr_archive_node(self, node: Any) -> None:
        from doxtr_mdr.collectors import get_mdr_env
        from doxtr_mdr.exporters.markdown_exporter import _render_md_table

        mdr_env = get_mdr_env(self.builder.env)
        archived = sort_decisions(
            filter_decisions(mdr_env.all_decisions.values(), DecisionFilter(only_archived=True)),
            node.get("sort") or "decided_on",
            descending=bool(node.get("descending", True)),
        )
        if not archived:
            self._emit("\n_No archived micro decisions._\n\n")
        else:
            self._emit(
                "\n"
                + _render_md_table(archived, ["id", "title", "status", "impact", "archived_on"])
                + "\n"
            )
        raise nodes.SkipNode

    def depart_mdr_archive_node(self, node: Any) -> None:
        pass

    def visit_mdr_ref(self, node: Any) -> None:
        pass

    def depart_mdr_ref(self, node: Any) -> None:
        pass

    # ---- Standard Docutils Nodes ----
    def visit_document(self, node: nodes.document) -> None:
        pass

    def depart_document(self, node: nodes.document) -> None:
        pass

    def visit_section(self, node: nodes.section) -> None:
        self._section_level += 1

    def depart_section(self, node: nodes.section) -> None:
        self._section_level = max(0, self._section_level - 1)

    def visit_title(self, node: nodes.title) -> None:
        self._in_title = True
        level = max(1, min(6, self._section_level or 1))
        self._emit("\n" + ("#" * level) + " ")

    def depart_title(self, node: nodes.title) -> None:
        self._in_title = False
        self._emit("\n\n")

    def visit_paragraph(self, node: nodes.paragraph) -> None:
        pass

    def depart_paragraph(self, node: nodes.paragraph) -> None:
        if not self._in_table:
            self._emit("\n\n" if not self._list_stack else "\n")

    def visit_Text(self, node: nodes.Text) -> None:
        self._emit(node.astext())

    def depart_Text(self, node: nodes.Text) -> None:
        pass

    def visit_strong(self, node: nodes.strong) -> None:
        self._emit("**")

    def depart_strong(self, node: nodes.strong) -> None:
        self._emit("**")

    def visit_emphasis(self, node: nodes.emphasis) -> None:
        self._emit("*")

    def depart_emphasis(self, node: nodes.emphasis) -> None:
        self._emit("*")

    def visit_literal(self, node: nodes.literal) -> None:
        self._emit("`")

    def depart_literal(self, node: nodes.literal) -> None:
        self._emit("`")

    def visit_literal_block(self, node: nodes.literal_block) -> None:
        lang = str(node.get("language", "") or "")
        self._emit(f"\n```{lang}\n{node.astext()}\n```\n\n")
        raise nodes.SkipNode

    def depart_literal_block(self, node: nodes.literal_block) -> None:
        pass

    def visit_bullet_list(self, node: nodes.bullet_list) -> None:
        self._list_stack.append(("bullet", 0))

    def depart_bullet_list(self, node: nodes.bullet_list) -> None:
        if self._list_stack:
            self._list_stack.pop()
        if not self._list_stack:
            self._emit("\n")

    def visit_enumerated_list(self, node: nodes.enumerated_list) -> None:
        self._list_stack.append(("enum", 1))

    def depart_enumerated_list(self, node: nodes.enumerated_list) -> None:
        if self._list_stack:
            self._list_stack.pop()
        if not self._list_stack:
            self._emit("\n")

    def visit_list_item(self, node: nodes.list_item) -> None:
        indent = "  " * max(0, len(self._list_stack) - 1)
        if self._list_stack and self._list_stack[-1][0] == "enum":
            kind, idx = self._list_stack[-1]
            self._emit(f"{indent}{idx}. ")
            self._list_stack[-1] = (kind, idx + 1)
        else:
            self._emit(f"{indent}- ")

    def depart_list_item(self, node: nodes.list_item) -> None:
        pass

    def visit_reference(self, node: nodes.reference) -> None:
        self._emit("[")

    def depart_reference(self, node: nodes.reference) -> None:
        uri = node.get("refuri", "")
        self._emit(f"]({uri})")

    def visit_table(self, node: nodes.table) -> None:
        self._in_table = True
        self._table_rows = []
        self._header_row_count = 0

    def depart_table(self, node: nodes.table) -> None:
        self._in_table = False
        if not self._table_rows:
            return
        cols = max(len(r) for r in self._table_rows)
        lines: list[str] = []
        for idx, row in enumerate(self._table_rows):
            padded = row + [""] * (cols - len(row))
            lines.append("| " + " | ".join(c.replace("\n", " ").strip() for c in padded) + " |")
            if idx == 0:
                lines.append("| " + " | ".join("---" for _ in padded) + " |")
        self._emit("\n" + "\n".join(lines) + "\n\n")

    def visit_thead(self, node: nodes.thead) -> None:
        self._in_header = True

    def depart_thead(self, node: nodes.thead) -> None:
        self._in_header = False

    def visit_row(self, node: nodes.row) -> None:
        self._current_row = []

    def depart_row(self, node: nodes.row) -> None:
        self._table_rows.append(self._current_row)
        if self._in_header:
            self._header_row_count += 1

    def visit_entry(self, node: nodes.entry) -> None:
        self._current_cell = []

    def depart_entry(self, node: nodes.entry) -> None:
        self._current_row.append("".join(self._current_cell).strip())

    def visit_comment(self, node: nodes.comment) -> None:
        raise nodes.SkipNode

    def visit_system_message(self, node: nodes.system_message) -> None:
        raise nodes.SkipNode

    def unknown_visit(self, node: nodes.Node) -> None:
        pass

    def unknown_departure(self, node: nodes.Node) -> None:
        pass


class MdrMarkdownBuilder(Builder):
    """Sphinx builder emitting GitHub-Flavored Markdown files with full MDR support."""

    name = "markdown"
    format = "markdown"
    epilog = "The Markdown files are in %(outdir)s."
    out_suffix = ".md"
    allow_parallel = True
    default_translator_class = MdrMarkdownTranslator

    def init(self) -> None:
        pass

    def get_outdated_docs(self) -> Iterator[str]:
        yield from self.env.found_docs

    def get_target_uri(self, docname: str, typ: str | None = None) -> str:
        return f"{docname}{self.out_suffix}"

    def prepare_writing(self, docnames: AbstractSet[str]) -> None:
        pass

    def write_doc(self, docname: str, doctree: nodes.document) -> None:
        visitor = cast(MdrMarkdownTranslator, self.create_translator(doctree, self))
        doctree.walkabout(visitor)
        output = visitor.astext()
        out_path = Path(self.outdir) / f"{docname}{self.out_suffix}"
        ensuredir(str(out_path.parent))
        out_path.write_text(output, encoding="utf-8")

    def finish(self) -> None:
        pass
