/* mdr-views.js - Client-side search, filter, sort, and table/cards view switcher */
(function () {
  "use strict";

  function initWrapper(wrapper) {
    if (wrapper.dataset.mdrBound === "true") return;
    wrapper.dataset.mdrBound = "true";

    const searchInput = wrapper.querySelector(".mdr-search-input");
    const statusSel = wrapper.querySelector(".mdr-filter-status");
    const impactSel = wrapper.querySelector(".mdr-filter-impact");
    const viewBtns = wrapper.querySelectorAll(".mdr-btn-view");
    const tablePanel = wrapper.querySelector(".mdr-panel-table");
    const cardsPanel = wrapper.querySelector(".mdr-panel-cards");
    const countLabel = wrapper.querySelector(".mdr-list-count");
    const tbody = wrapper.querySelector("tbody");
    const headers = wrapper.querySelectorAll("th.mdr-th-sortable");

    const tableRows = Array.from(wrapper.querySelectorAll("tbody tr.mdr-row"));
    const cards = Array.from(wrapper.querySelectorAll(".mdr-cards-grid article.mdr-card"));

    let sortCol = null;
    let sortDesc = true;

    function applyFilters() {
      const q = (searchInput ? searchInput.value : "").trim().toLowerCase();
      const st = statusSel ? statusSel.value.toLowerCase() : "";
      const imp = impactSel ? impactSel.value.toLowerCase() : "";

      let visibleCount = 0;
      const matches = (el) => {
        if (st && (el.dataset.status || "").toLowerCase() !== st) return false;
        if (imp && (el.dataset.impact || "").toLowerCase() !== imp) return false;
        if (q && !(el.dataset.search || "").toLowerCase().includes(q)) return false;
        return true;
      };

      tableRows.forEach((tr) => {
        const ok = matches(tr);
        tr.hidden = !ok;
        if (ok) visibleCount += 1;
      });
      cards.forEach((card) => {
        card.hidden = !matches(card);
      });

      if (countLabel) {
        countLabel.textContent = `${visibleCount} of ${tableRows.length} decisions`;
      }
    }

    function applySort(col) {
      if (sortCol === col) {
        sortDesc = !sortDesc;
      } else {
        sortCol = col;
        sortDesc = true;
      }

      headers.forEach((th) => {
        th.classList.remove("is-sorted-asc", "is-sorted-desc");
        if (th.dataset.sortCol === sortCol) {
          th.classList.add(sortDesc ? "is-sorted-desc" : "is-sorted-asc");
        }
      });

      if (!tbody) return;
      const sorted = tableRows.slice().sort((a, b) => {
        const av = a.getAttribute(`data-sort-${col}`) || "";
        const bv = b.getAttribute(`data-sort-${col}`) || "";
        const anum = Number(av);
        const bnum = Number(bv);
        let cmp;
        if (av !== "" && bv !== "" && !Number.isNaN(anum) && !Number.isNaN(bnum)) {
          cmp = anum - bnum;
        } else {
          cmp = av.localeCompare(bv, undefined, { numeric: true, sensitivity: "base" });
        }
        return sortDesc ? -cmp : cmp;
      });
      sorted.forEach((tr) => tbody.appendChild(tr));
    }

    function setView(view) {
      viewBtns.forEach((b) => b.classList.toggle("is-active", b.dataset.view === view));
      if (tablePanel) tablePanel.hidden = view !== "table";
      if (cardsPanel) cardsPanel.hidden = view !== "cards";
    }

    if (searchInput) searchInput.addEventListener("input", applyFilters);
    if (statusSel) statusSel.addEventListener("change", applyFilters);
    if (impactSel) impactSel.addEventListener("change", applyFilters);
    viewBtns.forEach((btn) => btn.addEventListener("click", () => setView(btn.dataset.view)));
    headers.forEach((th) => th.addEventListener("click", () => applySort(th.dataset.sortCol)));
  }

  function initAll() {
    document.querySelectorAll('[data-mdr-list="true"]').forEach(initWrapper);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initAll);
  } else {
    initAll();
  }
})();
