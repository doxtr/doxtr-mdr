"""CSV exporter for doxtr-mdr."""

from __future__ import annotations

import csv
import io
from collections.abc import Iterable, Sequence

from doxtr_mdr.constants import DEFAULT_COLUMNS
from doxtr_mdr.fields import BY_NAME, DecisionData, resolve_column_name


def format_csv_cell(decision: DecisionData, column: str) -> str:
    """Format a single decision field for CSV output."""
    val = getattr(decision, column, None)
    if val is None:
        return ""
    if isinstance(val, bool):
        return "true" if val else "false"
    if isinstance(val, list):
        return "; ".join(str(item) for item in val)
    return str(val)


def export_csv(
    decisions: Iterable[DecisionData],
    *,
    columns: Sequence[str] | None = None,
    include_bom: bool = False,
) -> str:
    """Export decisions as RFC 4180 CSV."""
    cols: list[str] = []
    for col in columns or DEFAULT_COLUMNS:
        resolved = resolve_column_name(col)
        if resolved and resolved not in cols:
            cols.append(resolved)
    if not cols:
        cols = list(DEFAULT_COLUMNS)

    buf = io.StringIO()
    if include_bom:
        buf.write("\ufeff")

    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow([BY_NAME[c].label if c in BY_NAME else c for c in cols])
    for dec in decisions:
        writer.writerow([format_csv_cell(dec, c) for c in cols])
    return buf.getvalue()
