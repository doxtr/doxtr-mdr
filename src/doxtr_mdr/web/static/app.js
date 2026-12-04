(function () {
  "use strict";

  const state = {
    view: localStorage.getItem("mdr_web_view") || "table",
    sort: "decided_on",
    order: "desc",
    status: "",
    impact: "",
    scope: "",
    tag: "",
    q: "",
    regex: false,
    archived: false,
    readOnly: false,
    editingId: null,
    meta: null,
    decisions: [],
  };

  const $ = (id) => document.getElementById(id);
  const esc = (s) =>
    String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

  function buildQueryParams() {
    const p = new URLSearchParams();
    if (state.q) p.set("q", state.q);
    if (state.regex) p.set("regex", "1");
    if (state.status) p.set("status", state.status);
    if (state.impact) p.set("impact", state.impact);
    if (state.scope) p.set("scope", state.scope);
    if (state.tag) p.set("tag", state.tag);
    if (state.archived) p.set("archived", "1");
    p.set("sort", `${state.sort},id`);
    p.set("order", state.order);
    return p;
  }

  async function api(url, opts = {}) {
    const res = await fetch(url, opts);
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
    return data;
  }

  async function refreshAll() {
    const [meta, listResp] = await Promise.all([
      api("/api/meta"),
      api(`/api/decisions?${buildQueryParams().toString()}`),
    ]);
    state.meta = meta;
    state.readOnly = Boolean(meta.read_only);
    state.decisions = listResp.decisions || [];

    $("app-title").textContent = meta.title || "Micro Decision Records";
    $("btn-new").hidden = state.readOnly;
    renderKpis(meta);
    renderFilterControls(meta);
    renderView();
  }

  function renderKpis(meta) {
    const sc = meta.status_counts || {};
    const cards = [
      { label: "Total Active", val: meta.total ?? 0 },
      { label: "Accepted", val: sc.accepted ?? 0 },
      { label: "Proposed", val: sc.proposed ?? 0 },
      { label: "Superseded", val: sc.superseded ?? 0 },
      { label: "Revisit Due", val: meta.revisit_due_count ?? 0 },
    ];
    $("kpi-strip").innerHTML = cards
      .map((c) => `<div class="kpi-card"><div class="kpi-label">${esc(c.label)}</div><div class="kpi-value">${c.val}</div></div>`)
      .join("");
  }

  function renderFilterControls(meta) {
    const pills = ["", ...(meta.statuses || [])];
    $("status-pills").innerHTML = pills
      .map((s) => `<button type="button" class="pill ${state.status === s ? "is-active" : ""}" data-status="${esc(s)}">${s || "All"}</button>`)
      .join("");
    $("status-pills").querySelectorAll(".pill").forEach((btn) =>
      btn.addEventListener("click", () => {
        state.status = btn.dataset.status || "";
        refreshDecisionsOnly();
      })
    );

    fillSelect($("impact-filter"), "All Impacts", meta.impacts || [], state.impact);
    fillSelect($("scope-filter"), "All Scopes", meta.scopes || [], state.scope);
    fillSelect($("tag-filter"), "All Tags", meta.tags || [], state.tag);
  }

  function fillSelect(sel, emptyLabel, values, current) {
    sel.innerHTML = `<option value="">${esc(emptyLabel)}</option>` +
      values.map((v) => `<option value="${esc(v)}" ${v === current ? "selected" : ""}>${esc(v)}</option>`).join("");
  }

  async function refreshDecisionsOnly() {
    const listResp = await api(`/api/decisions?${buildQueryParams().toString()}`);
    state.decisions = listResp.decisions || [];
    $("status-pills").querySelectorAll(".pill").forEach((b) =>
      b.classList.toggle("is-active", (b.dataset.status || "") === state.status)
    );
    renderView();
  }

  function renderView() {
    $("view-table").classList.toggle("is-active", state.view === "table");
    $("view-cards").classList.toggle("is-active", state.view === "cards");
    $("sort-dir").textContent = state.order === "desc" ? "Desc ↓" : "Asc ↑";
    $("result-meta").textContent = `Showing ${state.decisions.length} decision(s)`;

    const container = $("content-area");
    if (!state.decisions.length) {
      container.innerHTML = `<p class="muted">No matching micro decisions found.</p>`;
      return;
    }

    if (state.view === "cards") {
      container.innerHTML = `<div class="cards-grid">${state.decisions.map(renderCard).join("")}</div>`;
      container.querySelectorAll(".card").forEach((el) =>
        el.addEventListener("click", () => openDetail(el.dataset.id))
      );
      return;
    }

    container.innerHTML = `
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th data-sort="id">ID</th>
              <th data-sort="title">Title</th>
              <th data-sort="status">Status</th>
              <th data-sort="impact">Impact</th>
              <th data-sort="scope">Scope</th>
              <th data-sort="decided_on">Decided On</th>
              <th>Tags</th>
            </tr>
          </thead>
          <tbody>
            ${state.decisions.map(renderRow).join("")}
          </tbody>
        </table>
      </div>`;

    container.querySelectorAll("th[data-sort]").forEach((th) =>
      th.addEventListener("click", () => {
        const col = th.dataset.sort;
        if (state.sort === col) {
          state.order = state.order === "desc" ? "asc" : "desc";
        } else {
          state.sort = col;
          state.order = "desc";
        }
        $("sort-field").value = state.sort;
        refreshDecisionsOnly();
      })
    );
    container.querySelectorAll("tbody tr").forEach((tr) =>
      tr.addEventListener("click", () => openDetail(tr.dataset.id))
    );
  }

  function renderRow(d) {
    return `<tr data-id="${esc(d.id)}">
      <td class="mono">${esc(d.id)}</td>
      <td><strong>${esc(d.title)}</strong>${d.rationale ? `<div class="muted" style="font-size:0.82rem">${esc(d.rationale)}</div>` : ""}</td>
      <td><span class="badge status-${esc(d.status)}">${esc(d.status)}</span></td>
      <td>${esc(d.impact)}</td>
      <td>${esc(d.scope || "—")}</td>
      <td>${esc(d.decided_on || "—")}</td>
      <td>${(d.tags || []).map((t) => `<span class="tag">${esc(t)}</span>`).join(" ")}</td>
    </tr>`;
  }

  function renderCard(d) {
    return `<article class="card status-${esc(d.status)}" data-id="${esc(d.id)}">
      <div class="card-head">
        <span class="mono muted">${esc(d.id)}</span>
        <span class="badge status-${esc(d.status)}">${esc(d.status)}</span>
      </div>
      <h3 class="card-title">${esc(d.title)}</h3>
      <div class="card-meta">
        <span>Impact: <strong>${esc(d.impact)}</strong></span>
        ${d.scope ? `<span>Scope: ${esc(d.scope)}</span>` : ""}
        ${d.decided_on ? `<span>${esc(d.decided_on)}</span>` : ""}
      </div>
      ${d.rationale ? `<div>${esc(d.rationale)}</div>` : ""}
      ${(d.tags || []).length ? `<div class="card-meta">${d.tags.map((t) => `<span class="tag">${esc(t)}</span>`).join("")}</div>` : ""}
    </article>`;
  }

  async function openDetail(id) {
    const d = await api(`/api/decisions/${encodeURIComponent(id)}`);
    $("detail-id").textContent = d.id;
    $("detail-title").textContent = d.title;

    const linkRefs = (ids) =>
      (ids || []).map((x) => `<a class="ref-link" data-jump="${esc(x)}">${esc(x)}</a>`).join(" ");

    $("detail-body").innerHTML = `
      <div class="card-meta">
        <span class="badge status-${esc(d.status)}">${esc(d.status)}</span>
        <span class="badge">${esc(d.impact)}</span>
        ${d.scope ? `<span><strong>Scope:</strong> ${esc(d.scope)}</span>` : ""}
        ${d.decided_on ? `<span><strong>Decided:</strong> ${esc(d.decided_on)}</span>` : ""}
        ${d.revisit_on ? `<span><strong>Revisit:</strong> ${esc(d.revisit_on)}</span>` : ""}
      </div>
      ${(d.deciders || []).length ? `<div><strong>Deciders:</strong> ${esc(d.deciders.join(", "))}</div>` : ""}
      ${(d.tags || []).length ? `<div>${d.tags.map((t) => `<span class="tag">${esc(t)}</span>`).join(" ")}</div>` : ""}
      ${d.context ? `<div><strong>Context</strong><div>${esc(d.context)}</div></div>` : ""}
      ${d.rationale ? `<div><strong>Rationale</strong><div>${esc(d.rationale)}</div></div>` : ""}
      ${(d.alternatives || []).length ? `<div><strong>Alternatives</strong><ul>${d.alternatives.map((a) => `<li>${esc(a)}</li>`).join("")}</ul></div>` : ""}
      ${d.consequences ? `<div><strong>Consequences</strong><div>${esc(d.consequences)}</div></div>` : ""}
      ${d.body ? `<div><strong>Notes</strong><pre style="white-space:pre-wrap;font:inherit">${esc(d.body)}</pre></div>` : ""}
      ${(d.supersedes || []).length ? `<div><strong>Supersedes:</strong> ${linkRefs(d.supersedes)}</div>` : ""}
      ${(d.superseded_by || []).length ? `<div><strong>Superseded By:</strong> ${linkRefs(d.superseded_by)}</div>` : ""}
      ${(d.related || []).length ? `<div><strong>Related:</strong> ${linkRefs(d.related)}</div>` : ""}
    `;

    $("detail-body").querySelectorAll(".ref-link").forEach((a) =>
      a.addEventListener("click", () => openDetail(a.dataset.jump))
    );

    const footer = $("detail-footer");
    if (state.readOnly) {
      footer.innerHTML = `<button class="btn" data-close="detail-modal" type="button">Close</button>`;
    } else {
      footer.innerHTML = `
        <button id="d-archive" class="btn" type="button">${d.archived ? "Unarchive" : "Archive"}</button>
        <button id="d-delete" class="btn btn-danger" type="button">Delete</button>
        <button id="d-supersede" class="btn" type="button">Supersede</button>
        <button id="d-edit" class="btn btn-primary" type="button">Edit</button>
      `;
      $("d-edit").onclick = () => { $("detail-modal").close(); openEditor(d); };
      $("d-archive").onclick = async () => {
        if (d.archived) {
          await api(`/api/decisions/${encodeURIComponent(d.id)}`, {
            method: "PATCH",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ archived: false, archived_on: null }),
          });
        } else {
          await api(`/api/decisions/${encodeURIComponent(d.id)}?archive=1`, { method: "DELETE" });
        }
        $("detail-modal").close();
        await refreshAll();
      };
      $("d-delete").onclick = async () => {
        if (!confirm(`Delete ${d.id} permanently?`)) return;
        await api(`/api/decisions/${encodeURIComponent(d.id)}`, { method: "DELETE" });
        $("detail-modal").close();
        await refreshAll();
      };
      $("d-supersede").onclick = async () => {
        const target = prompt(`Supersede ${d.id} with existing ID or new decision title:`);
        if (!target || !target.trim()) return;
        await api(`/api/decisions/${encodeURIComponent(d.id)}/supersede`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ target: target.trim() }),
        });
        $("detail-modal").close();
        await refreshAll();
      };
    }
    footer.querySelectorAll("[data-close]").forEach((btn) =>
      btn.addEventListener("click", () => $(btn.dataset.close).close())
    );
    $("detail-modal").showModal();
  }

  function openEditor(dec = null) {
    state.editingId = dec ? dec.id : null;
    $("editor-heading").textContent = dec ? `Edit ${dec.id}` : "New Micro Decision";
    $("editor-error").hidden = true;
    $("f-title").value = dec ? dec.title : "";
    $("f-status").value = dec ? dec.status : "accepted";
    $("f-impact").value = dec ? dec.impact : "medium";
    $("f-scope").value = dec ? (dec.scope || "") : "";
    $("f-decided-on").value = dec ? (dec.decided_on || "") : new Date().toISOString().slice(0, 10);
    $("f-deciders").value = dec ? (dec.deciders || []).join(", ") : "";
    $("f-tags").value = dec ? (dec.tags || []).join(", ") : "";
    $("f-revisit-on").value = dec ? (dec.revisit_on || "") : "";
    $("f-supersedes").value = dec ? (dec.supersedes || []).join(", ") : "";
    $("f-related").value = dec ? (dec.related || []).join(", ") : "";
    $("f-context").value = dec ? (dec.context || "") : "";
    $("f-rationale").value = dec ? (dec.rationale || "") : "";
    $("f-alternatives").value = dec ? (dec.alternatives || []).join("\n") : "";
    $("f-consequences").value = dec ? (dec.consequences || "") : "";
    $("f-body").value = dec ? (dec.body || "") : "";
    $("editor-modal").showModal();
  }

  function bindEvents() {
    $("search-input").addEventListener("input", (e) => { state.q = e.target.value.trim(); refreshDecisionsOnly(); });
    $("regex-toggle").addEventListener("change", (e) => { state.regex = e.target.checked; refreshDecisionsOnly(); });
    $("impact-filter").addEventListener("change", (e) => { state.impact = e.target.value; refreshDecisionsOnly(); });
    $("scope-filter").addEventListener("change", (e) => { state.scope = e.target.value; refreshDecisionsOnly(); });
    $("tag-filter").addEventListener("change", (e) => { state.tag = e.target.value; refreshDecisionsOnly(); });
    $("archived-toggle").addEventListener("change", (e) => { state.archived = e.target.checked; refreshDecisionsOnly(); });
    $("sort-field").addEventListener("change", (e) => { state.sort = e.target.value; refreshDecisionsOnly(); });
    $("sort-dir").addEventListener("click", () => {
      state.order = state.order === "desc" ? "asc" : "desc";
      refreshDecisionsOnly();
    });
    $("view-table").addEventListener("click", () => {
      state.view = "table";
      localStorage.setItem("mdr_web_view", "table");
      renderView();
    });
    $("view-cards").addEventListener("click", () => {
      state.view = "cards";
      localStorage.setItem("mdr_web_view", "cards");
      renderView();
    });
    $("btn-new").addEventListener("click", () => openEditor(null));
    $("btn-theme").addEventListener("click", () => {
      const root = document.documentElement;
      const next = root.dataset.colorScheme === "dark" ? "light" : "dark";
      root.dataset.colorScheme = next;
      localStorage.setItem("mdr_web_scheme", next);
    });
    const savedScheme = localStorage.getItem("mdr_web_scheme");
    if (savedScheme) document.documentElement.dataset.colorScheme = savedScheme;

    $("btn-export-menu").addEventListener("click", () => {
      $("export-menu").hidden = !$("export-menu").hidden;
    });
    $("export-menu").querySelectorAll("a[data-export]").forEach((a) =>
      a.addEventListener("click", (e) => {
        e.preventDefault();
        const params = buildQueryParams();
        if (a.dataset.style) params.set("style", a.dataset.style);
        window.location.href = `/api/export/${a.dataset.export}?${params.toString()}`;
        $("export-menu").hidden = true;
      })
    );
    document.querySelectorAll("[data-close]").forEach((btn) =>
      btn.addEventListener("click", () => $(btn.dataset.close).close())
    );

    $("editor-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const splitCsv = (v) => v.split(",").map((x) => x.trim()).filter(Boolean);
      const payload = {
        title: $("f-title").value.trim(),
        status: $("f-status").value,
        impact: $("f-impact").value,
        scope: $("f-scope").value.trim() || null,
        decided_on: $("f-decided-on").value || null,
        deciders: splitCsv($("f-deciders").value),
        tags: splitCsv($("f-tags").value),
        revisit_on: $("f-revisit-on").value || null,
        supersedes: splitCsv($("f-supersedes").value),
        related: splitCsv($("f-related").value),
        context: $("f-context").value.trim(),
        rationale: $("f-rationale").value.trim(),
        alternatives: $("f-alternatives").value.split("\n").map((x) => x.trim()).filter(Boolean),
        consequences: $("f-consequences").value.trim(),
        body: $("f-body").value.trim(),
      };
      try {
        if (state.editingId) {
          await api(`/api/decisions/${encodeURIComponent(state.editingId)}`, {
            method: "PATCH",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload),
          });
        } else {
          await api("/api/decisions", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload),
          });
        }
        $("editor-modal").close();
        await refreshAll();
      } catch (err) {
        $("editor-error").textContent = err.message;
        $("editor-error").hidden = false;
      }
    });
  }

  bindEvents();
  refreshAll();
})();
