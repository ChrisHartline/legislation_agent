"""Command-line interface for the legislation research agent."""

from __future__ import annotations

import click
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

console = Console()


@click.group()
def cli() -> None:
    """Legislation Agent — AI-powered US federal legislation research."""


@cli.command()
@click.argument("query")
@click.option("--congress", "-c", default=119, show_default=True, help="Congress number")
@click.option("--limit", "-n", default=10, show_default=True, help="Max results")
def search(query: str, congress: int, limit: int) -> None:
    """Search Congress.gov for bills matching QUERY."""
    from legislation_agent.agent.tools import search_congress

    with console.status("[cyan]Searching Congress.gov...[/cyan]"):
        result = search_congress(query, congress=congress, limit=limit)

    if not result.get("success"):
        console.print(f"[red]Error:[/red] {result.get('error')}")
        raise SystemExit(1)

    bills = result.get("results", [])
    if not bills:
        console.print("[yellow]No bills found.[/yellow]")
        return

    table = Table(title=f"Search: '{query}' — {congress}th Congress", show_lines=True)
    table.add_column("Bill", style="bold cyan", width=12)
    table.add_column("Title", width=50)
    table.add_column("Introduced", width=12)
    table.add_column("Latest Action", width=40)

    for b in bills:
        table.add_row(
            b.get("bill_number", ""),
            b.get("title", "")[:100],
            b.get("introduced_date", ""),
            f"{b.get('latest_action_date', '')} {b.get('latest_action', '')}".strip()[:80],
        )

    console.print(table)


@cli.command()
@click.argument("bill")
@click.option("--congress", "-c", default=119, show_default=True, help="Congress number")
def ingest(bill: str, congress: int) -> None:
    """Retrieve and ingest BILL into the knowledge base (e.g. HR1234, S.567)."""
    from legislation_agent.agent.tools import retrieve_bill

    with console.status(f"[cyan]Retrieving {bill}...[/cyan]"):
        result = retrieve_bill(bill, congress=congress)

    if not result.get("success"):
        console.print(f"[red]Error:[/red] {result.get('error')}")
        raise SystemExit(1)

    content = (
        f"[bold]{result.get('bill_number')}[/bold] — {result.get('title')}\n\n"
        f"Sponsor: {result.get('sponsor', 'N/A')}\n"
        f"Introduced: {result.get('introduced_date', 'N/A')}\n"
        f"Status: {result.get('status', 'N/A')}\n\n"
        f"[green]✓ Ingested {result.get('chunks_added')} new chunks[/green] "
        f"({result.get('total_chunks')} total, via {result.get('parse_method')})"
    )
    console.print(Panel(content, title="Bill Ingested", border_style="green"))


@cli.command()
@click.argument("bill")
@click.option("--congress", "-c", default=119, show_default=True, help="Congress number")
def status(bill: str, congress: int) -> None:
    """Show current status, sponsor, and recent actions for BILL."""
    from legislation_agent.agent.tools import get_bill_status

    with console.status(f"[cyan]Fetching status for {bill}...[/cyan]"):
        result = get_bill_status(bill, congress=congress)

    if not result.get("success"):
        console.print(f"[red]Error:[/red] {result.get('error')}")
        raise SystemExit(1)

    actions = result.get("recent_actions", [])
    actions_text = "\n".join(
        f"  {a.get('date', '')}  {a.get('text', '')}" for a in actions
    ) or "  None"

    content = (
        f"[bold]{result.get('bill_number')}[/bold] — {result.get('title')}\n\n"
        f"Congress: {result.get('congress')}th\n"
        f"Introduced: {result.get('introduced_date', 'N/A')}\n"
        f"Sponsor: {result.get('sponsor', 'N/A')}\n"
        f"Policy Area: {result.get('policy_area', 'N/A')}\n\n"
        f"[bold]Latest Action[/bold] ({result.get('latest_action_date', '')}):\n"
        f"  {result.get('latest_action', 'N/A')}\n\n"
        f"[bold]Recent Actions:[/bold]\n{actions_text}"
    )
    console.print(Panel(content, title="Bill Status", border_style="cyan"))


@cli.command()
@click.argument("question", nargs=-1, required=True)
def ask(question: tuple[str, ...]) -> None:
    """Ask a one-shot question about legislation (quoted or unquoted)."""
    from legislation_agent.agent.orchestrator import research

    q = " ".join(question)
    console.print(f"\n[bold cyan]Question:[/bold cyan] {q}\n")
    console.rule("[dim]Answer[/dim]")
    research(q, stream_output=True)
    console.rule()


@cli.command()
def research() -> None:
    """Start an interactive legislation research session."""
    from legislation_agent.agent.orchestrator import research as do_research

    console.print(
        Panel(
            "Interactive legislation research session.\n"
            "Type your question and press Enter. Type [bold]exit[/bold] or [bold]quit[/bold] to end.",
            title="Legislation Research",
            border_style="cyan",
        )
    )

    while True:
        try:
            question = console.input("\n[bold cyan]>[/bold cyan] ").strip()
        except (EOFError, KeyboardInterrupt):
            console.print("\n[dim]Session ended.[/dim]")
            break

        if not question:
            continue
        if question.lower() in {"exit", "quit", "q"}:
            console.print("[dim]Session ended.[/dim]")
            break

        console.rule("[dim]Answer[/dim]")
        do_research(question, stream_output=True)
        console.rule()


@cli.group()
def kb() -> None:
    """Knowledge base management commands."""


@kb.command("stats")
def kb_stats() -> None:
    """Show knowledge base statistics."""
    from legislation_agent.store.knowledge_base import KnowledgeBase

    store = KnowledgeBase()
    stats = store.stats()

    content = (
        f"Total chunks: [bold]{stats['total_chunks']}[/bold]\n"
        f"Total bills:  [bold]{stats['total_bills']}[/bold]"
    )
    console.print(Panel(content, title="Knowledge Base Stats", border_style="blue"))


@kb.command("list")
def kb_list() -> None:
    """List all bills in the knowledge base."""
    from legislation_agent.store.knowledge_base import KnowledgeBase

    store = KnowledgeBase()
    bills = store.get_bills()

    if not bills:
        console.print("[yellow]Knowledge base is empty. Use 'legis ingest <bill>' to add bills.[/yellow]")
        return

    table = Table(title="Bills in Knowledge Base", show_lines=True)
    table.add_column("Bill", style="bold cyan", width=14)
    table.add_column("Congress", width=10)
    table.add_column("Sponsor", width=40)
    table.add_column("Retrieved", width=12)

    for b in sorted(bills, key=lambda x: x.get("bill_number", "")):
        table.add_row(
            b.get("bill_number", ""),
            b.get("congress", ""),
            b.get("sponsor", "")[:60],
            b.get("retrieved_date", ""),
        )

    console.print(table)
