"""
CodeAgent - A terminal-based coding agent powered by LLMs.

This package provides a natural language interface for code generation,
modification, debugging, and execution in sandboxed environments.
"""

__version__ = "0.1.0"
__author__ = "Arnob Rizwan"

from codeagent.agent import CodeAgent
from codeagent.models import Intent, CodeChange, ExecutionResult

__all__ = ["CodeAgent", "Intent", "CodeChange", "ExecutionResult"]
