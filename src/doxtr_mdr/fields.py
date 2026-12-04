"""Central field registry and DecisionData model for doxtr-mdr."""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any

from doxtr_mdr.constants import (
    DEFAULT_IMPACT,
    DEFAULT_IMPACTS,
    DEFAULT_STATUS,
    DEFAULT_STATUSES,
)
from doxtr_mdr.exceptions import MdrCycleError, MdrValidationError

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_SAFE_HTML_ID_RE = re.compile(r"[^a-zA-Z0-9_-]+")


@dataclass(frozen=True)
class FieldDefinition:
    """Metadata describing a single micro-decision field."""

    name: str
    rst_option: str
    json_key: str
    label: str
    field_type: str = "str"  # str | list | date | datetime | bool
    mergeable: bool = True
    displayable: bool = True
    serializable: bool = True
    searchable: bool = True
    sortable: bool = False
    default: Any = None


DECISION_FIELDS: tuple[FieldDefinition, ...] = (
    FieldDefinition(
        name="id",
        rst_option="id",
        json_key="id",
        label="ID",
        field_type="str",
        mergeable=False,
        displayable=True,
        serializable=False,  # stored as dict key in decisions.json
        searchable=True,
        sortable=True,
        default="",
    ),
    FieldDefinition(
        name="title",
        rst_option="title",
        json_key="title",
        label="Title",
        field_type="str",
        mergeable=True,
        displayable=True,
        serializable=True,
        searchable=True,
        sortable=True,
        default="",
    ),
    FieldDefinition(
        name="status",
        rst_option="status",
        json_key="status",
        label="Status",
        field_type="str",
        mergeable=True,
        displayable=True,
        serializable=True,
        searchable=True,
        sortable=True,
        default=DEFAULT_STATUS,
    ),
    FieldDefinition(
        name="impact",
        rst_option="impact",
        json_key="impact",
        label="Impact",
        field_type="str",
        mergeable=True,
        displayable=True,
        serializable=True,
        searchable=True,
        sortable=True,
        default=DEFAULT_IMPACT,
    ),
    FieldDefinition(
        name="decided_on",
        rst_option="decided-on",
        json_key="decided_on",
        label="Decided On",
        field_type="date",
        mergeable=True,
        displayable=True,
        serializable=True,
        searchable=False,
        sortable=True,
        default=None,
    ),
    FieldDefinition(
        name="scope",
        rst_option="scope",
        json_key="scope",
        label="Scope",
        field_type="str",
        mergeable=True,
        displayable=True,
        serializable=True,
        searchable=True,
        sortable=True,
        default=None,
    ),
    FieldDefinition(
        name="deciders",
        rst_option="deciders",
        json_key="deciders",
        label="Deciders",
        field_type="list",
        mergeable=True,
        displayable=True,
        serializable=True,
        searchable=True,
        sortable=False,
        default=list,
    ),
    FieldDefinition(
        name="tags",
        rst_option="tags",
        json_key="tags",
        label="Tags",
        field_type="list",
        mergeable=True,
        displayable=True,
        serializable=True,
        searchable=True,
        sortable=False,
        default=list,
    ),
    FieldDefinition(
        name="rationale",
        rst_option="rationale",
        json_key="rationale",
        label="Rationale",
        field_type="str",
        mergeable=True,
        displayable=True,
        serializable=True,
        searchable=True,
        sortable=False,
        default="",
    ),
    FieldDefinition(
        name="context",
        rst_option="context",
        json_key="context",
        label="Context",
        field_type="str",
        mergeable=True,
        displayable=True,
        serializable=True,
        searchable=True,
        sortable=False,
        default="",
    ),
    FieldDefinition(
        name="alternatives",
        rst_option="alternatives",
        json_key="alternatives",
        label="Alternatives",
        field_type="list",
        mergeable=True,
        displayable=True,
        serializable=True,
        searchable=True,
        sortable=False,
        default=list,
    ),
    FieldDefinition(
        name="consequences",
        rst_option="consequences",
        json_key="consequences",
        label="Consequences",
        field_type="str",
        mergeable=True,
        displayable=True,
        serializable=True,
        searchable=True,
        sortable=False,
        default="",
    ),
    FieldDefinition(
        name="supersedes",
        rst_option="supersedes",
        json_key="supersedes",
        label="Supersedes",
        field_type="list",
        mergeable=True,
        displayable=True,
        serializable=True,
        searchable=True,
        sortable=False,
        default=list,
    ),
    FieldDefinition(
        name="superseded_by",
        rst_option="superseded-by",
        json_key="superseded_by",
        label="Superseded By",
        field_type="list",
        mergeable=True,
        displayable=True,
        serializable=True,
        searchable=True,
        sortable=False,
        default=list,
    ),
    FieldDefinition(
        name="related",
        rst_option="related",
        json_key="related",
        label="Related",
        field_type="list",
        mergeable=True,
        displayable=True,
        serializable=True,
        searchable=True,
        sortable=False,
        default=list,
    ),
    FieldDefinition(
        name="revisit_on",
        rst_option="revisit-on",
        json_key="revisit_on",
        label="Revisit On",
        field_type="date",
        mergeable=True,
        displayable=True,
        serializable=True,
        searchable=False,
        sortable=True,
        default=None,
    ),
    FieldDefinition(
        name="body",
        rst_option="body",
        json_key="body",
        label="Notes",
        field_type="str",
        mergeable=True,
        displayable=False,
        serializable=True,
        searchable=True,
        sortable=False,
        default="",
    ),
    FieldDefinition(
        name="created",
        rst_option="created",
        json_key="created",
        label="Created",
        field_type="datetime",
        mergeable=False,
        displayable=True,
        serializable=True,
        searchable=False,
        sortable=True,
        default=None,
    ),
    FieldDefinition(
        name="updated",
        rst_option="updated",
        json_key="updated",
        label="Updated",
        field_type="datetime",
        mergeable=False,
        displayable=True,
        serializable=True,
        searchable=False,
        sortable=True,
        default=None,
    ),
    FieldDefinition(
        name="archived",
        rst_option="archived",
        json_key="archived",
        label="Archived",
        field_type="bool",
        mergeable=False,
        displayable=False,
        serializable=True,
        searchable=False,
        sortable=False,
        default=False,
    ),
    FieldDefinition(
        name="archived_on",
        rst_option="archived-on",
        json_key="archived_on",
        label="Archived On",
        field_type="datetime",
        mergeable=False,
        displayable=False,
        serializable=True,
        searchable=False,
        sortable=False,
        default=None,
    ),
)

