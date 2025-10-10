"""
Command-line interface using Click.
"""

import os
import sys
from pathlib import Path

import click
from rich.console import Console
from rich.table import Table

from codeagent.agent import CodeAgent
from codeagent.models import AgentConfig, ModelConfig, ModelProvider
from codeagent.state import StateManager

console = Console()


@click.group(invoke_without_command=True)
@click.argument("prompt", required=False)
@click.option(
    "--model",
    "-m",
    type=click.Choice(
        [
            # FREE Puter (login with your account - no API key!)
            "puter",
            # Paid providers
            "gpt-4-turbo-preview",
            "gpt-4",
            "gpt-3.5-turbo",
            "claude-3-opus-20240229",
            "claude-3-sonnet-20240229",
            "claude-3-haiku-20240307",
            "deepseek-chat",
            "deepseek-coder",
        ],
        case_sensitive=False,
    ),
    help="LLM model to use",
)
@click.option(
    "--yolo",
    is_flag=True,
    help="Skip all confirmations (trust mode)",
)
@click.option(
    "--workspace",
    "-w",
    type=click.Path(exists=True, file_okay=False, dir_okay=True),
    default=".",
    help="Workspace directory path",
)
@click.option(
    "--session",
    "-s",
    type=str,
    help="Session ID to resume or create (e.g., 'feature-auth' or session UUID)",
)
@click.option(
    "--mock-sandbox",
    is_flag=True,
    hidden=True,
    help="Use mock sandbox for testing",
)
@click.pass_context
def main(ctx, prompt, model, yolo, workspace, session, mock_sandbox):
    """
    CodeAgent - AI-powered terminal coding assistant.

    Examples:
        agent "add error handling to login.py"
        agent --model claude-3-sonnet "refactor database queries"
        agent --yolo "add logging to all functions"
        agent --session feature-auth "continue working on auth"
    """
    # If no command and no prompt, show help
    if ctx.invoked_subcommand is None and not prompt:
        click.echo(ctx.get_help())
        return

    # If prompt provided, process it
    if prompt:
        try:
            # Determine model config
            config = _get_config_from_options(model, workspace)

            # Create agent with session support
            agent = CodeAgent(
                config=config,
                workspace_path=workspace,
                use_mock_sandbox=mock_sandbox,
                session_id=session,
            )

            # Process request
            agent.process_request(prompt, auto_approve=yolo)

        except KeyboardInterrupt:
            console.print("\n[yellow]Interrupted by user[/yellow]")
            sys.exit(1)
        except Exception as e:
            console.print(f"[red]Error: {e}[/red]")
            sys.exit(1)


@main.command()
@click.argument("num_commits", type=int, default=1)
@click.option(
    "--workspace",
    "-w",
    type=click.Path(exists=True, file_okay=False, dir_okay=True),
    default=".",
    help="Workspace directory path",
)
def undo(num_commits, workspace):
    """
    Undo last N commits (default: 1).

    Examples:
        agent undo
        agent undo 3
    """
    try:
        agent = CodeAgent(workspace_path=workspace, use_mock_sandbox=True)
        agent.undo_changes(num_commits)

    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        sys.exit(1)


@main.command()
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
def history(limit, workspace):
    """
    Show git commit history.

    Examples:
        agent history
        agent history --limit 20
    """
    try:
        agent = CodeAgent(workspace_path=workspace, use_mock_sandbox=True)
        agent.show_history(limit)

    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        sys.exit(1)


@main.command()
@click.option(
    "--limit",
    "-n",
    type=int,
    default=10,
    help="Number of conversations to show",
)
def list(limit):
    """
    List recent conversations.

    Examples:
        agent list
        agent list --limit 20
    """
    try:
        agent = CodeAgent(use_mock_sandbox=True)
        agent.show_conversations(limit)

    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        sys.exit(1)


