"""Tests for the Click + Rich ``mdr`` CLI."""

from __future__ import annotations

import json
from pathlib import Path

from click.testing import CliRunner

from doxtr_mdr.cli.main import cli


def test_cli_full_lifecycle(tmp_path: Path) -> None:
    runner = CliRunner()
    store = tmp_path / ".mdr" / "decisions.json"

    res_init = runner.invoke(cli, ["--store", str(store), "init"])
    assert res_init.exit_code == 0
    assert store.exists()

    res_add = runner.invoke(
        cli,
        [
            "--store",
            str(store),
            "--json",
            "add",
            "Use Click for CLI",
            "--impact",
            "high",
            "--scope",
            "cli",
            "--tag",
            "cli,ux",
            "--rationale",
            "Matches doxtr-doto.",
            "--alternative",
            "argparse",
            "--alternative",
            "typer",
        ],
    )
    assert res_add.exit_code == 0, res_add.output
    added = json.loads(res_add.output)
    assert added["id"] == "MDR-001"
    assert added["alternatives"] == ["argparse", "typer"]

    res_add2 = runner.invoke(
        cli,
        [
            "--store",
            str(store),
            "add",
            "Use stdlib HTTP server",
            "--status",
            "proposed",
            "--impact",
            "medium",
            "--scope",
            "web",
        ],
    )
    assert res_add2.exit_code == 0

    for fmt in ("table", "cards", "list", "json", "csv", "markdown"):
        res_list = runner.invoke(
            cli,
            ["--store", str(store), "list", "--format", fmt, "--sort", "impact"],
        )
        assert res_list.exit_code == 0, (fmt, res_list.output)
        assert "MDR-001" in res_list.output

    res_show = runner.invoke(cli, ["--store", str(store), "show", "MDR-001"])
    assert res_show.exit_code == 0
    assert "Use Click for CLI" in res_show.output

    res_upd = runner.invoke(
        cli,
        ["--store", str(store), "update", "MDR-002", "--add-tag", "server", "--scope", "api"],
    )
    assert res_upd.exit_code == 0

    res_stat = runner.invoke(cli, ["--store", str(store), "status", "MDR-002", "accepted"])
    assert res_stat.exit_code == 0
    assert "MDR-002 -> accepted" in res_stat.output

    res_sup = runner.invoke(
        cli,
        ["--store", str(store), "supersede", "MDR-002", "Use ThreadingHTTPServer"],
    )
    assert res_sup.exit_code == 0
    assert "MDR-002 superseded by MDR-003" in res_sup.output

    res_search = runner.invoke(
        cli,
        ["--store", str(store), "--json", "search", "^Use.*Click", "--regex"],
    )
    assert res_search.exit_code == 0, res_search.output
    hits = json.loads(res_search.output)["decisions"]
    assert [h["id"] for h in hits] == ["MDR-001"]

    res_stats = runner.invoke(cli, ["--store", str(store), "stats", "--group-by", "status"])
    assert res_stats.exit_code == 0
    assert "accepted" in res_stats.output

    out_html = tmp_path / "report.html"
    res_exp = runner.invoke(
        cli,
        ["--store", str(store), "export", "-f", "html", "--style", "cards", "-o", str(out_html)],
    )
    assert res_exp.exit_code == 0
    assert out_html.exists()

    split_dir = tmp_path / "adrs"
    res_split = runner.invoke(
        cli,
        ["--store", str(store), "export", "--split-dir", str(split_dir)],
    )
    assert res_split.exit_code == 0
    assert (split_dir / "index.md").exists()

    assert runner.invoke(cli, ["--store", str(store), "archive", "MDR-002"]).exit_code == 0
    assert runner.invoke(cli, ["--store", str(store), "unarchive", "MDR-002"]).exit_code == 0
    assert runner.invoke(cli, ["--store", str(store), "delete", "MDR-002", "--yes"]).exit_code == 0
