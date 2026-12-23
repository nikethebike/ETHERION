import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from etherion_contracts import Message, MessageRole

from .models import Conversation


class ConversationStore:
    """SQLite-backed storage for conversations and their messages."""

    def __init__(self, database_path: str | Path) -> None:
        self.database_path = Path(database_path)

        if str(database_path).strip() == ":memory:":
            raise ValueError(
                "Use a file-backed database path; in-memory databases "
                "are not supported by this store."
            )

        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(
            self.database_path,
            timeout=10.0,
        )
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 10000")
        return connection

    def _initialize(self) -> None:
        with self._connect() as connection:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS conversations (
                    id TEXT PRIMARY KEY,
                    title TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS messages (
                    sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                    id TEXT NOT NULL UNIQUE,
                    conversation_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    metadata_json TEXT NOT NULL,
                    FOREIGN KEY (conversation_id)
                        REFERENCES conversations(id)
                        ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS
                    idx_messages_conversation_sequence
                ON messages(conversation_id, sequence);

                CREATE INDEX IF NOT EXISTS
                    idx_conversations_updated_at
                ON conversations(updated_at);
                """
            )

    def create_conversation(
        self,
        conversation_id: str,
        title: str | None = None,
    ) -> Conversation:
        if not isinstance(conversation_id, str) or not conversation_id.strip():
            raise ValueError("conversation_id must be a non-empty string")

        if title is not None and not isinstance(title, str):
            raise ValueError("title must be a string or None")

        now = datetime.now(timezone.utc).isoformat()

        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO conversations (id, title, created_at, updated_at)
                VALUES (?, ?, ?, ?)
                """,
                (conversation_id, title, now, now),
            )

        return self.get_conversation(conversation_id)

    def get_conversation(self, conversation_id: str) -> Conversation | None:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT
                    c.id,
                    c.title,
                    c.created_at,
                    c.updated_at,
                    COUNT(m.sequence) AS message_count
                FROM conversations AS c
                LEFT JOIN messages AS m
                    ON m.conversation_id = c.id
                WHERE c.id = ?
                GROUP BY c.id
                """,
                (conversation_id,),
            ).fetchone()

        if row is None:
            return None

        return self._conversation_from_row(row)

    def list_conversations(self, limit: int = 50) -> tuple[Conversation, ...]:
        if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
            raise ValueError("limit must be a positive integer")

        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT
                    c.id,
                    c.title,
                    c.created_at,
                    c.updated_at,
                    COUNT(m.sequence) AS message_count
                FROM conversations AS c
                LEFT JOIN messages AS m
                    ON m.conversation_id = c.id
                GROUP BY c.id
                ORDER BY c.updated_at DESC, c.id ASC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()

        return tuple(self._conversation_from_row(row) for row in rows)

    def add_message(self, message: Message) -> Message:
        if not isinstance(message, Message):
            raise ValueError("message must be a Message")

        metadata_json = json.dumps(
            message.metadata,
            ensure_ascii=False,
            separators=(",", ":"),
        )
        timestamp = message.created_at.isoformat()
        saved_at = datetime.now(timezone.utc).isoformat()

        with self._connect() as connection:
            connection.execute(
                """
                INSERT OR IGNORE INTO conversations (
                    id, title, created_at, updated_at
                )
                VALUES (?, NULL, ?, ?)
                """,
                (
                    message.conversation_id,
                    timestamp,
                    saved_at,
                ),
            )

            connection.execute(
                """
                INSERT INTO messages (
                    id,
                    conversation_id,
                    role,
                    content,
                    timestamp,
                    metadata_json
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    message.id,
                    message.conversation_id,
                    message.role.value,
                    message.content,
                    timestamp,
                    metadata_json,
                ),
            )

            connection.execute(
                """
                UPDATE conversations
                SET updated_at = ?
                WHERE id = ?
                """,
                (saved_at, message.conversation_id),
            )

        return message

    def get_messages(
        self,
        conversation_id: str,
        limit: int | None = None,
    ) -> tuple[Message, ...]:
        if not isinstance(conversation_id, str) or not conversation_id.strip():
            raise ValueError("conversation_id must be a non-empty string")

        if limit is not None:
            if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
                raise ValueError("limit must be a positive integer or None")

        with self._connect() as connection:
            if limit is None:
                rows = connection.execute(
                    """
                    SELECT *
                    FROM messages
                    WHERE conversation_id = ?
                    ORDER BY sequence ASC
                    """,
                    (conversation_id,),
                ).fetchall()
            else:
                rows = connection.execute(
                    """
                    SELECT *
                    FROM (
                        SELECT *
                        FROM messages
                        WHERE conversation_id = ?
                        ORDER BY sequence DESC
                        LIMIT ?
                    )
                    ORDER BY sequence ASC
                    """,
                    (conversation_id, limit),
                ).fetchall()

        return tuple(self._message_from_row(row) for row in rows)

    @staticmethod
    def _conversation_from_row(row: sqlite3.Row) -> Conversation:
        return Conversation(
            id=row["id"],
            title=row["title"],
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
            message_count=row["message_count"],
        )

    @staticmethod
    def _message_from_row(row: sqlite3.Row) -> Message:
        return Message(
            id=row["id"],
            conversation_id=row["conversation_id"],
            role=MessageRole(row["role"]),
            content=row["content"],
            created_at=datetime.fromisoformat(row["timestamp"]),
            metadata=json.loads(row["metadata_json"]),
        )
