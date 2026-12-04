"""Container-friendly HTTP server and JSON REST API for doxtr-mdr."""

from __future__ import annotations

import json
import mimetypes
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

from doxtr_mdr import __version__
from doxtr_mdr.constants import DEFAULT_IMPACTS, DEFAULT_STATUSES
from doxtr_mdr.exceptions import MdrError, MdrNotFoundError, MdrValidationError
from doxtr_mdr.exporters import export_csv, export_html, export_json, export_markdown
from doxtr_mdr.fields import DecisionData, parse_csv_list
from doxtr_mdr.query import DecisionFilter, filter_decisions, sort_decisions
from doxtr_mdr.sync import JsonStore

STATIC_DIR = Path(__file__).parent / "static"


def _parse_bool_param(params: dict[str, list[str]], key: str) -> bool:
    vals = params.get(key, [])
    if not vals:
        return False
    return vals[0].strip().lower() in {"1", "true", "yes", "on"}


def _build_filter_from_params(params: dict[str, list[str]]) -> DecisionFilter:
    def _list_param(name: str) -> list[str]:
        raw = ",".join(params.get(name, []))
        return parse_csv_list(raw)

    q_vals = params.get("q", [])
    query = q_vals[0].strip() if q_vals and q_vals[0].strip() else None

    return DecisionFilter(
        statuses=_list_param("status"),
        exclude_statuses=_list_param("exclude_status"),
        impacts=_list_param("impact"),
        scopes=_list_param("scope"),
        deciders=_list_param("decider"),
        tags=_list_param("tag"),
        revisit_due_only=_parse_bool_param(params, "revisit_due"),
        include_archived=_parse_bool_param(params, "archived"),
        search=query,
        regex=_parse_bool_param(params, "regex"),
    )


class MdrWebServer(ThreadingHTTPServer):
    """Multi-threaded HTTP server backing the ``doxtr-mdr`` CRUD Web UI."""

    allow_reuse_address = True

    def __init__(
        self,
        server_address: tuple[str, int],
        store_path: Path | str,
        *,
        read_only: bool = False,
        title: str = "Micro Decision Records",
    ) -> None:
        self.store = JsonStore(store_path)
        self.store.ensure_initialized()
        self.lock = threading.Lock()
        self.read_only = read_only
        self.title = title
        super().__init__(server_address, MdrRequestHandler)


