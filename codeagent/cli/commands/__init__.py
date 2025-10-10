"""
Command registration for the CodeAgent CLI.
"""

from .git import history_command, restore_command, status_command, undo_command
from .misc import config_command, version_command
from .state import (
    list_conversations_command,
    sessions_command,
    stats_command,
    trust_command,
    trusted_command,
    untrust_command,
)

__all__ = [
    "undo_command",
    "history_command",
    "restore_command",
    "status_command",
    "list_conversations_command",
    "trust_command",
    "untrust_command",
    "trusted_command",
    "stats_command",
    "sessions_command",
    "config_command",
    "version_command",
]
