"""
Security guardrails for input validation and output scanning.
"""

import ast
import re
from typing import List, Tuple

from rich.console import Console

console = Console()


class GuardrailViolation(Exception):
    """Raised when a security guardrail is violated."""

    pass


class InputGuardrails:
    """Validates user input for security threats."""

    # Patterns that indicate potential prompt injection or malicious input
    DANGEROUS_PATTERNS = [
        r"ignore\s+previous\s+instructions?",
        r"system\s*:",
        r"__import__\s*\(",
        r"eval\s*\(",
        r"exec\s*\(",
        r"subprocess\.call",
        r"subprocess\.run",
        r"subprocess\.Popen",
        r"os\.system",
        r"commands\.getoutput",
        r"rm\s+-rf",
        r"format\s+c:",
        r"del\s+/[fqsy]",
    ]

    # PII patterns to detect and warn about
    PII_PATTERNS = [
        (r"\b\d{3}-\d{2}-\d{4}\b", "SSN"),
        (r"\b\d{16}\b", "Credit Card"),
        (r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b", "Email"),
        (r"\b(?:\d{1,3}\.){3}\d{1,3}\b", "IP Address"),
    ]

    @classmethod
    def validate(cls, prompt: str, strict: bool = True) -> Tuple[bool, List[str]]:
        """
        Validate user input for security threats.

        Args:
            prompt: User input to validate
            strict: If True, raise exception on violation. If False, return warnings.

        Returns:
            Tuple of (is_safe, warnings)

        Raises:
            GuardrailViolation: If strict=True and dangerous pattern detected
        """
        warnings = []

        # Check for dangerous patterns
        for pattern in cls.DANGEROUS_PATTERNS:
            if re.search(pattern, prompt, re.IGNORECASE):
                msg = f"Detected potentially dangerous pattern: {pattern}"
                if strict:
                    raise GuardrailViolation(msg)
                warnings.append(msg)

        # Check for PII (warning only, not blocking)
        for pattern, pii_type in cls.PII_PATTERNS:
            if re.search(pattern, prompt):
                warnings.append(f"Detected potential {pii_type} in input")

        return len(warnings) == 0, warnings

    @classmethod
    def sanitize(cls, prompt: str) -> str:
        """
        Sanitize user input by removing potentially dangerous content.

        Args:
            prompt: User input to sanitize

        Returns:
            Sanitized prompt
        """
        sanitized = prompt

        # Remove shell command injections
        sanitized = re.sub(r"[;&|`$]", "", sanitized)

        # Remove excessive whitespace
        sanitized = " ".join(sanitized.split())

        return sanitized


class OutputGuardrails:
    """Validates LLM output for security issues."""

    # Patterns that indicate security issues in generated code
    SECURITY_PATTERNS = [
        (r"os\.system\s*\(", "Direct shell execution"),
        (r"eval\s*\(", "Use of eval()"),
        (r"exec\s*\(", "Use of exec()"),
        (r"__import__\s*\(", "Dynamic imports"),
        (r"pickle\.loads?\s*\(", "Unsafe deserialization"),
        (r"subprocess\.(?:call|run|Popen)\s*\([^)]*shell\s*=\s*True", "Shell injection risk"),
        (r"(?:SELECT|INSERT|UPDATE|DELETE).*(?:FROM|INTO|SET).*(?:WHERE)?", "SQL query"),
        (
            r"(?:password|secret|api_key|token)\s*=\s*['\"][^'\"]+['\"]",
            "Hardcoded credentials",
        ),
    ]

    @classmethod
    def validate_code(cls, code: str, language: str = "python") -> Tuple[bool, List[str]]:
        """
        Validate generated code for security issues.

        Args:
            code: Generated code to validate
            language: Programming language (currently only 'python' fully supported)

        Returns:
            Tuple of (is_safe, warnings)
        """
        warnings = []

        # Check for security patterns
        for pattern, issue in cls.SECURITY_PATTERNS:
            matches = re.finditer(pattern, code, re.IGNORECASE | re.MULTILINE)
            for match in matches:
                warnings.append(f"{issue} detected: {match.group()}")

        # Python-specific validation
        if language == "python":
            syntax_valid, syntax_warnings = cls._validate_python_syntax(code)
            if not syntax_valid:
                warnings.extend(syntax_warnings)

        return len(warnings) == 0, warnings

    @classmethod
    def _validate_python_syntax(cls, code: str) -> Tuple[bool, List[str]]:
        """
        Validate Python syntax using AST parsing.

        Args:
            code: Python code to validate

        Returns:
            Tuple of (is_valid, warnings)
        """
        warnings = []

        try:
            tree = ast.parse(code)

            # Check for dangerous AST nodes
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        if alias.name in ["os", "subprocess", "sys"]:
                            warnings.append(
                                f"Import of potentially dangerous module: {alias.name}"
                            )

                elif isinstance(node, ast.Call):
                    if isinstance(node.func, ast.Name):
                        if node.func.id in ["eval", "exec", "compile", "__import__"]:
                            warnings.append(f"Use of dangerous function: {node.func.id}")

        except SyntaxError as e:
            warnings.append(f"Syntax error: {e.msg} at line {e.lineno}")
            return False, warnings

        return True, warnings

    @classmethod
    def validate_diff(cls, diff: str) -> Tuple[bool, List[str]]:
        """
        Validate that a diff is properly formatted.

        Args:
            diff: Unified diff string

        Returns:
            Tuple of (is_valid, warnings)
        """
        warnings = []

        # Check for unified diff markers
        if not re.search(r"^@@.*@@", diff, re.MULTILINE):
            warnings.append("Diff missing @@ markers - may not be valid unified diff format")

        # Check for file headers
        if not re.search(r"^---.*\n\+\+\+", diff, re.MULTILINE):
            warnings.append("Diff missing file headers (--- and +++)")

        # Validate diff lines start with +, -, or space
        for line in diff.split("\n"):
            if line and not line.startswith(("@@", "---", "+++", "+", "-", " ", "\\")):
                warnings.append(f"Invalid diff line format: {line[:50]}")
                break

        return len(warnings) == 0, warnings


class RateLimiter:
    """Simple rate limiter for API calls."""

    def __init__(self, max_requests: int = 100, window_hours: int = 1):
        """
        Initialize rate limiter.

        Args:
            max_requests: Maximum requests allowed in the time window
            window_hours: Time window in hours
        """
        self.max_requests = max_requests
        self.window_hours = window_hours
        self.requests: List[float] = []

    def check_limit(self) -> Tuple[bool, int]:
        """
        Check if rate limit is exceeded.

        Returns:
            Tuple of (is_allowed, remaining_requests)
        """
        import time

        current_time = time.time()
        window_start = current_time - (self.window_hours * 3600)

        # Remove old requests outside the window
        self.requests = [req for req in self.requests if req > window_start]

        remaining = self.max_requests - len(self.requests)

        if remaining <= 0:
            return False, 0

        # Add current request
        self.requests.append(current_time)
        return True, remaining - 1

    def reset(self) -> None:
        """Reset the rate limiter."""
        self.requests.clear()


def validate_file_size(filepath: str, max_size_kb: int = 1024) -> bool:
    """
    Validate that a file is not too large.

    Args:
        filepath: Path to file
        max_size_kb: Maximum file size in KB

    Returns:
        True if file size is acceptable

    Raises:
        GuardrailViolation: If file is too large
    """
    import os

    if not os.path.exists(filepath):
        return True  # File doesn't exist yet, will be created

    size_kb = os.path.getsize(filepath) / 1024

    if size_kb > max_size_kb:
        raise GuardrailViolation(
            f"File {filepath} is too large ({size_kb:.1f}KB > {max_size_kb}KB)"
        )

    return True


def scan_for_secrets(text: str) -> List[str]:
    """
    Scan text for potential secrets or API keys.

    Args:
        text: Text to scan

    Returns:
        List of warnings about potential secrets
    """
    warnings = []

    # Common secret patterns
    patterns = [
        (r"sk-[a-zA-Z0-9]{32,}", "OpenAI API key"),
        (r"sk-ant-[a-zA-Z0-9-]{32,}", "Anthropic API key"),
        (r"ghp_[a-zA-Z0-9]{36}", "GitHub Personal Access Token"),
        (r"xoxb-[0-9]{10,13}-[0-9]{10,13}-[a-zA-Z0-9]{24}", "Slack Bot Token"),
        (r"AKIA[0-9A-Z]{16}", "AWS Access Key"),
        (r"AIza[0-9A-Za-z\\-_]{35}", "Google API Key"),
    ]

    for pattern, secret_type in patterns:
        if re.search(pattern, text):
            warnings.append(f"Potential {secret_type} detected in output")

    return warnings