BY_NAME: dict[str, FieldDefinition] = {f.name: f for f in DECISION_FIELDS}
BY_RST: dict[str, FieldDefinition] = {f.rst_option: f for f in DECISION_FIELDS}
BY_JSON: dict[str, FieldDefinition] = {f.json_key: f for f in DECISION_FIELDS}

MERGE_FIELDS: tuple[FieldDefinition, ...] = tuple(f for f in DECISION_FIELDS if f.mergeable)
DISPLAY_FIELDS: tuple[FieldDefinition, ...] = tuple(f for f in DECISION_FIELDS if f.displayable)
SEARCHABLE_FIELDS: tuple[FieldDefinition, ...] = tuple(f for f in DECISION_FIELDS if f.searchable)
SORTABLE_FIELDS: tuple[FieldDefinition, ...] = tuple(f for f in DECISION_FIELDS if f.sortable)
SERIALIZABLE_FIELDS: tuple[FieldDefinition, ...] = tuple(
    f for f in DECISION_FIELDS if f.serializable
)

DISPLAY_COLUMN_NAMES: tuple[str, ...] = tuple(f.name for f in DISPLAY_FIELDS)


def sanitize_html_id(decision_id: str) -> str:
    """Convert an arbitrary decision ID into a stable HTML/LaTeX anchor slug."""
    cleaned = _SAFE_HTML_ID_RE.sub("-", decision_id.strip()).strip("-")
    return f"mdr-{cleaned or 'item'}"


def parse_csv_list(raw: str | Iterable[str] | None, *, sep: str = ",") -> list[str]:
    """Parse a comma-separated string or iterable into deduplicated non-empty strings."""
    if raw is None:
        return []
    if isinstance(raw, str):
        items = [part.strip() for part in raw.split(sep)]
    else:
        items = [str(part).strip() for part in raw]
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        if item and item not in seen:
            seen.add(item)
            result.append(item)
    return result


def parse_alternatives(raw: str | Iterable[str] | None) -> list[str]:
    """Parse alternatives from semicolon/pipe/comma-separated string or list."""
    if raw is None:
        return []
    if isinstance(raw, str):
        delimiter = ";" if ";" in raw else ("|" if "|" in raw else ",")
        return parse_csv_list(raw, sep=delimiter)
    return parse_csv_list(raw)


def normalize_iso_date(raw: str | date | datetime | None) -> str | None:
    """Validate and normalize a date string/object to ``YYYY-MM-DD``."""
    if raw is None:
        return None
    if isinstance(raw, datetime):
        return raw.date().isoformat()
    if isinstance(raw, date):
        return raw.isoformat()
    value = str(raw).strip()
    if not value:
        return None
    if _DATE_RE.match(value):
        # Validate calendar validity (e.g. reject 2026-02-30)
        date.fromisoformat(value)
        return value
    # Support full ISO datetime strings by extracting date prefix
    if "T" in value:
        dt = datetime.fromisoformat(value)
        return dt.date().isoformat()
    parsed = date.fromisoformat(value)
    return parsed.isoformat()


