"""
Command-line interface entry point for CodeAgent.
"""

import click

from codeagent.agent import CodeAgent
from codeagent.cli.commands import (
    config_command,
    history_command,
    list_conversations_command,
    restore_command,
    sessions_command,
    stats_command,
    status_command,
    trust_command,
    trusted_command,
    undo_command,
    untrust_command,
    version_command,
)
from codeagent.cli.context import handle_cli_errors
from codeagent.models import AgentConfig, ModelConfig, ModelProvider


@click.group(invoke_without_command=True)
@click.argument("prompt", required=False)
@click.option(
    "--model",
    "-m",
    type=click.Choice(
        [
            "puter",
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
def main(
    ctx: click.Context,
    prompt: str | None,
    model: str | None,
    yolo: bool,
    workspace: str,
    session: str | None,
    mock_sandbox: bool,
) -> None:
    """
    CodeAgent - AI-powered terminal coding assistant.

    Examples:
        agent "add error handling to login.py"
        agent --model claude-3-sonnet "refactor database queries"
        agent --yolo "add logging to all functions"
        agent --session feature-auth "continue working on auth"
    """
    if ctx.invoked_subcommand is not None:
        return

    if not prompt:
        click.echo(ctx.get_help())
        return

    _execute_prompt(prompt, model, workspace, session, mock_sandbox, yolo)


@handle_cli_errors
def _execute_prompt(
    prompt: str,
    model_option: str | None,
    workspace: str,
    session: str | None,
    use_mock_sandbox: bool,
    auto_approve: bool,
) -> None:
    """Process a natural language prompt through the agent."""
    config = _get_config_from_options(model_option, workspace)
    agent = CodeAgent(
        config=config,
        workspace_path=workspace,
        use_mock_sandbox=use_mock_sandbox,
        session_id=session,
    )
    agent.process_request(prompt, auto_approve=auto_approve)


def _register_commands(root: click.Group) -> None:
    """Register subcommands defined in separate modules."""
    root.add_command(undo_command)
    root.add_command(history_command)
    root.add_command(restore_command)
    root.add_command(status_command)

    root.add_command(list_conversations_command)
    root.add_command(trust_command)
    root.add_command(untrust_command)
    root.add_command(trusted_command)
    root.add_command(stats_command)
    root.add_command(sessions_command)

    root.add_command(config_command)
    root.add_command(version_command)


def _get_config_from_options(model: str | None, workspace: str) -> AgentConfig:
    """
    Create AgentConfig from CLI options.

    Args:
        model: Model name
        workspace: Workspace path

    Returns:
        AgentConfig
    """
    if model:
        if model == "puter":
            provider = ModelProvider.PUTER
            model = "gpt-4.1-nano"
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
        provider = ModelProvider.PUTER
        model_config = ModelConfig(provider=provider, model_name="gpt-4.1-nano")

    return AgentConfig(model=model_config, workspace_path=workspace)


_register_commands(main)

__all__ = ["main"]
