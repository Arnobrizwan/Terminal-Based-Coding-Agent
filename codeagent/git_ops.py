"""
Git operations for versioning and rollback functionality.
"""

import os
from datetime import datetime
from typing import List, Optional, Tuple

from git import Repo
from git.exc import GitCommandError, InvalidGitRepositoryError

from codeagent.models import CodeChange


class GitManager:
    """Manages git operations for code versioning."""

    def __init__(self, repo_path: str = "."):
        """
        Initialize Git manager.

        Args:
            repo_path: Path to git repository

        Raises:
            InvalidGitRepositoryError: If path is not a git repository
        """
        self.repo_path = os.path.abspath(repo_path)

        try:
            self.repo = Repo(self.repo_path)
        except InvalidGitRepositoryError:
            # Initialize new repository if it doesn't exist
            self.repo = Repo.init(self.repo_path)

        # Configure git if not already configured
        self._ensure_git_config()

    def _ensure_git_config(self) -> None:
        """Ensure git is configured with user name and email."""
        try:
            self.repo.config_reader().get_value("user", "name")
            self.repo.config_reader().get_value("user", "email")
        except Exception:
            # Set default config for CodeAgent
            with self.repo.config_writer() as git_config:
                git_config.set_value("user", "name", "CodeAgent")
                git_config.set_value("user", "email", "codeagent@local")

    def create_snapshot(self, message: str = "Pre-change snapshot") -> str:
        """
        Create a git commit snapshot of current state.

        Args:
            message: Commit message

        Returns:
            Commit hash

        Raises:
            GitCommandError: If commit fails
        """
        # Stage all changes
        self.repo.git.add(A=True)

        # Check if there are changes to commit
        if not self.repo.is_dirty() and not self.repo.untracked_files:
            # No changes, return current HEAD
            return str(self.repo.head.commit.hexsha)

        # Create commit
        commit = self.repo.index.commit(message)
        return str(commit.hexsha)

    def commit_changes(
        self, files: List[str], message: str, description: Optional[str] = None
    ) -> CodeChange:
        """
        Commit specific file changes.

        Args:
            files: List of file paths to commit
            message: Commit message
            description: Optional detailed description

        Returns:
            CodeChange object with commit metadata

        Raises:
            GitCommandError: If commit fails
        """
        # Stage specified files
        self.repo.index.add(files)

        # Create commit message
        full_message = message
        if description:
            full_message = f"{message}\n\n{description}"

        # Commit
        commit = self.repo.index.commit(full_message)

        # Get diff for the commit
        if commit.parents:
            diff = self.repo.git.diff(commit.parents[0].hexsha, commit.hexsha)
        else:
            # First commit, show all content as additions
            diff = self.repo.git.show(commit.hexsha)

        return CodeChange(
            filepath=", ".join(files),
            diff=diff,
            commit_hash=str(commit.hexsha),
            timestamp=datetime.fromtimestamp(commit.committed_date),
            description=description,
        )

    def undo_last_commit(self, num_commits: int = 1) -> List[str]:
        """
        Undo the last N commits.

        Args:
            num_commits: Number of commits to undo

        Returns:
            List of undone commit hashes

        Raises:
            GitCommandError: If reset fails
        """
        if num_commits < 1:
            raise ValueError("num_commits must be at least 1")

        # Get commit hashes that will be undone
        commits = list(self.repo.iter_commits(max_count=num_commits))
        commit_hashes = [str(c.hexsha) for c in commits]

        # Reset to N commits ago
        target = f"HEAD~{num_commits}"
        self.repo.git.reset("--hard", target)

        return commit_hashes

    def restore_commit(self, commit_hash: str) -> None:
        """
        Restore repository to a specific commit.

        Args:
            commit_hash: Commit hash to restore to

        Raises:
            GitCommandError: If reset fails
        """
        self.repo.git.reset("--hard", commit_hash)

    def get_commit_history(self, max_count: int = 10) -> List[dict]:
        """
        Get recent commit history.

        Args:
            max_count: Maximum number of commits to retrieve

        Returns:
            List of commit dictionaries with hash, message, author, date
        """
        commits = []

        for commit in self.repo.iter_commits(max_count=max_count):
            commits.append(
                {
                    "hash": str(commit.hexsha)[:8],
                    "full_hash": str(commit.hexsha),
                    "message": commit.message.strip(),
                    "author": str(commit.author),
                    "date": datetime.fromtimestamp(commit.committed_date),
                    "files_changed": len(commit.stats.files),
                }
            )

        return commits

    def get_file_history(self, filepath: str, max_count: int = 5) -> List[dict]:
        """
        Get commit history for a specific file.

        Args:
            filepath: Path to file
            max_count: Maximum number of commits to retrieve

        Returns:
            List of commit dictionaries
        """
        commits = []

        try:
            for commit in self.repo.iter_commits(paths=filepath, max_count=max_count):
                commits.append(
                    {
                        "hash": str(commit.hexsha)[:8],
                        "full_hash": str(commit.hexsha),
                        "message": commit.message.strip(),
                        "author": str(commit.author),
                        "date": datetime.fromtimestamp(commit.committed_date),
                    }
                )
        except GitCommandError:
            # File doesn't exist in history
            pass

        return commits

    def get_diff(
        self, commit_hash: Optional[str] = None, filepath: Optional[str] = None
    ) -> str:
        """
        Get diff for a commit or current changes.

        Args:
            commit_hash: Specific commit to get diff for (None for current changes)
            filepath: Specific file to get diff for (None for all files)

        Returns:
            Unified diff string
        """
        if commit_hash:
            # Get diff for specific commit
            commit = self.repo.commit(commit_hash)
            if commit.parents:
                if filepath:
                    return self.repo.git.diff(commit.parents[0].hexsha, commit.hexsha, filepath)
                return self.repo.git.diff(commit.parents[0].hexsha, commit.hexsha)
            else:
                # First commit
                if filepath:
                    return self.repo.git.show(commit.hexsha, filepath)
                return self.repo.git.show(commit.hexsha)
        else:
            # Get diff for current changes
            if filepath:
                return self.repo.git.diff(filepath)
            return self.repo.git.diff()

    def is_clean(self) -> bool:
        """
        Check if repository has no uncommitted changes.

        Returns:
            True if repository is clean
        """
        return not self.repo.is_dirty() and not self.repo.untracked_files

    def get_status(self) -> dict:
        """
        Get repository status.

        Returns:
            Dictionary with modified, added, deleted, untracked files
        """
        status = {
            "modified": [],
            "added": [],
            "deleted": [],
            "untracked": self.repo.untracked_files,
        }

        # Get changed files
        if self.repo.head.is_valid():
            for item in self.repo.index.diff(None):
                if item.change_type == "M":
                    status["modified"].append(item.a_path)
                elif item.change_type == "D":
                    status["deleted"].append(item.a_path)

            for item in self.repo.index.diff("HEAD"):
                if item.change_type == "A":
                    status["added"].append(item.a_path)

        return status

    def create_branch(self, branch_name: str) -> None:
        """
        Create a new branch.

        Args:
            branch_name: Name of the branch to create

        Raises:
            GitCommandError: If branch creation fails
        """
        self.repo.git.checkout("-b", branch_name)

    def switch_branch(self, branch_name: str) -> None:
        """
        Switch to an existing branch.

        Args:
            branch_name: Name of the branch to switch to

        Raises:
            GitCommandError: If branch switch fails
        """
        self.repo.git.checkout(branch_name)

    def get_current_branch(self) -> str:
        """
        Get current branch name.

        Returns:
            Current branch name
        """
        return str(self.repo.active_branch)

    def stash_changes(self, message: Optional[str] = None) -> None:
        """
        Stash current changes.

        Args:
            message: Optional stash message
        """
        if message:
            self.repo.git.stash("save", message)
        else:
            self.repo.git.stash()

    def pop_stash(self) -> None:
        """Pop most recent stash."""
        self.repo.git.stash("pop")

    def get_remote_url(self) -> Optional[str]:
        """
        Get remote repository URL.

        Returns:
            Remote URL or None if no remote configured
        """
        try:
            return str(self.repo.remote().url)
        except Exception:
            return None
