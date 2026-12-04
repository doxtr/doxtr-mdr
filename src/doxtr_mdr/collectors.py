"""Sphinx environment collector for doxtr-mdr."""

from __future__ import annotations

from collections.abc import Set as AbstractSet
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from docutils import nodes
from sphinx.environment.collectors import EnvironmentCollector

from doxtr_mdr.fields import DecisionData

if TYPE_CHECKING:
    from sphinx.application import Sphinx
    from sphinx.environment import BuildEnvironment


@dataclass
class MdrEnvironment:
    """Container attached to ``env.mdr_env`` holding collected micro decisions."""

    all_decisions: dict[str, DecisionData] = field(default_factory=dict)
    pending_rst_updates: list[tuple[Any, ...]] = field(default_factory=list)


def get_mdr_env(env: BuildEnvironment) -> MdrEnvironment:
    """Return or initialize the ``MdrEnvironment`` on ``env``."""
    mdr_env = getattr(env, "mdr_env", None)
    if not isinstance(mdr_env, MdrEnvironment):
        mdr_env = MdrEnvironment()
        env.mdr_env = mdr_env  # type: ignore[attr-defined]
    return mdr_env


class MdrCollector(EnvironmentCollector):
    """Collect ``mdr_node`` directives across documents in parallel-safe builds."""

    def clear_doc(self, app: Sphinx, env: BuildEnvironment, docname: str) -> None:
        mdr_env = get_mdr_env(env)
        stale = [
            did
            for did, dec in mdr_env.all_decisions.items()
            if dec.docname == docname and dec.source in {"rst", "merged"}
        ]
        for did in stale:
            del mdr_env.all_decisions[did]

    def merge_other(
        self,
        app: Sphinx,
        env: BuildEnvironment,
        docnames: AbstractSet[str],
        other: BuildEnvironment,
    ) -> None:
        mdr_env = get_mdr_env(env)
        other_env = get_mdr_env(other)
        for did, dec in other_env.all_decisions.items():
            if dec.docname in docnames:
                mdr_env.all_decisions[did] = dec

    def process_doc(self, app: Sphinx, doctree: nodes.document) -> None:
        from doxtr_mdr.nodes import mdr_node

        env = app.env
        mdr_env = get_mdr_env(env)
        domain = env.get_domain("mdr")

        for node in doctree.findall(mdr_node):
            dec = node.get("decision")
            if not isinstance(dec, DecisionData):
                continue
            dec.docname = env.docname
            dec.lineno = node.line
            dec.content_nodes = list(node.children)
            dec.source = "rst"
            mdr_env.all_decisions[dec.id] = dec
            if hasattr(domain, "note_decision"):
                domain.note_decision(dec.id, env.docname, node.line or 0, dec.title)

    def get_updated_docs(self, app: Sphinx, env: BuildEnvironment) -> list[str]:
        return []
