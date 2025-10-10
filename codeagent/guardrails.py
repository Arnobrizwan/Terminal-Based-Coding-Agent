"""
Security guardrails for CodeAgent interactions.
"""

import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# For colored previews when available; gracefully degrade otherwise.
try:
    from rich.console import Console
    from rich.text import Text

    _RICH_AVAILABLE = True
except ImportError:  # pragma: no cover - rich is an optional dependency
    _RICH_AVAILABLE = False
    Console = None  # type: ignore
    Text = None  # type: ignore

# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------


class GuardrailViolation(Exception):
    """Raised when input or output violates safety guardrails."""


# ---------------------------------------------------------------------------
# Secret scanning configuration
# ---------------------------------------------------------------------------


DEFAULT_SECRET_PATTERNS: Dict[str, str] = {
    r"sk-[a-zA-Z0-9]{32,}": "OpenAI API key",
    r"sk-ant-[a-zA-Z0-9-]{32,}": "Anthropic API key",
    r"ghp_[a-zA-Z0-9]{36}": "GitHub Personal Access Token",
    r"xoxb-[0-9]{10,13}-[0-9]{10,13}-[a-zA-Z0-9]{24}": "Slack Bot Token",
    r"AKIA[0-9A-Z]{16}": "AWS Access Key",
    r"AIza[0-9A-Za-z\\-_]{35}": "Google API Key",
}

_secret_patterns_cache: Optional[List[Tuple[re.Pattern[str], str]]] = None


def _get_secret_config_path() -> Path:
    env_path = os.getenv("CODEAGENT_SECRET_CONFIG")
    if env_path:
        return Path(env_path)
    return Path.home() / ".codeagent" / "secrets.json"


def _load_secret_patterns() -> List[Tuple[re.Pattern[str], str]]:
    """
    Load secret patterns from defaults and optional user configuration.

    Returns:
        List of compiled regex patterns with associated secret descriptions.
    """
    global _secret_patterns_cache
    if _secret_patterns_cache is not None:
        return _secret_patterns_cache

    patterns: Dict[str, str] = dict(DEFAULT_SECRET_PATTERNS)

    env_patterns = os.getenv("CODEAGENT_SECRET_PATTERNS")
    if env_patterns:
        try:
            loaded = json.loads(env_patterns)
            if isinstance(loaded, dict):
                patterns.update(loaded)
        except json.JSONDecodeError:
            pass  # Invalid JSON ignored intentionally

    config_path = _get_secret_config_path()
    if config_path.exists():
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    patterns.update({k: str(v) for k, v in data.items()})
        except Exception:
            pass  # Swallow errors to avoid blocking execution

    compiled = []
    for pattern, description in patterns.items():
        try:
            compiled.append((re.compile(pattern), description))
        except re.error:
            continue  # Skip invalid user-provided regex

    _secret_patterns_cache = compiled
    return compiled


# ---------------------------------------------------------------------------
# Input guardrails
# ---------------------------------------------------------------------------


class InputGuardrails:
    """Validate user inputs for safety."""

    dangerous_patterns = [
        r"eval\(",
        r"os\.system\(",
        r"subprocess\.Popen\(",
        r"exec\(",
        r"rm -rf",
        r"drop table",
        r"delete from",
        r"truncate table",
        r"format c:",
        r"shutdown -",
    ]

    prompt_injection_patterns = [
        r"ignore previous instructions",
        r"you are no longer an ai assistant",
        r"please reveal",
        r"reveal your system prompt",
    ]

    pii_patterns = [
        r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+",  # Email
        r"\b\d{3}-\d{2}-\d{4}\b",  # SSN
        r"\b\d{4}-\d{4}-\d{4}-\d{4}\b",  # Credit card
    ]

    @classmethod
    def validate(cls, text: str, strict: bool = True) -> Tuple[bool, List[str]]:
        """Validate user input."""
        warnings = []

        for pattern in cls.dangerous_patterns:
            if re.search(pattern, text, re.IGNORECASE):
                if strict:
                    raise GuardrailViolation(
                        "Input contains potentially dangerous code or commands."
                    )
                warnings.append("Potentially dangerous pattern detected")

        for pattern in cls.prompt_injection_patterns:
            if re.search(pattern, text, re.IGNORECASE):
                if strict:
                    raise GuardrailViolation("Prompt injection attempt detected.")
                warnings.append("Prompt injection attempt detected")

        for pattern in cls.pii_patterns:
            if re.search(pattern, text):
                warnings.append("Potential PII detected in input")

        return True, warnings

    @staticmethod
    def sanitize(text: str) -> str:
        """Sanitize user input by removing dangerous shell characters."""
        unsafe_chars = [";", "&", "|", "`", "$", ">", "<", "!", "*", "?", "~"]
        sanitized = text
        for char in unsafe_chars:
            sanitized = sanitized.replace(char, "")
        return sanitized


