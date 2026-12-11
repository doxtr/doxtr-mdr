"""Tests for Sphinx directives, cross-references, sync, theme-core, and builders."""

from __future__ import annotations

import csv
import io
import json
import zipfile
from collections.abc import Callable
from pathlib import Path

from sphinx.application import Sphinx


def _sample_rst() -> str:
    return """
===========================
Micro Decisions Showcase
===========================

.. mdr:: Adopt JSON store for decisions
   :id: MDR-101
   :status: accepted
   :impact: high
   :decided-on: 2026-02-01
   :scope: storage
   :deciders: alice, bob
   :tags: storage, json
   :rationale: Git-friendly and standalone.
   :context: Needs CLI and Sphinx support.
   :alternatives: SQLite; YAML files
   :consequences: Requires atomic temp-file writes.

   Detailed body content with **bold** and ``code``.

.. mdr:: Evaluate container port 8010
   :id: MDR-102
   :status: proposed
   :impact: medium
   :decided-on: 2026-02-10
   :scope: web
   :tags: web, container
   :revisit-on: 2099-01-01
   :related: MDR-101

Cross-references: :mdr:`MDR-101` and :mdr:`the storage choice <MDR-101>`.

Table View
----------

.. mdr-list::
   :format: table
   :columns: id, title, status, impact, scope, decided_on
   :sort: impact
   :order: desc
   :searchable: true
   :export-csv: true

Cards View
----------

.. mdr-list::
   :format: cards
   :status: accepted, proposed

List View
---------

.. mdr-list::
   :format: list
   :limit: 2

Summary
-------

.. mdr-summary::
   :group-by: status, impact
   :show-chart: true
   :chart-type: bar

.. mdr-summary::
   :group-by: status
   :show-chart: true
   :chart-type: pie

Archive
-------

.. mdr-archive::
"""


def test_sphinx_html_and_static_exports(
    build_sphinx: Callable[..., tuple[Sphinx, Path]],
) -> None:
    app, outdir = build_sphinx(
        {"index.rst": _sample_rst()},
        conf_extra=("mdr_export_json = True\nmdr_export_csv = True\nmdr_sync_on_build = True\n"),
        builder="html",
        name="html_full",
    )

    html = (outdir / "index.html").read_text(encoding="utf-8")
    assert "Adopt JSON store for decisions" in html
    assert 'data-mdr-list="true"' in html
    assert "mdr-cards-grid" in html
    assert "mdr-chart-svg" in html
    assert "mdr.css" in html
    assert "mdr-views.js" in html

    # Verify JSON & CSV static exports
    json_export = outdir / "_static" / "mdr-decisions.json"
    csv_export = outdir / "_static" / "mdr-decisions.csv"
    assert json_export.exists()
    assert csv_export.exists()
    parsed = json.loads(json_export.read_text(encoding="utf-8"))
    assert parsed["count"] == 2
    rows = list(csv.reader(io.StringIO(csv_export.read_text(encoding="utf-8"))))
    assert len(rows) == 3  # header + 2 decisions

    # Verify bidirectional JSON store created
    store_file = Path(app.srcdir) / ".mdr" / "decisions.json"
    assert store_file.exists()


def test_sphinx_epub_build_and_css_safety(
    build_sphinx: Callable[..., tuple[Sphinx, Path]],
) -> None:
    _, outdir = build_sphinx(
        {"index.rst": _sample_rst()},
        builder="epub",
        name="epub_test",
    )
    epubs = list(outdir.glob("*.epub"))
    assert len(epubs) == 1
    with zipfile.ZipFile(epubs[0]) as zf:
        css_members = [n for n in zf.namelist() if n.endswith("mdr.css")]
        assert css_members
        css_text = zf.read(css_members[0]).decode("utf-8")
        assert "light-dark(" not in css_text
        assert "color-mix(" not in css_text
        assert ":has(" not in css_text


