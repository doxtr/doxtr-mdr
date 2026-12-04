"""Click CLI entry point for doxtr-mdr."""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import click

from doxtr_mdr import __version__
from doxtr_mdr.cli.config import MdrCliConfig, load_cli_config, write_default_toml
from doxtr_mdr.cli.output import (
    make_console,
    render_decision_card,
    render_decisions,
    render_stats,
)
from doxtr_mdr.constants import VALID_SORT_FIELDS
from doxtr_mdr.exceptions import MdrError
from doxtr_mdr.exporters import (
    export_csv,
    export_html,
    export_json,
    export_markdown,
    export_markdown_dir,
)
from doxtr_mdr.fields import DecisionData, parse_csv_list, parse_date_safe
from doxtr_mdr.query import DecisionFilter, filter_decisions, sort_decisions, summarize_decisions
from doxtr_mdr.sync import JsonStore


@dataclass
class CliContext:
    """Shared context passed down through Click subcommands."""

    cfg: MdrCliConfig
    store: JsonStore
    json_output: bool
    color: str
    quiet: bool
    console: Any


pass_ctx = click.make_pass_decorator(CliContext)


def _load_or_init_decisions(ctx: CliContext) -> list[DecisionData]:
    if not ctx.store.exists():
        return []
    return ctx.store.list_all(include_archived=True)


@click.group(context_settings={"help_option_names": ["-h", "--help"]})
@click.option(
    "-c", "--config", type=click.Path(path_type=Path), default=None, help="Path to .mdr.toml."
)
@click.option(
    "-s", "--store", type=click.Path(path_type=Path), default=None, help="Path to decisions.json."
)
@click.option("-j", "--json", "json_output", is_flag=True, help="Output machine-readable JSON.")
@click.option(
    "--color",
    type=click.Choice(["auto", "always", "never"], case_sensitive=False),
    default="auto",
    help="Color output mode.",
)
@click.option("-q", "--quiet", is_flag=True, help="Suppress informational messages.")
@click.version_option(version=__version__, prog_name="mdr")
@click.pass_context
def cli(
    click_ctx: click.Context,
    config: Path | None,
    store: Path | None,
    json_output: bool,
    color: str,
    quiet: bool,
) -> None:
    """Capture, search, sort, and publish Micro Decision Records (MDR)."""
    cfg = load_cli_config(config_file=config, store_override=store)
    click_ctx.obj = CliContext(
        cfg=cfg,
        store=JsonStore(cfg.store_path),
        json_output=json_output,
        color=color.lower(),
        quiet=quiet,
        console=make_console(color.lower()),
    )


@cli.command("init")
@click.option("-f", "--force", is_flag=True, help="Overwrite existing .mdr.toml if present.")
@pass_ctx
def cmd_init(ctx: CliContext, force: bool) -> None:
    """Initialize .mdr/decisions.json and .mdr.toml in the current project."""
    ctx.store.ensure_initialized()
    toml_path = ctx.cfg.project_root / ".mdr.toml"
    if force or not toml_path.exists():
        write_default_toml(toml_path)
    if ctx.json_output:
        click.echo(json.dumps({"store": str(ctx.store.path), "config": str(toml_path)}))
    elif not ctx.quiet:
        click.echo(f"Initialized MDR store at {ctx.store.path}")
        click.echo(f"Configuration file: {toml_path}")


