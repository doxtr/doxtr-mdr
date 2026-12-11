"""doxtr-mdr - Micro Decision Records for Sphinx, CLI, TUI, and Web."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from sphinx.application import Sphinx
    from sphinx.environment import BuildEnvironment

__version__ = "0.2.0"

__all__ = ["setup", "__version__"]


def setup(app: Sphinx) -> dict[str, Any]:
    """Set up the ``doxtr_mdr`` Sphinx extension."""
    from doxtr_mdr.builders.confluence import MdrConfluenceTransform
    from doxtr_mdr.builders.markdown import MdrMarkdownBuilder
    from doxtr_mdr.collectors import MdrCollector
    from doxtr_mdr.config import setup_config
    from doxtr_mdr.directives import (
        MdrArchiveDirective,
        MdrDirective,
        MdrListDirective,
        MdrSummaryDirective,
    )
    from doxtr_mdr.domain import MdrDomain
    from doxtr_mdr.nodes import (
        depart_mdr_archive_node_html,
        depart_mdr_archive_node_latex,
        depart_mdr_list_node_html,
        depart_mdr_list_node_latex,
        depart_mdr_node_html,
        depart_mdr_node_latex,
        depart_mdr_ref_html,
        depart_mdr_ref_latex,
        depart_mdr_summary_node_html,
        depart_mdr_summary_node_latex,
        mdr_archive_node,
        mdr_list_node,
        mdr_node,
        mdr_ref,
        mdr_summary_node,
        visit_mdr_archive_node_html,
        visit_mdr_archive_node_latex,
        visit_mdr_list_node_epub,
        visit_mdr_list_node_html,
        visit_mdr_list_node_latex,
        visit_mdr_node_html,
        visit_mdr_node_latex,
        visit_mdr_ref_html,
        visit_mdr_ref_latex,
        visit_mdr_summary_node_html,
        visit_mdr_summary_node_latex,
    )
    from doxtr_mdr.roles import mdr_role, resolve_mdr_xref
    from doxtr_mdr.sync import perform_bidirectional_sync, write_rst_updates

    setup_config(app)
    app.add_domain(MdrDomain)

    app.add_node(
        mdr_node,
        html=(visit_mdr_node_html, depart_mdr_node_html),
        latex=(visit_mdr_node_latex, depart_mdr_node_latex),
        epub=(visit_mdr_node_html, depart_mdr_node_html),
    )
    app.add_node(
        mdr_list_node,
        html=(visit_mdr_list_node_html, depart_mdr_list_node_html),
        latex=(visit_mdr_list_node_latex, depart_mdr_list_node_latex),
        epub=(visit_mdr_list_node_epub, depart_mdr_list_node_html),
    )
    app.add_node(
        mdr_summary_node,
        html=(visit_mdr_summary_node_html, depart_mdr_summary_node_html),
        latex=(visit_mdr_summary_node_latex, depart_mdr_summary_node_latex),
        epub=(visit_mdr_summary_node_html, depart_mdr_summary_node_html),
    )
    app.add_node(
        mdr_archive_node,
        html=(visit_mdr_archive_node_html, depart_mdr_archive_node_html),
        latex=(visit_mdr_archive_node_latex, depart_mdr_archive_node_latex),
        epub=(visit_mdr_archive_node_html, depart_mdr_archive_node_html),
    )
    app.add_node(
        mdr_ref,
        html=(visit_mdr_ref_html, depart_mdr_ref_html),
        latex=(visit_mdr_ref_latex, depart_mdr_ref_latex),
        epub=(visit_mdr_ref_html, depart_mdr_ref_html),
    )

    app.add_directive("mdr", MdrDirective)
    app.add_directive("mdr-list", MdrListDirective)
    app.add_directive("mdr-summary", MdrSummaryDirective)
    app.add_directive("mdr-archive", MdrArchiveDirective)

    app.add_role("mdr", mdr_role)
    app.connect("missing-reference", resolve_mdr_xref)

    app.add_env_collector(MdrCollector)
    app.add_post_transform(MdrConfluenceTransform)

    if "markdown" not in app.registry.builders:
        app.add_builder(MdrMarkdownBuilder)

    # Bidirectional sync + revisit warnings
    app.connect("env-check-consistency", perform_bidirectional_sync, priority=100)
    app.connect("env-check-consistency", _warn_revisit_due, priority=300)
    app.connect("build-finished", write_rst_updates)

    # Themes & static exports
    app.connect("builder-inited", _add_html_assets)
    app.connect("builder-inited", _add_epub_css)
    app.connect("builder-inited", _add_custom_css_files)
    app.connect("config-inited", _setup_latex_theme)
    app.connect("config-inited", _setup_latex_preamble)
    app.connect("config-inited", _apply_doxtr_semantic_colors, priority=950)
    app.connect("build-finished", _export_static_artifacts)

    return {
        "version": __version__,
        "parallel_read_safe": True,
        "parallel_write_safe": True,
    }


def _discover_project_themes(app: Sphinx) -> dict[str, Path | None]:
    srcdir = Path(app.srcdir)
    mdr_dir = srcdir / "_mdr"
    found: dict[str, Path | None] = {"html": None, "latex": None, "epub": None}
    if not mdr_dir.exists():
        return found
    for kind, pattern in (("html", "*.css"), ("latex", "*.sty"), ("epub", "*.css")):
        sub = mdr_dir / kind
        if sub.exists() and list(sub.glob(pattern)):
            found[kind] = sub
    return found


def _add_html_assets(app: Sphinx) -> None:
    from doxtr_mdr.config import get_config

    if app.builder.name not in ("html", "dirhtml", "singlehtml", "readthedocs"):
        return

    discovered = _discover_project_themes(app)
    static_paths = list(getattr(app.config, "html_static_path", []) or [])

    if discovered["html"]:
        if str(discovered["html"]) not in static_paths:
            static_paths.append(str(discovered["html"]))
        for css_file in sorted(discovered["html"].glob("*.css")):
            app.add_css_file(css_file.name)
    else:
        theme_name = str(get_config(app, "html_theme") or "default")
        theme_map = {"default": "mdr.css", "minimal": "mdr-minimal.css"}
        css_name = theme_map.get(theme_name, "mdr.css")
        theme_dir = Path(__file__).parent / "themes" / "html"
        if str(theme_dir) not in static_paths:
            static_paths.append(str(theme_dir))
        app.add_css_file(css_name)

    # Interactive JS (table/cards toggle, live search, column sort)
    project_js = Path(app.srcdir) / "_mdr" / "html" / "mdr-views.js"
    js_dir = project_js.parent if project_js.exists() else Path(__file__).parent / "themes" / "html"
    if (js_dir / "mdr-views.js").exists():
        if str(js_dir) not in static_paths:
            static_paths.append(str(js_dir))
        app.add_js_file("mdr-views.js")

    app.config.html_static_path = static_paths


def _add_epub_css(app: Sphinx) -> None:
    from doxtr_mdr.config import get_config

    if app.builder.name not in ("epub", "epub3"):
        return
    discovered = _discover_project_themes(app)
    static_paths = list(getattr(app.config, "html_static_path", []) or [])
    if discovered["epub"]:
        if str(discovered["epub"]) not in static_paths:
            static_paths.append(str(discovered["epub"]))
        for css_path in sorted(discovered["epub"].glob("*.css")):
            app.add_css_file(css_path.name)
    else:
        theme_name = str(
            get_config(app, "epub_theme") or get_config(app, "html_theme") or "default"
        )
        css_file = "mdr-minimal.css" if theme_name == "minimal" else "mdr.css"
        theme_dir = Path(__file__).parent / "themes" / "epub"
        if str(theme_dir) not in static_paths:
            static_paths.append(str(theme_dir))
        app.add_css_file(css_file)
    app.config.html_static_path = static_paths


def _add_custom_css_files(app: Sphinx) -> None:
    from doxtr_mdr.config import get_config

    if app.builder.name not in ("html", "dirhtml", "singlehtml", "readthedocs"):
        return
    for css in get_config(app, "html_css_files") or []:
        app.add_css_file(str(css))


def _setup_latex_theme(app: Sphinx, config: Any) -> None:
    """Inject ``mdr.sty`` into ``latex_elements['preamble']`` at ``config-inited``."""
    from doxtr_mdr.config import get_config

    discovered = _discover_project_themes(app)
    additional = list(getattr(config, "latex_additional_files", []) or [])
    latex_elements = dict(getattr(config, "latex_elements", {}) or {})
    existing = latex_elements.get("preamble", "")

    if discovered["latex"]:
        for sty_path in sorted(discovered["latex"].glob("*.sty")):
            if str(sty_path) not in additional:
                additional.append(str(sty_path))
            line = f"\\usepackage{{{sty_path.stem}}}\n"
            if line not in existing:
                existing += line
    else:
        theme_name = str(get_config(app, "latex_theme") or "default")
        theme_dir = Path(__file__).parent / "themes" / "latex"
        base_sty = theme_dir / "mdr.sty"
        if str(base_sty) not in additional:
            additional.append(str(base_sty))
        if theme_name == "minimal":
            min_sty = theme_dir / "mdr-minimal.sty"
            if str(min_sty) not in additional:
                additional.append(str(min_sty))
            line = "\\usepackage{mdr-minimal}\n"
        else:
            line = "\\usepackage{mdr}\n"
        if line not in existing:
            existing += line

    latex_elements["preamble"] = existing
    config.latex_elements = latex_elements
    config.latex_additional_files = additional


def _setup_latex_preamble(app: Sphinx, config: Any) -> None:
    preamble = getattr(config, "mdr_latex_preamble", "")
    if preamble:
        latex_elements = dict(getattr(config, "latex_elements", {}) or {})
        latex_elements["preamble"] = latex_elements.get("preamble", "") + "\n" + str(preamble)
        config.latex_elements = latex_elements


def _apply_doxtr_semantic_colors(app: Sphinx, config: Any) -> None:
    from doxtr_mdr.integration.doxtr import apply_doxtr_semantic_colors

    apply_doxtr_semantic_colors(app)


def _export_static_artifacts(app: Sphinx, exception: Exception | None) -> None:
    if exception is not None:
        return
    from doxtr_mdr.collectors import get_mdr_env
    from doxtr_mdr.config import get_config
    from doxtr_mdr.exporters import export_csv, export_json
    from doxtr_mdr.query import sort_decisions

    do_json = bool(get_config(app, "export_json"))
    do_csv = bool(get_config(app, "export_csv"))
    if not (do_json or do_csv):
        return

    mdr_env = get_mdr_env(app.env)
    decisions = sort_decisions(
        mdr_env.all_decisions.values(), ["decided_on", "id"], descending=True
    )
    static_dir = Path(app.outdir) / "_static"
    static_dir.mkdir(parents=True, exist_ok=True)

    if do_json:
        (static_dir / "mdr-decisions.json").write_text(export_json(decisions), encoding="utf-8")
    if do_csv:
        cols = list(get_config(app, "default_columns") or [])
        (static_dir / "mdr-decisions.csv").write_text(
            export_csv(decisions, columns=cols), encoding="utf-8"
        )


def _warn_revisit_due(app: Sphinx, env: BuildEnvironment) -> None:
    from sphinx.util import logging

    from doxtr_mdr.collectors import get_mdr_env
    from doxtr_mdr.config import get_config

    if not get_config(app, "warn_revisit_due"):
        return
    logger = logging.getLogger("doxtr_mdr")
    mdr_env = get_mdr_env(env)
    for did, dec in mdr_env.all_decisions.items():
        if dec.is_revisit_due():
            loc = f"{dec.docname}:{dec.lineno}" if dec.docname else did
            logger.warning(
                f"Decision {did} is due for revisit (revisit_on: {dec.revisit_on})",
                location=loc,
                type="mdr",
                subtype="revisit_due",
            )