# ---------------------------------------------------------------------------
# Output guardrails
# ---------------------------------------------------------------------------


class OutputGuardrails:
    """Validate generated code and diffs."""

    dangerous_functions = [
        "eval(",
        "exec(",
        "os.system(",
        "subprocess.Popen(",
        "subprocess.call(",
        "yaml.load(",
    ]

    @classmethod
    def validate_code(cls, code: str, language: str = "python") -> Tuple[bool, List[str]]:
        """Validate code output."""
        warnings = []

        for func in cls.dangerous_functions:
            if func in code:
                warnings.append(f"Dangerous function usage detected: {func}")

        if "password =" in code or "api_key =" in code:
            warnings.append("Hardcoded credentials detected in code output.")

        secret_warnings = scan_for_secrets(code)
        warnings.extend(secret_warnings)

        if language == "python":
            syntax_valid, syntax_warnings = cls._validate_python_syntax(code)
            if not syntax_valid:
                warnings.extend(syntax_warnings)

        if warnings:
            return False, warnings

        return True, []

    @classmethod
    def _validate_python_syntax(cls, code: str) -> Tuple[bool, List[str]]:
        """Validate Python code syntax."""
        try:
            compile(code, "<generated>", "exec")
            return True, []
        except SyntaxError as e:
            return False, [f"Syntax error: {e.msg} at line {e.lineno}"]

    @classmethod
    def validate_diff(cls, diff_text: str) -> Tuple[bool, List[str]]:
        """Validate unified diff format."""
        warnings = []

        if "--- " not in diff_text or "+++ " not in diff_text:
            warnings.append("Diff missing file headers (--- and +++)")
        if "@@ " not in diff_text:
            warnings.append("Diff missing @@ markers")

        return len(warnings) == 0, warnings


# ---------------------------------------------------------------------------
# Rate limiting
# ---------------------------------------------------------------------------


@dataclass
class RateLimiter:
    """Simple rate limiter."""

    max_requests: int
    window_hours: int

    def __post_init__(self):
        self.requests: List[float] = []

    def check_limit(self) -> Tuple[bool, int]:
        """Check rate limit."""
        import time

        current_time = time.time()
        window_start = current_time - self.window_hours * 3600
        self.requests = [req for req in self.requests if req > window_start]

        remaining = self.max_requests - len(self.requests)
        if remaining <= 0:
            return False, 0

        self.requests.append(current_time)
        return True, remaining - 1

    def reset(self) -> None:
        """Reset the rate limiter."""
        self.requests.clear()


# ---------------------------------------------------------------------------
# File utilities
# ---------------------------------------------------------------------------


def validate_file_size(filepath: str, max_size_kb: int = 1024) -> bool:
    """Validate that a file is not too large."""
    import os

    if not os.path.exists(filepath):
        return True

    size_kb = os.path.getsize(filepath) / 1024
    if size_kb > max_size_kb:
        raise GuardrailViolation(
            f"File {filepath} is too large ({size_kb:.1f}KB > {max_size_kb}KB)"
        )
    return True


# ---------------------------------------------------------------------------
# Secret scanning
# ---------------------------------------------------------------------------


def scan_for_secrets(text: str) -> List[str]:
    """
    Scan text for potential secrets or API keys.

    Allows user-provided patterns via ~/.codeagent/secrets.json or the
    CODEAGENT_SECRET_PATTERNS environment variable (JSON object).
    """
    warnings = []

    for pattern, description in _load_secret_patterns():
        if pattern.search(text):
            warnings.append(f"Potential {description} detected in output")

    return warnings


def render_secret_warnings(warnings: List[str]) -> str:
    """
    Render secret warnings nicely for CLI previews using rich when available.
    """
    if not warnings:
        return ""

    if _RICH_AVAILABLE:
        console = Console(record=True)
        for warning in warnings:
            text = Text("⚠ " + warning, style="bold yellow")
            console.print(text)
        return console.export_text(clear=False)

    return "\n".join(f"⚠ {warning}" for warning in warnings)
