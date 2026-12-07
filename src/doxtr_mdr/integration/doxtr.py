"""Optional integration with doxtr-theme-core and doxtr-pdf-layout-core."""

from __future__ import annotations

import copy
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from doxtr_mdr.enums import MdrIntegration

if TYPE_CHECKING:
    from sphinx.application import Sphinx

MDR_COLOR_EXPRESSIONS: dict[str, str] = {
    # Decision statuses
    "mdr@proposed": "dd:info",
    "mdr@accepted": "dd:success",
    "mdr@superseded": "dd:warning",
    "mdr@deprecated": "dd:secondary",
    "mdr@rejected": "dd:danger",
    # Impact levels
    "mdr@low": "dd:secondary",
    "mdr@medium": "dd:primary",
    "mdr@high": "dd:warning",
    "mdr@critical": "dd:danger",
    # Box & typography colors
    "mdr@bg": "dd:surface",
    "mdr@border": "dd:border",
    "mdr@titlebg": "dd:primary",
    "mdr@titlefg": "dd:primary:contrast:fg:page",
    "mdr@text": "dd:text",
    "mdr@label": "dd:text_muted",
}


def detect_doxtr_features(app: Sphinx) -> dict[str, bool]:
    """Detect available doxtr theme extensions without hard dependencies."""
    return {
        "pdf_backend": "doxtr_pdf_layout_core" in app.extensions,
        "theme_core": (
            "doxtr_theme_core" in app.extensions
            or "doxtr_pdf_layout_core" in app.extensions
            or getattr(app.config, "doxtr_dark_mode_strategy_resolved", None) is not None
        ),
        "theme_config": hasattr(app.config, "doxtr_theme_defaults"),
    }


def _core_light_palette_defaults() -> (
    tuple[dict[str, str], Callable[[dict[str, Any], dict[str, Any]], dict[str, Any]]] | None
):
    try:
        from doxtr_theme_core import DOXTR_SEMANTIC_PALETTE, deep_update
    except ImportError:
        try:
            from doxtr_pdf_layout_core.core_config import DOXTR_SEMANTIC_PALETTE
            from doxtr_pdf_layout_core.utils import deep_update
        except ImportError:
            return None
    return copy.deepcopy(DOXTR_SEMANTIC_PALETTE), deep_update


def _merged_semantic_palette(app: Sphinx) -> dict[str, str] | None:
    defaults = _core_light_palette_defaults()
    if defaults is None:
        return None
    base_palette, deep_update = defaults
    config = app.config
    theme_raw = getattr(config, "doxtr_theme_defaults", None) or {}
    user_raw = getattr(config, "doxtr_semantic_palette", None) or {}
    palette_theme = {
        k: v for k, v in (theme_raw.get("semantic_palette", {}) or {}).items() if k != "dark"
    }
    palette_user = {k: v for k, v in user_raw.items() if k != "dark"}
    return deep_update(
        deep_update(base_palette, copy.deepcopy(palette_theme)),
        copy.deepcopy(palette_user),
    )


def _is_dark_mode_enabled(config: Any) -> bool:
    raw_scheme = str(getattr(config, "doxtr_color_scheme", "auto") or "auto").strip().lower()
    if raw_scheme == "dark":
        return True
    if raw_scheme == "light":
        return False
    dark_flag = getattr(config, "doxtr_dark_mode", False)
    if isinstance(dark_flag, (bool, int)):
        return bool(dark_flag)
    return str(dark_flag).strip().lower() not in {"", "0", "false", "no", "none", "off"}


def _resolve_effective_palette(app: Sphinx) -> tuple[dict[str, str], bool] | None:
    light_palette = _merged_semantic_palette(app)
    if not light_palette:
        return None
    config = app.config
    is_dark = _is_dark_mode_enabled(config)
    active_raw = getattr(config, "doxtr_active_semantic_palette", None)
    if isinstance(active_raw, dict) and active_raw:
        return {
            str(k): str(v) for k, v in active_raw.items() if k != "dark" and isinstance(v, str)
        }, is_dark
    if not is_dark:
        return light_palette, False
    try:
        from doxtr_theme_core import compute_dark_palette

        theme_raw = getattr(config, "doxtr_theme_defaults", None) or {}
        theme_pal = theme_raw.get("semantic_palette", {}) if isinstance(theme_raw, dict) else {}
        theme_dark = (
            dict(theme_pal.get("dark", {})) if isinstance(theme_pal.get("dark"), dict) else {}
        )
        user_raw = getattr(config, "doxtr_semantic_palette", None) or {}
        user_dark = (
            dict(user_raw.get("dark", {}))
            if isinstance(user_raw, dict) and isinstance(user_raw.get("dark"), dict)
            else {}
        )
        extra_dark = dict(getattr(config, "doxtr_dark_semantic_palette", None) or {})
        dark_overrides = {
            **{str(k): str(v) for k, v in theme_dark.items() if isinstance(v, str)},
            **{str(k): str(v) for k, v in user_dark.items() if isinstance(v, str)},
            **{str(k): str(v) for k, v in extra_dark.items() if isinstance(v, str)},
        }
        strategy = str(getattr(config, "doxtr_dark_mode_strategy", "auto") or "auto")
        computed = compute_dark_palette(light_palette, dark_overrides, strategy=strategy)
        return {str(k): str(v) for k, v in computed.items() if isinstance(v, str)}, True
    except ImportError:
        return light_palette, True


