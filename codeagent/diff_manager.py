"""
Diff generation and application using unified diff format.
"""

import os
import re
from typing import Dict, Iterable, List, Optional, Tuple

import diff_match_patch as dmp_module

from codeagent.guardrails import OutputGuardrails
from rich.console import Console
from rich.panel import Panel
from rich.text import Text


class DiffManager:
    """Manages diff generation and application."""

    def __init__(self):
        """Initialize diff manager."""
        self.dmp = dmp_module.diff_match_patch()

    def parse_unified_diff(self, diff_text: str) -> List[Dict[str, any]]:
        """
        Parse unified diff format into structured changes.

        Args:
            diff_text: Unified diff string

        Returns:
            List of file changes with filepath, hunks, and line changes
        """
        file_changes = []
        current_file = None
        current_hunk = None

        lines = diff_text.split("\n")

        for line in lines:
            # File header
            if line.startswith("--- "):
                if current_file:
                    file_changes.append(current_file)

                filepath = line[4:].strip()
                # Remove a/ prefix if present
                if filepath.startswith("a/"):
                    filepath = filepath[2:]

                current_file = {
                    "filepath": filepath,
                    "hunks": [],
                }
                current_hunk = None

            elif line.startswith("+++ "):
                # New file path (we already have it from ---)
                continue

            elif line.startswith("@@"):
                # Hunk header
                if current_file is None:
                    continue

                # Parse hunk header: @@ -start,count +start,count @@
                match = re.match(r"@@ -(\d+),?(\d*) \+(\d+),?(\d*) @@", line)
                if match:
                    old_start = int(match.group(1))
                    old_count = int(match.group(2)) if match.group(2) else 1
                    new_start = int(match.group(3))
                    new_count = int(match.group(4)) if match.group(4) else 1

                    current_hunk = {
                        "old_start": old_start,
                        "old_count": old_count,
                        "new_start": new_start,
                        "new_count": new_count,
                        "lines": [],
                    }
                    current_file["hunks"].append(current_hunk)

            elif current_hunk is not None:
                # Diff line
                if line.startswith("+"):
                    current_hunk["lines"].append({"type": "add", "content": line[1:]})
                elif line.startswith("-"):
                    current_hunk["lines"].append({"type": "remove", "content": line[1:]})
                elif line.startswith(" "):
                    current_hunk["lines"].append({"type": "context", "content": line[1:]})
                elif line.startswith("\\"):
                    # "\ No newline at end of file" - ignore
                    continue

        # Add last file
        if current_file:
            file_changes.append(current_file)

        return file_changes

    def apply_diff(self, diff_text: str, base_path: str = ".") -> List[str]:
        """
        Apply unified diff to files.

        Args:
            diff_text: Unified diff string
            base_path: Base directory path

        Returns:
            List of modified file paths

        Raises:
            ValueError: If diff is invalid or cannot be applied
        """
        # Validate diff format
        is_valid, warnings = OutputGuardrails.validate_diff(diff_text)
        if not is_valid:
            raise ValueError(f"Invalid diff format: {', '.join(warnings)}")

        # Parse diff
        file_changes = self.parse_unified_diff(diff_text)

        if not file_changes:
            raise ValueError("No file changes found in diff")

        modified_files = []

        for file_change in file_changes:
            filepath = os.path.join(base_path, file_change["filepath"])

            # Read current file content (or empty if new file)
            if os.path.exists(filepath):
                with open(filepath, "r", encoding="utf-8") as f:
                    original_lines = f.readlines()
            else:
                original_lines = []

            # Apply hunks
            new_lines = self._apply_hunks(original_lines, file_change["hunks"])

            # Write modified content
            os.makedirs(os.path.dirname(filepath), exist_ok=True)
            with open(filepath, "w", encoding="utf-8") as f:
                f.writelines(new_lines)

            modified_files.append(file_change["filepath"])

        return modified_files

    def _apply_hunks(self, original_lines: List[str], hunks: List[dict]) -> List[str]:
        """
        Apply hunks to original lines.

        Args:
            original_lines: Original file lines
            hunks: List of hunks to apply

        Returns:
            Modified lines
        """
        # Ensure lines end with newline
        original_lines = [
            line if line.endswith("\n") else line + "\n" for line in original_lines
        ]

        result_lines = []
        current_pos = 0

        for hunk in hunks:
            # Add lines before this hunk
            hunk_start = hunk["old_start"] - 1  # Convert to 0-indexed
            result_lines.extend(original_lines[current_pos:hunk_start])

            # Apply hunk changes
            old_pos = hunk_start
            for line_change in hunk["lines"]:
                if line_change["type"] == "context":
                    # Context line - copy from original
                    if old_pos < len(original_lines):
                        result_lines.append(original_lines[old_pos])
                        old_pos += 1
                elif line_change["type"] == "remove":
                    # Remove line - skip it
                    old_pos += 1
                elif line_change["type"] == "add":
                    # Add line
                    content = line_change["content"]
                    if not content.endswith("\n"):
                        content += "\n"
                    result_lines.append(content)

            current_pos = old_pos

        # Add remaining lines
        result_lines.extend(original_lines[current_pos:])

        return result_lines

    def generate_diff(self, original: str, modified: str, filepath: str) -> str:
        """
        Generate unified diff between two versions of a file.

        Args:
            original: Original file content
            modified: Modified file content
            filepath: File path for diff headers

        Returns:
            Unified diff string
        """
        # Split into lines
        original_lines = original.splitlines(keepends=True)
        modified_lines = modified.splitlines(keepends=True)

        # Generate diff using diff_match_patch
        diffs = self.dmp.diff_main(original, modified)
        self.dmp.diff_cleanupSemantic(diffs)

        # Convert to unified diff format
        return self._diffs_to_unified(diffs, filepath, original_lines, modified_lines)

    def _diffs_to_unified(
        self,
        diffs: List[Tuple[int, str]],
        filepath: str,
        original_lines: List[str],
        modified_lines: List[str],
    ) -> str:
        """
        Convert diff_match_patch diffs to unified diff format.

        Args:
            diffs: List of (operation, text) tuples
            filepath: File path
            original_lines: Original file lines
            modified_lines: Modified file lines

        Returns:
            Unified diff string
        """
        # Build unified diff manually
        result = [f"--- a/{filepath}", f"+++ b/{filepath}"]

        # Simple implementation: treat entire file as one hunk
        old_count = len(original_lines)
        new_count = len(modified_lines)

        result.append(f"@@ -1,{old_count} +1,{new_count} @@")

        # Add diff lines
        for op, text in diffs:
            lines = text.splitlines(keepends=True)
            for line in lines:
                if op == -1:  # Deletion
                    result.append(f"-{line.rstrip()}")
                elif op == 1:  # Addition
                    result.append(f"+{line.rstrip()}")
                else:  # Equal (context)
                    result.append(f" {line.rstrip()}")

        return "\n".join(result)

    def preview_diff(self, diff_text: str) -> str:
        """
        Generate a human-readable preview of diff changes.

        Args:
            diff_text: Unified diff string

        Returns:
            Formatted preview string
        """
        file_changes = self.parse_unified_diff(diff_text)
        sections = []

        for file_change in file_changes:
            filepath = file_change["filepath"]
            file_text = Text()

            for index, hunk in enumerate(file_change["hunks"], start=1):
                additions = sum(1 for line in hunk["lines"] if line["type"] == "add")
                deletions = sum(1 for line in hunk["lines"] if line["type"] == "remove")

                header = f"@@ -{hunk['old_start']},{hunk['old_count']} +{hunk['new_start']},{hunk['new_count']} @@"
                file_text.append(header + "\n", style="cyan")

                for line in hunk["lines"]:
                    if line["type"] == "add":
                        file_text.append(f"+ {line['content']}\n", style="green")
                    elif line["type"] == "remove":
                        file_text.append(f"- {line['content']}\n", style="red")
                    else:
                        file_text.append(f"  {line['content']}\n", style="dim")

                if index < len(file_change["hunks"]):
                    file_text.append("\n")

            panel = Panel(
                file_text or Text("No changes detected.", style="dim"),
                title=f"📄 {filepath}",
                subtitle=f"+{sum(1 for h in file_change['hunks'] for l in h['lines'] if l['type']=='add')} "
                f"-{sum(1 for h in file_change['hunks'] for l in h['lines'] if l['type']=='remove')}",
                border_style="cyan",
                expand=False,
            )
            sections.append(panel)

        console = Console(width=100, record=True)
        for section in sections:
            console.print(section)
        return console.export_text(clear=False)

    def validate_diff_syntax(self, diff_text: str, language: str = "python") -> Tuple[bool, List[str]]:
        """
        Validate that diff produces syntactically correct code.

        Args:
            diff_text: Unified diff string
            language: Programming language

        Returns:
            Tuple of (is_valid, warnings)
        """
        warnings = []

        try:
            file_changes = self.parse_unified_diff(diff_text)

            for file_change in file_changes:
                # Extract the new content from diff
                new_content = self._extract_new_content(file_change)

                # Validate syntax
                is_valid, syntax_warnings = OutputGuardrails.validate_code(
                    new_content, language
                )

                if not is_valid:
                    warnings.extend(
                        [f"{file_change['filepath']}: {w}" for w in syntax_warnings]
                    )

        except Exception as e:
            warnings.append(f"Error validating diff: {str(e)}")

        return len(warnings) == 0, warnings

    def _extract_new_content(self, file_change: dict) -> str:
        """
        Extract the new file content from a parsed diff.

        Args:
            file_change: Parsed file change dictionary

        Returns:
            New file content as string
        """
        lines = []

        for hunk in file_change["hunks"]:
            for line in hunk["lines"]:
                if line["type"] in ["add", "context"]:
                    lines.append(line["content"])

        return "\n".join(lines)

    def get_file_stats(self, diff_text: str) -> Dict[str, dict]:
        """
        Get statistics about changes in diff.

        Args:
            diff_text: Unified diff string

        Returns:
            Dictionary mapping filepath to stats (additions, deletions, changes)
        """
        file_changes = self.parse_unified_diff(diff_text)

        stats = {}

        for file_change in file_changes:
            filepath = file_change["filepath"]

            additions = 0
            deletions = 0

            for hunk in file_change["hunks"]:
                for line in hunk["lines"]:
                    if line["type"] == "add":
                        additions += 1
                    elif line["type"] == "remove":
                        deletions += 1

            stats[filepath] = {
                "additions": additions,
                "deletions": deletions,
                "changes": additions + deletions,
            }

        return stats
