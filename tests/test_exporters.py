"""Tests for CSV, Markdown, JSON, and standalone HTML exporters."""

from __future__ import annotations

import csv
import io
import json
import re
from pathlib import Path

from doxtr_mdr.exporters import (
    export_csv,
    export_html,
    export_json,
    export_markdown,
    export_markdown_dir,
)
from doxtr_mdr.fields import DecisionData


def test_export_csv(sample_decisions: list[DecisionData]) -> None:
    out = export_csv(sample_decisions, columns=["id", "title", "status", "tags"], include_bom=True)
    assert out.startswith("\ufeff")
    rows = list(csv.reader(io.StringIO(out.lstrip("\ufeff"))))
    assert rows[0] == ["ID", "Title", "Status", "Tags"]
    assert rows[1][0] == "MDR-001"
    assert rows[1][3] == "storage; json"


def test_export_markdown_styles_and_split_dir(
    sample_decisions: list[DecisionData], tmp_path: Path
) -> None:
    table_md = export_markdown(sample_decisions, style="table", columns=["id", "title", "status"])
    assert "| ID | Title | Status |" in table_md
    assert "| MDR-001 |" in table_md

    cards_md = export_markdown(sample_decisions, style="cards")
    assert "### [MDR-001]" in cards_md
    assert "**Rationale**" in cards_md

    adr_md = export_markdown(sample_decisions, style="adr")
    assert "# MDR-001:" in adr_md
    assert "## Considered Options" in adr_md

    written = export_markdown_dir(sample_decisions, tmp_path / "mdr-docs")
    assert (tmp_path / "mdr-docs" / "index.md").exists()
    assert len(written) == len(sample_decisions) + 1


def test_export_json_and_html(sample_decisions: list[DecisionData]) -> None:
    raw_json = export_json(sample_decisions)
    parsed = json.loads(raw_json)
    assert parsed["count"] == len(sample_decisions)
    assert parsed["decisions"][0]["id"] == "MDR-001"

    xss_dec = DecisionData(id="XSS-1", title="Test </script><script>alert(1)</script>")
    html_out = export_html([*sample_decisions, xss_dec], title="Decisions", default_view="cards")
    assert "<title>Decisions</title>" in html_out
    assert "</script><script>alert(1)" not in html_out
    assert "<\\/script>" in html_out
    match = re.search(r'<script id="mdr-data" type="application/json">(.*?)</script>', html_out)
    assert match is not None
    embedded = json.loads(match.group(1).replace("<\\/", "</"))
    assert len(embedded) == len(sample_decisions) + 1
