"""Enumerations for doxtr-mdr."""

from __future__ import annotations

from enum import Enum


class DecisionStatus(str, Enum):
    """Lifecycle status of a micro decision."""

    PROPOSED = "proposed"
    ACCEPTED = "accepted"
    SUPERSEDED = "superseded"
    DEPRECATED = "deprecated"
    REJECTED = "rejected"


class DecisionImpact(str, Enum):
    """Impact level of a micro decision."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class ListFormat(str, Enum):
    """Supported rendering formats for decision lists."""

    TABLE = "table"
    CARDS = "cards"
    LIST = "list"


class ConflictAction(str, Enum):
    """Policy when bidirectional RST <-> JSON sync detects a conflict."""

    ERROR = "error"
    WARN = "warn"
    PREFER_RST = "prefer-rst"
    PREFER_JSON = "prefer-json"


class MdrIntegration(str, Enum):
    """Doxtr theme-core integration mode."""

    AUTO = "auto"
    ENABLED = "enabled"
    DISABLED = "disabled"


class IdFormat(str, Enum):
    """Auto-generated decision ID format."""

    SEQUENTIAL = "sequential"
    HASH = "hash"


class LatexLayout(str, Enum):
    """LaTeX box layout style."""

    DEFAULT = "default"
    COMPACT = "compact"
