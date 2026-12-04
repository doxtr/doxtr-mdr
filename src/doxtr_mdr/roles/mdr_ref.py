"""Cross-reference role ``:mdr:`` for micro decision records."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from docutils import nodes
from sphinx.addnodes import pending_xref
from sphinx.util.nodes import split_explicit_title

from doxtr_mdr.fields import sanitize_html_id

if TYPE_CHECKING:
    from docutils.parsers.rst.states import Inliner
    from sphinx.application import Sphinx
    from sphinx.environment import BuildEnvironment


def mdr_role(
    name: str,
    rawtext: str,
    text: str,
    lineno: int,
    inliner: Inliner,
    options: dict[str, Any] | None = None,
    content: list[str] | None = None,
) -> tuple[list[nodes.Node], list[nodes.system_message]]:
    """Role handler for ``:mdr:`MDR-001``` and ``:mdr:`Custom Text <MDR-001>```."""
    has_explicit_title, title, target = split_explicit_title(text)
    clean_target = target.strip()

    ref_node = pending_xref(
        rawtext,
        refdomain="mdr",
        reftype="decision",
        reftarget=clean_target,
        refwarn=True,
        refexplicit=has_explicit_title,
        classes=["mdr-ref"],
    )
    ref_node["mdr_target"] = clean_target
    display = title if has_explicit_title else clean_target
    ref_node += nodes.literal(rawtext, display, classes=["xref", "mdr"])
    return [ref_node], []


def resolve_mdr_xref(
    app: Sphinx,
    env: BuildEnvironment,
    node: pending_xref,
    contnode: nodes.Node,
) -> nodes.reference | None:
    """Fallback resolver for JSON-only decisions on Sphinx ``missing-reference``."""
    if node.get("refdomain") != "mdr" and node.get("reftype") not in {"mdr", "decision"}:
        return None

    from doxtr_mdr.collectors import get_mdr_env

    target = str(node.get("mdr_target") or node.get("reftarget") or "").strip()
    mdr_env = get_mdr_env(env)
    dec = mdr_env.all_decisions.get(target)
    if dec is None:
        return None

    anchor = sanitize_html_id(dec.id)
    if dec.docname:
        try:
            refuri = f"{app.builder.get_relative_uri(env.docname, dec.docname)}#{anchor}"
        except Exception:  # noqa: BLE001
            refuri = f"#{anchor}"
    else:
        # JSON-only decision (no dedicated RST definition page)
        refuri = f"#{anchor}"

    ref = nodes.reference("", "", internal=True, refuri=refuri, classes=["mdr-ref"])
    ref["title"] = f"{dec.id}: {dec.title}"
    ref += contnode
    return ref