@cli.command("add")
@click.argument("title")
@click.option(
    "--id", "decision_id", default="", help="Explicit decision ID (auto-generated if omitted)."
)
@click.option(
    "--status",
    default=None,
    help="Decision status (proposed|accepted|superseded|deprecated|rejected).",
)
@click.option("--impact", default=None, help="Impact level (low|medium|high|critical).")
@click.option("--scope", default=None, help="Component, service, or domain scope.")
@click.option(
    "--decider", "deciders", multiple=True, help="Decision owner(s). Repeatable or comma-separated."
)
@click.option("--tag", "tags", multiple=True, help="Tag(s). Repeatable or comma-separated.")
@click.option("--rationale", default="", help="Why this option was chosen.")
@click.option("--context", default="", help="Context or constraints behind the decision.")
@click.option(
    "--alternative",
    "alternatives",
    multiple=True,
    help="Alternative option considered. Repeatable.",
)
@click.option("--consequences", default="", help="Expected trade-offs or follow-on effects.")
@click.option("--supersedes", multiple=True, help="Decision ID(s) this decision supersedes.")
@click.option("--related", multiple=True, help="Related decision ID(s).")
@click.option("--revisit-on", default=None, help="Revisit date (YYYY-MM-DD).")
@click.option(
    "--date", "decided_on", default=None, help="Decision date (YYYY-MM-DD, defaults to today)."
)
@click.option("--body", default="", help="Extended Markdown/reST notes.")
@pass_ctx
def cmd_add(
    ctx: CliContext,
    title: str,
    decision_id: str,
    status: str | None,
    impact: str | None,
    scope: str | None,
    deciders: tuple[str, ...],
    tags: tuple[str, ...],
    rationale: str,
    context: str,
    alternatives: tuple[str, ...],
    consequences: str,
    supersedes: tuple[str, ...],
    related: tuple[str, ...],
    revisit_on: str | None,
    decided_on: str | None,
    body: str,
) -> None:
    """Capture a new micro decision."""
    dec = DecisionData(
        id=decision_id.strip(),
        title=title,
        status=status or ctx.cfg.default_status,
        impact=impact or ctx.cfg.default_impact,
        decided_on=decided_on,
        scope=scope,
        deciders=parse_csv_list(",".join(deciders)) if deciders else [],
        tags=parse_csv_list(",".join(tags)) if tags else [],
        rationale=rationale,
        context=context,
        alternatives=list(alternatives),
        consequences=consequences,
        supersedes=parse_csv_list(",".join(supersedes)) if supersedes else [],
        related=parse_csv_list(",".join(related)) if related else [],
        revisit_on=revisit_on,
        body=body,
    )
    created = ctx.store.add(
        dec,
        prefix=ctx.cfg.id_prefix,
        id_format=ctx.cfg.id_format,
        allowed_statuses=ctx.cfg.statuses,
        allowed_impacts=ctx.cfg.impacts,
    )
    if ctx.json_output:
        click.echo(json.dumps(created.to_dict(include_id=True), indent=2))
    elif not ctx.quiet:
        click.echo(f"Added decision {created.id}")
        render_decision_card(created, console=ctx.console, color=ctx.color)


@cli.command("list")
@click.option("--status", default=None, help="Filter by status (comma-separated).")
@click.option("--exclude-status", default=None, help="Exclude statuses (comma-separated).")
@click.option("--impact", default=None, help="Filter by impact (comma-separated).")
@click.option("--scope", default=None, help="Filter by scope (comma-separated).")
@click.option("--decider", default=None, help="Filter by decider (comma-separated).")
@click.option("--tag", "tags", default=None, help="Filter by tags (comma-separated).")
@click.option("--since", default=None, help="Decided on or after YYYY-MM-DD.")
@click.option("--until", default=None, help="Decided on or before YYYY-MM-DD.")
@click.option(
    "--revisit-due", is_flag=True, help="Only show decisions whose revisit date has arrived."
)
@click.option("--archived", is_flag=True, help="Include archived decisions.")
@click.option(
    "--sort",
    "sort_by",
    default="decided_on,id",
    help=f"Sort field(s): {', '.join(VALID_SORT_FIELDS)}.",
)
@click.option("--reverse", is_flag=True, help="Sort ascending instead of descending.")
@click.option("--limit", type=int, default=None, help="Limit number of returned decisions.")
@click.option(
    "-f",
    "--format",
    "fmt",
    type=click.Choice(["table", "cards", "list", "json", "csv", "markdown"], case_sensitive=False),
    default="table",
    help="Output format.",
)
@click.option("--columns", default=None, help="Comma-separated columns for table/csv/markdown.")
@pass_ctx
def cmd_list(
    ctx: CliContext,
    status: str | None,
    exclude_status: str | None,
    impact: str | None,
    scope: str | None,
    decider: str | None,
    tags: str | None,
    since: str | None,
    until: str | None,
    revisit_due: bool,
    archived: bool,
    sort_by: str,
    reverse: bool,
    limit: int | None,
    fmt: str,
    columns: str | None,
) -> None:
    """List micro decisions with filtering, sorting, and table/card views."""
    flt = DecisionFilter(
        statuses=parse_csv_list(status),
        exclude_statuses=parse_csv_list(exclude_status),
        impacts=parse_csv_list(impact),
        scopes=parse_csv_list(scope),
        deciders=parse_csv_list(decider),
        tags=parse_csv_list(tags),
        decided_after=parse_date_safe(since),
        decided_before=parse_date_safe(until),
        revisit_due_only=revisit_due,
        include_archived=archived,
    )
    items = filter_decisions(_load_or_init_decisions(ctx), flt)
    items = sort_decisions(items, sort_by, descending=not reverse)
    if limit is not None and limit >= 0:
        items = items[:limit]

    effective_fmt = "json" if ctx.json_output else fmt
    cols = parse_csv_list(columns) or ctx.cfg.default_columns
    render_decisions(items, effective_fmt, columns=cols, color=ctx.color, console=ctx.console)