@main.command()
@click.argument("commit_hash")
@click.option(
    "--workspace",
    "-w",
    type=click.Path(exists=True, file_okay=False, dir_okay=True),
    default=".",
    help="Workspace directory path",
)
def restore(commit_hash, workspace):
    """
    Restore repository to a specific commit.

    Examples:
        agent restore a3f9d2e
    """
    try:
        agent = CodeAgent(workspace_path=workspace, use_mock_sandbox=True)

        # Confirm restoration
        response = console.input(
            f"\n[bold yellow]Restore to commit {commit_hash}? This will discard all changes after this commit. [y/n]:[/bold yellow] "
        )

        if response.lower() in ["y", "yes"]:
            agent.git_manager.restore_commit(commit_hash)
            console.print(f"[green]✓ Restored to commit {commit_hash}[/green]")
        else:
            console.print("[yellow]Restore cancelled[/yellow]")

    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        sys.exit(1)


@main.command()
@click.argument("filepath")
def trust(filepath):
    """
    Add file to trusted list (skip confirmations).

    Examples:
        agent trust auth.py
        agent trust src/utils.py
    """
    try:
        state_manager = StateManager()
        state_manager.add_trusted_file(filepath)
        console.print(f"[green]✓ Added {filepath} to trusted files[/green]")

    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        sys.exit(1)


@main.command()
@click.argument("filepath")
def untrust(filepath):
    """
    Remove file from trusted list.

    Examples:
        agent untrust auth.py
    """
    try:
        state_manager = StateManager()
        state_manager.remove_trusted_file(filepath)
        console.print(f"[green]✓ Removed {filepath} from trusted files[/green]")

    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        sys.exit(1)


@main.command()
def trusted():
    """
    List all trusted files.

    Examples:
        agent trusted
    """
    try:
        state_manager = StateManager()
        files = state_manager.get_trusted_files()

        if not files:
            console.print("[yellow]No trusted files[/yellow]")
            return

        console.print("\n[bold]Trusted Files:[/bold]")
        for filepath in files:
            console.print(f"  • {filepath}")

    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        sys.exit(1)


@main.command()
def stats():
    """
    Show CodeAgent statistics.

    Examples:
        agent stats
    """
    try:
        state_manager = StateManager()
        stats = state_manager.get_stats()

        table = Table(title="CodeAgent Statistics", show_header=True)
        table.add_column("Metric", style="cyan")
        table.add_column("Value", style="green")

        table.add_row("Total Conversations", str(stats["total_conversations"]))
        table.add_row("Total File Changes", str(stats["total_file_changes"]))
        table.add_row("Total Executions", str(stats["total_executions"]))
        table.add_row("Trusted Files", str(stats["trusted_files"]))
        table.add_row("Total Sessions", str(stats["total_sessions"]))

        console.print(table)

    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        sys.exit(1)


@main.command()
def config():
    """
    Show current configuration.

    Examples:
        agent config
    """
    try:
        console.print("\n[bold]Configuration:[/bold]\n")

        # Check API keys
        deepseek_key = os.getenv("DEEPSEEK_API_KEY")
        openai_key = os.getenv("OPENAI_API_KEY")
        anthropic_key = os.getenv("ANTHROPIC_API_KEY")
        e2b_key = os.getenv("E2B_API_KEY")

        table = Table(show_header=True)
        table.add_column("Setting", style="cyan")
        table.add_column("Value", style="white")

        table.add_row(
            "DeepSeek API Key",
            "[green]✓ Set[/green]" if deepseek_key else "[red]✗ Not set[/red]",
        )
        table.add_row(
            "OpenAI API Key",
            "[green]✓ Set[/green]" if openai_key else "[red]✗ Not set[/red]",
        )
        table.add_row(
            "Anthropic API Key",
            "[green]✓ Set[/green]" if anthropic_key else "[red]✗ Not set[/red]",
        )
        table.add_row(
            "E2B API Key",
            "[green]✓ Set[/green]" if e2b_key else "[red]✗ Not set[/red]",
        )

        # Config directory
        config_dir = Path.home() / ".codeagent"
        table.add_row("Config Directory", str(config_dir))
        table.add_row(
            "Database",
            str(config_dir / "state.db") + (" [green]✓[/green]" if (config_dir / "state.db").exists() else " [dim](not created)[/dim]"),
        )

        console.print(table)

        # Show setup instructions if keys missing
        if not deepseek_key and not openai_key and not anthropic_key:
            console.print("\n[yellow]⚠ No LLM API keys configured![/yellow]")
            console.print("\nSet up API keys:")
            console.print("  export DEEPSEEK_API_KEY='sk-...'")
            console.print("  export OPENAI_API_KEY='sk-...'")
            console.print("  export ANTHROPIC_API_KEY='sk-ant-...'")

        if not e2b_key:
            console.print("\n[yellow]⚠ E2B API key not configured (sandbox execution disabled)[/yellow]")
            console.print("\nGet your E2B API key:")
            console.print("  1. Visit https://e2b.dev/docs")
            console.print("  2. Sign up and get API key")
            console.print("  3. export E2B_API_KEY='...'")

    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        sys.exit(1)


