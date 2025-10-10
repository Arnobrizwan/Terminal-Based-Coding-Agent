"""
E2B sandboxed execution environment using Firecracker microVMs.
"""

import logging
import os
import time
from typing import Any, Dict, List, Optional, Tuple

from e2b import Sandbox
from e2b.sandbox.commands.command_handle import CommandExitException

from codeagent.models import ExecutionResult


logger = logging.getLogger(__name__)


class SandboxManager:
    """Manages sandboxed code execution using E2B."""

    def __init__(
        self,
        timeout: int = 30,
        memory_mb: int = 512,
        cpu_count: float = 0.5,
        max_output_bytes: int = 131072,
    ):
        """
        Initialize sandbox manager.

        Args:
            timeout: Execution timeout in seconds
            memory_mb: Memory limit in MB
            cpu_count: CPU count (can be fractional)
            max_output_bytes: Maximum combined stdout/stderr size before truncation (bytes)

        Raises:
            ValueError: If E2B_API_KEY is not set
        """
        self.timeout = timeout
        self.memory_mb = memory_mb
        self.cpu_count = cpu_count
        self.max_output_bytes = max_output_bytes

        # Check for API key
        self.api_key = os.getenv("E2B_API_KEY")
        if not self.api_key:
            raise ValueError(
                "E2B_API_KEY environment variable not set. "
                "Get your API key from https://e2b.dev/docs"
            )

    def execute_code(
        self,
        code: str,
        language: str = "python",
        files: Optional[Dict[str, str]] = None,
    ) -> ExecutionResult:
        """
        Execute code in isolated sandbox.

        Args:
            code: Code to execute
            language: Programming language (currently supports 'python', 'bash')
            files: Optional dictionary of filepath -> content to upload

        Returns:
            ExecutionResult with output, exit code, and duration

        Raises:
            Exception: If sandbox creation or execution fails
        """
        start_time = time.time()
        sandbox = None
        warnings: List[str] = []

        try:
            # Create sandbox
            sandbox = Sandbox.create(api_key=self.api_key, timeout=self.timeout)

            # Upload files if provided
            if files:
                for filepath, content in files.items():
                    sandbox.files.write(filepath, content)

            # Execute code based on language
            if language == "python":
                result = self._execute_python(sandbox, code, warnings)
            elif language == "bash":
                result = self._execute_bash(sandbox, code, warnings)
            else:
                raise ValueError(f"Unsupported language: {language}")

            duration_ms = int((time.time() - start_time) * 1000)

            stdout, stderr, resource_usage = self._apply_post_execution_safeguards(
                sandbox, result["stdout"], result.get("stderr"), warnings
            )
            sandbox_id = self._sandbox_identifier(sandbox)

            return ExecutionResult(
                output=stdout,
                exit_code=result["exit_code"],
                duration_ms=duration_ms,
                error=stderr if stderr else None,
                sandbox_id=sandbox_id,
                warnings=warnings or None,
                resource_usage=resource_usage,
            )

        except Exception as e:
            duration_ms = int((time.time() - start_time) * 1000)
            sandbox_id = self._sandbox_identifier(sandbox)

            return ExecutionResult(
                output="",
                exit_code=1,
                duration_ms=duration_ms,
                error=str(e),
                sandbox_id=sandbox_id,
                warnings=warnings or None,
            )

        finally:
            # Always cleanup sandbox
            if sandbox:
                try:
                    sandbox.kill()
                except Exception:
                    pass  # Ignore cleanup errors

    def _execute_python(
        self, sandbox: Sandbox, code: str, warnings: List[str]
    ) -> Dict[str, Any]:
        """
        Execute Python code in sandbox.

        Args:
            sandbox: E2B sandbox instance
            code: Python code to execute

        Returns:
            Dictionary with stdout, stderr, exit_code
        """
        # Write code to file
        sandbox.files.write("/tmp/script.py", code)

        return self._run_command(sandbox, "python3 /tmp/script.py", warnings)

    def _execute_bash(
        self, sandbox: Sandbox, code: str, warnings: List[str]
    ) -> Dict[str, Any]:
        """
        Execute bash script in sandbox.

        Args:
            sandbox: E2B sandbox instance
            code: Bash script to execute

        Returns:
            Dictionary with stdout, stderr, exit_code
        """
        # Write script to file
        sandbox.files.write("/tmp/script.sh", code)

        # Make executable
        sandbox.commands.run("chmod +x /tmp/script.sh")

        return self._run_command(sandbox, "/tmp/script.sh", warnings)

    def execute_tests(
        self,
        test_command: str,
        files: Optional[Dict[str, str]] = None,
        working_dir: str = "/tmp",
    ) -> ExecutionResult:
        """
        Execute test suite in sandbox.

        Args:
            test_command: Command to run tests (e.g., "pytest", "npm test")
            files: Optional files to upload
            working_dir: Working directory for test execution

        Returns:
            ExecutionResult with test output
        """
        start_time = time.time()
        sandbox = None
        warnings: List[str] = []

        try:
            sandbox = Sandbox.create(api_key=self.api_key, timeout=self.timeout)

            # Upload files
            if files:
                for filepath, content in files.items():
                    full_path = f"{working_dir}/{filepath}"
                    sandbox.files.write(full_path, content)

            # Run test command
            result = self._run_command(
                sandbox, test_command, warnings, working_dir=working_dir
            )

            duration_ms = int((time.time() - start_time) * 1000)

            stdout, stderr, resource_usage = self._apply_post_execution_safeguards(
                sandbox, result["stdout"], result.get("stderr"), warnings
            )
            sandbox_id = self._sandbox_identifier(sandbox)

            duration_ms = int((time.time() - start_time) * 1000)

            return ExecutionResult(
                output=stdout,
                exit_code=result["exit_code"],
                duration_ms=duration_ms,
                error=stderr if stderr else None,
                sandbox_id=sandbox_id,
                warnings=warnings or None,
                resource_usage=resource_usage,
            )

        except Exception as e:
            duration_ms = int((time.time() - start_time) * 1000)
            sandbox_id = self._sandbox_identifier(sandbox)

            return ExecutionResult(
                output="",
                exit_code=1,
                duration_ms=duration_ms,
                error=str(e),
                sandbox_id=sandbox_id,
                warnings=warnings or None,
            )

        finally:
            if sandbox:
                try:
                    sandbox.kill()
                except Exception:
                    pass

    def validate_environment(self) -> bool:
        """
        Validate that E2B sandbox can be created.

        Returns:
            True if sandbox can be created successfully

        Raises:
            Exception: If validation fails with details
        """
        try:
            sandbox = Sandbox.create(api_key=self.api_key, timeout=10)

            # Run simple test
            result = sandbox.commands.run("echo 'test'")

            success = result.exit_code == 0

            sandbox.kill()

            return success

        except Exception as e:
            raise Exception(f"E2B sandbox validation failed: {str(e)}")

    def get_sandbox_info(self) -> Dict[str, any]:
        """
        Get information about sandbox configuration.

        Returns:
            Dictionary with sandbox settings
        """
        return {
            "timeout": self.timeout,
            "memory_mb": self.memory_mb,
            "cpu_count": self.cpu_count,
            "api_key_set": bool(self.api_key),
            "max_output_bytes": self.max_output_bytes,
        }

    @staticmethod
    def _sandbox_identifier(sandbox: Optional[Sandbox]) -> Optional[str]:
        """Safely extract sandbox identifier regardless of SDK version."""
        if sandbox is None:
            return None
        return getattr(sandbox, "sandbox_id", getattr(sandbox, "id", None))

    def _build_limited_command(self, command: str) -> str:
        """Construct command string with hard resource limits."""
        limit_kb = max(1, int(self.memory_mb) * 1024)
        cpu_time_limit = max(1, int(self.timeout))
        parts = [
            f"ulimit -v {limit_kb}",
            f"ulimit -t {cpu_time_limit}",
            "set -o pipefail",
            command,
        ]
        script = "; ".join(parts)
        return f"bash -lc '{self._escape_single_quotes(script)}'"

    @staticmethod
    def _escape_single_quotes(value: str) -> str:
        """Escape single quotes for embedding inside single-quoted shell strings."""
        return value.replace("'", "'\"'\"'")

    def _run_command(
        self,
        sandbox: Sandbox,
        command: str,
        warnings: List[str],
        working_dir: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Execute a command with enforced limits and capture output."""
        limited_command = self._build_limited_command(command)

        try:
            result = sandbox.commands.run(
                cmd=limited_command,
                timeout=self.timeout,
                cwd=working_dir,
            )
            return {
                "stdout": result.stdout,
                "stderr": result.stderr,
                "exit_code": result.exit_code,
            }
        except CommandExitException as exc:
            detail = exc.error or exc.stderr
            if detail:
                warnings.append(
                    f"Command exited with code {exc.exit_code}: {detail.strip()}"
                )
            else:
                warnings.append(f"Command exited with code {exc.exit_code}.")
            return {
                "stdout": exc.stdout,
                "stderr": exc.stderr or exc.error or "",
                "exit_code": exc.exit_code,
            }

    def _apply_post_execution_safeguards(
        self,
        sandbox: Sandbox,
        stdout: str,
        stderr: Optional[str],
        warnings: List[str],
    ) -> Tuple[str, Optional[str], Optional[Dict[str, float]]]:
        """Apply output truncation and resource accounting after execution."""
        remaining_bytes = max(int(self.max_output_bytes), 0)
        safe_stdout, consumed, stdout_warnings = self._truncate_output(
            stdout, "stdout", remaining_bytes
        )
        warnings.extend(stdout_warnings)
        remaining_bytes = max(0, remaining_bytes - consumed)

        safe_stderr = None
        if stderr is not None:
            safe_stderr, consumed, stderr_warnings = self._truncate_output(
                stderr, "stderr", remaining_bytes
            )
            warnings.extend(stderr_warnings)
            remaining_bytes = max(0, remaining_bytes - consumed)

        resource_usage, resource_warnings = self._collect_resource_usage(sandbox)
        warnings.extend(resource_warnings)

        if resource_usage:
            self._log_resource_usage(
                self._sandbox_identifier(sandbox), resource_usage
            )

        return safe_stdout, safe_stderr, resource_usage

    def _truncate_output(
        self, output: Optional[str], stream_name: str, available_bytes: int
    ) -> Tuple[str, int, List[str]]:
        """Truncate output ensuring combined limit across streams."""
        if not output:
            return "", 0, []

        if available_bytes <= 0:
            warning = (
                f"{stream_name} suppressed because combined output limit "
                f"of {self.max_output_bytes} bytes was exceeded."
            )
            logger.warning(warning)
            return "", 0, [warning]

        encoded = output.encode("utf-8", errors="replace")
        output_size = len(encoded)
        if output_size <= available_bytes:
            return output, output_size, []

        truncated_encoded = encoded[:available_bytes]
        truncated = truncated_encoded.decode("utf-8", errors="replace")
        warning = (
            f"{stream_name} exceeded remaining output budget of {available_bytes} bytes "
            f"(max {self.max_output_bytes}) and was truncated."
        )
        logger.warning(warning)
        return f"{truncated}\n...[output truncated]...", available_bytes, [warning]

    def _collect_resource_usage(
        self, sandbox: Sandbox
    ) -> Tuple[Optional[Dict[str, float]], List[str]]:
        """Fetch resource metrics and generate warnings for limit violations."""
        warnings: List[str] = []
        try:
            metrics = sandbox.get_metrics()
        except Exception as exc:
            msg = f"Failed to collect sandbox metrics: {exc}"
            logger.debug(msg)
            warnings.append(msg)
            return None, warnings

        if not metrics:
            return None, warnings

        peak_cpu_pct = max(m.cpu_used_pct for m in metrics)
        peak_mem_mb = max(m.mem_used for m in metrics) / (1024 * 1024)
        peak_disk_mb = max(m.disk_used for m in metrics) / (1024 * 1024)

        resource_usage = {
            "peak_cpu_pct": round(peak_cpu_pct, 2),
            "peak_memory_mb": round(peak_mem_mb, 2),
            "peak_disk_mb": round(peak_disk_mb, 2),
        }

        allowed_cpu_pct = max(self.cpu_count, 0) * 100
        if allowed_cpu_pct and peak_cpu_pct > allowed_cpu_pct:
            warnings.append(
                f"CPU usage peaked at {peak_cpu_pct:.2f}% exceeding configured limit of {allowed_cpu_pct:.2f}%."
            )

        if peak_mem_mb > self.memory_mb:
            warnings.append(
                f"Memory usage peaked at {peak_mem_mb:.2f} MB exceeding limit of {self.memory_mb} MB."
            )

        return resource_usage, warnings

    def _log_resource_usage(
        self, sandbox_id: Optional[str], resource_usage: Dict[str, float]
    ) -> None:
        """Log summarized resource consumption for auditing."""
        if sandbox_id:
            logger.info("Sandbox %s resource usage: %s", sandbox_id, resource_usage)
        else:
            logger.info("Sandbox resource usage: %s", resource_usage)


class MockSandboxManager(SandboxManager):
    """
    Mock sandbox manager for testing without E2B API key.
    """

    def __init__(
        self,
        timeout: int = 30,
        memory_mb: int = 512,
        cpu_count: float = 0.5,
        max_output_bytes: int = 131072,
    ):
        """Initialize mock sandbox (doesn't require API key)."""
        self.timeout = timeout
        self.memory_mb = memory_mb
        self.cpu_count = cpu_count
        self.max_output_bytes = max_output_bytes
        self.api_key = "mock-key"

    def execute_code(
        self,
        code: str,
        language: str = "python",
        files: Optional[Dict[str, str]] = None,
    ) -> ExecutionResult:
        """
        Mock code execution (doesn't actually run code).

        Returns a success result for testing purposes.
        """
        import time

        start_time = time.time()

        # Simulate execution delay
        time.sleep(0.1)

        duration_ms = int((time.time() - start_time) * 1000)

        return ExecutionResult(
            output="Mock execution successful\n",
            exit_code=0,
            duration_ms=duration_ms,
            error=None,
            sandbox_id="mock-sandbox-id",
            warnings=[],
            resource_usage={
                "peak_cpu_pct": 10.0,
                "peak_memory_mb": min(self.memory_mb, 64),
                "peak_disk_mb": 5.0,
            },
        )

    def execute_tests(
        self,
        test_command: str,
        files: Optional[Dict[str, str]] = None,
        working_dir: str = "/tmp",
    ) -> ExecutionResult:
        """Mock test execution."""
        import time

        start_time = time.time()
        time.sleep(0.1)

        duration_ms = int((time.time() - start_time) * 1000)

        return ExecutionResult(
            output="All tests passed (mock)\n",
            exit_code=0,
            duration_ms=duration_ms,
            error=None,
            sandbox_id="mock-sandbox-id",
            warnings=[],
            resource_usage={
                "peak_cpu_pct": 12.0,
                "peak_memory_mb": min(self.memory_mb, 80),
                "peak_disk_mb": 6.0,
            },
        )

    def validate_environment(self) -> bool:
        """Mock validation always succeeds."""
        return True