@cli.command("show")
@click.argument("decision_id")
@pass_ctx
def cmd_show(ctx: CliContext, decision_id: str) -> None:
    """Show full details for a single decision."""
    dec = ctx.store.get(decision_id)
    if ctx.json_output:
        click.echo(json.dumps(dec.to_dict(include_id=True), indent=2))
    else:
        render_decision_card(dec, console=ctx.console, color=ctx.color)


@cli.command("update")
@click.argument("decision_id")
@click.option("--title", default=None)
@click.option("--status", default=None)
@click.option("--impact", default=None)
@click.option("--scope", default=None)
@click.option("--date", "decided_on", default=None)
@click.option("--revisit-on", default=None)
@click.option("--rationale", default=None)
@click.option("--context", default=None)
@click.option("--consequences", default=None)
@click.option("--body", default=None)
@click.option("--deciders", default=None, help="Comma-separated deciders.")
@click.option("--tags", default=None, help="Replace tags (comma-separated).")
@click.option("--add-tag", multiple=True, help="Add a tag.")
@click.option("--remove-tag", multiple=True, help="Remove a tag.")
@click.option("--add-alternative", multiple=True, help="Append an alternative.")
@click.option("--supersedes", default=None, help="Comma-separated IDs.")
@click.option("--related", default=None, help="Comma-separated IDs.")
@pass_ctx
def cmd_update(
    ctx: CliContext,
    decision_id: str,
    title: str | None,
    status: str | None,
    impact: str | None,
    scope: str | None,
    decided_on: str | None,
    revisit_on: str | None,
    rationale: str | None,
    context: str | None,
    consequences: str | None,
    body: str | None,
    deciders: str | None,
    tags: str | None,
    add_tag: tuple[str, ...],
    remove_tag: tuple[str, ...],
    add_alternative: tuple[str, ...],
    supersedes: str | None,
    related: str | None,
) -> None:
    """Update one or more fields on an existing decision."""
    existing = ctx.store.get(decision_id)
    updates: dict[str, Any] = {}
    for key, val in (
        ("title", title),
        ("status", status),
        ("impact", impact),
        ("scope", scope),
        ("decided_on", decided_on),
        ("revisit_on", revisit_on),
        ("rationale", rationale),
        ("context", context),
        ("consequences", consequences),
        ("body", body),
    ):
        if val is not None:
            updates[key] = val

    if deciders is not None:
        updates["deciders"] = parse_csv_list(deciders)
    if supersedes is not None:
        updates["supersedes"] = parse_csv_list(supersedes)
    if related is not None:
        updates["related"] = parse_csv_list(related)

    new_tags = parse_csv_list(tags) if tags is not None else list(existing.tags)
    for t in add_tag:
        if t.strip() and t.strip() not in new_tags:
            new_tags.append(t.strip())
    if remove_tag:
        rm = {t.strip() for t in remove_tag}
        new_tags = [t for t in new_tags if t not in rm]
    if tags is not None or add_tag or remove_tag:
        updates["tags"] = new_tags

    if add_alternative:
        alts = list(existing.alternatives)
        for a in add_alternative:
            if a.strip() and a.strip() not in alts:
                alts.append(a.strip())
        updates["alternatives"] = alts

    updated = ctx.store.update(
        decision_id,
        updates,
        allowed_statuses=ctx.cfg.statuses,
        allowed_impacts=ctx.cfg.impacts,
    )
    if ctx.json_output:
        click.echo(json.dumps(updated.to_dict(include_id=True), indent=2))
    elif not ctx.quiet:
        click.echo(f"Updated decision {updated.id}")
        render_decision_card(updated, console=ctx.console, color=ctx.color)


