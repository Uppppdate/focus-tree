from datetime import date, datetime, timezone
import sqlite3

from focus_tree.storage import DEFAULT_DAILY_GOAL_SECONDS, FocusStorage


def test_session_can_be_paused_and_completed(tmp_path) -> None:
    storage = FocusStorage(tmp_path / "focus.sqlite3")
    session_id = storage.create_session()

    storage.save_progress(session_id, 125, "paused")
    session = storage.get_open_session()
    assert session is not None
    assert session["duration_seconds"] == 125
    assert session["status"] == "paused"
    assert storage.completed_focus_seconds() == 0

    storage.complete_session(session_id, 150)
    assert storage.get_open_session() is None
    assert storage.completed_focus_seconds() == 150
    assert storage.daily_focus_seconds() == 150
    storage.close()


def test_interrupted_running_session_recovers_as_paused(tmp_path) -> None:
    database = tmp_path / "focus.sqlite3"
    first = FocusStorage(database)
    session_id = first.create_session()
    first.save_progress(session_id, 91, "active")
    first.close()

    # A new app instance performs recovery; the last checkpoint is retained,
    # but the closed-app interval is not counted.
    second = FocusStorage(database)
    session = second.get_open_session()
    assert session is not None
    assert session["duration_seconds"] == 91
    assert session["status"] == "paused"
    assert second.daily_focus_seconds() == 91
    second.close()


def test_only_one_unfinished_session_is_allowed(tmp_path) -> None:
    storage = FocusStorage(tmp_path / "focus.sqlite3")
    storage.create_session()

    try:
        storage.create_session()
    except Exception as exc:
        assert "UNIQUE" in str(exc).upper()
    else:
        raise AssertionError("A second unfinished session should not be allowed")
    finally:
        storage.close()


def test_daily_goal_is_persistent_and_bounded(tmp_path) -> None:
    database = tmp_path / "focus.sqlite3"
    storage = FocusStorage(database)
    assert storage.daily_goal_seconds() == DEFAULT_DAILY_GOAL_SECONDS

    storage.set_daily_goal_seconds(3 * 60 * 60)
    assert storage.daily_goal_seconds() == 3 * 60 * 60
    storage.close()

    reopened = FocusStorage(database)
    assert reopened.daily_goal_seconds() == 3 * 60 * 60
    reopened.set_daily_goal_seconds(37 * 60)
    assert reopened.daily_goal_seconds() == 37 * 60
    reopened.close()


def test_daily_totals_accumulate_only_new_seconds(tmp_path) -> None:
    storage = FocusStorage(tmp_path / "focus.sqlite3")
    session_id = storage.create_session()

    storage.save_progress(session_id, 120, "active")
    storage.save_progress(session_id, 135, "active")
    storage.save_progress(session_id, 150, "paused")

    assert storage.daily_focus_seconds(date.today()) == 150
    storage.close()


def test_phase_one_database_is_migrated_without_losing_session(tmp_path) -> None:
    database = tmp_path / "legacy.sqlite3"
    connection = sqlite3.connect(database)
    connection.execute(
        """
        CREATE TABLE focus_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            started_at TEXT NOT NULL,
            ended_at TEXT,
            duration_seconds INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL
        )
        """
    )
    connection.execute(
        """
        INSERT INTO focus_sessions (started_at, duration_seconds, status)
        VALUES (?, 75, 'active')
        """,
        (datetime.now(timezone.utc).isoformat(),),
    )
    connection.commit()
    connection.close()

    storage = FocusStorage(database)
    session = storage.get_open_session()
    assert session is not None
    assert session["duration_seconds"] == 75
    assert session["status"] == "paused"
    assert storage.daily_focus_seconds() == 75
    storage.close()