def parse_date_safe(raw: str | date | datetime | None) -> date | None:
    """Parse an ISO date string safely, returning ``None`` on empty or invalid input."""
    if raw is None:
        return None
    if isinstance(raw, datetime):
        return raw.date()
    if isinstance(raw, date):
        return raw
    value = str(raw).strip()
    if not value:
        return None
    try:
        if "T" in value:
            return datetime.fromisoformat(value).date()
        return date.fromisoformat(value)
    except ValueError:
        return None


@dataclass
class DecisionData:
    """Canonical in-memory representation of a single Micro Decision Record."""

    id: str
    title: str
    status: str = DEFAULT_STATUS
    impact: str = DEFAULT_IMPACT
    decided_on: str | None = None
    rationale: str = ""
    context: str = ""
    alternatives: list[str] = field(default_factory=list)
    consequences: str = ""
    deciders: list[str] = field(default_factory=list)
    scope: str | None = None
    tags: list[str] = field(default_factory=list)
    supersedes: list[str] = field(default_factory=list)
    superseded_by: list[str] = field(default_factory=list)
    related: list[str] = field(default_factory=list)
    revisit_on: str | None = None
    body: str = ""
    created: str | None = None
    updated: str | None = None
    archived: bool = False
    archived_on: str | None = None
    # Transient Sphinx/RST metadata (not serialized as user fields unless in _sync)
    docname: str | None = None
    lineno: int | None = None
    page_title: str | None = None
    source: str = "json"
    id_autogenerated: bool = False
    content_nodes: list[Any] = field(default_factory=list)
    sync_meta: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.normalize()

    def normalize(self) -> None:
        """Normalize scalar whitespace, enum casing, dates, and list fields."""
        self.id = str(self.id).strip()
        self.title = str(self.title).strip()
        self.status = str(self.status).strip().lower() if self.status else DEFAULT_STATUS
        self.impact = str(self.impact).strip().lower() if self.impact else DEFAULT_IMPACT
        self.rationale = str(self.rationale or "").strip()
        self.context = str(self.context or "").strip()
        self.consequences = str(self.consequences or "").strip()
        self.body = str(self.body or "").strip()
        self.scope = str(self.scope).strip() if self.scope and str(self.scope).strip() else None

        self.deciders = parse_csv_list(self.deciders)
        self.tags = parse_csv_list(self.tags)
        self.alternatives = parse_alternatives(self.alternatives)
        self.supersedes = parse_csv_list(self.supersedes)
        self.superseded_by = parse_csv_list(self.superseded_by)
        self.related = parse_csv_list(self.related)

        if self.decided_on is not None:
            try:
                self.decided_on = normalize_iso_date(self.decided_on)
            except ValueError:
                pass
        if self.revisit_on is not None:
            try:
                self.revisit_on = normalize_iso_date(self.revisit_on)
            except ValueError:
                pass

    def validate(
        self,
        *,
        allowed_statuses: Iterable[str] = DEFAULT_STATUSES,
        allowed_impacts: Iterable[str] = DEFAULT_IMPACTS,
        required_fields: Iterable[str] = (),
    ) -> list[str]:
        """Validate decision data and raise ``MdrValidationError`` if invalid.

        Returns:
            Empty list when valid (errors raise ``MdrValidationError``).
        """
        errors: list[str] = []
        if not self.title:
            errors.append("Decision title must not be empty.")

        statuses = {s.lower() for s in allowed_statuses}
        if self.status.lower() not in statuses:
            errors.append(
                f"Invalid status '{self.status}'. Expected one of: {', '.join(sorted(statuses))}."
            )

        impacts = {i.lower() for i in allowed_impacts}
        if self.impact.lower() not in impacts:
            errors.append(
                f"Invalid impact '{self.impact}'. Expected one of: {', '.join(sorted(impacts))}."
            )

        for date_field in ("decided_on", "revisit_on"):
            raw_val = getattr(self, date_field)
            if raw_val is not None:
                try:
                    setattr(self, date_field, normalize_iso_date(raw_val))
                except ValueError as exc:
                    errors.append(f"Invalid {date_field} '{raw_val}': {exc}")

        if self.id and self.id in self.supersedes:
            errors.append(f"Decision '{self.id}' cannot supersede itself.")

        for req in required_fields:
            key = req.strip().replace("-", "_")
            val = getattr(self, key, None)
            if val is None or val == "" or val == []:
                errors.append(f"Required field '{req}' is missing.")

        if errors:
            raise MdrValidationError(" ".join(errors))
        return []

    def is_revisit_due(self, today: date | None = None) -> bool:
        """Return True if ``revisit_on`` is today or earlier and decision is active."""
        if self.archived or self.status in {"superseded", "deprecated", "rejected"}:
            return False
        rev = parse_date_safe(self.revisit_on)
        if rev is None:
            return False
        ref_date = today or date.today()
        return rev <= ref_date

    def to_dict(self, *, include_id: bool = True, include_sync: bool = False) -> dict[str, Any]:
        """Serialize decision into a JSON-compatible dictionary."""
        data: dict[str, Any] = {}
        if include_id:
            data["id"] = self.id
        for fdef in SERIALIZABLE_FIELDS:
            data[fdef.json_key] = getattr(self, fdef.name)
        if include_sync and self.sync_meta:
            data["_sync"] = self.sync_meta
        return data

    def to_sync_dict(self) -> dict[str, Any]:
        """Return dictionary of mergeable fields for 3-way RST <-> JSON sync."""
        return {fdef.json_key: getattr(self, fdef.name) for fdef in MERGE_FIELDS}

    @classmethod
    def from_dict(cls, decision_id: str, data: Mapping[str, Any]) -> DecisionData:
        """Construct a ``DecisionData`` instance from a stored dictionary."""
        sync_raw = data.get("_sync")
        sync_meta: dict[str, Any] = dict(sync_raw) if isinstance(sync_raw, Mapping) else {}
        archive_raw = sync_meta.get("_archive")
        archive_meta: Mapping[str, Any] = archive_raw if isinstance(archive_raw, Mapping) else {}
        rst_line_raw = sync_meta.get("rst_line")
        lineno_val = rst_line_raw if isinstance(rst_line_raw, int) else data.get("lineno")
        return cls(
            id=str(data.get("id") or decision_id),
            title=str(data.get("title") or ""),
            status=str(data.get("status") or DEFAULT_STATUS),
            impact=str(data.get("impact") or DEFAULT_IMPACT),
            decided_on=data.get("decided_on"),
            rationale=str(data.get("rationale") or ""),
            context=str(data.get("context") or ""),
            alternatives=list(data.get("alternatives") or []),
            consequences=str(data.get("consequences") or ""),
            deciders=list(data.get("deciders") or []),
            scope=data.get("scope"),
            tags=list(data.get("tags") or []),
            supersedes=list(data.get("supersedes") or []),
            superseded_by=list(data.get("superseded_by") or []),
            related=list(data.get("related") or []),
            revisit_on=data.get("revisit_on"),
            body=str(data.get("body") or ""),
            created=data.get("created"),
            updated=data.get("updated"),
            archived=bool(data.get("archived", False)),
            archived_on=data.get("archived_on"),
            docname=(
                str(sync_meta["rst_file"]).rsplit(".", 1)[0]
                if sync_meta.get("rst_file")
                else data.get("docname")
            ),
            lineno=lineno_val,
            page_title=archive_meta.get("page_title") or data.get("page_title"),
            source=str(data.get("source") or "json"),
            sync_meta=sync_meta,
        )


