"""Explicit personal notes. Conversation transcripts never enter this store."""

import sqlite3
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Memory:
    id: int
    topic: str
    value: str


class MemoryStore:
    """One local profile per database. Numbered entries keep stable IDs."""

    def __init__(self, path: Path):
        self.path = path

    def _connect(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(self.path, timeout=2)
        try:
            db.execute("PRAGMA secure_delete = ON")
            db.execute("""
                CREATE TABLE IF NOT EXISTS memories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    topic TEXT NOT NULL UNIQUE,
                    value TEXT NOT NULL CHECK(length(trim(value)) BETWEEN 1 AND 300)
                )
            """)
        except Exception:
            db.close()
            raise
        return db

    def entries(self) -> tuple[Memory, ...]:
        if not self.path.exists():
            return ()
        with closing(self._connect()) as db:
            rows = db.execute("SELECT id, topic, value FROM memories ORDER BY id")
            return tuple(Memory(*row) for row in rows)

    def save(self, topic: str, value: str) -> None:
        with closing(self._connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            updated = db.execute("UPDATE memories SET value = ? WHERE topic = ?", (value, topic))
            if not updated.rowcount:
                db.execute("INSERT INTO memories (topic, value) VALUES (?, ?)", (topic, value))

    def change(self, entry: Memory, value: str | None) -> bool:
        """Reject a stale selection if another client changed the record."""
        with closing(self._connect()) as db, db:
            if value is None:
                result = db.execute(
                    "DELETE FROM memories WHERE id = ? AND value = ?", (entry.id, entry.value)
                )
            else:
                result = db.execute(
                    "UPDATE memories SET value = ? WHERE id = ? AND value = ?",
                    (value, entry.id, entry.value),
                )
            return result.rowcount == 1
