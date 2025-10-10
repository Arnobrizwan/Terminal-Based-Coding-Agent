"""
Demo script showing CodeAgent capabilities.

This script demonstrates the main features of CodeAgent programmatically.
For normal usage, use the CLI: `agent "your prompt"`

Notes
-----
- Requirement mapping: each demo function highlights a high-level capability so
  maintainers can trace behaviour back to the documented product requirements.
- The demo uses the mock sandbox/LLM backends to avoid network calls. Execution
  timing, validation, and resource reporting therefore differ from the real E2B
  microVM and Puter integrations; treat this as an illustrative walkthrough, not
  an exhaustive integration test.
"""

import os
import tempfile

from codeagent.agent import CodeAgent
from codeagent.models import AgentConfig, ModelConfig, ModelProvider


def demo_basic_modification():
    """Demo: Basic code modification (Requirements: RQ-MOD-001, RQ-GIT-002)."""
    print("\n" + "=" * 60)
    print("DEMO 1: Basic Code Modification")
    print("=" * 60)

    with tempfile.TemporaryDirectory() as tmpdir:
        # Initialize git repo
        os.system(f"cd {tmpdir} && git init && git config user.name 'Demo' && git config user.email 'demo@test.com'")

        # Create sample file
        sample_file = os.path.join(tmpdir, "calculator.py")
        with open(sample_file, "w") as f:
            f.write("""def add(a, b):
    return a + b

def subtract(a, b):
    return a - b
""")

        # Create agent
        agent = CodeAgent(workspace_path=tmpdir, use_mock_sandbox=True)

        # Process request
        print("\nPrompt: 'Add error handling to calculator.py'")
        intent, changes, execution = agent.process_request(
            "Add error handling to calculator.py",
            auto_approve=True
        )

        print(f"\n✓ Intent: {intent.intent}")
        print(f"✓ Changes applied: {len(changes)} file(s)")


def demo_create_new_file():
    """Demo: Creating new file (Requirements: RQ-CREATE-003)."""
    print("\n" + "=" * 60)
    print("DEMO 2: Create New File")
    print("=" * 60)

    with tempfile.TemporaryDirectory() as tmpdir:
        os.system(f"cd {tmpdir} && git init && git config user.name 'Demo' && git config user.email 'demo@test.com'")

        agent = CodeAgent(workspace_path=tmpdir, use_mock_sandbox=True)

        print("\nPrompt: 'Create a utils.py file with a function to validate email addresses'")
        intent, changes, execution = agent.process_request(
            "Create a utils.py file with a function to validate email addresses",
            auto_approve=True
        )

        print(f"\n✓ Intent: {intent.intent}")
        print(f"✓ Changes applied: {len(changes)} file(s)")


def demo_undo_rollback():
    """Demo: Undo and rollback (Requirements: RQ-GIT-004).

    Shows history inspection and multi-step rollback using the mock git repo.
    """
    print("\n" + "=" * 60)
    print("DEMO 3: Undo and Rollback")
    print("=" * 60)

    with tempfile.TemporaryDirectory() as tmpdir:
        os.system(f"cd {tmpdir} && git init && git config user.name 'Demo' && git config user.email 'demo@test.com'")

        # Create sample file
        sample_file = os.path.join(tmpdir, "test.py")
        with open(sample_file, "w") as f:
            f.write("def test():\n    pass\n")

        agent = CodeAgent(workspace_path=tmpdir, use_mock_sandbox=True)

        # Make some changes
        print("\nMaking 3 changes...")
        for i in range(3):
            agent.process_request(
                f"Add comment 'Version {i}' to test.py",
                auto_approve=True
            )

        # Show history
        print("\n--- Commit History ---")
        agent.show_history(5)

        # Undo last 2 changes
        print("\nUndoing last 2 changes...")
        agent.undo_changes(2)

        print("\n--- Updated History ---")
        agent.show_history(5)


def demo_trusted_files():
    """Demo: Trusted files system (Requirements: RQ-TRUST-005)."""
    print("\n" + "=" * 60)
    print("DEMO 4: Trusted Files System")
    print("=" * 60)

    # Add trusted file
    print("\nAdding 'config.py' to trusted files...")
    agent = CodeAgent(use_mock_sandbox=True)
    agent.state_manager.add_trusted_file("config.py")

    # Check if trusted
    is_trusted = agent.state_manager.is_file_trusted("config.py")
    print(f"✓ config.py is trusted: {is_trusted}")

    # List trusted files
    trusted = agent.state_manager.get_trusted_files()
    print(f"✓ Total trusted files: {len(trusted)}")

    # Remove from trusted
    print("\nRemoving 'config.py' from trusted files...")
    agent.state_manager.remove_trusted_file("config.py")

    is_trusted = agent.state_manager.is_file_trusted("config.py")
    print(f"✓ config.py is trusted: {is_trusted}")


def demo_statistics():
    """Demo: View statistics (Requirements: RQ-STATE-006)."""
    print("\n" + "=" * 60)
    print("DEMO 5: Statistics")
    print("=" * 60)

    agent = CodeAgent(use_mock_sandbox=True)
    stats = agent.state_manager.get_stats()

    print("\nCodeAgent Statistics:")
    for key, value in stats.items():
        print(f"  {key}: {value}")


def main():
    """Run all demos."""
    print("\n" + "=" * 60)
    print("CodeAgent Demo Script")
    print("=" * 60)
    print("\nThis script demonstrates CodeAgent's core features.")
    print("Note: Using mock sandbox/LLM (no network access, limited accuracy)")

    try:
        demo_basic_modification()
        demo_create_new_file()
        demo_undo_rollback()
        demo_trusted_files()
        demo_statistics()

        print("\n" + "=" * 60)
        print("All demos completed successfully!")
        print("=" * 60)
        print("\nTo use CodeAgent with real LLM:")
        print("  1. Set OPENAI_API_KEY or ANTHROPIC_API_KEY")
        print("  2. Run: agent 'your prompt here'")
        print("\nSee README.md for more examples.")

    except Exception as e:
        print(f"\n❌ Error running demo: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
