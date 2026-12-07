# doxtr-mdr

**Micro Decision Records (MDR)** for Sphinx documentation, CLI, Textual TUI, and container-friendly Web UI.

## Features

- **Fast Micro-Decision Capture**: Capture lightweight decisions with ID, title, status, impact, date, scope, deciders, tags, rationale, context, alternatives, consequences, supersession links, and revisit dates.
- **Bidirectional RST <-> JSON Sync**: Author decisions inline with `.. mdr::` directives in Sphinx reStructuredText or via CLI/TUI/Web UI backed by `.mdr/decisions.json`, merged cleanly with 3-way field-level sync.
- **Rich Views & Multi-Format Sphinx Output**: Render decisions as tables, cards, lists, or summaries across **HTML** (interactive search, filter, sort, table/card toggle), **LaTeX/PDF** (`tcolorbox` cards & `longtable` with `doxtr-theme-core` / `doxtr-pdf-layout-core` light/dark support), **EPUB**, **Confluence**, and **Markdown**.
- **Exporters**: Export filtered and sorted decisions to **CSV**, **Markdown** (`table`, `cards`, `adr`), **JSON**, and standalone self-contained **HTML**.
- **CLI, TUI, and Web UI**:
  - `mdr` CLI built with Click & Rich
  - `mdr tui` interactive Textual terminal UI with table/cards toggle, search, sort, and CRUD modals
  - `mdr serve` zero-dependency CRUD web server bound to `0.0.0.0:8010` for seamless container access (e.g., `doxtr/reactor`)

## Quick Start

```bash
mdr init
mdr add "Use JSON store with 3-way RST sync" --impact high --scope architecture --rationale "Works standalone and in Sphinx"
mdr list --format cards
mdr serve --host 0.0.0.0 --port 8010
```
