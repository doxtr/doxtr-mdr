"""Optional Jinja2 template loader with project-override resolution and pure-Python fallback."""

from __future__ import annotations

from pathlib import Path
from typing import Any

try:
    import jinja2

    JINJA2_AVAILABLE = True
except ImportError:  # pragma: no cover
    jinja2 = None  # type: ignore[assignment]
    JINJA2_AVAILABLE = False

_DEFAULT_TEMPLATE_DIR = Path(__file__).parent / "templates" / "html"


def render_html_template(
    template_name: str,
    context: dict[str, Any],
    *,
    srcdir: str | Path | None = None,
) -> str | None:
    """Render an HTML template via Jinja2 if installed, respecting ``_mdr/templates/html/`` overrides.

    Returns ``None`` if Jinja2 is not installed so callers can use the pure-Python fallback.
    """
    if not JINJA2_AVAILABLE or jinja2 is None:
        return None

    search_paths: list[str] = []
    if srcdir is not None:
        override_dir = Path(srcdir) / "_mdr" / "templates" / "html"
        if override_dir.is_dir():
            search_paths.append(str(override_dir))
    search_paths.append(str(_DEFAULT_TEMPLATE_DIR))

    env = jinja2.Environment(
        loader=jinja2.FileSystemLoader(search_paths),
        autoescape=jinja2.select_autoescape(["html", "xml"]),
        trim_blocks=True,
        lstrip_blocks=True,
    )
    tpl = env.get_template(template_name)
    return tpl.render(**context)
