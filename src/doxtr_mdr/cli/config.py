"""CLI configuration discovery and loading for doxtr-mdr."""

from __future__ import annotations

import ast
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from doxtr_mdr.constants import (
    DEFAULT_COLUMNS,
    DEFAULT_ID_PREFIX,
    DEFAULT_IMPACT,
    DEFAULT_IMPACTS,
    DEFAULT_JSON_FILE,
    DEFAULT_STATUS,
    DEFAULT_STATUSES,
)
from doxtr_mdr.enums import IdFormat

if sys.version_info >= (3, 11):
    import tomllib
else:  # pragma: no cover
    import tomli as tomllib


@dataclass
class MdrCliConfig:
    """Resolved runtime configuration for the ``mdr`` CLI, TUI, and Web UI."""

    project_root: Path
    store_path: Path
    id_prefix: str = DEFAULT_ID_PREFIX
    id_format: str = IdFormat.SEQUENTIAL.value
    default_status: str = DEFAULT_STATUS
    default_impact: str = DEFAULT_IMPACT
    default_columns: list[str] = field(default_factory=lambda: list(DEFAULT_COLUMNS))
    statuses: list[str] = field(default_factory=lambda: list(DEFAULT_STATUSES))
    impacts: list[str] = field(default_factory=lambda: list(DEFAULT_IMPACTS))


def _find_project_root(start: Path) -> Path:
    """Walk upward from ``start`` looking for ``.mdr.toml``, ``.mdr/``, or ``conf.py``."""
    cur = start.resolve()
    for candidate in (cur, *cur.parents):
        if (candidate / ".mdr.toml").exists() or (candidate / ".mdr").is_dir():
            return candidate
        if (candidate / "conf.py").exists() or (candidate / "source" / "conf.py").exists():
            return candidate
        if (candidate / ".git").exists():
            return candidate
    return cur


def _read_sphinx_conf_hints(conf_py: Path) -> dict[str, Any]:
    """Safely extract literal ``mdr_*`` assignments from a Sphinx ``conf.py`` via AST."""
    hints: dict[str, Any] = {}
    try:
        tree = ast.parse(conf_py.read_text(encoding="utf-8"))
    except (OSError, SyntaxError):
        return hints

    for stmt in tree.body:
        if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1:
            target = stmt.targets[0]
            if isinstance(target, ast.Name) and target.id.startswith("mdr_"):
                try:
                    hints[target.id] = ast.literal_eval(stmt.value)
                except (ValueError, TypeError):
                    pass
    return hints


def load_cli_config(
    *,
    config_file: Path | str | None = None,
    store_override: Path | str | None = None,
    cwd: Path | None = None,
) -> MdrCliConfig:
    """Load CLI configuration from ``.mdr.toml`` and/or Sphinx ``conf.py``."""
    base_dir = Path(cwd) if cwd else Path.cwd()
    if config_file is not None:
        cfg_path = Path(config_file).resolve()
        root = cfg_path.parent
    else:
        root = _find_project_root(base_dir)
        cfg_path = root / ".mdr.toml"

    toml_data: dict[str, Any] = {}
    if cfg_path.exists():
        with open(cfg_path, "rb") as handle:
            parsed = tomllib.load(handle)
        if isinstance(parsed, dict):
            toml_data = parsed

    mdr_sec = toml_data.get("mdr", toml_data)
    if not isinstance(mdr_sec, dict):
        mdr_sec = {}

    conf_hints: dict[str, Any] = {}
    for candidate in (root / "conf.py", root / "source" / "conf.py"):
        if candidate.exists():
            conf_hints = _read_sphinx_conf_hints(candidate)
            break

    raw_json = (
        str(store_override)
        if store_override is not None
        else str(mdr_sec.get("json_file") or conf_hints.get("mdr_json_file") or DEFAULT_JSON_FILE)
    )
    store_path = Path(raw_json)
    if not store_path.is_absolute():
        store_path = (root / store_path).resolve()

    return MdrCliConfig(
        project_root=root,
        store_path=store_path,
        id_prefix=str(
            mdr_sec.get("id_prefix") or conf_hints.get("mdr_id_prefix") or DEFAULT_ID_PREFIX
        ),
        id_format=str(mdr_sec.get("id_format") or IdFormat.SEQUENTIAL.value),
        default_status=str(
            mdr_sec.get("default_status") or conf_hints.get("mdr_default_status") or DEFAULT_STATUS
        ),
        default_impact=str(
            mdr_sec.get("default_impact") or conf_hints.get("mdr_default_impact") or DEFAULT_IMPACT
        ),
        default_columns=list(
            mdr_sec.get("default_columns")
            or conf_hints.get("mdr_default_columns")
            or DEFAULT_COLUMNS
        ),
        statuses=list(
            mdr_sec.get("statuses") or conf_hints.get("mdr_statuses") or DEFAULT_STATUSES
        ),
        impacts=list(mdr_sec.get("impacts") or conf_hints.get("mdr_impacts") or DEFAULT_IMPACTS),
    )


def write_default_toml(path: Path, *, json_file: str = DEFAULT_JSON_FILE) -> None:
    """Write a starter ``.mdr.toml`` configuration file."""
    content = (
        "[mdr]\n"
        f'json_file = "{json_file}"\n'
        f'id_prefix = "{DEFAULT_ID_PREFIX}"\n'
        f'id_format = "{IdFormat.SEQUENTIAL.value}"\n'
        f'default_status = "{DEFAULT_STATUS}"\n'
        f'default_impact = "{DEFAULT_IMPACT}"\n'
    )
    path.write_text(content, encoding="utf-8")
