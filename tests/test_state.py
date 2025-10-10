"""
Basic regression tests for the StateManager to ensure WAL mode and retry setup.
"""

import os
import sqlite3
import tempfile
import threading
import time

from codeagent.models import CodeChange, ExecutionResult, Intent, IntentType
from codeagent.state import StateManager


def _mock_intent() -> Intent:
    return Intent(
        intent=IntentType.MODIFY,
        target_files=["foo.py"],
        description="Test",
        requires_execution=False,
    )


def test_wal_mode_enabled():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = os.path.join(tmpdir, "state.db")
        manager = StateManager(db_path=db_path)
        try:
            pragma = manager.conn.execute("PRAGMA journal_mode").fetchone()[0]
            assert pragma.lower() == "wal"
        finally:
            manager.close()


def test_transaction_retries_on_lock():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = os.path.join(tmpdir, "state.db")
        manager = StateManager(db_path=db_path)
        blocker = sqlite3.connect(db_path, timeout=1, check_same_thread=False)
        blocker.execute("PRAGMA journal_mode=WAL")
        blocker.execute("BEGIN IMMEDIATE;")

        def release_lock():
            time.sleep(0.1)
            blocker.commit()

        thread = threading.Thread(target=release_lock)
        thread.start()

        try:
            manager.add_trusted_file("locked.py")
            assert "locked.py" in manager.get_trusted_files()
        finally:
            thread.join()
            blocker.close()
            manager.close()


def test_save_and_load_conversation():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = os.path.join(tmpdir, "state.db")
        manager = StateManager(db_path=db_path)
        try:
            conversation_id = manager.save_conversation(
                prompt="Hello",
                intent=_mock_intent(),
                response="World",
                model="test-model",
                changes=[
                    CodeChange(filepath="foo.py", diff="+1", description="test")
                ],
                execution=ExecutionResult(
                    output="ok",
                    exit_code=0,
                    duration_ms=10,
                    sandbox_id="demo",
                ),
                session_id="session-1",
            )

            fetched = manager.get_conversation(conversation_id)
            assert fetched is not None
            assert fetched.prompt == "Hello"
            assert fetched.execution is not None
            assert fetched.execution.output == "ok"

        finally:
            manager.close()
