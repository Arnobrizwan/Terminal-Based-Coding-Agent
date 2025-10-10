"""
SQLite-based state management for conversation history and persistence.
"""

import json
import os
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from codeagent.models import CodeChange, Conversation, ExecutionResult, Intent


class StateManager:
    """Manages persistent state using SQLite."""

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
        self.conn = sqlite3.connect(db_path)
        self.conn.row_factory = sqlite3.Row  # Enable column access by name

        self._init_database()

    def _init_database(self) -> None:
        """Initialize database schema."""
        cursor = self.conn.cursor()

        # Conversations table
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS conversations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp DATETIME NOT NULL,
                prompt TEXT NOT NULL,
                intent JSON NOT NULL,
                response TEXT,
                model TEXT NOT NULL,
                session_id TEXT
            )
        """
        )

        # File changes table
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS file_changes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id INTEGER NOT NULL,
                filepath TEXT NOT NULL,
                diff TEXT NOT NULL,
                commit_hash TEXT,
                timestamp DATETIME,
                description TEXT,
                FOREIGN KEY (conversation_id) REFERENCES conversations(id)
            )
        """
        )

        # Executions table
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS executions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id INTEGER NOT NULL,
                code TEXT,
                output TEXT NOT NULL,
                exit_code INTEGER NOT NULL,
                duration_ms INTEGER NOT NULL,
                error TEXT,
                sandbox_id TEXT,
                FOREIGN KEY (conversation_id) REFERENCES conversations(id)
            )
        """
        )

        # Trusted files table
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS trusted_files (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                filepath TEXT UNIQUE NOT NULL,
                added_at DATETIME NOT NULL
            )
        """
        )

        # Sessions table
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                id TEXT PRIMARY KEY,
                created_at DATETIME NOT NULL,
                last_active DATETIME NOT NULL,
                metadata JSON
            )
        """
        )

        # Create indexes for performance
        cursor.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_conversations_timestamp 
            ON conversations(timestamp DESC)
        """
        )

        cursor.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_file_changes_conversation 
            ON file_changes(conversation_id)
        """
        )

        cursor.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_executions_conversation 
            ON executions(conversation_id)
        """
        )

        self.conn.commit()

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
        """
        Save conversation to database.

        Args:
            prompt: User's prompt
            intent: Parsed intent
            response: Agent's response
            model: Model used
            changes: List of code changes
            execution: Optional execution result
            session_id: Optional session ID

        Returns:
            Conversation ID
        """
        cursor = self.conn.cursor()

        # Insert conversation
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

        # Insert file changes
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

        # Insert execution result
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

        self.conn.commit()
        return conversation_id

    def get_conversation(self, conversation_id: int) -> Optional[Conversation]:
        """
        Get conversation by ID.

        Args:
            conversation_id: Conversation ID

        Returns:
            Conversation object or None if not found
        """
        cursor = self.conn.cursor()

        # Get conversation
        cursor.execute(
            """
            SELECT * FROM conversations WHERE id = ?
        """,
            (conversation_id,),
        )

        row = cursor.fetchone()
        if not row:
            return None

        # Get file changes
        cursor.execute(
            """
            SELECT * FROM file_changes WHERE conversation_id = ?
        """,
            (conversation_id,),
        )

        changes = []
        for change_row in cursor.fetchall():
            changes.append(
                CodeChange(
                    filepath=change_row["filepath"],
                    diff=change_row["diff"],
                    commit_hash=change_row["commit_hash"],
                    timestamp=datetime.fromisoformat(change_row["timestamp"])
                    if change_row["timestamp"]
                    else None,
                    description=change_row["description"],
                )
            )

        # Get execution
        cursor.execute(
            """
            SELECT * FROM executions WHERE conversation_id = ?
        """,
            (conversation_id,),
        )

        execution = None
        exec_row = cursor.fetchone()
        if exec_row:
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
        """
        Get recent conversations.

        Args:
            limit: Maximum number of conversations to return

        Returns:
            List of conversation dictionaries
        """
        cursor = self.conn.cursor()

        cursor.execute(
            """
            SELECT id, timestamp, prompt, intent, model
            FROM conversations
            ORDER BY timestamp DESC
            LIMIT ?
        """,
            (limit,),
        )

        conversations = []
        for row in cursor.fetchall():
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
        """
        Search conversations by prompt text.

        Args:
            query: Search query
            limit: Maximum results

        Returns:
            List of matching conversations
        """
        cursor = self.conn.cursor()

        cursor.execute(
            """
            SELECT id, timestamp, prompt, intent, model
            FROM conversations
            WHERE prompt LIKE ?
            ORDER BY timestamp DESC
            LIMIT ?
        """,
            (f"%{query}%", limit),
        )

        conversations = []
        for row in cursor.fetchall():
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

    def add_trusted_file(self, filepath: str) -> None:
        """
        Add file to trusted list.

        Args:
            filepath: Path to trust
        """
        cursor = self.conn.cursor()

        cursor.execute(
            """
            INSERT OR IGNORE INTO trusted_files (filepath, added_at)
            VALUES (?, ?)
        """,
            (filepath, datetime.now()),
        )

        self.conn.commit()

    def remove_trusted_file(self, filepath: str) -> None:
        """
        Remove file from trusted list.

        Args:
            filepath: Path to untrust
        """
        cursor = self.conn.cursor()

        cursor.execute(
            """
            DELETE FROM trusted_files WHERE filepath = ?
        """,
            (filepath,),
        )

        self.conn.commit()

    def get_trusted_files(self) -> List[str]:
        """
        Get list of trusted files.

        Returns:
            List of trusted file paths
        """
        cursor = self.conn.cursor()

        cursor.execute(
            """
            SELECT filepath FROM trusted_files ORDER BY filepath
        """
        )

        return [row["filepath"] for row in cursor.fetchall()]

    def is_file_trusted(self, filepath: str) -> bool:
        """
        Check if file is trusted.

        Args:
            filepath: Path to check

        Returns:
            True if file is trusted
        """
        cursor = self.conn.cursor()

        cursor.execute(
            """
            SELECT COUNT(*) as count FROM trusted_files WHERE filepath = ?
        """,
            (filepath,),
        )

        return cursor.fetchone()["count"] > 0

    def create_session(self, session_id: str, metadata: Optional[dict] = None) -> None:
        """
        Create new session.

        Args:
            session_id: Unique session ID
            metadata: Optional session metadata
        """
        cursor = self.conn.cursor()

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

        self.conn.commit()

    def update_session_activity(self, session_id: str) -> None:
        """
        Update session last active time.

        Args:
            session_id: Session ID
        """
        cursor = self.conn.cursor()

        cursor.execute(
            """
            UPDATE sessions SET last_active = ? WHERE id = ?
        """,
            (datetime.now(), session_id),
        )

        self.conn.commit()

    def get_session_conversations(self, session_id: str) -> List[dict]:
        """
        Get all conversations in a session.

        Args:
            session_id: Session ID

        Returns:
            List of conversations
        """
        cursor = self.conn.cursor()

        cursor.execute(
            """
            SELECT id, timestamp, prompt, intent, model
            FROM conversations
            WHERE session_id = ?
            ORDER BY timestamp ASC
        """,
            (session_id,),
        )

        conversations = []
        for row in cursor.fetchall():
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
        """
        Get session by ID.

        Args:
            session_id: Session ID

        Returns:
            Session dict or None if not found
        """
        cursor = self.conn.cursor()

        cursor.execute(
            """
            SELECT id, created_at, last_active, metadata
            FROM sessions
            WHERE id = ?
        """,
            (session_id,),
        )

        row = cursor.fetchone()
        if not row:
            return None

        return {
            "id": row["id"],
            "created_at": datetime.fromisoformat(row["created_at"]),
            "last_active": datetime.fromisoformat(row["last_active"]),
            "metadata": json.loads(row["metadata"]) if row["metadata"] else {},
        }

    def get_all_sessions(self, limit: int = 50) -> List[dict]:
        """
        Get all sessions ordered by last activity.

        Args:
            limit: Maximum number of sessions to return

        Returns:
            List of session dicts with conversation counts
        """
        cursor = self.conn.cursor()

        cursor.execute(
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
        for row in cursor.fetchall():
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
        """
        Get database statistics.

        Returns:
            Dictionary with stats
        """
        cursor = self.conn.cursor()

        stats = {}

        # Total conversations
        cursor.execute("SELECT COUNT(*) as count FROM conversations")
        stats["total_conversations"] = cursor.fetchone()["count"]

        # Total file changes
        cursor.execute("SELECT COUNT(*) as count FROM file_changes")
        stats["total_file_changes"] = cursor.fetchone()["count"]

        # Total executions
        cursor.execute("SELECT COUNT(*) as count FROM executions")
        stats["total_executions"] = cursor.fetchone()["count"]

        # Trusted files
        cursor.execute("SELECT COUNT(*) as count FROM trusted_files")
        stats["trusted_files"] = cursor.fetchone()["count"]

        # Sessions
        cursor.execute("SELECT COUNT(*) as count FROM sessions")
        stats["total_sessions"] = cursor.fetchone()["count"]

        return stats

    def close(self) -> None:
        """Close database connection."""
        self.conn.close()

    def __enter__(self):
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()
