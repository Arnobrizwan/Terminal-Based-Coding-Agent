"""
State and session related CLI commands.
"""

import click

from codeagent.agent import CodeAgent
from codeagent.cli.context import console, handle_cli_errors
from codeagent.state import StateManager


def _state_manager() -> StateManager:
    return StateManager()


@click.command(name="list")
@click.option(
    "--limit",
    "-n",
    type=int,
    default=10,
    help="Number of conversations to show",
)
@handle_cli_errors
def list_conversations_command(limit: int) -> None:
    """List recent conversations."""
    agent = CodeAgent(use_mock_sandbox=True)
    agent.show_conversations(limit)


@click.command("trust")
@click.argument("filepath")
@handle_cli_errors
def trust_command(filepath: str) -> None:
    """Add a file to the trusted list (skips confirmations)."""
    manager = _state_manager()
    manager.add_trusted_file(filepath)
    console.print(f"[green]✓ Added {filepath} to trusted files[/green]")


@click.command("untrust")
@click.argument("filepath")
@handle_cli_errors
def untrust_command(filepath: str) -> None:
    """Remove a file from the trusted list."""
    manager = _state_manager()
    manager.remove_trusted_file(filepath)
    console.print(f"[green]✓ Removed {filepath} from trusted files[/green]")


@click.command("trusted")
@handle_cli_errors
def trusted_command() -> None:
    """Display all trusted files."""
    manager = _state_manager()
    files = manager.get_trusted_files()

    if not files:
        console.print("[yellow]No trusted files[/yellow]")
        return

    console.print("\n[bold]Trusted Files:[/bold]")
    for filepath in files:
        console.print(f"  • {filepath}")


@click.command("stats")
@handle_cli_errors
def stats_command() -> None:
    """Show CodeAgent usage statistics."""
    manager = _state_manager()
    stats = manager.get_stats()

    from rich.table import Table

    table = Table(title="CodeAgent Statistics", show_header=True)
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="green")

    table.add_row("Total Conversations", str(stats["total_conversations"]))
    table.add_row("Total File Changes", str(stats["total_file_changes"]))
    table.add_row("Total Executions", str(stats["total_executions"]))
    table.add_row("Trusted Files", str(stats["trusted_files"]))
    table.add_row("Total Sessions", str(stats["total_sessions"]))

    console.print(table)


@click.command("sessions")
@click.option(
    "--limit",
    "-n",
    type=int,
    default=20,
    help="Number of sessions to show",
)
@handle_cli_errors
def sessions_command(limit: int) -> None:
    """List saved sessions with recent activity."""
    manager = _state_manager()
    sessions = manager.get_all_sessions(limit)

    if not sessions:
        console.print("[yellow]No sessions found[/yellow]")
        return

    from rich.table import Table

    table = Table(title="Sessions", show_header=True)
    table.add_column("Session ID", style="cyan")
    table.add_column("Conversations", style="green")
    table.add_column("Created", style="dim")
    table.add_column("Last Active", style="yellow")

    for session in sessions:
        session_id = session["id"]
        if len(session_id) > 36:
            session_id = session_id[:8] + "..."

        table.add_row(
            session_id,
            str(session["conversation_count"]),
            session["created_at"].strftime("%Y-%m-%d %H:%M"),
            session["last_active"].strftime("%Y-%m-%d %H:%M"),
        )

    console.print(table)
    console.print("\n[dim]💡 Resume a session with: agent --session <session-id> \"your prompt\"[/dim]")
