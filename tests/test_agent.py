"""
Tests for core agent functionality.
"""

import os
import sqlite3
import tempfile

import pytest
from git.exc import GitCommandError

from codeagent.agent import CodeAgent
from codeagent.models import (
    AgentConfig,
    CodeChange,
    ExecutionResult,
    Intent,
    IntentType,
    ModelConfig,
    ModelProvider,
)


class TestCodeAgent:
    """Test CodeAgent core functionality."""

    @pytest.fixture
    def temp_workspace(self):
        """Create temporary workspace for testing."""
        with tempfile.TemporaryDirectory() as tmpdir:
            # Initialize git repo
            os.system(f"cd {tmpdir} && git init")
            os.system(f"cd {tmpdir} && git config user.name 'Test'")
            os.system(f"cd {tmpdir} && git config user.email 'test@test.com'")

            # Create a sample file
            test_file = os.path.join(tmpdir, "test.py")
            with open(test_file, "w") as f:
                f.write("def hello():\n    print('Hello')\n")

            yield tmpdir

    @pytest.fixture
    def agent(self, temp_workspace):
        """Create agent instance for testing."""
        # Use mock sandbox to avoid needing E2B API key
        os.environ.setdefault("PUTER_API_TOKEN", "test-token")
        os.environ["CODEAGENT_STATE_DB"] = os.path.join(temp_workspace, "state.db")
        return CodeAgent(workspace_path=temp_workspace, use_mock_sandbox=True)

    def test_agent_initialization(self, agent):
        """Test agent initializes correctly."""
        assert agent is not None
        assert agent.llm_client is not None
        assert agent.diff_manager is not None
        assert agent.git_manager is not None
        assert agent.state_manager is not None

    def test_get_repository_context(self, agent, temp_workspace):
        """Test repository context generation."""
        context = agent._get_repository_context()

        assert context is not None
        assert "test.py" in context or "Repository files" in context

    def test_read_target_files(self, agent, temp_workspace):
        """Test reading target files."""
        file_contents = agent._read_target_files(["test.py"])

        assert "test.py" in file_contents
        assert "hello" in file_contents["test.py"]

    def test_read_nonexistent_file(self, agent):
        """Test reading nonexistent file."""
        file_contents = agent._read_target_files(["nonexistent.py"])

        # Should return empty dict or not include the file
        assert "nonexistent.py" not in file_contents or file_contents["nonexistent.py"] == ""

    def test_undo_changes(self, agent, temp_workspace):
        """Test undo functionality."""
        # Create a commit
        test_file = os.path.join(temp_workspace, "test.py")

        # Initial baseline commit so HEAD~1 exists
        agent.git_manager.commit_changes(["test.py"], "Initial commit")

        with open(test_file, "w") as f:
            f.write("def hello():\n    print('Modified')\n")

        agent.git_manager.commit_changes(["test.py"], "Test commit")

        # Undo
        commit_hashes = agent.undo_changes(1)

        assert len(commit_hashes) == 1

    def test_show_history(self, agent, temp_workspace):
        """Test showing commit history."""
        # Create some commits
        test_file = os.path.join(temp_workspace, "test.py")

        for i in range(3):
            with open(test_file, "w") as f:
                f.write(f"def hello():\n    print('Version {i}')\n")
            agent.git_manager.commit_changes(["test.py"], f"Commit {i}")

        # Show history (should not raise exception)
        agent.show_history(5)

    def test_show_conversations(self, agent):
        """Test showing conversation history."""
        # Should not raise exception even with no conversations
        agent.show_conversations(10)

    def test_process_request_database_failure(self, agent, monkeypatch):
        """Simulate database failure during conversation persist."""

        class StubLLM:
            def generate_intent(self, prompt, context=None):
                return Intent(
                    intent=IntentType.MODIFY,
                    target_files=["test.py"],
                    description="Update greeting",
                    requires_execution=False,
                    reasoning="Stub",
                )

            def generate_diff(self, intent, file_contents, context=None):
                return """--- a/test.py
+++ b/test.py
@@ -1,2 +1,3 @@
 def hello():
-    print('Hello')
+    print('Hello, test!')
+    return True
"""

        monkeypatch.setattr(agent, "llm_client", StubLLM())
        monkeypatch.setattr(
            agent.state_manager,
            "save_conversation",
            lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("db failure")),
        )

        with pytest.raises(RuntimeError):
            agent.process_request("Update greeting", auto_approve=True)

    def test_undo_changes_git_failure(self, agent, monkeypatch):
        """Ensure git failures propagate during undo."""

        def fail(*args, **kwargs):
            raise GitCommandError("reset", 128, "fatal", "fatal")

        monkeypatch.setattr(agent.git_manager, "undo_last_commit", fail)

        with pytest.raises(GitCommandError):
            agent.undo_changes(1)

    def test_execute_code_sandbox_failure(self, agent, temp_workspace, monkeypatch):
        """Sandbox errors should bubble up for the caller to handle."""
        test_file = os.path.join(temp_workspace, "run.py")
        with open(test_file, "w") as f:
            f.write("print('hello')\n")

        def boom(*args, **kwargs):
            raise RuntimeError("sandbox failure")

        monkeypatch.setattr(agent.sandbox_manager, "execute_code", boom)

        with pytest.raises(RuntimeError):
            agent._execute_code(["run.py"])


class TestAgentConfig:
    """Test agent configuration."""

    def test_default_config_openai(self, monkeypatch):
        """Test default config with OpenAI key."""
        monkeypatch.setenv("OPENAI_API_KEY", "sk-test")

        config = AgentConfig(
            model=ModelConfig(
                provider=ModelProvider.OPENAI,
                model_name="gpt-4-turbo-preview"
            )
        )

        assert config.model.provider == ModelProvider.OPENAI
        assert config.auto_commit is True
        assert config.safety.enable_sandbox is True

    def test_default_config_anthropic(self, monkeypatch):
        """Test default config with Anthropic key."""
        monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test")

        config = AgentConfig(
            model=ModelConfig(
                provider=ModelProvider.ANTHROPIC,
                model_name="claude-3-sonnet-20240229"
            )
        )

        assert config.model.provider == ModelProvider.ANTHROPIC

    def test_custom_config(self):
        """Test custom configuration."""
        config = AgentConfig(
            model=ModelConfig(
                provider=ModelProvider.OPENAI,
                model_name="gpt-4",
                temperature=0.5
            ),
            auto_commit=False,
            max_context_tokens=10000
        )

        assert config.model.temperature == 0.5
        assert config.auto_commit is False
        assert config.max_context_tokens == 10000