@cli.command("status")
@click.argument("decision_id")
@click.argument("new_status")
@pass_ctx
def cmd_status(ctx: CliContext, decision_id: str, new_status: str) -> None:
    """Quickly transition a decision's status."""
    updated = ctx.store.update(
        decision_id,
        {"status": new_status},
        allowed_statuses=ctx.cfg.statuses,
        allowed_impacts=ctx.cfg.impacts,
    )
    if ctx.json_output:
        click.echo(json.dumps(updated.to_dict(include_id=True), indent=2))
    elif not ctx.quiet:
        click.echo(f"{updated.id} -> {updated.status}")


@cli.command("supersede")
@click.argument("old_id")
@click.argument("new_title_or_id")
@click.option("--impact", default=None)
@click.option("--rationale", default="")
@click.option("--scope", default=None)
@pass_ctx
def cmd_supersede(
    ctx: CliContext,
    old_id: str,
    new_title_or_id: str,
    impact: str | None,
    rationale: str,
    scope: str | None,
) -> None:
    """Mark OLD_ID as superseded by an existing ID or a new decision title."""
    all_decs = ctx.store.load_all(include_archived=True)
    if new_title_or_id in all_decs:
        arg: DecisionData | str = new_title_or_id
    else:
        old_dec = ctx.store.get(old_id)
        arg = DecisionData(
            id="",
            title=new_title_or_id,
            status=ctx.cfg.default_status,
            impact=impact or old_dec.impact or ctx.cfg.default_impact,
            scope=scope or old_dec.scope,
            rationale=rationale,
            tags=list(old_dec.tags),
            deciders=list(old_dec.deciders),
        )
    old_dec, new_dec = ctx.store.supersede(
        old_id,
        arg,
        prefix=ctx.cfg.id_prefix,
        id_format=ctx.cfg.id_format,
    )
    if ctx.json_output:
        click.echo(
            json.dumps(
                {
                    "superseded": old_dec.to_dict(include_id=True),
                    "replacement": new_dec.to_dict(include_id=True),
                },
                indent=2,
            )
        )
    elif not ctx.quiet:
        click.echo(f"{old_dec.id} superseded by {new_dec.id}")


@cli.command("search")
@click.argument("query")
@click.option("-r", "--regex", is_flag=True, help="Treat QUERY as a regular expression.")
@click.option(
    "-f", "--field", "fields", multiple=True, help="Restrict search to specific field(s)."
)
@click.option("--sort", "sort_by", default="decided_on,id", help="Sort field(s).")
@click.option("--reverse", is_flag=True, help="Sort ascending.")
@click.option("--archived", is_flag=True, help="Include archived decisions.")
@click.option(
    "--format",
    "fmt",
    type=click.Choice(["table", "cards", "list", "json", "csv", "markdown"], case_sensitive=False),
    default="table",
)
@pass_ctx
def cmd_search(
    ctx: CliContext,
    query: str,
    regex: bool,
    fields: tuple[str, ...],
    sort_by: str,
    reverse: bool,
    archived: bool,
    fmt: str,
) -> None:
    """Search micro decisions by text or regex."""
    flt = DecisionFilter(
        search=query,
        regex=regex,
        search_fields=list(fields) if fields else None,
        include_archived=archived,
    )
    items = sort_decisions(
        filter_decisions(_load_or_init_decisions(ctx), flt),
        sort_by,
        descending=not reverse,
    )
    effective_fmt = "json" if ctx.json_output else fmt
    render_decisions(
        items,
        effective_fmt,
        columns=ctx.cfg.default_columns,
        color=ctx.color,
        console=ctx.console,
    )


