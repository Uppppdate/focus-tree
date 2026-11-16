"""SQLite persistence for focus sessions."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path


class FocusStorage:
    """Store completed and resumable focus sessions in a local SQLite file."""

    def __init__(self, database_path: str | Path) -> None:
        self.database_path = str(database_path)
        if self.database_path != ":memory:":
            Path(self.database_path).expanduser().parent.mkdir(
                parents=True, exist_ok=True
            )

        self._connection = sqlite3.connect(self.database_path)
        self._connection.row_factory = sqlite3.Row
        self._connection.execute("PRAGMA foreign_keys = ON")
        self._create_schema()
        self.recover_interrupted_session()

    @staticmethod
    def _now_iso() -> str:
        return datetime.now(timezone.utc).isoformat(timespec="seconds")

    def _create_schema(self) -> None:
        with self._connection:
            self._connection.execute(
                """
                CREATE TABLE IF NOT EXISTS focus_sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    started_at TEXT NOT NULL,
                    ended_at TEXT,
                    duration_seconds INTEGER NOT NULL DEFAULT 0
                        CHECK (duration_seconds >= 0),
                    status TEXT NOT NULL
                        CHECK (status IN ('active', 'paused', 'completed'))
                )
                """
            )
            # At most one unfinished session can exist, regardless of whether
            # it is currently running or paused.
            self._connection.execute(
                """
                CREATE UNIQUE INDEX IF NOT EXISTS one_unfinished_session
                ON focus_sessions ((1))
                WHERE status IN ('active', 'paused')
                """
            )
            self._connection.execute("PRAGMA user_version = 1")

    def recover_interrupted_session(self) -> None:
        """Convert a previously running session to paused on app startup.

        The last checkpointed duration is kept as-is. Time while the app was
        closed is deliberately not counted.
        """
        with self._connection:
            self._connection.execute(
                "UPDATE focus_sessions SET status = 'paused' "
                "WHERE status = 'active'"
            )

    def get_open_session(self) -> sqlite3.Row | None:
        return self._connection.execute(
            """
            SELECT id, started_at, duration_seconds, status
            FROM focus_sessions
            WHERE status IN ('active', 'paused')
            LIMIT 1
            """
        ).fetchone()

    def create_session(self) -> int:
        """Create a new unfinished session and return its database id."""
        with self._connection:
            cursor = self._connection.execute(
                """
                INSERT INTO focus_sessions (started_at, duration_seconds, status)
                VALUES (?, 0, 'active')
                """,
                (self._now_iso(),),
            )
        return int(cursor.lastrowid)

    def save_progress(
        self, session_id: int, duration_seconds: int, status: str
    ) -> None:
        """Checkpoint an unfinished session as active or paused."""
        if status not in {"active", "paused"}:
            raise ValueError("An unfinished session must be active or paused")

        with self._connection:
            cursor = self._connection.execute(
                """
                UPDATE focus_sessions
                SET duration_seconds = ?, status = ?, ended_at = NULL
                WHERE id = ? AND status IN ('active', 'paused')
                """,
                (max(0, int(duration_seconds)), status, session_id),
            )
            if cursor.rowcount != 1:
                raise ValueError(f"Open focus session {session_id} was not found")

    def complete_session(self, session_id: int, duration_seconds: int) -> None:
        """Mark an unfinished session as completed."""
        with self._connection:
            cursor = self._connection.execute(
                """
                UPDATE focus_sessions
                SET duration_seconds = ?, status = 'completed', ended_at = ?
                WHERE id = ? AND status IN ('active', 'paused')
                """,
                (max(0, int(duration_seconds)), self._now_iso(), session_id),
            )
            if cursor.rowcount != 1:
                raise ValueError(f"Open focus session {session_id} was not found")

    def discard_empty_session(self, session_id: int) -> None:
        """Remove an empty unfinished session (for example, an immediate stop)."""
        with self._connection:
            self._connection.execute(
                """
                DELETE FROM focus_sessions
                WHERE id = ? AND status IN ('active', 'paused')
                    AND duration_seconds = 0
                """,
                (session_id,),
            )

    def completed_focus_seconds(self) -> int:
        row = self._connection.execute(
            "SELECT COALESCE(SUM(duration_seconds), 0) AS total "
            "FROM focus_sessions WHERE status = 'completed'"
        ).fetchone()
        return int(row["total"])

    def all_recorded_focus_seconds(self) -> int:
        """Return all completed time plus the last saved unfinished time."""
        row = self._connection.execute(
            "SELECT COALESCE(SUM(duration_seconds), 0) AS total "
            "FROM focus_sessions"
        ).fetchone()
        return int(row["total"])

    def close(self) -> None:
        self._connection.close()