def test_sphinx_latex_and_doxtr_theme_core_integration(
    build_sphinx: Callable[..., tuple[Sphinx, Path]],
) -> None:
    _, outdir_light = build_sphinx(
        {"index.rst": _sample_rst()},
        extensions=["doxtr_theme_core", "doxtr_pdf_layout_core", "doxtr_mdr"],
        conf_extra=(
            "doxtr_semantic_palette = {'primary': '#1E3A8A'}\nmdr_doxtr_integration = 'auto'\n"
        ),
        builder="latex",
        name="latex_light",
    )
    assert (outdir_light / "mdr.sty").exists()
    tex_files = list(outdir_light.glob("*.tex"))
    assert tex_files
    tex_light = tex_files[0].read_text(encoding="utf-8")
    assert r"\usepackage{mdr}" in tex_light
    assert "% mdr semantic palette overrides" in tex_light
    assert r"\definecolor{mdr@accepted}{HTML}" in tex_light
    assert r"\begin{mdrboxaccepted}" in tex_light
    assert r"\begin{doxtradaptivelandscape}" in tex_light
    assert "fontawesome" not in (outdir_light / "mdr.sty").read_text(encoding="utf-8").lower()

    _, outdir_dark = build_sphinx(
        {"index.rst": _sample_rst()},
        extensions=["doxtr_theme_core", "doxtr_pdf_layout_core", "doxtr_mdr"],
        conf_extra="doxtr_dark_mode = True\n",
        builder="latex",
        name="latex_dark",
    )
    tex_dark = list(outdir_dark.glob("*.tex"))[0].read_text(encoding="utf-8")
    assert "% mdr semantic palette overrides" in tex_dark
    assert r"\definecolor{mdr@bg}{HTML}" in tex_dark


def test_sphinx_confluence_and_markdown_builders(
    build_sphinx: Callable[..., tuple[Sphinx, Path]],
) -> None:
    _, conf_out = build_sphinx(
        {"index.rst": _sample_rst()},
        extensions=["sphinxcontrib.confluencebuilder", "doxtr_mdr"],
        conf_extra=(
            "confluence_page_generation_notice = False\n"
            "confluence_adv_restricted = ['ext-sphinxcontrib.mermaid']\n"
        ),
        builder="confluence",
        name="conf_test",
    )
    conf_files = list(conf_out.glob("*.conf"))
    assert conf_files
    conf_text = conf_files[0].read_text(encoding="utf-8")
    assert "Adopt JSON store for decisions" in conf_text
    assert 'ac:name="panel"' in conf_text
    assert 'ac:name="status"' in conf_text
    assert 'ac:name="expand"' in conf_text
    assert "Decision Summary" in conf_text

    _, md_out = build_sphinx(
        {"index.rst": _sample_rst()},
        builder="markdown",
        name="md_test",
    )
    md_file = md_out / "index.md"
    assert md_file.exists()
    md_text = md_file.read_text(encoding="utf-8")
    assert "### [MDR-101] Adopt JSON store for decisions" in md_text
    assert "| ID | Title | Status |" in md_text
    assert "**Decisions by Status" in md_text


def test_mdr_html_auto_dual_wcag_summary_charts(
    build_sphinx: Callable[..., tuple[Sphinx, Path]],
) -> None:
    _, html_out = build_sphinx(
        {"index.rst": _sample_rst()},
        extensions=["doxtr_theme_core", "doxtr_html_layout_core", "doxtr_mdr"],
        conf_extra=(
            "html_theme = 'doxtr_core'\n"
            "doxtr_color_scheme = 'auto'\n"
            "doxtr_image_reference_bg = '#FFFFFF'\n"
            "doxtr_image_reference_bg_dark = '#1A1B26'\n"
        ),
        builder="html",
        name="mdr_dual_html",
    )
    html_text = (html_out / "index.html").read_text(encoding="utf-8")
    assert 'class="doxtr-img-light"' in html_text
    assert 'class="doxtr-img-dark"' in html_text
    assert 'class="mdr-chart-svg"' in html_text

    _, dark_out = build_sphinx(
        {"index.rst": _sample_rst()},
        extensions=["doxtr_theme_core", "doxtr_html_layout_core", "doxtr_mdr"],
        conf_extra=(
            "html_theme = 'doxtr_core'\n"
            "doxtr_color_scheme = 'dark'\n"
            "doxtr_image_reference_bg_dark = '#1A1B26'\n"
        ),
        builder="html",
        name="mdr_dark_html",
    )
    dark_text = (dark_out / "index.html").read_text(encoding="utf-8")
    assert 'class="doxtr-img-light"' not in dark_text
    assert 'class="doxtr-img-dark"' not in dark_text
    assert 'class="mdr-chart-svg"' in dark_text