@main.command()
@click.option(
    "--workspace",
    "-w",
    type=click.Path(exists=True, file_okay=False, dir_okay=True),
    default=".",
    help="Workspace directory path",
)
def status(workspace):
    """
    Show git repository status.

    Examples:
        agent status
    """
    try:
        agent = CodeAgent(workspace_path=workspace, use_mock_sandbox=True)
        status = agent.git_manager.get_status()

        console.print("\n[bold]Repository Status:[/bold]\n")

        if agent.git_manager.is_clean():
            console.print("[green]✓ Working directory clean[/green]")
        else:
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

    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        sys.exit(1)


@main.command()
@click.option(
    "--limit",
    "-n",
    type=int,
    default=20,
    help="Number of sessions to show",
)
def sessions(limit):
    """
    List all sessions.

    Examples:
        agent sessions
        agent sessions --limit 50
    """
    try:
        state_manager = StateManager()
        sessions = state_manager.get_all_sessions(limit)

        if not sessions:
            console.print("[yellow]No sessions found[/yellow]")
            return

        table = Table(title="Sessions", show_header=True)
        table.add_column("Session ID", style="cyan")
        table.add_column("Conversations", style="green")
        table.add_column("Created", style="dim")
        table.add_column("Last Active", style="yellow")

        for session in sessions:
            # Truncate long UUIDs for better display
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

    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        sys.exit(1)


@main.command()
def version():
    """
    Show CodeAgent version.

    Examples:
        agent version
    """
    from codeagent import __version__

    console.print(f"[bold cyan]CodeAgent[/bold cyan] version {__version__}")
    console.print("Built with ❤️  using Windsurf IDE and Claude Sonnet 4")


def _get_config_from_options(model: str, workspace: str) -> AgentConfig:
    """
    Create AgentConfig from CLI options.

    Args:
        model: Model name
        workspace: Workspace path

    Returns:
        AgentConfig
    """
    # Determine provider from model name
    if model:
        # FREE Puter (login with account)
        if model == "puter":
            provider = ModelProvider.PUTER
            model = "gpt-4.1-nano"  # Default Puter model
        # Paid providers
        elif model.startswith("gpt"):
            provider = ModelProvider.OPENAI
        elif model.startswith("claude"):
            provider = ModelProvider.ANTHROPIC
        elif model.startswith("deepseek"):
            provider = ModelProvider.DEEPSEEK
        else:
            raise ValueError(f"Unknown model: {model}")

        model_config = ModelConfig(provider=provider, model_name=model)
    else:
        # Use default: Puter (FREE with login)
        provider = ModelProvider.PUTER
        model = "gpt-4.1-nano"
        model_config = ModelConfig(provider=provider, model_name=model)

    return AgentConfig(model=model_config, workspace_path=workspace)


if __name__ == "__main__":
    main()
