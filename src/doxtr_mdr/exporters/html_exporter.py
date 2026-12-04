"""Self-contained static HTML exporter with interactive search, sort, and table/card views."""

from __future__ import annotations

import html
import json
from collections.abc import Iterable

from doxtr_mdr.fields import DecisionData


def export_html(
    decisions: Iterable[DecisionData],
    *,
    title: str = "Micro Decision Records",
    default_view: str = "table",
) -> str:
    """Export decisions into a standalone single-file HTML report."""
    items = [d.to_dict(include_id=True) for d in decisions]
    escaped_title = html.escape(title)
    # Prevent </script> injection inside inline JSON script block
    safe_json = json.dumps(items, ensure_ascii=False).replace("</", "<\\/")
    safe_view = "cards" if default_view == "cards" else "table"

    return f"""<!DOCTYPE html>
<html lang="en" data-color-scheme="light">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{escaped_title}</title>
  <style>
    :root {{
      --mdr-bg: var(--dd-bg, #ffffff);
      --mdr-surface: var(--dd-surface, #f8fafc);
      --mdr-surface-alt: var(--dd-surface-alt, #eef2f7);
      --mdr-border: var(--dd-border, #cbd5e1);
      --mdr-text: var(--dd-text, #0f172a);
      --mdr-muted: var(--dd-text-muted, #475569);
      --mdr-primary: var(--dd-primary, #0a58ca);
      --mdr-accepted: var(--dd-success, #157347);
      --mdr-proposed: var(--dd-info, #0a58ca);
      --mdr-superseded: var(--dd-warning, #b45309);
      --mdr-deprecated: var(--dd-secondary, #59636e);
      --mdr-rejected: var(--dd-danger, #c82333);
      --mdr-radius: var(--doxtr-radius, 8px);
      --mdr-font: var(--dd-font-sans, system-ui, -apple-system, sans-serif);
      --mdr-mono: var(--dd-font-mono, ui-monospace, SFMono-Regular, Menlo, monospace);
    }}
    html[data-color-scheme="dark"] {{
      --mdr-bg: var(--dd-bg, #12161f);
      --mdr-surface: var(--dd-surface, #1a202c);
      --mdr-surface-alt: var(--dd-surface-alt, #252e3f);
      --mdr-border: var(--dd-border, #364154);
      --mdr-text: var(--dd-text, #f1f5f9);
      --mdr-muted: var(--dd-text-muted, #94a3b8);
      --mdr-primary: var(--dd-primary, #6ea8fe);
      --mdr-accepted: var(--dd-success, #6dd094);
      --mdr-proposed: var(--dd-info, #6ea8fe);
      --mdr-superseded: var(--dd-warning, #ffb86c);
      --mdr-deprecated: var(--dd-secondary, #94a3b8);
      --mdr-rejected: var(--dd-danger, #ff6b6b);
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0; padding: 1.5rem; background: var(--mdr-bg); color: var(--mdr-text);
      font-family: var(--mdr-font); line-height: 1.5;
    }}
    .wrap {{ max-width: 1200px; margin: 0 auto; }}
    header {{ display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 1rem; margin-bottom: 1rem; }}
    h1 {{ margin: 0; font-size: 1.5rem; }}
    .controls {{
      display: flex; flex-wrap: wrap; gap: 0.6rem; align-items: center;
      padding: 0.75rem; background: var(--mdr-surface); border: 1px solid var(--mdr-border);
      border-radius: var(--mdr-radius); margin-bottom: 1rem;
    }}
    input, select, button {{
      font: inherit; padding: 0.4rem 0.65rem; border-radius: 6px;
      border: 1px solid var(--mdr-border); background: var(--mdr-bg); color: var(--mdr-text);
    }}
    input[type="search"] {{ flex: 1 1 220px; }}
    button {{ cursor: pointer; }}
    button.active {{ background: var(--mdr-primary); color: #fff; border-color: var(--mdr-primary); }}
    .badge {{
      display: inline-block; padding: 0.12rem 0.45rem; border-radius: 999px;
      font-size: 0.75rem; font-weight: 600; text-transform: uppercase;
      border: 1px solid currentColor;
    }}
    .status-accepted {{ color: var(--mdr-accepted); }}
    .status-proposed {{ color: var(--mdr-proposed); }}
    .status-superseded {{ color: var(--mdr-superseded); }}
    .status-deprecated {{ color: var(--mdr-deprecated); }}
    .status-rejected {{ color: var(--mdr-rejected); }}
    table {{ width: 100%; border-collapse: collapse; background: var(--mdr-surface); border: 1px solid var(--mdr-border); border-radius: var(--mdr-radius); overflow: hidden; }}
    th, td {{ padding: 0.6rem 0.75rem; text-align: left; border-bottom: 1px solid var(--mdr-border); vertical-align: top; }}
    th {{ background: var(--mdr-surface-alt); font-size: 0.85rem; cursor: pointer; user-select: none; }}
    .cards {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(320px, 1fr)); gap: 1rem; }}
    .card {{
      background: var(--mdr-surface); border: 1px solid var(--mdr-border);
      border-left-width: 4px; border-radius: var(--mdr-radius); padding: 0.9rem 1rem;
      display: flex; flex-direction: column; gap: 0.5rem;
    }}
    .card.status-accepted {{ border-left-color: var(--mdr-accepted); }}
    .card.status-proposed {{ border-left-color: var(--mdr-proposed); }}
    .card.status-superseded {{ border-left-color: var(--mdr-superseded); }}
    .card.status-deprecated {{ border-left-color: var(--mdr-deprecated); }}
    .card.status-rejected {{ border-left-color: var(--mdr-rejected); }}
    .card-head {{ display: flex; justify-content: space-between; align-items: baseline; gap: 0.5rem; }}
    .id {{ font-family: var(--mdr-mono); font-size: 0.85rem; color: var(--mdr-muted); }}
    .meta {{ font-size: 0.85rem; color: var(--mdr-muted); display: flex; flex-wrap: wrap; gap: 0.5rem; }}
    .tag {{ background: var(--mdr-surface-alt); padding: 0.1rem 0.4rem; border-radius: 4px; font-size: 0.78rem; }}
    .count {{ font-size: 0.85rem; color: var(--mdr-muted); margin-bottom: 0.5rem; }}
  </style>
</head>
<body>
  <div class="wrap">
    <header>
      <h1>{escaped_title}</h1>
      <div style="display:flex;gap:0.5rem;">
        <button id="themeToggle" type="button">Toggle Theme</button>
      </div>
    </header>
    <div class="controls">
      <input id="q" type="search" placeholder="Search title, rationale, scope, tags..." />
      <label style="display:flex;align-items:center;gap:0.25rem;font-size:0.85rem;">
        <input id="regexToggle" type="checkbox" /> Regex
      </label>
      <select id="statusFilter"><option value="">All Statuses</option></select>
      <select id="impactFilter"><option value="">All Impacts</option></select>
      <select id="sortField">
        <option value="decided_on">Sort: Date</option>
        <option value="id">Sort: ID</option>
        <option value="title">Sort: Title</option>
        <option value="status">Sort: Status</option>
        <option value="impact">Sort: Impact</option>
        <option value="scope">Sort: Scope</option>
      </select>
      <button id="sortDir" type="button">Desc</button>
      <button id="viewTable" type="button">Table</button>
      <button id="viewCards" type="button">Cards</button>
    </div>
    <div id="count" class="count"></div>
    <div id="output"></div>
  </div>
  <script id="mdr-data" type="application/json">{safe_json}</script>
  <script>
    const DATA = JSON.parse(document.getElementById("mdr-data").textContent || "[]");
    const IMPACT_RANK = {{ low: 0, medium: 1, high: 2, critical: 3 }};
    const STATUS_RANK = {{ rejected: 0, deprecated: 1, superseded: 2, proposed: 3, accepted: 4 }};
    let state = {{ view: "{safe_view}", sort: "decided_on", desc: true }};

    function esc(s) {{
      return String(s ?? "").replace(/[&<>"]/g, c => ({{ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }}[c]));
    }}
    function populateFilters() {{
      const sSel = document.getElementById("statusFilter");
      const iSel = document.getElementById("impactFilter");
      [...new Set(DATA.map(d => d.status).filter(Boolean))].sort().forEach(v => {{
        const o = document.createElement("option"); o.value = v; o.textContent = v; sSel.appendChild(o);
      }});
      [...new Set(DATA.map(d => d.impact).filter(Boolean))].sort().forEach(v => {{
        const o = document.createElement("option"); o.value = v; o.textContent = v; iSel.appendChild(o);
      }});
    }}
    function getFiltered() {{
      const q = document.getElementById("q").value.trim();
      const useRe = document.getElementById("regexToggle").checked;
      const st = document.getElementById("statusFilter").value;
      const imp = document.getElementById("impactFilter").value;
      let re = null;
      if (q && useRe) {{ try {{ re = new RegExp(q, "i"); }} catch {{ re = null; }} }}
      let list = DATA.filter(d => {{
        if (st && d.status !== st) return false;
        if (imp && d.impact !== imp) return false;
        if (!q) return true;
        const hay = [d.id, d.title, d.rationale, d.context, d.consequences, d.scope, (d.tags||[]).join(" "), (d.deciders||[]).join(" "), (d.alternatives||[]).join(" "), d.body].join("\\n");
        return re ? re.test(hay) : hay.toLowerCase().includes(q.toLowerCase());
      }});
      list.sort((a, b) => {{
        let av = a[state.sort] ?? "", bv = b[state.sort] ?? "";
        let cmp = 0;
        if (state.sort === "impact") cmp = (IMPACT_RANK[av] ?? -1) - (IMPACT_RANK[bv] ?? -1);
        else if (state.sort === "status") cmp = (STATUS_RANK[av] ?? -1) - (STATUS_RANK[bv] ?? -1);
        else cmp = String(av).localeCompare(String(bv), undefined, {{ numeric: true, sensitivity: "base" }});
        return state.desc ? -cmp : cmp;
      }});
      return list;
    }}
    function render() {{
      const items = getFiltered();
      document.getElementById("count").textContent = `${{items.length}} of ${{DATA.length}} decisions`;
      document.getElementById("viewTable").classList.toggle("active", state.view === "table");
      document.getElementById("viewCards").classList.toggle("active", state.view === "cards");
      document.getElementById("sortDir").textContent = state.desc ? "Desc" : "Asc";
      const out = document.getElementById("output");
      if (!items.length) {{ out.innerHTML = "<p>No matching micro decisions.</p>"; return; }}
      if (state.view === "cards") {{
        out.innerHTML = `<div class="cards">${{items.map(d => `
          <article class="card status-${{esc(d.status)}}">
            <div class="card-head">
              <span class="id">${{esc(d.id)}}</span>
              <span class="badge status-${{esc(d.status)}}">${{esc(d.status)}}</span>
            </div>
            <strong>${{esc(d.title)}}</strong>
            <div class="meta">
              <span>Impact: ${{esc(d.impact)}}</span>
              ${{d.scope ? `<span>Scope: ${{esc(d.scope)}}</span>` : ""}}
              ${{d.decided_on ? `<span>Date: ${{esc(d.decided_on)}}</span>` : ""}}
            </div>
            ${{d.rationale ? `<div>${{esc(d.rationale)}}</div>` : ""}}
            ${{(d.tags||[]).length ? `<div class="meta">${{d.tags.map(t => `<span class="tag">${{esc(t)}}</span>`).join("")}}</div>` : ""}}
          </article>`).join("")}}</div>`;
      }} else {{
        out.innerHTML = `<table><thead><tr>
          <th data-sort="id">ID</th><th data-sort="title">Title</th><th data-sort="status">Status</th>
          <th data-sort="impact">Impact</th><th data-sort="scope">Scope</th><th data-sort="decided_on">Decided On</th><th>Tags</th>
        </tr></thead><tbody>${{items.map(d => `<tr>
          <td class="id">${{esc(d.id)}}</td>
          <td><strong>${{esc(d.title)}}</strong>${{d.rationale ? `<div style="font-size:0.82rem;color:var(--mdr-muted)">${{esc(d.rationale)}}</div>` : ""}}</td>
          <td><span class="badge status-${{esc(d.status)}}">${{esc(d.status)}}</span></td>
          <td>${{esc(d.impact)}}</td>
          <td>${{esc(d.scope || "—")}}</td>
          <td>${{esc(d.decided_on || "—")}}</td>
          <td>${{(d.tags||[]).map(t => `<span class="tag">${{esc(t)}}</span>`).join(" ")}}</td>
        </tr>`).join("")}}</tbody></table>`;
        out.querySelectorAll("th[data-sort]").forEach(th => th.addEventListener("click", () => {{
          const col = th.dataset.sort;
          if (state.sort === col) state.desc = !state.desc; else {{ state.sort = col; state.desc = true; }}
          document.getElementById("sortField").value = state.sort;
          render();
        }}));
      }}
    }}
    populateFilters();
    ["q", "regexToggle", "statusFilter", "impactFilter"].forEach(id => document.getElementById(id).addEventListener("input", render));
    document.getElementById("sortField").addEventListener("change", e => {{ state.sort = e.target.value; render(); }});
    document.getElementById("sortDir").addEventListener("click", () => {{ state.desc = !state.desc; render(); }});
    document.getElementById("viewTable").addEventListener("click", () => {{ state.view = "table"; render(); }});
    document.getElementById("viewCards").addEventListener("click", () => {{ state.view = "cards"; render(); }});
    document.getElementById("themeToggle").addEventListener("click", () => {{
      const root = document.documentElement;
      root.dataset.colorScheme = root.dataset.colorScheme === "dark" ? "light" : "dark";
    }});
    render();
  </script>
</body>
</html>
"""
