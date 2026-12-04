"""Sphinx domain for doxtr-mdr micro decisions."""

from __future__ import annotations

from collections.abc import Iterable
from collections.abc import Set as AbstractSet
from typing import TYPE_CHECKING, Any

from docutils import nodes
from sphinx.domains import Domain, ObjType
from sphinx.roles import XRefRole
from sphinx.util.nodes import make_refnode

from doxtr_mdr.fields import sanitize_html_id

if TYPE_CHECKING:
    from sphinx.addnodes import pending_xref
    from sphinx.builders import Builder
    from sphinx.environment import BuildEnvironment


class MdrXRefRole(XRefRole):
    """Cross-reference role for micro decision records (``:mdr:decision:`ID```)."""

    def process_link(
        self,
        env: BuildEnvironment,
        refnode: nodes.Element,
        has_explicit_title: bool,
        title: str,
        target: str,
    ) -> tuple[str, str]:
        refnode["mdr:decision_id"] = target.strip()
        if not has_explicit_title:
            title = target.strip()
        return title, target.strip()


class MdrDomain(Domain):
    """Sphinx domain storing micro-decision anchors and resolving cross-references."""

    name = "mdr"
    label = "Micro Decisions"

    object_types = {
        "decision": ObjType("decision", "decision"),
    }

    directives = {}

    roles = {
        "decision": MdrXRefRole(),
    }

    initial_data = {
        "decisions": {},  # decision_id -> (docname, lineno, title)
    }

    @property
    def decisions(self) -> dict[str, tuple[str, int, str]]:
        """Mapping of decision_id -> (docname, lineno, title)."""
        data: dict[str, tuple[str, int, str]] = self.data.setdefault("decisions", {})
        return data

    def note_decision(
        self,
        decision_id: str,
        docname: str,
        lineno: int,
        title: str,
    ) -> None:
        """Record a decision definition location in domain data."""
        self.decisions[decision_id] = (docname, lineno, title)

    def clear_doc(self, docname: str) -> None:
        """Remove decisions originating from ``docname`` before re-read."""
        stale = [did for did, (doc, _, _) in self.decisions.items() if doc == docname]
        for did in stale:
            del self.decisions[did]

    def merge_domaindata(
        self,
        docnames: AbstractSet[str],
        otherdata: dict[str, Any],
    ) -> None:
        """Merge domain entries from parallel workers."""
        for did, entry in otherdata.get("decisions", {}).items():
            if entry[0] in docnames:
                self.decisions[did] = entry

    def resolve_xref(
        self,
        env: BuildEnvironment,
        fromdocname: str,
        builder: Builder,
        typ: str,
        target: str,
        node: pending_xref,
        contnode: nodes.Element,
    ) -> nodes.reference | None:
        """Resolve a ``pending_xref`` to its decision anchor."""
        entry = self.decisions.get(target)
        if entry is None:
            return None
        docname, _lineno, title = entry
        anchor = sanitize_html_id(target)
        return make_refnode(builder, fromdocname, docname, anchor, contnode, title)

    def get_objects(self) -> Iterable[tuple[str, str, str, str, str, int]]:
        """Yield object entries for Sphinx inventory and intersphinx."""
        for did, (docname, _lineno, _title) in self.decisions.items():
            anchor = sanitize_html_id(did)
            yield (did, did, "decision", docname, anchor, 1)
