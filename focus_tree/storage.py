"""SQLite persistence for Focus Tree sessions and focus statistics."""

from __future__ import annotations

import sqlite3
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from statistics import pstdev

from focus_tree.cultures import TREE_CULTURES


DEFAULT_DAILY_GOAL_SECONDS = 4 * 60 * 60
DEFAULT_WEEKLY_GOAL_SECONDS = 20 * 60 * 60
MIN_GOAL_SECONDS = 60
MAX_DAILY_GOAL_SECONDS = 24 * 60 * 60
MAX_WEEKLY_GOAL_SECONDS = 7 * 24 * 60 * 60
TREE_MATURE_SECONDS = 8 * 60 * 60
TREE_YOUNG_SECONDS = 2 * 60 * 60
TREE_FRUIT_LIFE_SECONDS = 40 * 60 * 60
GOLDEN_WEEKLY_POINTS = 1


class FocusStorage:
    """Store resumable sessions, per-day goals, weekly goals and statistics."""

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
        # Snapshot the active day's goal before a future day can change it.
        self.daily_goal_seconds()
        self.weekly_goal_seconds()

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
                CREATE TABLE IF NOT EXISTS daily_goals (
                    focus_date TEXT PRIMARY KEY,
                    goal_seconds INTEGER NOT NULL CHECK (goal_seconds > 0)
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
            self._connection.execute(
                """
                CREATE TABLE IF NOT EXISTS tree_state (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    growth_seconds INTEGER NOT NULL DEFAULT 0
                        CHECK (growth_seconds >= 0),
                    species TEXT NOT NULL DEFAULT 'oak',
                    species_locked INTEGER NOT NULL DEFAULT 0
                )
                """
            )
            self._connection.execute(
                """
                INSERT OR IGNORE INTO tree_state (id, growth_seconds)
                VALUES (1, 0)
                """
            )
            self._connection.execute(
                """
                CREATE TABLE IF NOT EXISTS tree_collection (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    collected_at TEXT NOT NULL,
                    growth_seconds INTEGER NOT NULL,
                    name TEXT NOT NULL DEFAULT '',
                    species TEXT NOT NULL DEFAULT 'oak',
                    focus_age_seconds INTEGER NOT NULL DEFAULT 0,
                    fruit_progress_seconds INTEGER NOT NULL DEFAULT 0,
                    lifetime_fruits INTEGER NOT NULL DEFAULT 0,
                    is_golden INTEGER NOT NULL DEFAULT 0,
                    golden_at TEXT
                )
                """
            )
            tree_state_columns = {
                row["name"]
                for row in self._connection.execute(
                    "PRAGMA table_info(tree_state)"
                ).fetchall()
            }
            if "species" not in tree_state_columns:
                self._connection.execute(
                    "ALTER TABLE tree_state "
                    "ADD COLUMN species TEXT NOT NULL DEFAULT 'oak'"
                )
            if "species_locked" not in tree_state_columns:
                self._connection.execute(
                    "ALTER TABLE tree_state "
                    "ADD COLUMN species_locked INTEGER NOT NULL DEFAULT 0"
                )
            collection_columns = {
                row["name"]
                for row in self._connection.execute(
                    "PRAGMA table_info(tree_collection)"
                ).fetchall()
            }
            if "name" not in collection_columns:
                self._connection.execute(
                    "ALTER TABLE tree_collection "
                    "ADD COLUMN name TEXT NOT NULL DEFAULT ''"
                )
            if "species" not in collection_columns:
                self._connection.execute(
                    "ALTER TABLE tree_collection "
                    "ADD COLUMN species TEXT NOT NULL DEFAULT 'oak'"
                )
            economy_columns = {
                row["name"]
                for row in self._connection.execute(
                    "PRAGMA table_info(tree_collection)"
                ).fetchall()
            }
            for column, declaration in (
                ("focus_age_seconds", "INTEGER NOT NULL DEFAULT 0"),
                ("fruit_progress_seconds", "INTEGER NOT NULL DEFAULT 0"),
                ("lifetime_fruits", "INTEGER NOT NULL DEFAULT 0"),
                ("is_golden", "INTEGER NOT NULL DEFAULT 0"),
                ("golden_at", "TEXT"),
            ):
                if column not in economy_columns:
                    self._connection.execute(
                        f"ALTER TABLE tree_collection ADD COLUMN {column} {declaration}"
                    )
            self._connection.execute(
                """
                CREATE TABLE IF NOT EXISTS weekly_goals (
                    week_start TEXT PRIMARY KEY,
                    goal_seconds INTEGER NOT NULL CHECK (goal_seconds > 0)
                )
                """
            )
            self._connection.execute(
                """
                CREATE TABLE IF NOT EXISTS tree_weekly_yields (
                    week_start TEXT NOT NULL,
                    tree_id INTEGER NOT NULL REFERENCES tree_collection(id)
                        ON DELETE CASCADE,
                    fruit_count INTEGER NOT NULL DEFAULT 0,
                    focus_seconds INTEGER NOT NULL DEFAULT 0,
                    rating_points INTEGER NOT NULL DEFAULT 0,
                    PRIMARY KEY (week_start, tree_id)
                )
                """
            )
            yield_columns = {
                row["name"]
                for row in self._connection.execute(
                    "PRAGMA table_info(tree_weekly_yields)"
                ).fetchall()
            }
            for column in ("focus_seconds", "rating_points"):
                if column not in yield_columns:
                    self._connection.execute(
                        f"ALTER TABLE tree_weekly_yields "
                        f"ADD COLUMN {column} INTEGER NOT NULL DEFAULT 0"
                    )
            # Preserve points already earned by older app versions.
            self._connection.execute(
                """
                UPDATE tree_weekly_yields
                SET rating_points = fruit_count
                WHERE rating_points = 0 AND fruit_count > 0
                """
            )
            with self._connection:
                self._connection.execute(
                    """
                    UPDATE tree_collection
                    SET name = 'Дерево №' || id
                    WHERE TRIM(COALESCE(name, '')) = ''
                    """
                )
                schema_version = int(
                    self._connection.execute("PRAGMA user_version").fetchone()[0]
                )
                if schema_version < 11:
                    legacy_trees = self._connection.execute(
                        "SELECT id, species, focus_age_seconds FROM tree_collection"
                    ).fetchall()
                    for tree in legacy_trees:
                        culture = TREE_CULTURES.get(
                            str(tree["species"] or "oak"), TREE_CULTURES["oak"]
                        )
                        # Keep already recorded fruit totals, while carrying the
                        # elapsed part of the next ripening interval forward.
                        progress = int(tree["focus_age_seconds"]) % culture.fruit_interval_seconds
                        self._connection.execute(
                            "UPDATE tree_collection SET fruit_progress_seconds = ? WHERE id = ?",
                            (progress, int(tree["id"])),
                        )
                    self._connection.execute("PRAGMA user_version = 11")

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

    def _current_daily_goal_default(self) -> int:
        raw_value = self._get_setting(
            "daily_goal_seconds", str(DEFAULT_DAILY_GOAL_SECONDS)
        )
        try:
            value = int(raw_value or DEFAULT_DAILY_GOAL_SECONDS)
        except ValueError:
            value = DEFAULT_DAILY_GOAL_SECONDS
        return min(MAX_DAILY_GOAL_SECONDS, max(MIN_GOAL_SECONDS, value))

    def daily_goal_seconds(self, focus_date: date | None = None) -> int:
        """Return the immutable goal recorded for the selected date.

        First access freezes today's value in daily_goals. A past date without
        a snapshot uses the original default rather than a newer preference.
        Future dates preview the most recently selected daily goal.
        """
        today = self._now().date()
        selected_date = focus_date or today
        row = self._connection.execute(
            "SELECT goal_seconds FROM daily_goals WHERE focus_date = ?",
            (selected_date.isoformat(),),
        ).fetchone()
        if row is not None:
            return int(row["goal_seconds"])

        if selected_date == today:
            value = self._current_daily_goal_default()
            with self._connection:
                self._connection.execute(
                    """
                    INSERT OR IGNORE INTO daily_goals (focus_date, goal_seconds)
                    VALUES (?, ?)
                    """,
                    (selected_date.isoformat(), value),
                )
            return value
        if selected_date > today:
            return self._current_daily_goal_default()
        return DEFAULT_DAILY_GOAL_SECONDS

    def set_daily_goal_seconds(
        self, seconds: int, focus_date: date | None = None
    ) -> None:
        """Save an independently stored whole-minute goal for one date."""
        value = min(MAX_DAILY_GOAL_SECONDS, max(MIN_GOAL_SECONDS, int(seconds)))
        today = self._now().date()
        selected_date = focus_date or today
        with self._connection:
            # Update the carry-forward preference only for today or a future day.
            if selected_date >= today:
                self._connection.execute(
                    """
                    INSERT INTO app_settings (setting_key, setting_value)
                    VALUES ('daily_goal_seconds', ?)
                    ON CONFLICT(setting_key)
                    DO UPDATE SET setting_value = excluded.setting_value
                    """,
                    (str(value),),
                )
            self._connection.execute(
                """
                INSERT INTO daily_goals (focus_date, goal_seconds)
                VALUES (?, ?)
                ON CONFLICT(focus_date)
                DO UPDATE SET goal_seconds = excluded.goal_seconds
                """,
                (selected_date.isoformat(), value),
            )

    def weekly_goal_seconds(self, week_start: date | None = None) -> int:
        selected_week = self.week_start(week_start)
        row = self._connection.execute(
            "SELECT goal_seconds FROM weekly_goals WHERE week_start = ?",
            (selected_week.isoformat(),),
        ).fetchone()
        if row is not None:
            return int(row["goal_seconds"])

        raw_value = self._get_setting(
            "weekly_goal_seconds", str(DEFAULT_WEEKLY_GOAL_SECONDS)
        )
        try:
            value = int(raw_value or DEFAULT_WEEKLY_GOAL_SECONDS)
        except ValueError:
            value = DEFAULT_WEEKLY_GOAL_SECONDS
        value = min(MAX_WEEKLY_GOAL_SECONDS, max(MIN_GOAL_SECONDS, value))
        with self._connection:
            self._connection.execute(
                """
                INSERT OR IGNORE INTO weekly_goals (week_start, goal_seconds)
                VALUES (?, ?)
                """,
                (selected_week.isoformat(), value),
            )
        return value

    def set_weekly_goal_seconds(
        self, seconds: int, week_start: date | None = None
    ) -> None:
        value = min(MAX_WEEKLY_GOAL_SECONDS, max(MIN_GOAL_SECONDS, int(seconds)))
        selected_week = self.week_start(week_start)
        with self._connection:
            self._connection.execute(
                """
                INSERT INTO weekly_goals (week_start, goal_seconds)
                VALUES (?, ?)
                ON CONFLICT(week_start)
                DO UPDATE SET goal_seconds = excluded.goal_seconds
                """,
                (selected_week.isoformat(), value),
            )
            if selected_week == self.week_start():
                self._connection.execute(
                    """
                    INSERT INTO app_settings (setting_key, setting_value)
                    VALUES ('weekly_goal_seconds', ?)
                    ON CONFLICT(setting_key)
                    DO UPDATE SET setting_value = excluded.setting_value
                    """,
                    (str(value),),
                )

    def _backfill_legacy_daily_totals(self) -> None:
        """Give older sessions a best-effort daily date without losing time."""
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
        """Recover unfinished sessions as paused, excluding app downtime."""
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
        self._add_tree_growth(seconds)
        if not last_checkpoint_at:
            self._add_daily_seconds(now.date(), seconds)
            self._add_tree_focus_rewards(now.date(), seconds)
            return
        try:
            start = datetime.fromisoformat(last_checkpoint_at).astimezone()
            end = now.astimezone()
        except (TypeError, ValueError):
            self._add_daily_seconds(now.date(), seconds)
            self._add_tree_focus_rewards(now.date(), seconds)
            return

        wall_seconds = end.timestamp() - start.timestamp()
        if wall_seconds <= 0 or start.date() == end.date():
            self._add_daily_seconds(end.date(), seconds)
            self._add_tree_focus_rewards(end.date(), seconds)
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
            self._add_tree_focus_rewards(cursor.date(), share)
            remaining -= share
            cursor = midnight
        self._add_daily_seconds(end.date(), remaining)
        self._add_tree_focus_rewards(end.date(), remaining)

    def save_progress(
        self, session_id: int, duration_seconds: int, status: str
    ) -> None:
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
        with self._connection:
            self._connection.execute(
                """
                DELETE FROM focus_sessions
                WHERE id = ? AND status IN ('active', 'paused')
                    AND duration_seconds = 0
                """,
                (session_id,),
            )

    def _add_tree_growth(self, seconds: int) -> None:
        if seconds <= 0:
            return
        self._connection.execute(
            """
            UPDATE tree_state
            SET growth_seconds = growth_seconds + ?
            WHERE id = 1
            """,
            (int(seconds),),
        )

    def _add_tree_focus_rewards(self, focus_date: date, seconds: int) -> None:
        """Advance each collected tree's own fruit clock using active focus."""
        if seconds <= 0:
            return
        rows = self._connection.execute(
            """
            SELECT id, species, focus_age_seconds, fruit_progress_seconds
            FROM tree_collection
            WHERE is_golden = 0
            ORDER BY id
            """
        ).fetchall()
        week_key = self.week_start(focus_date).isoformat()
        for row in rows:
            tree_id = int(row["id"])
            species = str(row["species"] or "oak")
            culture = TREE_CULTURES.get(species, TREE_CULTURES["oak"])
            age = int(row["focus_age_seconds"])
            progress = int(row["fruit_progress_seconds"])
            applied = min(seconds, max(0, TREE_FRUIT_LIFE_SECONDS - age))
            if applied <= 0:
                continue

            new_fruits, new_points, new_progress = culture.harvest_from_progress(
                progress, applied
            )
            lifetime_age = age + applied
            becomes_golden = lifetime_age >= TREE_FRUIT_LIFE_SECONDS

            weekly_row = self._connection.execute(
                """
                SELECT focus_seconds, fruit_count, rating_points
                FROM tree_weekly_yields
                WHERE week_start = ? AND tree_id = ?
                """,
                (week_key, tree_id),
            ).fetchone()
            previous_week_focus = (
                int(weekly_row["focus_seconds"]) if weekly_row is not None else 0
            )
            previous_fruits = (
                int(weekly_row["fruit_count"]) if weekly_row is not None else 0
            )
            previous_points = (
                int(weekly_row["rating_points"]) if weekly_row is not None else 0
            )

            self._connection.execute(
                """
                UPDATE tree_collection
                SET focus_age_seconds = ?,
                    fruit_progress_seconds = ?,
                    lifetime_fruits = lifetime_fruits + ?,
                    is_golden = ?,
                    golden_at = CASE WHEN ? THEN ? ELSE golden_at END
                WHERE id = ?
                """,
                (
                    lifetime_age,
                    new_progress,
                    new_fruits,
                    1 if becomes_golden else 0,
                    1 if becomes_golden else 0,
                    focus_date.isoformat() if becomes_golden else None,
                    tree_id,
                ),
            )
            self._connection.execute(
                """
                INSERT INTO tree_weekly_yields (
                    week_start, tree_id, fruit_count, focus_seconds, rating_points
                )
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(week_start, tree_id)
                DO UPDATE SET
                    fruit_count = excluded.fruit_count,
                    focus_seconds = excluded.focus_seconds,
                    rating_points = excluded.rating_points
                """,
                (
                    week_key,
                    tree_id,
                    previous_fruits + new_fruits,
                    previous_week_focus + applied,
                    previous_points + new_points,
                ),
            )

    def weekly_tree_rewards(self, week_start: date | None = None) -> dict[str, object]:
        """Return the selected week's species-specific fruit points and golden bonus."""
        start = self.week_start(week_start)
        rows = self._connection.execute(
            """
            SELECT c.species,
                   SUM(y.fruit_count) AS fruit_count,
                   SUM(y.rating_points) AS rating_points
            FROM tree_weekly_yields AS y
            JOIN tree_collection AS c ON c.id = y.tree_id
            WHERE y.week_start = ?
            GROUP BY c.species
            """,
            (start.isoformat(),),
        ).fetchall()
        fruit_counts = {
            str(row["species"]): int(row["fruit_count"] or 0)
            for row in rows
        }
        fruit_point_breakdown = {
            str(row["species"]): int(row["rating_points"] or 0)
            for row in rows
        }
        fruit_total = sum(fruit_counts.values())
        fruit_points = sum(fruit_point_breakdown.values())
        golden_row = self._connection.execute(
            """
            SELECT COUNT(*) AS golden_count
            FROM tree_collection
            WHERE is_golden = 1 AND golden_at < ?
            """,
            (start.isoformat(),),
        ).fetchone()
        golden_count = int(golden_row["golden_count"] or 0)
        golden_points = golden_count * GOLDEN_WEEKLY_POINTS
        return {
            "fruit_counts": fruit_counts,
            "fruit_total": fruit_total,
            "fruit_point_breakdown": fruit_point_breakdown,
            "fruit_points": fruit_points,
            "golden_count": golden_count,
            "golden_points": golden_points,
            "rating": fruit_points + golden_points,
        }

    def completed_week_report(
        self, week_start: date | None = None
    ) -> dict[str, int | float | None]:
        """Calculate weekday-focused metrics and a modest next-goal suggestion."""
        start = self.week_start(week_start)
        if start + timedelta(days=6) >= self._now().date():
            raise ValueError("The selected week is not complete yet")
        days = self.weekly_stats(start)
        weekday_values = [int(item["focus_seconds"]) for item in days[:5]]
        weekday_total = sum(weekday_values)
        weekday_average = weekday_total / 5
        weekday_deviation = sum(
            abs(value - weekday_average) for value in weekday_values
        ) / 5
        weekday_stddev = pstdev(weekday_values)
        weekend_bonus = sum(int(item["focus_seconds"]) for item in days[5:])
        target = self.weekly_goal_seconds(start)
        deviation = weekday_total - target
        previous_totals: list[int] = []
        for offset in range(1, 5):
            prior_week = self.weekly_stats(start - timedelta(days=7 * offset))
            previous_totals.append(
                sum(int(item["focus_seconds"]) for item in prior_week[:5])
            )
        available_history = [value for value in previous_totals if value > 0]
        suggested_goal: int | None = None
        if available_history:
            baseline_per_week = sum(available_history) / len(available_history)
            suggested_goal = int(round((baseline_per_week * 1.10) / 1800) * 1800)
            suggested_goal = max(60 * 60, suggested_goal)
            suggested_goal = min(MAX_WEEKLY_GOAL_SECONDS, suggested_goal)
        annual_seconds = weekday_total * 52
        return {
            "weekday_total": weekday_total,
            "weekday_average": round(weekday_average),
            "weekday_mean_deviation": round(weekday_deviation),
            "weekday_stddev": round(weekday_stddev),
            "weekday_target": target,
            "weekday_deviation": deviation,
            "weekday_target_percent": round(weekday_total * 100 / target) if target else 0,
            "weekend_bonus": weekend_bonus,
            "annual_seconds": annual_seconds,
            "annual_eight_hour_days": round(annual_seconds / (8 * 60 * 60), 1),
            "annual_forty_hour_weeks": round(annual_seconds / (40 * 60 * 60), 1),
            "suggested_weekly_goal": suggested_goal,
        }

    def tree_growth_seconds(self) -> int:
        row = self._connection.execute(
            "SELECT growth_seconds FROM tree_state WHERE id = 1"
        ).fetchone()
        return int(row["growth_seconds"]) if row is not None else 0

    def tree_stage(self) -> str:
        growth = self.tree_growth_seconds()
        if growth >= TREE_MATURE_SECONDS:
            return "mature"
        if growth >= TREE_YOUNG_SECONDS:
            return "young"
        return "sprout"

    def current_tree_species(self) -> str:
        row = self._connection.execute(
            "SELECT species FROM tree_state WHERE id = 1"
        ).fetchone()
        return str(row["species"]) if row is not None else "oak"

    def set_current_tree_species(self, species: str) -> None:
        allowed = {"oak", "pine", "spruce", "apple", "pear", "cherry"}
        selected = species if species in allowed else "oak"
        with self._connection:
            self._connection.execute(
                "UPDATE tree_state SET species = ?, species_locked = 0 WHERE id = 1",
                (selected,),
            )

    def current_tree_species_locked(self) -> bool:
        """The species picker stays available throughout the growing stage."""
        return False

    def unlock_current_tree_species(self) -> None:
        with self._connection:
            self._connection.execute(
                "UPDATE tree_state SET species_locked = 0 WHERE id = 1"
            )

    def unlock_species_if_tree_unstarted(self) -> None:
        """Compatibility helper: species selection is never locked."""
        self.unlock_current_tree_species()

    def lock_species_if_tree_started(self) -> None:
        """Compatibility helper retained for older callers; selection stays open."""
        self.unlock_current_tree_species()

    def collect_mature_tree(self, name: str = "Моё дерево") -> int | None:
        """Collect an adult tree under its chosen name and reset its progress."""
        clean_name = " ".join(str(name).split())[:40] or "Моё дерево"
        with self._connection:
            row = self._connection.execute(
                "SELECT growth_seconds FROM tree_state WHERE id = 1"
            ).fetchone()
            growth = int(row["growth_seconds"]) if row is not None else 0
            if growth < TREE_MATURE_SECONDS:
                return None
            cursor = self._connection.execute(
                """
                INSERT INTO tree_collection (collected_at, growth_seconds, name, species)
                VALUES (?, ?, ?, ?)
                """,
                (
                    self._now_iso(),
                    TREE_MATURE_SECONDS,
                    clean_name,
                    self.current_tree_species(),
                ),
            )
            # Any extra time after maturity carries into the next tree.
            self._connection.execute(
                """
                UPDATE tree_state
                SET growth_seconds = ?, species_locked = 0
                WHERE id = 1
                """,
                (max(0, growth - TREE_MATURE_SECONDS),),
            )
            return int(cursor.lastrowid)

    def tree_collection(self) -> list[dict[str, object]]:
        rows = self._connection.execute(
            """
            SELECT id, collected_at, growth_seconds, name, species,
                   focus_age_seconds, fruit_progress_seconds, lifetime_fruits,
                   is_golden, golden_at,
                   COALESCE((
                       SELECT fruit_count FROM tree_weekly_yields
                       WHERE tree_id = tree_collection.id AND week_start = ?
                   ), 0) AS weekly_fruits,
                   COALESCE((
                       SELECT focus_seconds FROM tree_weekly_yields
                       WHERE tree_id = tree_collection.id AND week_start = ?
                   ), 0) AS weekly_focus_seconds,
                   COALESCE((
                       SELECT rating_points FROM tree_weekly_yields
                       WHERE tree_id = tree_collection.id AND week_start = ?
                   ), 0) AS weekly_rating_points
            FROM tree_collection
            ORDER BY id DESC
            """,
            (
                self.week_start().isoformat(),
                self.week_start().isoformat(),
                self.week_start().isoformat(),
            ),
        ).fetchall()
        return [dict(row) for row in rows]

    def rename_collected_tree(self, tree_id: int, name: str) -> bool:
        clean_name = " ".join(str(name).split())
        if not clean_name or len(clean_name) > 40:
            return False
        with self._connection:
            cursor = self._connection.execute(
                "UPDATE tree_collection SET name = ? WHERE id = ?",
                (clean_name, int(tree_id)),
            )
            return cursor.rowcount > 0

    def daily_focus_seconds(self, focus_date: date | None = None) -> int:
        selected_date = focus_date or self._now().date()
        row = self._connection.execute(
            """
            SELECT duration_seconds FROM daily_focus_totals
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
        row = self._connection.execute(
            "SELECT COALESCE(SUM(duration_seconds), 0) AS total "
            "FROM focus_sessions"
        ).fetchone()
        return int(row["total"])

    @staticmethod
    def week_start(selected_date: date | None = None) -> date:
        value = selected_date or date.today()
        return value - timedelta(days=value.weekday())

    def weekly_stats(self, week_start: date | None = None) -> list[dict[str, object]]:
        """Return goal and recorded focus for each day, Monday through Sunday."""
        start = self.week_start(week_start)
        days: list[dict[str, object]] = []
        for offset in range(7):
            selected = start + timedelta(days=offset)
            days.append(
                {
                    "date": selected,
                    "focus_seconds": self.daily_focus_seconds(selected),
                    "goal_seconds": self.daily_goal_seconds(selected),
                }
            )
        return days

    def current_streak(self, reference_date: date | None = None) -> int:
        """Count consecutive calendar days with any recorded focus."""
        cursor = reference_date or self._now().date()
        if self.daily_focus_seconds(cursor) == 0:
            cursor -= timedelta(days=1)
        streak = 0
        while self.daily_focus_seconds(cursor) > 0:
            streak += 1
            cursor -= timedelta(days=1)
        return streak

    def weekday_stability(
        self,
        week_start: date | None = None,
        reference_date: date | None = None,
    ) -> int | None:
        """Return consistency (0–100) across elapsed weekdays in the chosen week.

        The score is one minus the coefficient of variation. Weekdays with no
        recorded focus count as zero; future weekdays are not included.
        """
        start = self.week_start(week_start)
        today = reference_date or self._now().date()
        last_day = min(start + timedelta(days=6), today)
        values: list[float] = []
        for offset in range(5):
            selected = start + timedelta(days=offset)
            if selected > last_day:
                break
            values.append(float(self.daily_focus_seconds(selected)))
        if len(values) < 2:
            return None
        average = sum(values) / len(values)
        if average <= 0:
            return 0
        coefficient = pstdev(values) / average
        return max(0, min(100, round((1.0 - coefficient) * 100)))

    def clear_all_focus_time(self) -> None:
        """Clear all recorded focus history and collected trees, retaining goal preferences."""
        with self._connection:
            self._connection.execute("DELETE FROM focus_sessions")
            self._connection.execute("DELETE FROM tree_weekly_yields")
            self._connection.execute("DELETE FROM weekly_goals")
            self._connection.execute("DELETE FROM daily_focus_totals")
            self._connection.execute("DELETE FROM daily_goals")
            self._connection.execute("DELETE FROM tree_collection")
            self._connection.execute(
                "UPDATE tree_state SET growth_seconds = 0, species = 'oak', "
                "species_locked = 0 WHERE id = 1"
            )

    def close(self) -> None:
        self._connection.close()
