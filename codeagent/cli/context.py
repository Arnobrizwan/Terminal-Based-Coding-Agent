"""
Shared CLI utilities and helpers.
"""

from functools import wraps
from typing import Callable, TypeVar

import click
from rich.console import Console

console = Console()

F = TypeVar("F", bound=Callable[..., object])


def handle_cli_errors(func: F) -> F:
    """
    Decorator to provide consistent CLI error handling for commands.

    Catches exceptions, reports them with the Rich console, and exits
    with a non-zero status code so shell scripts can detect failures.
    """

    @wraps(func)
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except click.exceptions.ClickException:
            raise
        except KeyboardInterrupt:
            console.print("\n[yellow]Interrupted by user[/yellow]")
            raise click.exceptions.Abort()
        except Exception as exc:  # pragma: no cover - defensive default
            console.print(f"[red]Error: {exc}[/red]")
            raise click.exceptions.Exit(code=1)

    return wrapper  # type: ignore[return-value]


def confirm(prompt: str) -> bool:
    """
    Prompt the user for a yes/no confirmation using the shared console.
    """
    response = console.input(f"\n[bold yellow]{prompt} [y/n]:[/bold yellow] ")
    return response.strip().lower() in {"y", "yes"}