def resolve_column_name(raw: str) -> str | None:
    """Normalize a user-supplied column name (hyphens or underscores) to canonical field name."""
    cleaned = raw.strip().lower().replace("-", "_")
    if cleaned in BY_NAME and BY_NAME[cleaned].displayable:
        return cleaned
    rst_cleaned = raw.strip().lower().replace("_", "-")
    if rst_cleaned in BY_RST and BY_RST[rst_cleaned].displayable:
        return BY_RST[rst_cleaned].name
    return None


def would_create_supersedes_cycle(
    decisions: Mapping[str, DecisionData],
    new_id: str,
    target_old_id: str,
) -> bool:
    """Check if adding ``new_id -> supersedes -> target_old_id`` creates a cycle."""
    if new_id == target_old_id:
        return True
    visited: set[str] = set()
    stack: list[str] = [target_old_id]
    while stack:
        current = stack.pop()
        if current == new_id:
            return True
        if current in visited:
            continue
        visited.add(current)
        item = decisions.get(current)
        if item is not None:
            stack.extend(item.supersedes)
    return False


def assert_no_supersedes_cycle(
    decisions: Mapping[str, DecisionData],
    new_id: str,
    target_old_id: str,
) -> None:
    """Raise ``MdrCycleError`` if ``new_id`` superseding ``target_old_id`` forms a cycle."""
    if would_create_supersedes_cycle(decisions, new_id, target_old_id):
        raise MdrCycleError(
            f"Supersession cycle detected: '{new_id}' cannot supersede '{target_old_id}'."
        )
