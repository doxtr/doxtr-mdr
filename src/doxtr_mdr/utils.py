"""Shared HTML, LaTeX, and text escaping helpers for doxtr-mdr."""

from __future__ import annotations

import html
import re
from typing import Any

_LATEX_REPLACEMENTS: tuple[tuple[str, str], ...] = (
    ("\\", r"\textbackslash{}"),
    ("&", r"\&"),
    ("%", r"\%"),
    ("$", r"\$"),
    ("#", r"\#"),
    ("_", r"\_"),
    ("{", r"\{"),
    ("}", r"\}"),
    ("~", r"\textasciitilde{}"),
    ("^", r"\textasciicircum{}"),
)


def escape_html(value: Any) -> str:
    """Escape text for safe HTML content and attribute values."""
    return html.escape(str(value or ""), quote=True)


def escape_latex(value: Any) -> str:
    """Escape plain text for safe inclusion in LaTeX documents."""
    text = str(value or "")
    out: list[str] = []
    repl = dict(_LATEX_REPLACEMENTS)
    for ch in text:
        out.append(repl.get(ch, ch))
    return "".join(out)


def truncate_text(value: str, max_len: int = 120) -> str:
    """Truncate long text with ellipsis on whitespace boundary when practical."""
    clean = re.sub(r"\s+", " ", value or "").strip()
    if len(clean) <= max_len:
        return clean
    clipped = clean[: max_len - 1].rstrip()
    return clipped + "…"
