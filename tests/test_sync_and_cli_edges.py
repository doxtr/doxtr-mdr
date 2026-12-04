"""Additional unit and integration tests for sync writeback, CLI config, and output modes."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

from click.testing import CliRunner
from sphinx.application import Sphinx

from doxtr_mdr.cli.config import load_cli_config
from doxtr_mdr.cli.main import cli
from doxtr_mdr.fields import DecisionData
from doxtr_mdr.sync import JsonStore


def test_sphinx_bidirectional_writeback_and_json_hydration(
    build_sphinx: Callable[..., tuple[Sphinx, Path]], tmp_path: Path
) -> None:
    rst_doc = (
        "Decisions\n"
        "=========\n\n"
        ".. mdr:: Cache API responses\n"
        "   :id: MDR-201\n"
        "   :status: proposed\n"
        "   :impact: medium\n\n"
        ".. mdr-list::\n"
        "   :format: table\n\n"
        "See :mdr:`MDR-201` and :mdr:`MDR-999`.\n"
    )
    # Build 1: creates .mdr/decisions.json with snapshot
    app1, _ = build_sphinx({"index.rst": rst_doc}, builder="html", name="sync_wb")
    srcdir = Path(app1.srcdir)
    store = JsonStore(srcdir / ".mdr" / "decisions.json")
    assert store.get("MDR-201").status == "proposed"

    # Simulate external edit via CLI/Web in JSON store + a JSON-only decision MDR-999
    store.update("MDR-201", {"status": "accepted", "rationale": "Verified benchmarks"})
    store.add(
        DecisionData(
            id="MDR-999",
            title="JSON-only CLI decision",
            status="accepted",
            impact="high",
            scope="cli",
        )
    )

    # Build 2: JSON-only change writes back to RST; JSON-only MDR-999 renders in mdr-list
    _, outdir2 = build_sphinx({"index.rst": rst_doc}, builder="html", name="sync_wb")
    updated_rst = (srcdir / "index.rst").read_text(encoding="utf-8")
    assert ":status: accepted" in updated_rst
    assert ":rationale: Verified benchmarks" in updated_rst
    html2 = (outdir2 / "index.html").read_text(encoding="utf-8")
    assert "JSON-only CLI decision" in html2


def test_cli_config_hints_and_plain_output(tmp_path: Path) -> None:
    proj = tmp_path / "proj"
    proj.mkdir()
    (proj / "conf.py").write_text(
        "mdr_json_file = 'custom/decisions.json'\n"
        "mdr_id_prefix = 'ADR'\n"
        "mdr_default_status = 'proposed'\n",
        encoding="utf-8",
    )
    cfg = load_cli_config(cwd=proj)
    assert cfg.id_prefix == "ADR"
    assert cfg.default_status == "proposed"
    assert cfg.store_path == (proj / "custom" / "decisions.json").resolve()

    runner = CliRunner()
    assert runner.invoke(cli, ["--store", str(cfg.store_path), "init"]).exit_code == 0
    res = runner.invoke(
        cli,
        ["--store", str(cfg.store_path), "--color", "never", "add", "Plain output check"],
    )
    assert res.exit_code == 0
    for fmt in ("table", "cards", "list"):
        out = runner.invoke(
            cli,
            ["--store", str(cfg.store_path), "--color", "never", "list", "-f", fmt],
        )
        assert out.exit_code == 0
        assert "Plain output check" in out.output
    stats = runner.invoke(cli, ["--store", str(cfg.store_path), "--color", "never", "stats"])
    assert stats.exit_code == 0

    j_stats = runner.invoke(cli, ["--store", str(cfg.store_path), "--json", "stats"])
    assert j_stats.exit_code == 0
    assert json.loads(j_stats.output)["total"] == 1
