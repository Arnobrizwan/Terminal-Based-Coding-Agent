"""
Miscellaneous CLI commands (config, version).
"""

import os
from pathlib import Path

import click
from rich.table import Table

from codeagent.cli.context import console, handle_cli_errors


@click.command("config")
@handle_cli_errors
def config_command() -> None:
    """Show current configuration and environment setup."""
    console.print("\n[bold]Configuration:[/bold]\n")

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

    config_dir = Path.home() / ".codeagent"
    db_path = config_dir / "state.db"
    table.add_row("Config Directory", str(config_dir))
    table.add_row(
        "Database",
        f"{db_path} {'[green]✓[/green]' if db_path.exists() else '[dim](not created)[/dim]'}",
    )

    console.print(table)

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


@click.command("version")
@handle_cli_errors
def version_command() -> None:
    """Display CodeAgent version information."""
    from codeagent import __version__

    console.print(f"[bold cyan]CodeAgent[/bold cyan] version {__version__}")
    console.print("Built with ❤️  using Windsurf IDE and Claude Sonnet 4")