@cli.command("archive")
@click.argument("decision_id")
@pass_ctx
def cmd_archive(ctx: CliContext, decision_id: str) -> None:
    """Archive a decision."""
    dec = ctx.store.archive(decision_id, archived=True)
    if ctx.json_output:
        click.echo(json.dumps(dec.to_dict(include_id=True), indent=2))
    elif not ctx.quiet:
        click.echo(f"Archived {dec.id}")


@cli.command("unarchive")
@click.argument("decision_id")
@pass_ctx
def cmd_unarchive(ctx: CliContext, decision_id: str) -> None:
    """Restore an archived decision."""
    dec = ctx.store.archive(decision_id, archived=False)
    if ctx.json_output:
        click.echo(json.dumps(dec.to_dict(include_id=True), indent=2))
    elif not ctx.quiet:
        click.echo(f"Restored {dec.id}")


@cli.command("delete")
@click.argument("decision_id")
@click.option("-y", "--yes", is_flag=True, help="Confirm deletion without prompt.")
@pass_ctx
def cmd_delete(ctx: CliContext, decision_id: str, yes: bool) -> None:
    """Permanently delete a decision."""
    if not yes:
        click.confirm(f"Delete decision {decision_id}?", abort=True)
    removed = ctx.store.delete(decision_id)
    if ctx.json_output:
        click.echo(json.dumps({"deleted": removed.id}))
    elif not ctx.quiet:
        click.echo(f"Deleted {removed.id}")


@cli.command("stats")
@click.option(
    "--group-by",
    type=click.Choice(["status", "impact", "scope", "deciders", "tags"], case_sensitive=False),
    default="status",
)
@click.option("--archived", is_flag=True, help="Include archived decisions.")
@pass_ctx
def cmd_stats(ctx: CliContext, group_by: str, archived: bool) -> None:
    """Show decision summary statistics."""
    items = filter_decisions(
        _load_or_init_decisions(ctx),
        DecisionFilter(include_archived=archived),
    )
    summary = summarize_decisions(items, group_by=group_by)
    if ctx.json_output:
        click.echo(
            json.dumps(
                {
                    "group_by": summary.group_by,
                    "total": summary.total,
                    "revisit_due_count": summary.revisit_due_count,
                    "groups": [
                        {"key": g.key, "count": g.count, "percentage": g.percentage}
                        for g in summary.groups
                    ],
                },
                indent=2,
            )
        )
    else:
        render_stats(summary, color=ctx.color, console=ctx.console)