class MdrRequestHandler(BaseHTTPRequestHandler):
    """HTTP request handler serving static UI assets and JSON REST API."""

    server: MdrWebServer

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        # Silence default stderr access logs during tests / quiet operation
        pass

    def _send_json(self, payload: Any, status: int = HTTPStatus.OK) -> None:
        body = json.dumps(payload, indent=2, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_bytes(
        self,
        data: bytes,
        content_type: str,
        *,
        status: int = HTTPStatus.OK,
        download_name: str | None = None,
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        if download_name:
            self.send_header("Content-Disposition", f'attachment; filename="{download_name}"')
        self.end_headers()
        self.wfile.write(data)

    def _read_json_body(self) -> dict[str, Any]:
        length_raw = self.headers.get("Content-Length", "0")
        try:
            length = int(length_raw)
        except ValueError as exc:
            raise MdrValidationError("Invalid Content-Length header.") from exc
        if length <= 0:
            return {}
        raw = self.rfile.read(length).decode("utf-8")
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise MdrValidationError(f"Malformed JSON body: {exc}") from exc
        if not isinstance(parsed, dict):
            raise MdrValidationError("Request body must be a JSON object.")
        return parsed

    def _serve_static(self, rel_path: str) -> None:
        target = (STATIC_DIR / rel_path).resolve()
        try:
            target.relative_to(STATIC_DIR.resolve())
        except ValueError:
            self._send_json({"error": "Forbidden"}, status=HTTPStatus.FORBIDDEN)
            return
        if not target.is_file():
            self._send_json({"error": "Not found"}, status=HTTPStatus.NOT_FOUND)
            return
        mime, _ = mimetypes.guess_type(str(target))
        content_type = f"{mime or 'application/octet-stream'}; charset=utf-8"
        self._send_bytes(target.read_bytes(), content_type)

    def _require_writable(self) -> bool:
        if self.server.read_only:
            self._send_json(
                {"error": "Server is running in read-only mode."},
                status=HTTPStatus.FORBIDDEN,
            )
            return False
        return True

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        path = parsed.path
        params = parse_qs(parsed.query)

        if path == "/" or path == "/index.html":
            self._serve_static("index.html")
            return
        if path.startswith("/static/"):
            self._serve_static(path.removeprefix("/static/"))
            return

        try:
            if path == "/api/meta":
                with self.server.lock:
                    all_decs = self.server.store.list_all(include_archived=False)
                status_counts: dict[str, int] = dict.fromkeys(DEFAULT_STATUSES, 0)
                impact_counts: dict[str, int] = dict.fromkeys(DEFAULT_IMPACTS, 0)
                scopes: set[str] = set()
                tags: set[str] = set()
                deciders: set[str] = set()
                revisit_due = 0
                for d in all_decs:
                    status_counts[d.status] = status_counts.get(d.status, 0) + 1
                    impact_counts[d.impact] = impact_counts.get(d.impact, 0) + 1
                    if d.scope:
                        scopes.add(d.scope)
                    tags.update(d.tags)
                    deciders.update(d.deciders)
                    if d.is_revisit_due():
                        revisit_due += 1

                self._send_json(
                    {
                        "title": self.server.title,
                        "version": __version__,
                        "read_only": self.server.read_only,
                        "total": len(all_decs),
                        "revisit_due_count": revisit_due,
                        "status_counts": status_counts,
                        "impact_counts": impact_counts,
                        "statuses": list(DEFAULT_STATUSES),
                        "impacts": list(DEFAULT_IMPACTS),
                        "scopes": sorted(scopes),
                        "tags": sorted(tags),
                        "deciders": sorted(deciders),
                    }
                )
                return

            if path == "/api/decisions":
                flt = _build_filter_from_params(params)
                sort_field = (params.get("sort") or ["decided_on,id"])[0]
                order = (params.get("order") or ["desc"])[0].lower()
                with self.server.lock:
                    all_decs = self.server.store.list_all(include_archived=True)
                items = sort_decisions(
                    filter_decisions(all_decs, flt),
                    sort_field,
                    descending=(order != "asc"),
                )
                self._send_json(
                    {
                        "total": len(items),
                        "decisions": [d.to_dict(include_id=True) for d in items],
                    }
                )
                return

            if path.startswith("/api/decisions/"):
                did = unquote(path.removeprefix("/api/decisions/").strip("/"))
                with self.server.lock:
                    dec = self.server.store.get(did)
                self._send_json(dec.to_dict(include_id=True))
                return

            if path.startswith("/api/export/"):
                fmt = path.removeprefix("/api/export/").strip("/").lower()
                flt = _build_filter_from_params(params)
                sort_field = (params.get("sort") or ["decided_on,id"])[0]
                order = (params.get("order") or ["desc"])[0].lower()
                style = (params.get("style") or ["table"])[0].lower()
                with self.server.lock:
                    all_decs = self.server.store.list_all(include_archived=True)
                items = sort_decisions(
                    filter_decisions(all_decs, flt),
                    sort_field,
                    descending=(order != "asc"),
                )

                if fmt == "csv":
                    self._send_bytes(
                        export_csv(items).encode("utf-8"),
                        "text/csv; charset=utf-8",
                        download_name="mdr-decisions.csv",
                    )
                elif fmt == "markdown":
                    self._send_bytes(
                        export_markdown(items, style=style, title=self.server.title).encode(
                            "utf-8"
                        ),
                        "text/markdown; charset=utf-8",
                        download_name="mdr-decisions.md",
                    )
                elif fmt == "json":
                    self._send_bytes(
                        export_json(items).encode("utf-8"),
                        "application/json; charset=utf-8",
                        download_name="mdr-decisions.json",
                    )
                elif fmt == "html":
                    self._send_bytes(
                        export_html(items, title=self.server.title).encode("utf-8"),
                        "text/html; charset=utf-8",
                        download_name="mdr-decisions.html",
                    )
                else:
                    self._send_json(
                        {"error": f"Unknown export format '{fmt}'."}, status=HTTPStatus.BAD_REQUEST
                    )
                return

            self._send_json({"error": "Not found"}, status=HTTPStatus.NOT_FOUND)
        except MdrNotFoundError as exc:
            self._send_json({"error": str(exc)}, status=HTTPStatus.NOT_FOUND)
        except MdrError as exc:
            self._send_json({"error": str(exc)}, status=HTTPStatus.BAD_REQUEST)

    def do_POST(self) -> None:  # noqa: N802
        if not self._require_writable():
            return
        path = urlparse(self.path).path
        try:
            payload = self._read_json_body()
            if path == "/api/decisions":
                dec = DecisionData(
                    id=str(payload.get("id") or ""),
                    title=str(payload.get("title") or ""),
                    status=str(payload.get("status") or "accepted"),
                    impact=str(payload.get("impact") or "medium"),
                    decided_on=payload.get("decided_on"),
                    scope=payload.get("scope"),
                    deciders=list(payload.get("deciders") or []),
                    tags=list(payload.get("tags") or []),
                    rationale=str(payload.get("rationale") or ""),
                    context=str(payload.get("context") or ""),
                    alternatives=list(payload.get("alternatives") or []),
                    consequences=str(payload.get("consequences") or ""),
                    supersedes=list(payload.get("supersedes") or []),
                    related=list(payload.get("related") or []),
                    revisit_on=payload.get("revisit_on"),
                    body=str(payload.get("body") or ""),
                )
                with self.server.lock:
                    created = self.server.store.add(dec)
                self._send_json(created.to_dict(include_id=True), status=HTTPStatus.CREATED)
                return

            if path.startswith("/api/decisions/") and path.endswith("/supersede"):
                inner = path.removeprefix("/api/decisions/").removesuffix("/supersede").strip("/")
                old_id = unquote(inner)
                target = payload.get("target") or payload.get("title") or ""
                if not str(target).strip():
                    raise MdrValidationError("Missing 'target' or 'title' for supersede.")
                with self.server.lock:
                    old_dec, new_dec = self.server.store.supersede(old_id, str(target).strip())
                self._send_json(
                    {
                        "superseded": old_dec.to_dict(include_id=True),
                        "replacement": new_dec.to_dict(include_id=True),
                    }
                )
                return

            self._send_json({"error": "Not found"}, status=HTTPStatus.NOT_FOUND)
        except MdrNotFoundError as exc:
            self._send_json({"error": str(exc)}, status=HTTPStatus.NOT_FOUND)
        except MdrError as exc:
            self._send_json({"error": str(exc)}, status=HTTPStatus.BAD_REQUEST)

    def do_PATCH(self) -> None:  # noqa: N802
        if not self._require_writable():
            return
        path = urlparse(self.path).path
        if not path.startswith("/api/decisions/"):
            self._send_json({"error": "Not found"}, status=HTTPStatus.NOT_FOUND)
            return
        did = unquote(path.removeprefix("/api/decisions/").strip("/"))
        try:
            payload = self._read_json_body()
            with self.server.lock:
                updated = self.server.store.update(did, payload)
            self._send_json(updated.to_dict(include_id=True))
        except MdrNotFoundError as exc:
            self._send_json({"error": str(exc)}, status=HTTPStatus.NOT_FOUND)
        except MdrError as exc:
            self._send_json({"error": str(exc)}, status=HTTPStatus.BAD_REQUEST)

    def do_DELETE(self) -> None:  # noqa: N802
        if not self._require_writable():
            return
        parsed = urlparse(self.path)
        path = parsed.path
        if not path.startswith("/api/decisions/"):
            self._send_json({"error": "Not found"}, status=HTTPStatus.NOT_FOUND)
            return
        did = unquote(path.removeprefix("/api/decisions/").strip("/"))
        params = parse_qs(parsed.query)
        archive_only = _parse_bool_param(params, "archive")
        try:
            with self.server.lock:
                if archive_only:
                    dec = self.server.store.archive(did, archived=True)
                    self._send_json({"archived": dec.id, "decision": dec.to_dict(include_id=True)})
                else:
                    removed = self.server.store.delete(did)
                    self._send_json({"deleted": removed.id})
        except MdrNotFoundError as exc:
            self._send_json({"error": str(exc)}, status=HTTPStatus.NOT_FOUND)
        except MdrError as exc:
            self._send_json({"error": str(exc)}, status=HTTPStatus.BAD_REQUEST)


def create_server(
    store_path: Path | str,
    *,
    host: str = "0.0.0.0",
    port: int = 8010,
    read_only: bool = False,
    title: str = "Micro Decision Records",
) -> MdrWebServer:
    """Create an ``MdrWebServer`` instance (pass ``port=0`` for ephemeral test ports)."""
    return MdrWebServer((host, port), store_path, read_only=read_only, title=title)


def run_server(
    store_path: Path | str,
    *,
    host: str = "0.0.0.0",
    port: int = 8010,
    read_only: bool = False,
    title: str = "Micro Decision Records",
) -> None:
    """Run the CRUD web server until interrupted."""
    server = create_server(store_path, host=host, port=port, read_only=read_only, title=title)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
