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
            # Paid providers
            "gpt-4-turbo-preview",
            "gpt-4",
            "gpt-3.5-turbo",
            "claude-3-opus-20240229",
            "claude-3-sonnet-20240229",
            "claude-3-haiku-20240307",
            "deepseek-chat",
            "deepseek-coder",
            # FREE Puter.js providers (no API key needed!)
            "free-gpt-4",
            "free-gpt-3.5",
            "free-claude-3-opus",
            "free-claude-3-sonnet",
            "free-llama-3-70b",
            "free-llama-3-8b",
            "grok-4",
            "grok-3",
            "free-liquid-ai",
            "free-kimi-k2",
        ],
        case_sensitive=False,
    ),
    help="LLM model to use (free- prefix = no API key needed!)",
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
    "--mock-sandbox",
    is_flag=True,
    hidden=True,
    help="Use mock sandbox for testing",
)
@click.pass_context
def main(ctx, prompt, model, yolo, workspace, mock_sandbox):
    """
    CodeAgent - AI-powered terminal coding assistant.

    Examples:
        agent "add error handling to login.py"
        agent --model claude-3-sonnet "refactor database queries"
        agent --yolo "add logging to all functions"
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

            # Create agent
            agent = CodeAgent(
                config=config,
                workspace_path=workspace,
                use_mock_sandbox=mock_sandbox,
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
        # Paid providers
        if model.startswith("gpt") and not model.startswith("free-"):
            provider = ModelProvider.OPENAI
        elif model.startswith("claude") and not model.startswith("free-"):
            provider = ModelProvider.ANTHROPIC
        elif model.startswith("deepseek"):
            provider = ModelProvider.DEEPSEEK
        # FREE Puter.js providers
        elif model.startswith("free-gpt"):
            provider = ModelProvider.PUTER_OPENAI
            # Map to Puter.js model names
            if model == "free-gpt-4":
                model = "openai/gpt-4-turbo"
            elif model == "free-gpt-3.5":
                model = "openai/gpt-3.5-turbo"
        elif model.startswith("free-claude"):
            provider = ModelProvider.PUTER_CLAUDE
            if model == "free-claude-3-opus":
                model = "anthropic/claude-3-opus"
            elif model == "free-claude-3-sonnet":
                model = "anthropic/claude-3-sonnet"
        elif model.startswith("free-llama"):
            provider = ModelProvider.PUTER_LLAMA
            if model == "free-llama-3-70b":
                model = "meta-llama/llama-3-70b-instruct"
            elif model == "free-llama-3-8b":
                model = "meta-llama/llama-3-8b-instruct"
        elif model.startswith("grok"):
            provider = ModelProvider.GROK
            if model == "grok-4":
                model = "x-ai/grok-4"
            elif model == "grok-3":
                model = "x-ai/grok-3"
        elif model == "free-liquid-ai":
            provider = ModelProvider.PUTER_LIQUID
            model = "liquid/lfm-40b"
        elif model == "free-kimi-k2":
            provider = ModelProvider.PUTER_KIMI
            model = "moonshot/kimi-k2"
        else:
            raise ValueError(f"Unknown model: {model}")

        model_config = ModelConfig(provider=provider, model_name=model)
    else:
        # Use default (will be determined by available API keys)
        # Grok is free, so prioritize it if no API keys are set
        if os.getenv("DEEPSEEK_API_KEY"):
            provider = ModelProvider.DEEPSEEK
            model = "deepseek-chat"
        elif os.getenv("OPENAI_API_KEY"):
            provider = ModelProvider.OPENAI
            model = "gpt-4-turbo-preview"
        elif os.getenv("ANTHROPIC_API_KEY"):
            provider = ModelProvider.ANTHROPIC
            model = "claude-3-sonnet-20240229"
        else:
            # Fall back to free Grok via Puter.js
            provider = ModelProvider.GROK
            model = "x-ai/grok-4"

        model_config = ModelConfig(provider=provider, model_name=model)

    return AgentConfig(model=model_config, workspace_path=workspace)


if __name__ == "__main__":
    main()
