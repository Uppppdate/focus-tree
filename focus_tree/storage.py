"""SQLite persistence for focus sessions, daily totals, and app settings."""

from __future__ import annotations

import sqlite3
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path


DEFAULT_DAILY_GOAL_SECONDS = 4 * 60 * 60


class FocusStorage:
    """Store resumable focus sessions and daily focus totals locally."""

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
        self._backfill_legacy_daily_totals()
        self.recover_interrupted_session()

    @staticmethod
    def _now() -> datetime:
        return datetime.now().astimezone()

    @classmethod
    def _now_iso(cls) -> str:
        return cls._now().isoformat(timespec="seconds")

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

            # Additive migration from phase 1. Existing sessions are preserved.
            columns = {
                row["name"]
                for row in self._connection.execute(
                    "PRAGMA table_info(focus_sessions)"
                ).fetchall()
            }
            if "last_checkpoint_at" not in columns:
                self._connection.execute(
                    "ALTER TABLE focus_sessions ADD COLUMN last_checkpoint_at TEXT"
                )

            self._connection.execute(
                """
                CREATE UNIQUE INDEX IF NOT EXISTS one_unfinished_session
                ON focus_sessions ((1))
                WHERE status IN ('active', 'paused')
                """
            )
            self._connection.execute(
                """
                CREATE TABLE IF NOT EXISTS daily_focus_totals (
                    focus_date TEXT PRIMARY KEY,
                    duration_seconds INTEGER NOT NULL DEFAULT 0
                        CHECK (duration_seconds >= 0)
                )
                """
            )
            self._connection.execute(
                """
                CREATE TABLE IF NOT EXISTS app_settings (
                    setting_key TEXT PRIMARY KEY,
                    setting_value TEXT NOT NULL
                )
                """
            )
            self._connection.execute("PRAGMA user_version = 2")

    def _get_setting(self, key: str, default: str | None = None) -> str | None:
        row = self._connection.execute(
            "SELECT setting_value FROM app_settings WHERE setting_key = ?",
            (key,),
        ).fetchone()
        return str(row["setting_value"]) if row is not None else default

    def get_setting(self, key: str, default: str | None = None) -> str | None:
        return self._get_setting(key, default)

    def set_setting(self, key: str, value: str) -> None:
        with self._connection:
            self._connection.execute(
                """
                INSERT INTO app_settings (setting_key, setting_value)
                VALUES (?, ?)
                ON CONFLICT(setting_key)
                DO UPDATE SET setting_value = excluded.setting_value
                """,
                (key, str(value)),
            )

    def daily_goal_seconds(self) -> int:
        raw_value = self._get_setting(
            "daily_goal_seconds", str(DEFAULT_DAILY_GOAL_SECONDS)
        )
        try:
            value = int(raw_value or DEFAULT_DAILY_GOAL_SECONDS)
        except ValueError:
            value = DEFAULT_DAILY_GOAL_SECONDS
        return min(24 * 60 * 60, max(30 * 60, value))

    def set_daily_goal_seconds(self, seconds: int) -> None:
        value = min(24 * 60 * 60, max(30 * 60, int(seconds)))
        self.set_setting("daily_goal_seconds", str(value))

    def _backfill_legacy_daily_totals(self) -> None:
        """Give phase-1 sessions a best-effort daily date without losing time."""
        if self._get_setting("daily_totals_backfill_v1") == "done":
            return

        rows = self._connection.execute(
            """
            SELECT started_at, duration_seconds
            FROM focus_sessions
            WHERE duration_seconds > 0
            """
        ).fetchall()

        totals: dict[str, int] = {}
        for row in rows:
            try:
                started = datetime.fromisoformat(row["started_at"])
                if started.tzinfo is None:
                    started = started.replace(tzinfo=timezone.utc)
                local_day = started.astimezone().date().isoformat()
            except (TypeError, ValueError):
                local_day = self._now().date().isoformat()
            totals[local_day] = totals.get(local_day, 0) + int(
                row["duration_seconds"]
            )

        with self._connection:
            for focus_date, seconds in totals.items():
                self._connection.execute(
                    """
                    INSERT INTO daily_focus_totals (focus_date, duration_seconds)
                    VALUES (?, ?)
                    ON CONFLICT(focus_date)
                    DO UPDATE SET duration_seconds =
                        daily_focus_totals.duration_seconds + excluded.duration_seconds
                    """,
                    (focus_date, seconds),
                )
            self._connection.execute(
                """
                INSERT INTO app_settings (setting_key, setting_value)
                VALUES ('daily_totals_backfill_v1', 'done')
                ON CONFLICT(setting_key)
                DO UPDATE SET setting_value = 'done'
                """
            )

    def recover_interrupted_session(self) -> None:
        """Resume interrupted sessions as paused; never count app downtime."""
        with self._connection:
            self._connection.execute(
                """
                UPDATE focus_sessions
                SET status = 'paused', last_checkpoint_at = NULL
                WHERE status = 'active'
                """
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
        now = self._now_iso()
        with self._connection:
            cursor = self._connection.execute(
                """
                INSERT INTO focus_sessions (
                    started_at, duration_seconds, status, last_checkpoint_at
                )
                VALUES (?, 0, 'active', ?)
                """,
                (now, now),
            )
        return int(cursor.lastrowid)

    def _add_daily_seconds(self, focus_date: date, seconds: int) -> None:
        if seconds <= 0:
            return
        self._connection.execute(
            """
            INSERT INTO daily_focus_totals (focus_date, duration_seconds)
            VALUES (?, ?)
            ON CONFLICT(focus_date)
            DO UPDATE SET duration_seconds =
                daily_focus_totals.duration_seconds + excluded.duration_seconds
            """,
            (focus_date.isoformat(), int(seconds)),
        )

    def _allocate_daily_delta(
        self, seconds: int, last_checkpoint_at: str | None, now: datetime
    ) -> None:
        """Attribute newly focused seconds to the local date(s) they span."""
        if seconds <= 0:
            return

        if not last_checkpoint_at:
            self._add_daily_seconds(now.date(), seconds)
            return

        try:
            start = datetime.fromisoformat(last_checkpoint_at).astimezone()
            end = now.astimezone()
        except (TypeError, ValueError):
            self._add_daily_seconds(now.date(), seconds)
            return

        wall_seconds = (end.timestamp() - start.timestamp())
        if wall_seconds <= 0 or start.date() == end.date():
            self._add_daily_seconds(end.date(), seconds)
            return

        remaining = seconds
        total_wall_seconds = max(1.0, wall_seconds)
        cursor = start
        while cursor.date() < end.date() and remaining > 0:
            next_date = cursor.date() + timedelta(days=1)
            midnight = datetime.combine(next_date, time.min).astimezone()
            segment_wall_seconds = max(
                0.0, midnight.timestamp() - cursor.timestamp()
            )
            share = min(
                remaining,
                round(seconds * segment_wall_seconds / total_wall_seconds),
            )
            self._add_daily_seconds(cursor.date(), share)
            remaining -= share
            cursor = midnight

        self._add_daily_seconds(end.date(), remaining)

    def save_progress(
        self, session_id: int, duration_seconds: int, status: str
    ) -> None:
        """Checkpoint an unfinished session and increment its daily total."""
        if status not in {"active", "paused"}:
            raise ValueError("An unfinished session must be active or paused")

        now = self._now()
        with self._connection:
            row = self._connection.execute(
                """
                SELECT duration_seconds, last_checkpoint_at
                FROM focus_sessions
                WHERE id = ? AND status IN ('active', 'paused')
                """,
                (session_id,),
            ).fetchone()
            if row is None:
                raise ValueError(f"Open focus session {session_id} was not found")

            previous = int(row["duration_seconds"])
            current = max(previous, max(0, int(duration_seconds)))
            self._allocate_daily_delta(
                current - previous, row["last_checkpoint_at"], now
            )
            cursor = self._connection.execute(
                """
                UPDATE focus_sessions
                SET duration_seconds = ?, status = ?, ended_at = NULL,
                    last_checkpoint_at = ?
                WHERE id = ?
                """,
                (
                    current,
                    status,
                    now.isoformat(timespec="seconds") if status == "active" else None,
                    session_id,
                ),
            )
            if cursor.rowcount != 1:
                raise ValueError(f"Open focus session {session_id} was not found")

    def complete_session(self, session_id: int, duration_seconds: int) -> None:
        """Complete a session and store any time since its last checkpoint."""
        now = self._now()
        with self._connection:
            row = self._connection.execute(
                """
                SELECT duration_seconds, last_checkpoint_at
                FROM focus_sessions
                WHERE id = ? AND status IN ('active', 'paused')
                """,
                (session_id,),
            ).fetchone()
            if row is None:
                raise ValueError(f"Open focus session {session_id} was not found")

            previous = int(row["duration_seconds"])
            current = max(previous, max(0, int(duration_seconds)))
            self._allocate_daily_delta(
                current - previous, row["last_checkpoint_at"], now
            )
            cursor = self._connection.execute(
                """
                UPDATE focus_sessions
                SET duration_seconds = ?, status = 'completed', ended_at = ?,
                    last_checkpoint_at = NULL
                WHERE id = ?
                """,
                (current, now.isoformat(timespec="seconds"), session_id),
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

    def daily_focus_seconds(self, focus_date: date | None = None) -> int:
        selected_date = focus_date or self._now().date()
        row = self._connection.execute(
            """
            SELECT duration_seconds
            FROM daily_focus_totals
            WHERE focus_date = ?
            """,
            (selected_date.isoformat(),),
        ).fetchone()
        return int(row["duration_seconds"]) if row is not None else 0

    def completed_focus_seconds(self) -> int:
        row = self._connection.execute(
            "SELECT COALESCE(SUM(duration_seconds), 0) AS total "
            "FROM focus_sessions WHERE status = 'completed'"
        ).fetchone()
        return int(row["total"])

    def all_recorded_focus_seconds(self) -> int:
        """Return completed time plus the last saved unfinished time."""
        row = self._connection.execute(
            "SELECT COALESCE(SUM(duration_seconds), 0) AS total "
            "FROM focus_sessions"
        ).fetchone()
        return int(row["total"])

    def close(self) -> None:
        self._connection.close()
