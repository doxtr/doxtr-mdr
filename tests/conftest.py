"""Shared test fixtures for doxtr-mdr."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest
from sphinx.application import Sphinx

from doxtr_mdr.fields import DecisionData
from doxtr_mdr.sync import JsonStore


@pytest.fixture
def sample_decisions() -> list[DecisionData]:
    """Return a diverse deterministic list of micro decisions for tests."""
    return [
        DecisionData(
            id="MDR-001",
            title="Use JSON store with atomic writes",
            status="accepted",
            impact="high",
            decided_on="2026-01-10",
            scope="storage",
            deciders=["alice", "bob"],
            tags=["storage", "json"],
            rationale="Human-readable and git-friendly persistence.",
            context="Need standalone CLI and Sphinx sync.",
            alternatives=["SQLite", "YAML files"],
            consequences="Must guard concurrent writes with locks.",
        ),
        DecisionData(
            id="MDR-002",
            title="Adopt stdlib ThreadingHTTPServer for Web UI",
            status="proposed",
            impact="medium",
            decided_on="2026-02-05",
            scope="web",
            deciders=["alice"],
            tags=["web", "container"],
            rationale="Zero runtime dependencies inside reactor containers.",
            revisit_on="2026-01-01",  # in the past -> revisit due
        ),
        DecisionData(
            id="MDR-003",
            title="Use legacy XML format",
            status="superseded",
            impact="low",
            decided_on="2025-11-20",
            scope="storage",
            deciders=["carol"],
            tags=["legacy"],
            superseded_by=["MDR-001"],
        ),
        DecisionData(
            id="MDR-004",
            title="Require TLS on external endpoints",
            status="accepted",
            impact="critical",
            decided_on="2026-03-01",
            scope="security",
            deciders=["bob"],
            tags=["security", "web"],
            rationale="Protect tokens in transit.",
        ),
    ]


@pytest.fixture
def populated_store(tmp_path: Path, sample_decisions: list[DecisionData]) -> JsonStore:
    """Create a temporary JsonStore pre-populated with sample decisions."""
    store = JsonStore(tmp_path / ".mdr" / "decisions.json")
    store.save_all({d.id: d for d in sample_decisions})
    return store


@pytest.fixture
def build_sphinx(tmp_path: Path) -> Callable[..., tuple[Sphinx, Path]]:
    """Helper fixture to create and build a temporary Sphinx project."""

    def _build(
        files: dict[str, str],
        *,
        conf_extra: str = "",
        extensions: list[str] | None = None,
        builder: str = "html",
        confoverrides: dict[str, object] | None = None,
        name: str = "proj",
    ) -> tuple[Sphinx, Path]:
        srcdir = tmp_path / f"{name}_src"
        outdir = tmp_path / f"{name}_out_{builder}"
        doctreedir = tmp_path / f"{name}_doctrees_{builder}"
        srcdir.mkdir(parents=True, exist_ok=True)
        exts = extensions if extensions is not None else ["doxtr_mdr"]
        conf_py = f"extensions = {exts!r}\nmaster_doc = 'index'\n{conf_extra}\n"
        (srcdir / "conf.py").write_text(conf_py, encoding="utf-8")
        for rel_path, content in files.items():
            target = srcdir / rel_path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")

        app = Sphinx(
            srcdir=str(srcdir),
            confdir=str(srcdir),
            outdir=str(outdir),
            doctreedir=str(doctreedir),
            buildername=builder,
            confoverrides=confoverrides or {},
            warningiserror=False,
        )
        app.build()
        return app, outdir

    return _build
