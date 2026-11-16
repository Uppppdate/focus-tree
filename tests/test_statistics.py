from datetime import date, timedelta

from focus_tree.storage import FocusStorage


def add_day_total(storage: FocusStorage, day: date, seconds: int) -> None:
    with storage._connection:
        storage._add_daily_seconds(day, seconds)


def test_daily_goal_accepts_any_whole_minute_value_and_is_date_specific(tmp_path) -> None:
    storage = FocusStorage(tmp_path / "focus.sqlite3")
    monday = date(2026, 11, 16)
    storage.set_daily_goal_seconds(73 * 60, monday)
    storage.set_daily_goal_seconds(115 * 60, monday + timedelta(days=1))

    assert storage.daily_goal_seconds(monday) == 73 * 60
    assert storage.daily_goal_seconds(monday + timedelta(days=1)) == 115 * 60
    storage.close()


def test_weekly_goal_is_persistent(tmp_path) -> None:
    database = tmp_path / "focus.sqlite3"
    storage = FocusStorage(database)
    storage.set_weekly_goal_seconds(23 * 60 * 60)
    storage.close()

    reopened = FocusStorage(database)
    assert reopened.weekly_goal_seconds() == 23 * 60 * 60
    reopened.close()


def test_weekly_stats_include_daily_goal_and_actual_focus(tmp_path) -> None:
    storage = FocusStorage(tmp_path / "focus.sqlite3")
    monday = date(2026, 11, 16)
    add_day_total(storage, monday, 2 * 60 * 60)
    storage.set_daily_goal_seconds(4 * 60 * 60, monday)
    storage.set_daily_goal_seconds(3 * 60 * 60, monday + timedelta(days=1))

    stats = storage.weekly_stats(monday)
    assert len(stats) == 7
    assert stats[0]["date"] == monday
    assert stats[0]["focus_seconds"] == 2 * 60 * 60
    assert stats[0]["goal_seconds"] == 4 * 60 * 60
    assert stats[1]["goal_seconds"] == 3 * 60 * 60
    assert stats[1]["focus_seconds"] == 0
    storage.close()


def test_current_streak_counts_consecutive_days_and_can_continue_from_yesterday(tmp_path) -> None:
    storage = FocusStorage(tmp_path / "focus.sqlite3")
    today = date(2026, 11, 16)
    add_day_total(storage, today - timedelta(days=1), 30 * 60)
    add_day_total(storage, today - timedelta(days=2), 45 * 60)
    add_day_total(storage, today - timedelta(days=3), 15 * 60)

    assert storage.current_streak(today) == 3
    add_day_total(storage, today, 20 * 60)
    assert storage.current_streak(today) == 4
    storage.close()


def test_weekday_stability_rewards_even_focus_and_penalizes_large_swings(tmp_path) -> None:
    storage = FocusStorage(tmp_path / "focus.sqlite3")
    monday = date(2026, 11, 16)
    add_day_total(storage, monday, 2 * 60 * 60)
    add_day_total(storage, monday + timedelta(days=1), 2 * 60 * 60)
    assert storage.weekday_stability(monday, monday + timedelta(days=1)) == 100

    uneven_start = date(2026, 11, 9)
    add_day_total(storage, uneven_start, 8 * 60 * 60)
    add_day_total(storage, uneven_start + timedelta(days=1), 15 * 60)
    score = storage.weekday_stability(uneven_start, uneven_start + timedelta(days=1))
    assert score is not None
    assert score < 15
    storage.close()


def test_weekday_stability_waits_for_two_elapsed_weekdays(tmp_path) -> None:
    storage = FocusStorage(tmp_path / "focus.sqlite3")
    monday = date(2026, 11, 16)
    add_day_total(storage, monday, 60 * 60)
    assert storage.weekday_stability(monday, monday) is None
    storage.close()


def test_clear_all_focus_time_removes_history_but_keeps_goal_preferences(tmp_path) -> None:
    storage = FocusStorage(tmp_path / "focus.sqlite3")
    session_id = storage.create_session()
    storage.save_progress(session_id, 90, "paused")
    storage.set_daily_goal_seconds(77 * 60)
    storage.set_weekly_goal_seconds(21 * 60 * 60)

    storage.clear_all_focus_time()

    assert storage.all_recorded_focus_seconds() == 0
    assert storage.daily_focus_seconds() == 0
    assert storage.get_open_session() is None
    assert storage.daily_goal_seconds() == 77 * 60
    assert storage.weekly_goal_seconds() == 21 * 60 * 60
    storage.close()