def resolve_mdr_palette_colors(app: Sphinx) -> dict[str, str]:
    """Resolve WCAG-checked hex overrides for ``mdr@*`` LaTeX color macros."""
    effective = _resolve_effective_palette(app)
    if effective is None:
        return {}
    palette, is_dark = effective
    raw_lvl = getattr(app.config, "_doxtr_resolved_wcag_level", None) or getattr(
        app.config, "doxtr_wcag_level", 4.5
    )
    try:
        wcag_level = float(raw_lvl) if raw_lvl is not None else 4.5
    except (TypeError, ValueError):
        wcag_level = 4.5
    color_debug = bool(getattr(app.config, "doxtr_wcag_color_debug", False))

    page_hex = palette.get("page")
    eff_is_dark: bool | None = (
        None if (isinstance(page_hex, str) and page_hex.startswith("#")) else is_dark
    )

    try:
        from doxtr_theme_core import resolve_container_colors

        container_raw = resolve_container_colors(
            palette,
            bg_key="surface",
            bg_alt_key="surface_alt",
            header_bg_key="primary",
            border_key="border",
            is_dark=eff_is_dark,
            wcag_level=wcag_level,
            color_debug=color_debug,
        )
        container = {str(k): str(v) for k, v in container_raw.items()}
    except (ImportError, AttributeError):
        return {}

    mapping = {
        "mdr@proposed": container.get("info", "#0A58CA"),
        "mdr@accepted": container.get("success", "#157347"),
        "mdr@superseded": container.get("warning", "#B45309"),
        "mdr@deprecated": container.get("secondary", "#59636E"),
        "mdr@rejected": container.get("danger", "#C82333"),
        "mdr@low": container.get("secondary", "#59636E"),
        "mdr@medium": container.get("primary", "#0A58CA"),
        "mdr@high": container.get("warning", "#B45309"),
        "mdr@critical": container.get("danger", "#C82333"),
        "mdr@bg": container.get("bg", "#F8FAFC"),
        "mdr@border": container.get("border", "#CBD5E1"),
        "mdr@titlebg": container.get("header_bg", "#183060"),
        "mdr@titlefg": container.get("header_fg", "#FFFFFF"),
        "mdr@text": container.get("text", "#0F172A"),
        "mdr@label": container.get("text_muted", "#475569"),
    }
    return {
        k: f"#{v.lstrip('#').upper()}"
        for k, v in mapping.items()
        if isinstance(v, str) and v.startswith("#")
    }


def build_mdr_color_preamble(resolved: dict[str, str]) -> str:
    """Build LaTeX ``\\definecolor`` preamble lines for ``mdr@*`` macros."""
    if not resolved:
        return ""
    lines = ["% mdr semantic palette overrides"]
    for macro_name, hex_color in resolved.items():
        clean = hex_color.lstrip("#")
        if len(clean) >= 6:
            lines.append(f"\\definecolor{{{macro_name}}}{{HTML}}{{{clean[:6].upper()}}}")
    if len(lines) == 1:
        return ""
    return "\n".join(lines) + "\n"


def apply_doxtr_semantic_colors(app: Sphinx) -> None:
    """Inject ``\\definecolor{mdr@*}`` overrides when ``doxtr-pdf-layout-core`` is active."""
    from doxtr_mdr.config import get_config

    if get_config(app, "doxtr_integration") == MdrIntegration.DISABLED.value:
        return
    features = detect_doxtr_features(app)
    if not features["pdf_backend"]:
        return

    resolved = resolve_mdr_palette_colors(app)
    if not resolved:
        return
    block = build_mdr_color_preamble(resolved)
    if not block:
        return

    latex_elements = dict(getattr(app.config, "latex_elements", {}) or {})
    existing = latex_elements.get("preamble", "")
    marker = "% mdr semantic palette overrides"
    if marker in existing:
        return
    latex_elements["preamble"] = existing + "\n" + block
    app.config.latex_elements = latex_elements


def get_landscape_min_columns(config_or_app: Any) -> int:
    default_min = 4
    try:
        from doxtr_pdf_layout_core.ast_processors.landscape import DEFAULT_MIN_COLUMNS

        default_min = int(DEFAULT_MIN_COLUMNS)
    except ImportError:
        pass
    cfg = getattr(config_or_app, "config", config_or_app)
    val = getattr(cfg, "doxtr_landscape_min_columns", None)
    return val if isinstance(val, int) and val > 0 else default_min


def wrap_longtable_in_landscape(body: str, col_count: int) -> str:
    n = col_count if isinstance(col_count, int) and col_count > 0 else 1
    return f"\n\\begin{{doxtradaptivelandscape}}[{n}]\n{body}\n\\end{{doxtradaptivelandscape}}\n"
