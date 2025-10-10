"""
E2B sandboxed execution environment using Firecracker microVMs.
"""

import os
import time
from typing import Dict, Optional

from e2b import Sandbox

from codeagent.models import ExecutionResult


class SandboxManager:
    """Manages sandboxed code execution using E2B."""

    def __init__(
        self,
        timeout: int = 30,
        memory_mb: int = 512,
        cpu_count: float = 0.5,
    ):
        """
        Initialize sandbox manager.

        Args:
            timeout: Execution timeout in seconds
            memory_mb: Memory limit in MB
            cpu_count: CPU count (can be fractional)

        Raises:
            ValueError: If E2B_API_KEY is not set
        """
        self.timeout = timeout
        self.memory_mb = memory_mb
        self.cpu_count = cpu_count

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

        try:
            # Create sandbox
            sandbox = Sandbox(api_key=self.api_key, timeout=self.timeout)

            # Upload files if provided
            if files:
                for filepath, content in files.items():
                    sandbox.filesystem.write(filepath, content)

            # Execute code based on language
            if language == "python":
                result = self._execute_python(sandbox, code)
            elif language == "bash":
                result = self._execute_bash(sandbox, code)
            else:
                raise ValueError(f"Unsupported language: {language}")

            duration_ms = int((time.time() - start_time) * 1000)

            return ExecutionResult(
                output=result["stdout"],
                exit_code=result["exit_code"],
                duration_ms=duration_ms,
                error=result.get("stderr"),
                sandbox_id=sandbox.id if sandbox else None,
            )

        except Exception as e:
            duration_ms = int((time.time() - start_time) * 1000)

            return ExecutionResult(
                output="",
                exit_code=1,
                duration_ms=duration_ms,
                error=str(e),
                sandbox_id=sandbox.id if sandbox else None,
            )

        finally:
            # Always cleanup sandbox
            if sandbox:
                try:
                    sandbox.kill()
                except Exception:
                    pass  # Ignore cleanup errors

    def _execute_python(self, sandbox: Sandbox, code: str) -> Dict[str, any]:
        """
        Execute Python code in sandbox.

        Args:
            sandbox: E2B sandbox instance
            code: Python code to execute

        Returns:
            Dictionary with stdout, stderr, exit_code
        """
        # Write code to file
        sandbox.filesystem.write("/tmp/script.py", code)

        # Execute with python
        process = sandbox.process.start("python3 /tmp/script.py")

        # Wait for completion
        process.wait()

        return {
            "stdout": process.output.stdout,
            "stderr": process.output.stderr,
            "exit_code": process.output.exit_code,
        }

    def _execute_bash(self, sandbox: Sandbox, code: str) -> Dict[str, any]:
        """
        Execute bash script in sandbox.

        Args:
            sandbox: E2B sandbox instance
            code: Bash script to execute

        Returns:
            Dictionary with stdout, stderr, exit_code
        """
        # Write script to file
        sandbox.filesystem.write("/tmp/script.sh", code)

        # Make executable
        sandbox.process.start("chmod +x /tmp/script.sh").wait()

        # Execute
        process = sandbox.process.start("/tmp/script.sh")
        process.wait()

        return {
            "stdout": process.output.stdout,
            "stderr": process.output.stderr,
            "exit_code": process.output.exit_code,
        }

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

        try:
            sandbox = Sandbox(api_key=self.api_key, timeout=self.timeout)

            # Upload files
            if files:
                for filepath, content in files.items():
                    full_path = f"{working_dir}/{filepath}"
                    sandbox.filesystem.write(full_path, content)

            # Run test command
            process = sandbox.process.start(f"cd {working_dir} && {test_command}")
            process.wait()

            duration_ms = int((time.time() - start_time) * 1000)

            return ExecutionResult(
                output=process.output.stdout,
                exit_code=process.output.exit_code,
                duration_ms=duration_ms,
                error=process.output.stderr if process.output.stderr else None,
                sandbox_id=sandbox.id,
            )

        except Exception as e:
            duration_ms = int((time.time() - start_time) * 1000)

            return ExecutionResult(
                output="",
                exit_code=1,
                duration_ms=duration_ms,
                error=str(e),
                sandbox_id=sandbox.id if sandbox else None,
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
            sandbox = Sandbox(api_key=self.api_key, timeout=10)

            # Run simple test
            process = sandbox.process.start("echo 'test'")
            process.wait()

            success = process.output.exit_code == 0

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
        }


class MockSandboxManager(SandboxManager):
    """
    Mock sandbox manager for testing without E2B API key.
    """

    def __init__(self, timeout: int = 30, memory_mb: int = 512, cpu_count: float = 0.5):
        """Initialize mock sandbox (doesn't require API key)."""
        self.timeout = timeout
        self.memory_mb = memory_mb
        self.cpu_count = cpu_count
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
        )

    def validate_environment(self) -> bool:
        """Mock validation always succeeds."""
        return True
