"""Sphinx configuration registration and lookup for doxtr-mdr."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Literal

from doxtr_mdr.constants import (
    DEFAULT_COLUMNS,
    DEFAULT_ID_PREFIX,
    DEFAULT_IMPACT,
    DEFAULT_IMPACTS,
    DEFAULT_JSON_FILE,
    DEFAULT_STATUS,
    DEFAULT_STATUSES,
)
from doxtr_mdr.enums import ConflictAction, LatexLayout, MdrIntegration

if TYPE_CHECKING:
    from sphinx.application import Sphinx

_CONFIG_SPEC: dict[str, tuple[Any, Literal["", "env", "html", "epub"]]] = {
    "enabled": (True, "env"),
    "json_file": (DEFAULT_JSON_FILE, "env"),
    "auto_create_json": (True, "env"),
    "sync_on_build": (True, "env"),
    "conflict_action": (ConflictAction.WARN.value, "env"),
    "default_status": (DEFAULT_STATUS, "env"),
    "default_impact": (DEFAULT_IMPACT, "env"),
    "id_prefix": (DEFAULT_ID_PREFIX, "env"),
    "statuses": (list(DEFAULT_STATUSES), "env"),
    "impacts": (list(DEFAULT_IMPACTS), "env"),
    "required_fields": ([], "env"),
    "warn_revisit_due": (True, "env"),
    "html_theme": ("default", "html"),
    "latex_theme": ("default", "env"),
    "epub_theme": ("default", "epub"),
    "html_css_files": ([], "html"),
    "latex_preamble": ("", "env"),
    "latex_layout": (LatexLayout.DEFAULT.value, "env"),
    "latex_column_specs": ({}, "env"),
    "export_json": (False, "env"),
    "export_csv": (False, "env"),
    "doxtr_integration": (MdrIntegration.AUTO.value, "env"),
    "default_columns": (list(DEFAULT_COLUMNS), "env"),
    "searchable_lists": (True, "html"),
}


def setup_config(app: Sphinx) -> None:
    """Register all ``mdr_*`` Sphinx configuration options."""
    for short_name, (default, rebuild) in _CONFIG_SPEC.items():
        full_name = f"mdr_{short_name}"
        if full_name not in app.config.values:
            val = (
                list(default)
                if isinstance(default, list)
                else (dict(default) if isinstance(default, dict) else default)
            )
            app.add_config_value(full_name, val, rebuild)


def get_config(app_or_config: Any, key: str) -> Any:
    """Read an ``mdr_*`` configuration option from a Sphinx app or Config object."""
    full_name = key if key.startswith("mdr_") else f"mdr_{key}"
    short_name = full_name.removeprefix("mdr_")
    default = _CONFIG_SPEC.get(short_name, (None, ""))[0]
    cfg = getattr(app_or_config, "config", app_or_config)
    return getattr(cfg, full_name, default)
