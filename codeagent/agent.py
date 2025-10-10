"""
Core CodeAgent orchestration - coordinates all components.
"""

import os
import uuid
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.syntax import Syntax
from rich.table import Table

from codeagent.diff_manager import DiffManager
from codeagent.git_ops import GitManager
from codeagent.guardrails import (
    GuardrailViolation,
    InputGuardrails,
    OutputGuardrails,
    render_secret_warnings,
    scan_for_secrets,
    validate_file_size,
)
from codeagent.llm_client import LLMClient, create_llm_client
from codeagent.models import (
    AgentConfig,
    CodeChange,
    ExecutionResult,
    Intent,
    ModelConfig,
    ModelProvider,
)
from codeagent.sandbox import MockSandboxManager, SandboxManager
from codeagent.state import StateManager

console = Console()


class CodeAgent:
    """Main agent class that orchestrates all operations."""

    def __init__(
        self,
        config: Optional[AgentConfig] = None,
        workspace_path: str = ".",
        use_mock_sandbox: bool = False,
        session_id: Optional[str] = None,
    ):
        """
        Initialize CodeAgent.

        Args:
            config: Agent configuration (uses defaults if None)
            workspace_path: Path to workspace directory
            use_mock_sandbox: Use mock sandbox for testing (no E2B API key needed)
            session_id: Optional session ID to resume. If None, creates new session.
        """
        # Set default config if not provided
        self.workspace_path = os.path.abspath(workspace_path)

        if config is None:
            config = self._get_default_config()

        self.config = config

        # Initialize components
        self.llm_client = create_llm_client(config.model)
        self.diff_manager = DiffManager()
        self.git_manager = GitManager(workspace_path)
        self.state_manager = StateManager()

        # Initialize sandbox (or mock)
        if use_mock_sandbox:
            self.sandbox_manager = MockSandboxManager(
                timeout=config.safety.sandbox_timeout,
                memory_mb=config.safety.sandbox_memory_mb,
            )
        else:
            try:
                self.sandbox_manager = SandboxManager(
                    timeout=config.safety.sandbox_timeout,
                    memory_mb=config.safety.sandbox_memory_mb,
                )
            except ValueError:
                console.print(
                    "[yellow]⚠ E2B_API_KEY not set. Sandbox execution disabled.[/yellow]"
                )
                self.sandbox_manager = None

        # Session management - resume or create new
        if session_id:
            # Try to resume existing session
            existing_session = self.state_manager.get_session(session_id)
            if existing_session:
                self.session_id = session_id
                self.state_manager.update_session_activity(session_id)
                console.print(f"[cyan]📋 Resumed session: {session_id}[/cyan]")

                # Display session context
                conversations = self.state_manager.get_session_conversations(session_id)
                if conversations:
                    console.print(f"[dim]  → {len(conversations)} previous conversation(s) in this session[/dim]")
            else:
                # Create new session with custom ID
                self.session_id = session_id
                self.state_manager.create_session(session_id, metadata={"custom": True})
                console.print(f"[cyan]📋 Created new session: {session_id}[/cyan]")
        else:
            # Create new session with UUID
            self.session_id = str(uuid.uuid4())
            self.state_manager.create_session(self.session_id)

    def _get_default_config(self) -> AgentConfig:
        """Get default agent configuration."""
        # Default to Puter (FREE with login - no API key needed!)
        provider = ModelProvider.PUTER
        model_name = "gpt-4.1-nano"

        model_config = ModelConfig(provider=provider, model_name=model_name)

        return AgentConfig(model=model_config, workspace_path=self.workspace_path)

    def process_request(
        self,
        prompt: str,
        auto_approve: bool = False,
        skip_execution: bool = False,
    ) -> Tuple[Intent, List[CodeChange], Optional[ExecutionResult]]:
        """
        Process user request end-to-end.

        Args:
            prompt: User's natural language request
            auto_approve: Skip confirmation prompts
            skip_execution: Skip code execution even if required

        Returns:
            Tuple of (intent, changes, execution_result)

        Raises:
            GuardrailViolation: If input fails security checks
        """
        console.print("\n[bold cyan]🤖 CodeAgent[/bold cyan]\n")

        # Step 1: Input validation
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            progress.add_task("Validating input...", total=None)

            if self.config.safety.enable_input_validation:
                is_safe, warnings = InputGuardrails.validate(prompt, strict=True)
                if warnings:
                    for warning in warnings:
                        console.print(f"[yellow]⚠ {warning}[/yellow]")

        # Step 2: Parse intent
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            progress.add_task("Analyzing request...", total=None)

            context = self._get_repository_context()
            intent = self.llm_client.generate_intent(prompt, context)

        # Display parsed intent
        self._display_intent(intent)

        # Step 3: Generate diff
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            progress.add_task("Generating changes...", total=None)

            file_contents = self._read_target_files(intent.target_files)
            diff_text = self.llm_client.generate_diff(intent, file_contents, context)

        # Validate diff
        if self.config.safety.enable_output_validation:
            is_valid, warnings = OutputGuardrails.validate_diff(diff_text)
            if not is_valid:
                console.print("[red]✗ Generated diff is invalid:[/red]")
                for warning in warnings:
                    console.print(f"  [red]• {warning}[/red]")
                raise ValueError("Invalid diff generated")

        # Display diff preview
        self._display_diff(diff_text)

        # Step 4: Get approval
        if not auto_approve:
            if not self._confirm_changes(intent.target_files):
                console.print("[yellow]Changes cancelled by user[/yellow]")
                return intent, [], None

        # Step 5: Create pre-change snapshot
        if self.config.auto_commit:
            snapshot_hash = self.git_manager.create_snapshot(f"Pre-change: {prompt[:50]}")
            console.print(f"[dim]📸 Snapshot created: {snapshot_hash[:8]}[/dim]")

        # Step 6: Apply changes
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            progress.add_task("Applying changes...", total=None)

            modified_files = self.diff_manager.apply_diff(diff_text, self.workspace_path)

        # Step 7: Commit changes
        changes = []
        if self.config.auto_commit and modified_files:
            change = self.git_manager.commit_changes(
                modified_files,
                f"Applied: {intent.description[:50]}",
                intent.description,
            )
            changes.append(change)

            console.print(f"[green]✓ Changes applied and committed: {change.commit_hash[:8]}[/green]")
        else:
            console.print("[green]✓ Changes applied[/green]")

        # Step 8: Execute code if needed
        execution_result = None
        if intent.requires_execution and not skip_execution and self.sandbox_manager:
            if not auto_approve:
                if not self._confirm_execution():
                    console.print("[yellow]Execution skipped by user[/yellow]")
                else:
                    execution_result = self._execute_code(modified_files, intent)
            else:
                execution_result = self._execute_code(modified_files, intent)

        # Step 9: Save to state
        self.state_manager.save_conversation(
            prompt=prompt,
            intent=intent,
            response=diff_text,
            model=self.config.model.model_name,
            changes=changes,
            execution=execution_result,
            session_id=self.session_id,
        )

        return intent, changes, execution_result

    def undo_changes(self, num_commits: int = 1) -> List[str]:
        """
        Undo last N commits.

        Args:
            num_commits: Number of commits to undo

        Returns:
            List of undone commit hashes
        """
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            progress.add_task(f"Undoing last {num_commits} commit(s)...", total=None)

            commit_hashes = self.git_manager.undo_last_commit(num_commits)

        console.print(f"[green]✓ Undone {num_commits} commit(s)[/green]")
        for hash in commit_hashes:
            console.print(f"  [dim]• {hash[:8]}[/dim]")

        return commit_hashes

    def show_history(self, limit: int = 10) -> None:
        """
        Display commit history.

        Args:
            limit: Number of commits to show
        """
        commits = self.git_manager.get_commit_history(limit)

        if not commits:
            console.print("[yellow]No commit history found[/yellow]")
            return

        table = Table(title="Commit History", show_header=True)
        table.add_column("Hash", style="cyan")
        table.add_column("Message", style="white")
        table.add_column("Date", style="dim")
        table.add_column("Files", style="green")

        for commit in commits:
            table.add_row(
                commit["hash"],
                commit["message"][:60] + "..." if len(commit["message"]) > 60 else commit["message"],
                commit["date"].strftime("%Y-%m-%d %H:%M"),
                str(commit["files_changed"]),
            )

        console.print(table)

    def show_conversations(self, limit: int = 10) -> None:
        """
        Display recent conversations.

        Args:
            limit: Number of conversations to show
        """
        conversations = self.state_manager.get_recent_conversations(limit)

        if not conversations:
            console.print("[yellow]No conversations found[/yellow]")
            return

        table = Table(title="Recent Conversations", show_header=True)
        table.add_column("ID", style="cyan")
        table.add_column("Prompt", style="white")
        table.add_column("Intent", style="green")
        table.add_column("Date", style="dim")

        for conv in conversations:
            table.add_row(
                str(conv["id"]),
                conv["prompt"],
                conv["intent"],
                conv["timestamp"].strftime("%Y-%m-%d %H:%M"),
            )

        console.print(table)

    def _get_repository_context(self) -> str:
        """
        Get repository context for LLM, including session history for context continuity.

        Returns:
            Context string with file tree, structure, and session history
        """
        context_parts = []

        # Get file tree
        try:
            files = []
            for root, dirs, filenames in os.walk(self.workspace_path):
                # Skip hidden and common ignore directories
                dirs[:] = [d for d in dirs if not d.startswith(".") and d not in ["node_modules", "__pycache__", "venv"]]

                for filename in filenames:
                    if not filename.startswith("."):
                        rel_path = os.path.relpath(os.path.join(root, filename), self.workspace_path)
                        files.append(rel_path)

            if files:
                context_parts.append("Repository files:")
                context_parts.extend([f"  - {f}" for f in files[:50]])  # Limit to 50 files

        except Exception:
            pass

        # Add session history for context continuity
        conversations = self.state_manager.get_session_conversations(self.session_id)
        if conversations:
            context_parts.append("\n\nSession History (for context continuity):")
            # Include last 3 conversations for context
            for conv in conversations[-3:]:
                context_parts.append(f"  - [{conv['timestamp'].strftime('%H:%M')}] {conv['prompt'][:100]}")
                context_parts.append(f"    → Intent: {conv['intent']}")

        return "\n".join(context_parts) if context_parts else "Empty repository"

    def _read_target_files(self, filepaths: List[str]) -> Dict[str, str]:
        """
        Read content of target files.

        Args:
            filepaths: List of file paths

        Returns:
            Dictionary mapping filepath to content
        """
        file_contents = {}
        max_size_kb = getattr(self.config.safety, "max_file_size_kb", 1024)

        for filepath in filepaths:
            full_path = os.path.join(self.workspace_path, filepath)

            if os.path.exists(full_path):
                try:
                    validate_file_size(full_path, max_size_kb=max_size_kb)
                except GuardrailViolation as violation:
                    console.print(f"[yellow]⚠ Skipping {filepath}: {violation}[/yellow]")
                    continue
                except Exception as e:
                    console.print(f"[yellow]⚠ Could not validate {filepath}: {e}[/yellow]")
                    continue

                try:
                    with open(full_path, "r", encoding="utf-8") as f:
                        file_contents[filepath] = f.read()
                except Exception as e:
                    console.print(f"[yellow]⚠ Could not read {filepath}: {e}[/yellow]")

        return file_contents

    def _display_intent(self, intent: Intent) -> None:
        """Display parsed intent."""
        console.print(Panel.fit(
            f"[bold]Intent:[/bold] {intent.intent}\n"
            f"[bold]Description:[/bold] {intent.description}\n"
            f"[bold]Target Files:[/bold] {', '.join(intent.target_files) if intent.target_files else 'auto-detect'}\n"
            f"[bold]Requires Execution:[/bold] {intent.requires_execution}",
            title="📋 Parsed Intent",
            border_style="cyan",
        ))

    def _display_diff(self, diff_text: str) -> None:
        """Display diff with syntax highlighting."""
        console.print("\n[bold]Proposed Changes:[/bold]")
        preview = self.diff_manager.preview_diff(diff_text)
        if preview.strip():
            console.print(preview, markup=False)

        console.print("\n[dim]Unified diff:[/dim]")
        syntax = Syntax(diff_text, "diff", theme="monokai", line_numbers=False)
        console.print(syntax)

        secret_warnings = scan_for_secrets(diff_text)
        if secret_warnings:
            console.print("\n[bold yellow]Secret Scan Warnings:[/bold yellow]")
            warning_text = render_secret_warnings(secret_warnings)
            if warning_text:
                console.print(warning_text, markup=False)

    def _confirm_changes(self, files: List[str]) -> bool:
        """
        Ask user to confirm changes.

        Args:
            files: List of files to be modified

        Returns:
            True if user confirms
        """
        # Check if any files are trusted
        trusted = all(self.state_manager.is_file_trusted(f) for f in files) if files else False

        if trusted:
            console.print("[dim]✓ All files are trusted, auto-approving[/dim]")
            return True

        response = console.input("\n[bold yellow]Apply these changes? [y/n/e/q]:[/bold yellow] ")
        return response.lower() in ["y", "yes"]

    def _confirm_execution(self) -> bool:
        """
        Ask user to confirm code execution.

        Returns:
            True if user confirms
        """
        response = console.input("\n[bold yellow]Run code in sandbox? [y/n]:[/bold yellow] ")
        return response.lower() in ["y", "yes"]

    def _detect_entry_point(self, files: List[str], file_contents: Dict[str, str], intent: Optional[Intent] = None) -> Optional[str]:
        """
        Intelligently detect the entry point file for execution.

        Args:
            files: List of modified files
            file_contents: Dictionary mapping filepath to content
            intent: Optional intent object for context

        Returns:
            Entry point filepath or None if can't determine
        """
        python_files = [f for f in files if f.endswith(".py")]

        if not python_files:
            return None

        if len(python_files) == 1:
            return python_files[0]

        # Score each file based on entry point indicators
        scores = {}

        for filepath in python_files:
            score = 0
            content = file_contents.get(filepath, "")

            # Check for __main__ block (strong indicator)
            if 'if __name__ == "__main__"' in content or "if __name__ == '__main__'" in content:
                score += 100

            # Check for common entry point names
            filename = os.path.basename(filepath)
            if filename in ["main.py", "app.py", "run.py", "cli.py", "server.py", "__main__.py"]:
                score += 50

            # Check for script-like patterns (imports at top, immediate execution)
            lines = content.split("\n")
            non_empty_lines = [l.strip() for l in lines if l.strip() and not l.strip().startswith("#")]

            if non_empty_lines:
                # Check if file has imports followed by immediate code (not just definitions)
                has_imports = any(l.startswith(("import ", "from ")) for l in non_empty_lines[:10])
                has_immediate_code = False

                for line in non_empty_lines:
                    # Skip imports, class/function definitions, docstrings
                    if line.startswith(("import ", "from ", "def ", "class ", '"""', "'''")):
                        continue
                    if line.startswith(("@", "#")):
                        continue
                    # Found immediate executable code
                    has_immediate_code = True
                    break

                if has_imports and has_immediate_code:
                    score += 30

            # Check for function calls that suggest entry point
            if any(pattern in content for pattern in ["argparse", "click", "sys.argv", ".run(", "app.run"]):
                score += 20

            # Check intent description for file mentions
            if intent and intent.description:
                if filepath in intent.description or filename in intent.description:
                    score += 40

            scores[filepath] = score

        # Get files with highest scores
        max_score = max(scores.values())
        top_files = [f for f, s in scores.items() if s == max_score]

        # If we have a clear winner (score > 0), return it
        if len(top_files) == 1 and max_score > 0:
            return top_files[0]

        # If multiple files have same score or no clear indicators, ask user
        return None

    def _prompt_entry_point_selection(self, candidates: List[str]) -> Optional[str]:
        """
        Prompt user to select entry point from candidates.

        Args:
            candidates: List of candidate files

        Returns:
            Selected filepath or None if cancelled
        """
        console.print("\n[yellow]⚠ Multiple potential entry points detected:[/yellow]")

        for i, filepath in enumerate(candidates, 1):
            console.print(f"  {i}. {filepath}")

        console.print(f"  0. Cancel execution")

        response = console.input("\n[bold yellow]Select entry point (0-{}):[/bold yellow] ".format(len(candidates)))

        try:
            choice = int(response)
            if choice == 0:
                return None
            if 1 <= choice <= len(candidates):
                return candidates[choice - 1]
        except ValueError:
            pass

        console.print("[red]Invalid selection[/red]")
        return None

    def _execute_code(self, files: List[str], intent: Optional[Intent] = None) -> ExecutionResult:
        """
        Execute code in sandbox with intelligent entry point detection.

        Args:
            files: List of modified files
            intent: Optional intent object for context-aware detection

        Returns:
            ExecutionResult
        """
        # Read file contents first
        file_contents = {}
        for filepath in files:
            full_path = os.path.join(self.workspace_path, filepath)
            if os.path.exists(full_path):
                try:
                    with open(full_path, "r", encoding="utf-8") as f:
                        file_contents[filepath] = f.read()
                except Exception as e:
                    console.print(f"[yellow]⚠ Could not read {filepath}: {e}[/yellow]")

        # Detect entry point intelligently
        entry_point = self._detect_entry_point(files, file_contents, intent)

        # If no clear entry point, prompt user
        if entry_point is None:
            python_files = [f for f in files if f.endswith(".py")]

            if not python_files:
                return ExecutionResult(
                    output="No Python files to execute",
                    exit_code=0,
                    duration_ms=0,
                )

            if len(python_files) > 1:
                entry_point = self._prompt_entry_point_selection(python_files)
                if entry_point is None:
                    console.print("[yellow]Execution cancelled[/yellow]")
                    return ExecutionResult(
                        output="Execution cancelled by user",
                        exit_code=0,
                        duration_ms=0,
                    )
            else:
                entry_point = python_files[0]

        console.print(f"[cyan]▶ Executing: {entry_point}[/cyan]")

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            progress.add_task("Running in sandbox...", total=None)

            code = file_contents[entry_point]

            result = self.sandbox_manager.execute_code(
                code=code,
                language="python",
                files=file_contents,
            )

        # Display result
        if result.exit_code == 0:
            console.print(f"[green]✓ Execution successful ({result.duration_ms}ms)[/green]")
        else:
            console.print(f"[red]✗ Execution failed (exit code {result.exit_code})[/red]")

        if result.output:
            console.print("\n[bold]Output:[/bold]")
            console.print(result.output)

        if result.error:
            console.print("\n[bold red]Error:[/bold red]")
            console.print(result.error)

        if result.warnings:
            console.print("\n[bold yellow]Sandbox Warnings:[/bold yellow]")
            for warning in result.warnings:
                console.print(f"[yellow]- {warning}[/yellow]")

        if result.resource_usage:
            console.print("\n[bold]Sandbox Resource Usage:[/bold]")
            for key, value in result.resource_usage.items():
                label = key.replace("_", " ").title()
                if isinstance(value, (int, float)):
                    console.print(f"{label}: {value:.2f}")
                else:
                    console.print(f"{label}: {value}")

        return result
