"""
SQLite-based state management for conversation history and persistence.
"""

import json
import os
import sqlite3
import threading
import time
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Callable, Generator, Iterable, List, Optional, Sequence, Tuple, TypeVar

from codeagent.models import CodeChange, Conversation, ExecutionResult, Intent

T = TypeVar("T")

DEFAULT_BUSY_TIMEOUT_MS = 5000
MAX_RETRY_ATTEMPTS = 5
RETRY_BACKOFF_FACTOR = 0.2


class StateManager:
    """Manages persistent state using SQLite with WAL journaling for resilience."""

    def __init__(self, db_path: Optional[str] = None):
        """
        Initialize state manager.

        Args:
            db_path: Path to SQLite database (default: ~/.codeagent/state.db)
        """
        if db_path is None:
            env_db = os.getenv("CODEAGENT_STATE_DB")
            if env_db:
                db_path = env_db
            else:
                config_dir = Path.home() / ".codeagent"
                config_dir.mkdir(exist_ok=True)
                db_path = str(config_dir / "state.db")

        self.db_path = db_path
        db_parent = Path(db_path).parent
        db_parent.mkdir(parents=True, exist_ok=True)

        # Use check_same_thread=False to allow usage across threads when guarded.
        self.conn = sqlite3.connect(
            db_path,
            timeout=DEFAULT_BUSY_TIMEOUT_MS / 1000,
            check_same_thread=False,
            isolation_level=None,  # We'll manage transactions manually
        )
        self.conn.row_factory = sqlite3.Row

        self._lock = threading.RLock()

        self._configure_connection(self.conn)
        self._init_database()

    @staticmethod
    def _configure_connection(conn: sqlite3.Connection) -> None:
        """Apply SQLite pragmas for WAL mode and durability."""
        cursor = conn.cursor()
        cursor.execute("PRAGMA journal_mode=WAL;")
        cursor.execute("PRAGMA synchronous=NORMAL;")
        cursor.execute(f"PRAGMA busy_timeout={DEFAULT_BUSY_TIMEOUT_MS};")
        cursor.execute("PRAGMA foreign_keys=ON;")
        cursor.close()

    @contextmanager
    def _transaction(self) -> Generator[sqlite3.Cursor, None, None]:
        """
        Context manager providing a cursor within a retrying write transaction.

        This wraps operations in BEGIN IMMEDIATE to avoid writer starvation and retries
        on transient locking errors. Any exception rolls back the transaction.
        """
        attempt = 0
        while True:
            with self._lock:
                cursor = self.conn.cursor()
                try:
                    cursor.execute("BEGIN IMMEDIATE;")
                    yield cursor
                    self.conn.commit()
                    break
                except sqlite3.OperationalError as exc:
                    self.conn.rollback()
                    cursor.close()
                    if "locked" in str(exc).lower() and attempt < MAX_RETRY_ATTEMPTS:
                        attempt += 1
                        time.sleep(RETRY_BACKOFF_FACTOR * attempt)
                        continue
                    raise
                except Exception:
                    self.conn.rollback()
                    cursor.close()
                    raise
                finally:
                    cursor.close()

    def _execute_read(
        self, query: str, params: Sequence[object] = (), many: bool = True
    ) -> Iterable[sqlite3.Row]:
        """Execute a read-only query with automatic cursor management."""
        cursor = self.conn.cursor()
        try:
            cursor.execute(query, params)
            rows = cursor.fetchall() if many else cursor.fetchone()
            if many:
                return rows
            return [] if rows is None else [rows]
        finally:
            cursor.close()

    def _init_database(self) -> None:
        """Initialize database schema."""
        with self._transaction() as cursor:
            cursor.executescript(
                """
                CREATE TABLE IF NOT EXISTS conversations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp DATETIME NOT NULL,
                    prompt TEXT NOT NULL,
                    intent JSON NOT NULL,
                    response TEXT,
                    model TEXT NOT NULL,
                    session_id TEXT
                );

                CREATE TABLE IF NOT EXISTS file_changes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    conversation_id INTEGER NOT NULL,
                    filepath TEXT NOT NULL,
                    diff TEXT NOT NULL,
                    commit_hash TEXT,
                    timestamp DATETIME,
                    description TEXT,
                    FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS executions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    conversation_id INTEGER NOT NULL,
                    code TEXT,
                    output TEXT NOT NULL,
                    exit_code INTEGER NOT NULL,
                    duration_ms INTEGER NOT NULL,
                    error TEXT,
                    sandbox_id TEXT,
                    FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS trusted_files (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    filepath TEXT UNIQUE NOT NULL,
                    added_at DATETIME NOT NULL
                );

                CREATE TABLE IF NOT EXISTS sessions (
                    id TEXT PRIMARY KEY,
                    created_at DATETIME NOT NULL,
                    last_active DATETIME NOT NULL,
                    metadata JSON
                );

                CREATE INDEX IF NOT EXISTS idx_conversations_timestamp 
                    ON conversations(timestamp DESC);

                CREATE INDEX IF NOT EXISTS idx_file_changes_conversation 
                    ON file_changes(conversation_id);

                CREATE INDEX IF NOT EXISTS idx_executions_conversation 
                    ON executions(conversation_id);
                """
            )

    def save_conversation(
        self,
        prompt: str,
        intent: Intent,
        response: str,
        model: str,
        changes: List[CodeChange],
        execution: Optional[ExecutionResult] = None,
        session_id: Optional[str] = None,
    ) -> int:
        """Save a conversation and related records atomically."""
        with self._transaction() as cursor:
            cursor.execute(
                """
                INSERT INTO conversations (timestamp, prompt, intent, response, model, session_id)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    datetime.now(),
                    prompt,
                    intent.model_dump_json(),
                    response,
                    model,
                    session_id,
                ),
            )
            conversation_id = cursor.lastrowid

            for change in changes:
                cursor.execute(
                    """
                    INSERT INTO file_changes 
                    (conversation_id, filepath, diff, commit_hash, timestamp, description)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        conversation_id,
                        change.filepath,
                        change.diff,
                        change.commit_hash,
                        change.timestamp or datetime.now(),
                        change.description,
                    ),
                )

            if execution:
                cursor.execute(
                    """
                    INSERT INTO executions 
                    (conversation_id, output, exit_code, duration_ms, error, sandbox_id)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        conversation_id,
                        execution.output,
                        execution.exit_code,
                        execution.duration_ms,
                        execution.error,
                        execution.sandbox_id,
                    ),
                )

        return conversation_id

    def get_conversation(self, conversation_id: int) -> Optional[Conversation]:
        """Retrieve a conversation by ID with associated changes and execution."""
        rows = self._execute_read(
            "SELECT * FROM conversations WHERE id = ?", (conversation_id,), many=False
        )
        row = rows[0] if rows else None
        if not row:
            return None

        changes_rows = self._execute_read(
            "SELECT * FROM file_changes WHERE conversation_id = ?", (conversation_id,)
        )
        changes = [
            CodeChange(
                filepath=change_row["filepath"],
                diff=change_row["diff"],
                commit_hash=change_row["commit_hash"],
                timestamp=datetime.fromisoformat(change_row["timestamp"])
                if change_row["timestamp"]
                else None,
                description=change_row["description"],
            )
            for change_row in changes_rows
        ]

        exec_rows = self._execute_read(
            "SELECT * FROM executions WHERE conversation_id = ?",
            (conversation_id,),
            many=False,
        )
        execution = None
        if exec_rows:
            exec_row = exec_rows[0]
            execution = ExecutionResult(
                output=exec_row["output"],
                exit_code=exec_row["exit_code"],
                duration_ms=exec_row["duration_ms"],
                error=exec_row["error"],
                sandbox_id=exec_row["sandbox_id"],
            )

        return Conversation(
            id=row["id"],
            timestamp=datetime.fromisoformat(row["timestamp"]),
            prompt=row["prompt"],
            intent=Intent.model_validate_json(row["intent"]),
            response=row["response"],
            model=row["model"],
            changes=changes,
            execution=execution,
        )

    def get_recent_conversations(self, limit: int = 10) -> List[dict]:
        """Return recent conversations for quick summaries."""
        rows = self._execute_read(
            """
            SELECT id, timestamp, prompt, intent, model
            FROM conversations
            ORDER BY timestamp DESC
            LIMIT ?
            """,
            (limit,),
        )

        conversations = []
        for row in rows:
            intent = Intent.model_validate_json(row["intent"])
            conversations.append(
                {
                    "id": row["id"],
                    "timestamp": datetime.fromisoformat(row["timestamp"]),
                    "prompt": row["prompt"][:100] + "..."
                    if len(row["prompt"]) > 100
                    else row["prompt"],
                    "intent": intent.intent,
                    "model": row["model"],
                }
            )
        return conversations

    def search_conversations(self, query: str, limit: int = 10) -> List[dict]:
        """Search conversations by prompt text."""
        rows = self._execute_read(
            """
            SELECT id, timestamp, prompt, intent, model
            FROM conversations
            WHERE prompt LIKE ?
            ORDER BY timestamp DESC
            LIMIT ?
            """,
            (f"%{query}%", limit),
        )

        results = []
        for row in rows:
            intent = Intent.model_validate_json(row["intent"])
            results.append(
                {
                    "id": row["id"],
                    "timestamp": datetime.fromisoformat(row["timestamp"]),
                    "prompt": row["prompt"],
                    "intent": intent.intent,
                    "model": row["model"],
                }
            )
        return results

    def add_trusted_file(self, filepath: str) -> None:
        """Add a file to the trusted list."""
        with self._transaction() as cursor:
            cursor.execute(
                """
                INSERT OR IGNORE INTO trusted_files (filepath, added_at)
                VALUES (?, ?)
                """,
                (filepath, datetime.now()),
            )

    def remove_trusted_file(self, filepath: str) -> None:
        """Remove a file from the trusted list."""
        with self._transaction() as cursor:
            cursor.execute(
                "DELETE FROM trusted_files WHERE filepath = ?", (filepath,),
            )

    def get_trusted_files(self) -> List[str]:
        """Return the list of trusted files."""
        rows = self._execute_read(
            "SELECT filepath FROM trusted_files ORDER BY filepath"
        )
        return [row["filepath"] for row in rows]

    def is_file_trusted(self, filepath: str) -> bool:
        """Check whether a file is trusted."""
        rows = self._execute_read(
            "SELECT 1 FROM trusted_files WHERE filepath = ? LIMIT 1",
            (filepath,),
            many=False,
        )
        return bool(rows)

    def create_session(self, session_id: str, metadata: Optional[dict] = None) -> None:
        """Create or replace a session record."""
        with self._transaction() as cursor:
            cursor.execute(
                """
                INSERT OR REPLACE INTO sessions (id, created_at, last_active, metadata)
                VALUES (?, ?, ?, ?)
                """,
                (
                    session_id,
                    datetime.now(),
                    datetime.now(),
                    json.dumps(metadata) if metadata else None,
                ),
            )

    def update_session_activity(self, session_id: str) -> None:
        """Update the last active timestamp for a session."""
        with self._transaction() as cursor:
            cursor.execute(
                "UPDATE sessions SET last_active = ? WHERE id = ?",
                (datetime.now(), session_id),
            )

    def get_session_conversations(self, session_id: str) -> List[dict]:
        """Return all conversations for a session."""
        rows = self._execute_read(
            """
            SELECT id, timestamp, prompt, intent, model
            FROM conversations
            WHERE session_id = ?
            ORDER BY timestamp ASC
            """,
            (session_id,),
        )

        conversations = []
        for row in rows:
            intent = Intent.model_validate_json(row["intent"])
            conversations.append(
                {
                    "id": row["id"],
                    "timestamp": datetime.fromisoformat(row["timestamp"]),
                    "prompt": row["prompt"],
                    "intent": intent.intent,
                    "model": row["model"],
                }
            )
        return conversations

    def get_session(self, session_id: str) -> Optional[dict]:
        """Retrieve a single session record."""
        rows = self._execute_read(
            """
            SELECT id, created_at, last_active, metadata
            FROM sessions
            WHERE id = ?
            """,
            (session_id,),
            many=False,
        )
        row = rows[0] if rows else None
        if not row:
            return None

        return {
            "id": row["id"],
            "created_at": datetime.fromisoformat(row["created_at"]),
            "last_active": datetime.fromisoformat(row["last_active"]),
            "metadata": json.loads(row["metadata"]) if row["metadata"] else {},
        }

    def get_all_sessions(self, limit: int = 50) -> List[dict]:
        """Return all sessions ordered by last activity."""
        rows = self._execute_read(
            """
            SELECT
                s.id,
                s.created_at,
                s.last_active,
                s.metadata,
                COUNT(c.id) as conversation_count
            FROM sessions s
            LEFT JOIN conversations c ON s.id = c.session_id
            GROUP BY s.id
            ORDER BY s.last_active DESC
            LIMIT ?
            """,
            (limit,),
        )

        sessions = []
        for row in rows:
            sessions.append(
                {
                    "id": row["id"],
                    "created_at": datetime.fromisoformat(row["created_at"]),
                    "last_active": datetime.fromisoformat(row["last_active"]),
                    "metadata": json.loads(row["metadata"]) if row["metadata"] else {},
                    "conversation_count": row["conversation_count"],
                }
            )
        return sessions

    def get_stats(self) -> dict:
        """Collect aggregation statistics for CLI reporting."""
        rows = self._execute_read(
            """
            SELECT
                (SELECT COUNT(*) FROM conversations) AS total_conversations,
                (SELECT COUNT(*) FROM file_changes) AS total_file_changes,
                (SELECT COUNT(*) FROM executions) AS total_executions,
                (SELECT COUNT(*) FROM trusted_files) AS trusted_files,
                (SELECT COUNT(*) FROM sessions) AS total_sessions
            """,
            many=False,
        )
        row = rows[0] if rows else None
        if not row:
            return {
                "total_conversations": 0,
                "total_file_changes": 0,
                "total_executions": 0,
                "trusted_files": 0,
                "total_sessions": 0,
            }

        return {
            "total_conversations": row["total_conversations"],
            "total_file_changes": row["total_file_changes"],
            "total_executions": row["total_executions"],
            "trusted_files": row["trusted_files"],
            "total_sessions": row["total_sessions"],
        }

    def close(self) -> None:
        """Close database connection."""
        with self._lock:
            self.conn.close()

    def __enter__(self) -> "StateManager":
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()
