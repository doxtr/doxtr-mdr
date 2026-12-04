"""Integration tests for the container-friendly CRUD Web UI and REST API."""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from doxtr_mdr.sync import JsonStore
from doxtr_mdr.web.server import MdrWebServer, create_server


def _request(
    base_url: str,
    path: str,
    *,
    method: str = "GET",
    payload: dict[str, Any] | None = None,
) -> tuple[int, str, dict[str, str]]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json"} if payload is not None else {}
    req = urllib.request.Request(f"{base_url}{path}", data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, resp.read().decode("utf-8"), dict(resp.headers)
    except urllib.error.HTTPError as err:
        return err.code, err.read().decode("utf-8"), dict(err.headers)


@pytest.fixture
def web_server(populated_store: JsonStore) -> Iterator[tuple[str, MdrWebServer]]:
    srv = create_server(populated_store.path, host="127.0.0.1", port=0, title="MDR Test")
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    port = srv.server_address[1]
    try:
        yield f"http://127.0.0.1:{port}", srv
    finally:
        srv.shutdown()
        srv.server_close()
        thread.join(timeout=2)


def test_web_ui_static_and_crud_api(web_server: tuple[str, MdrWebServer]) -> None:
    base_url, _ = web_server

    # Static UI
    code, html, _ = _request(base_url, "/")
    assert code == 200
    assert "Micro Decision Records" in html

    code_js, js, _ = _request(base_url, "/static/app.js")
    assert code_js == 200 and "/api/decisions" in js

    code_trav, _, _ = _request(base_url, "/static/../server.py")
    assert code_trav in {403, 404}

    # Meta + query filtering/sorting
    code_meta, meta_raw, _ = _request(base_url, "/api/meta")
    assert code_meta == 200
    meta = json.loads(meta_raw)
    assert meta["total"] == 4
    assert meta["read_only"] is False

    code_list, list_raw, _ = _request(
        base_url, "/api/decisions?status=accepted&sort=impact&order=desc"
    )
    assert code_list == 200
    items = json.loads(list_raw)["decisions"]
    assert [d["id"] for d in items] == ["MDR-004", "MDR-001"]

    code_re, re_raw, _ = _request(base_url, "/api/decisions?q=%5ERequire%20TLS&regex=1")
    assert code_re == 200
    assert [d["id"] for d in json.loads(re_raw)["decisions"]] == ["MDR-004"]

    # Create
    code_post, post_raw, _ = _request(
        base_url,
        "/api/decisions",
        method="POST",
        payload={"title": "Enable CORS on read API", "impact": "low", "scope": "web"},
    )
    assert code_post == 201
    created = json.loads(post_raw)
    assert created["id"] == "MDR-005"

    # Patch
    code_patch, patch_raw, _ = _request(
        base_url,
        "/api/decisions/MDR-005",
        method="PATCH",
        payload={"status": "proposed", "rationale": "Needed for browser tools"},
    )
    assert code_patch == 200
    assert json.loads(patch_raw)["status"] == "proposed"

    # Supersede
    code_sup, sup_raw, _ = _request(
        base_url,
        "/api/decisions/MDR-005/supersede",
        method="POST",
        payload={"target": "Use same-origin SPA proxy"},
    )
    assert code_sup == 200
    sup_json = json.loads(sup_raw)
    assert sup_json["superseded"]["status"] == "superseded"
    assert sup_json["replacement"]["id"] == "MDR-006"

    # Export endpoints
    for fmt, expected in (
        ("csv", "MDR-001"),
        ("markdown?style=cards", "### [MDR-001]"),
        ("json", '"decisions"'),
        ("html", "<title>MDR Test</title>"),
    ):
        c_exp, body_exp, hdrs = _request(base_url, f"/api/export/{fmt}")
        assert c_exp == 200
        assert expected in body_exp
        assert "attachment;" in hdrs.get("Content-Disposition", "")

    # Archive & Delete
    assert _request(base_url, "/api/decisions/MDR-005?archive=1", method="DELETE")[0] == 200
    assert _request(base_url, "/api/decisions/MDR-005", method="DELETE")[0] == 200
    assert _request(base_url, "/api/decisions/MDR-005")[0] == 404


def test_web_ui_read_only_enforced(tmp_path: Path) -> None:
    store = JsonStore(tmp_path / "decisions.json")
    srv = create_server(store.path, host="127.0.0.1", port=0, read_only=True)
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        assert _request(base, "/api/decisions", method="POST", payload={"title": "Nope"})[0] == 403
        assert (
            _request(
                base, "/api/decisions/MDR-001", method="PATCH", payload={"status": "accepted"}
            )[0]
            == 403
        )
        assert _request(base, "/api/decisions/MDR-001", method="DELETE")[0] == 403
    finally:
        srv.shutdown()
        srv.server_close()
        thread.join(timeout=2)
