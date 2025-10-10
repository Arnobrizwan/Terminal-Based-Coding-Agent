"""
Git-related CLI commands for CodeAgent.
"""

import click

from codeagent.agent import CodeAgent
from codeagent.cli.context import console, handle_cli_errors, confirm


def _build_agent(workspace: str, use_mock: bool = True) -> CodeAgent:
    return CodeAgent(workspace_path=workspace, use_mock_sandbox=use_mock)


@click.command("undo")
@click.argument("num_commits", type=int, default=1)
@click.option(
    "--workspace",
    "-w",
    type=click.Path(exists=True, file_okay=False, dir_okay=True),
    default=".",
    help="Workspace directory path",
)
@handle_cli_errors
def undo_command(num_commits: int, workspace: str) -> None:
    """Undo the last N commits (default: 1)."""
    agent = _build_agent(workspace)
    agent.undo_changes(num_commits)


@click.command("history")
@click.option(
    "--limit",
    "-n",
    type=int,
    default=10,
    help="Number of commits to show",
)
@click.option(
    "--workspace",
    "-w",
    type=click.Path(exists=True, file_okay=False, dir_okay=True),
    default=".",
    help="Workspace directory path",
)
@handle_cli_errors
def history_command(limit: int, workspace: str) -> None:
    """Display recent git commit history."""
    agent = _build_agent(workspace)
    agent.show_history(limit)


@click.command("restore")
@click.argument("commit_hash")
@click.option(
    "--workspace",
    "-w",
    type=click.Path(exists=True, file_okay=False, dir_okay=True),
    default=".",
    help="Workspace directory path",
)
@handle_cli_errors
def restore_command(commit_hash: str, workspace: str) -> None:
    """Restore the repository to a specific commit."""
    agent = _build_agent(workspace)

    if confirm(f"Restore to commit {commit_hash}? This will discard changes after this commit."):
        agent.git_manager.restore_commit(commit_hash)
        console.print(f"[green]✓ Restored to commit {commit_hash}[/green]")
    else:
        console.print("[yellow]Restore cancelled[/yellow]")


@click.command("status")
@click.option(
    "--workspace",
    "-w",
    type=click.Path(exists=True, file_okay=False, dir_okay=True),
    default=".",
    help="Workspace directory path",
)
@handle_cli_errors
def status_command(workspace: str) -> None:
    """Show git repository status."""
    agent = _build_agent(workspace)
    status = agent.git_manager.get_status()

    console.print("\n[bold]Repository Status:[/bold]\n")

    if agent.git_manager.is_clean():
        console.print("[green]✓ Working directory clean[/green]")
        return

    if status["modified"]:
        console.print("[yellow]Modified files:[/yellow]")
        for file in status["modified"]:
            console.print(f"  • {file}")

    if status["added"]:
        console.print("\n[green]Added files:[/green]")
        for file in status["added"]:
            console.print(f"  • {file}")

    if status["deleted"]:
        console.print("\n[red]Deleted files:[/red]")
        for file in status["deleted"]:
            console.print(f"  • {file}")

    if status["untracked"]:
        console.print("\n[dim]Untracked files:[/dim]")
        for file in status["untracked"]:
            console.print(f"  • {file}")