@cli.command("export")
@click.option(
    "-f",
    "--format",
    "fmt",
    type=click.Choice(["csv", "markdown", "json", "html"], case_sensitive=False),
    default="markdown",
    help="Export format.",
)
@click.option(
    "--style",
    type=click.Choice(["table", "cards", "adr"], case_sensitive=False),
    default="table",
    help="Markdown or HTML view style.",
)
@click.option("--columns", default=None, help="Comma-separated columns for CSV/Markdown table.")
@click.option(
    "-o", "--output", type=click.Path(path_type=Path), default=None, help="Output file path."
)
@click.option(
    "--split-dir",
    type=click.Path(path_type=Path),
    default=None,
    help="Directory for per-decision ADR Markdown files.",
)
@click.option("--status", default=None)
@click.option("--impact", default=None)
@click.option("--scope", default=None)
@click.option("--tag", "tags", default=None)
@click.option("--sort", "sort_by", default="decided_on,id")
@click.option("--reverse", is_flag=True)
@click.option("--archived", is_flag=True)
@click.option("--title", default="Micro Decision Records")
@click.option("--bom", is_flag=True, help="Prepend UTF-8 BOM for Excel CSV compatibility.")
@pass_ctx
def cmd_export(
    ctx: CliContext,
    fmt: str,
    style: str,
    columns: str | None,
    output: Path | None,
    split_dir: Path | None,
    status: str | None,
    impact: str | None,
    scope: str | None,
    tags: str | None,
    sort_by: str,
    reverse: bool,
    archived: bool,
    title: str,
    bom: bool,
) -> None:
    """Export filtered and sorted decisions to CSV, Markdown, JSON, or standalone HTML."""
    flt = DecisionFilter(
        statuses=parse_csv_list(status),
        impacts=parse_csv_list(impact),
        scopes=parse_csv_list(scope),
        tags=parse_csv_list(tags),
        include_archived=archived,
    )
    items = sort_decisions(
        filter_decisions(_load_or_init_decisions(ctx), flt),
        sort_by,
        descending=not reverse,
    )
    cols = parse_csv_list(columns) or ctx.cfg.default_columns

    if split_dir is not None:
        written = export_markdown_dir(items, split_dir, title=title)
        if not ctx.quiet:
            click.echo(f"Wrote {len(written)} Markdown file(s) to {split_dir}")
        return

    norm_fmt = fmt.lower()
    if norm_fmt == "csv":
        rendered = export_csv(items, columns=cols, include_bom=bom)
    elif norm_fmt == "json":
        rendered = export_json(items)
    elif norm_fmt == "html":
        view = "cards" if style.lower() == "cards" else "table"
        rendered = export_html(items, title=title, default_view=view)
    else:
        rendered = export_markdown(items, style=style, columns=cols, title=title)

    if output is not None:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(rendered, encoding="utf-8")
        if not ctx.quiet:
            click.echo(f"Exported {len(items)} decision(s) to {output}")
    else:
        click.echo(rendered, nl=False)


@cli.command("tui")
@pass_ctx
def cmd_tui(ctx: CliContext) -> None:
    """Launch the interactive Textual terminal UI."""
    from doxtr_mdr.cli.tui import TEXTUAL_AVAILABLE, launch_tui

    if not TEXTUAL_AVAILABLE:
        raise click.ClickException(
            "Textual is not installed. Install with: pip install 'doxtr-mdr[tui]'"
        )
    ctx.store.ensure_initialized()
    launch_tui(ctx.cfg)


@cli.command("serve")
@click.option("--host", default="0.0.0.0", show_default=True, help="Host interface to bind.")
@click.option("--port", type=int, default=8010, show_default=True, help="HTTP port to listen on.")
@click.option("--read-only", is_flag=True, help="Disable write endpoints in the Web UI.")
@click.option("--title", default="Micro Decision Records", show_default=True, help="Web UI title.")
@pass_ctx
def cmd_serve(
    ctx: CliContext,
    host: str,
    port: int,
    read_only: bool,
    title: str,
) -> None:
    """Start the container-friendly CRUD Web UI (defaults to 0.0.0.0:8010)."""
    from doxtr_mdr.web.server import run_server

    ctx.store.ensure_initialized()
    if not ctx.quiet:
        mode = "read-only" if read_only else "read-write"
        click.echo(f"Serving doxtr-mdr ({mode}) at http://{host}:{port} (store: {ctx.store.path})")
    run_server(ctx.store.path, host=host, port=port, read_only=read_only, title=title)


def main() -> int:
    """Main CLI entry point returning a standard exit code."""
    try:
        cli(standalone_mode=False)
        return 0
    except MdrError as exc:
        click.echo(f"Error: {exc}", err=True)
        return 1
    except click.ClickException as exc:
        exc.show()
        return exc.exit_code
    except click.Abort:
        click.echo("Aborted.", err=True)
        return 130


if __name__ == "__main__":
    sys.exit(main())
