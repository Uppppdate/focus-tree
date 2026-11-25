import sqlite3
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
    storage.set_current_tree_species("cherry")

    storage.clear_all_focus_time()

    assert storage.all_recorded_focus_seconds() == 0
    assert storage.daily_focus_seconds() == 0
    assert storage.get_open_session() is None
    assert storage.daily_goal_seconds() == 77 * 60
    assert storage.weekly_goal_seconds() == 21 * 60 * 60
    assert storage.current_tree_species() == "oak"
    storage.close()



def test_daily_goal_is_frozen_for_each_date_and_not_rewritten_by_tomorrow(tmp_path) -> None:
    storage = FocusStorage(tmp_path / "focus.sqlite3")
    today = date.today()
    yesterday = today - timedelta(days=1)
    tomorrow = today + timedelta(days=1)

    storage.set_daily_goal_seconds(95 * 60, today)
    assert storage.daily_goal_seconds(today) == 95 * 60

    storage.set_daily_goal_seconds(140 * 60, tomorrow)
    assert storage.daily_goal_seconds(today) == 95 * 60
    assert storage.daily_goal_seconds(tomorrow) == 140 * 60
    # A missing old-day snapshot must not inherit the newest setting.
    assert storage.daily_goal_seconds(yesterday) == 4 * 60 * 60
    storage.close()


def test_tree_grows_only_from_newly_recorded_session_seconds(tmp_path) -> None:
    storage = FocusStorage(tmp_path / "focus.sqlite3")
    session_id = storage.create_session()
    storage.save_progress(session_id, 120, "active")
    storage.save_progress(session_id, 175, "active")
    storage.save_progress(session_id, 240, "paused")

    assert storage.tree_growth_seconds() == 240
    assert storage.tree_stage() == "sprout"
    storage.close()


def test_tree_matures_at_eight_hours_and_can_be_collected(tmp_path) -> None:
    storage = FocusStorage(tmp_path / "focus.sqlite3")
    session_id = storage.create_session()
    storage.save_progress(session_id, 8 * 60 * 60 + 600, "paused")

    assert storage.tree_growth_seconds() == 8 * 60 * 60 + 600
    assert storage.tree_stage() == "mature"
    tree_id = storage.collect_mature_tree()
    assert tree_id is not None
    assert storage.tree_growth_seconds() == 600
    assert storage.tree_stage() == "sprout"
    assert len(storage.tree_collection()) == 1
    assert storage.tree_collection()[0]["id"] == tree_id
    assert storage.tree_collection()[0]["growth_seconds"] == 8 * 60 * 60
    storage.close()


def test_tree_cannot_be_collected_before_maturity(tmp_path) -> None:
    storage = FocusStorage(tmp_path / "focus.sqlite3")
    session_id = storage.create_session()
    storage.save_progress(session_id, 7 * 60 * 60 + 59 * 60, "paused")

    assert storage.collect_mature_tree() is None
    assert storage.tree_collection() == []
    storage.close()


def test_clearing_focus_history_resets_all_time_stats_and_tree_collection(tmp_path) -> None:
    storage = FocusStorage(tmp_path / "focus.sqlite3")
    session_id = storage.create_session()
    storage.save_progress(session_id, 8 * 60 * 60, "paused")
    storage.complete_session(session_id, 8 * 60 * 60)
    storage.collect_mature_tree()

    second_session = storage.create_session()
    storage.save_progress(second_session, 90, "paused")
    storage.clear_all_focus_time()

    assert storage.tree_growth_seconds() == 0
    assert storage.tree_collection() == []
    assert storage.all_recorded_focus_seconds() == 0
    assert storage.daily_focus_seconds() == 0
    storage.close()


def test_collected_tree_keeps_the_user_provided_name(tmp_path) -> None:
    storage = FocusStorage(tmp_path / "focus.sqlite3")
    session_id = storage.create_session()
    storage.save_progress(session_id, 8 * 60 * 60, "paused")

    tree_id = storage.collect_mature_tree("Дуб у озера")

    assert tree_id is not None
    assert storage.tree_collection()[0]["name"] == "Дуб у озера"
    storage.close()


def test_existing_tree_collection_rows_receive_default_names(tmp_path) -> None:
    database = tmp_path / "legacy.sqlite3"
    connection = sqlite3.connect(database)
    connection.execute(
        """
        CREATE TABLE tree_collection (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            collected_at TEXT NOT NULL,
            growth_seconds INTEGER NOT NULL
        )
        """
    )
    connection.execute(
        """
        INSERT INTO tree_collection (collected_at, growth_seconds)
        VALUES ('2026-11-01T12:00:00+00:00', 28800)
        """
    )
    connection.commit()
    connection.close()

    storage = FocusStorage(database)

    assert storage.tree_collection()[0]["name"] == "Дерево №1"
    assert storage.tree_collection()[0]["species"] == "oak"
    storage.close()



def test_current_tree_species_is_saved_and_copied_to_collected_tree(tmp_path) -> None:
    storage = FocusStorage(tmp_path / "focus.sqlite3")
    storage.set_current_tree_species("apple")
    assert storage.current_tree_species() == "apple"

    session_id = storage.create_session()
    storage.save_progress(session_id, 8 * 60 * 60, "paused")
    tree_id = storage.collect_mature_tree("Яблоня у дома")

    assert tree_id is not None
    item = storage.tree_collection()[0]
    assert item["id"] == tree_id
    assert item["species"] == "apple"
    assert item["name"] == "Яблоня у дома"
    assert storage.current_tree_species() == "apple"
    storage.close()


def test_collected_tree_can_be_renamed_and_invalid_names_are_rejected(tmp_path) -> None:
    storage = FocusStorage(tmp_path / "focus.sqlite3")
    session_id = storage.create_session()
    storage.save_progress(session_id, 8 * 60 * 60, "paused")
    tree_id = storage.collect_mature_tree("Старое имя")
    assert tree_id is not None

    assert storage.rename_collected_tree(tree_id, "  Новое   имя  ")
    assert storage.tree_collection()[0]["name"] == "Новое имя"
    assert not storage.rename_collected_tree(tree_id, "   ")
    assert not storage.rename_collected_tree(tree_id, "x" * 41)
    assert storage.tree_collection()[0]["name"] == "Новое имя"
    storage.close()



def test_current_tree_species_survives_database_reopen(tmp_path) -> None:
    database = tmp_path / "focus.sqlite3"
    storage = FocusStorage(database)
    storage.set_current_tree_species("spruce")
    storage.close()

    reopened = FocusStorage(database)
    assert reopened.current_tree_species() == "spruce"
    reopened.close()



def test_collected_trees_produce_fruit_only_from_new_active_focus_time(tmp_path) -> None:
    storage = FocusStorage(tmp_path / "focus.sqlite3")
    growing = storage.create_session()
    storage.save_progress(growing, 8 * 60 * 60, "paused")
    storage.complete_session(growing, 8 * 60 * 60)
    storage.set_current_tree_species("apple")
    tree_id = storage.collect_mature_tree("Яблоня")

    assert tree_id is not None
    session_id = storage.create_session()
    storage.save_progress(session_id, 15 * 60 * 60, "paused")
    tree = storage.tree_collection()[0]
    assert tree["weekly_fruits"] == 7
    assert tree["weekly_rating_points"] == 140
    assert tree["fruit_progress_seconds"] == 60 * 60

    storage.save_progress(session_id, 16 * 60 * 60, "paused")
    tree = storage.tree_collection()[0]
    assert tree["weekly_fruits"] == 8
    assert tree["weekly_rating_points"] == 160
    assert tree["focus_age_seconds"] == 16 * 60 * 60
    assert tree["fruit_progress_seconds"] == 0
    rewards = storage.weekly_tree_rewards()
    assert rewards["fruit_counts"] == {"apple": 8}
    assert rewards["fruit_point_breakdown"] == {"apple": 160}
    assert rewards["rating"] == 160
    storage.close()


def test_tree_turns_golden_after_forty_focus_hours_and_bonus_starts_next_week(tmp_path) -> None:
    storage = FocusStorage(tmp_path / "focus.sqlite3")
    growing = storage.create_session()
    storage.save_progress(growing, 8 * 60 * 60, "paused")
    storage.complete_session(growing, 8 * 60 * 60)
    storage.set_current_tree_species("pine")
    tree_id = storage.collect_mature_tree("Сосна")
    assert tree_id is not None

    session_id = storage.create_session()
    storage.save_progress(session_id, 40 * 60 * 60, "paused")

    tree = storage.tree_collection()[0]
    assert tree["is_golden"] == 1
    assert tree["focus_age_seconds"] == 40 * 60 * 60
    assert tree["lifetime_fruits"] == 40

    current_week = storage.week_start()
    current = storage.weekly_tree_rewards(current_week)
    next_week = storage.weekly_tree_rewards(current_week + timedelta(days=7))
    assert current["golden_count"] == 0
    assert next_week["golden_count"] == 1
    assert next_week["golden_points"] == 1
    storage.close()


def test_completed_week_report_counts_weekdays_and_weekend_as_bonus(tmp_path) -> None:
    storage = FocusStorage(tmp_path / "focus.sqlite3")
    this_week = storage.week_start()
    previous_week = this_week - timedelta(days=7)
    weekday_seconds = [2, 3, 4, 5, 6]
    for offset, hours in enumerate(weekday_seconds):
        add_day_total(storage, previous_week + timedelta(days=offset), hours * 60 * 60)
    add_day_total(storage, previous_week + timedelta(days=5), 3 * 60 * 60)
    add_day_total(storage, previous_week + timedelta(days=6), 2 * 60 * 60)
    storage.set_weekly_goal_seconds(18 * 60 * 60)

    report = storage.completed_week_report(previous_week)

    assert report["weekday_total"] == 20 * 60 * 60
    assert report["weekday_average"] == 4 * 60 * 60
    assert report["weekend_bonus"] == 5 * 60 * 60
    assert report["weekday_deviation"] == 2 * 60 * 60
    assert report["weekday_target_percent"] == 111
    assert report["annual_seconds"] == 20 * 60 * 60 * 52
    storage.close()


def test_completed_week_report_rejects_the_current_incomplete_week(tmp_path) -> None:
    storage = FocusStorage(tmp_path / "focus.sqlite3")
    try:
        storage.completed_week_report(storage.week_start())
    except ValueError:
        pass
    else:
        raise AssertionError("The current week must not have a final report")
    storage.close()



def test_tree_weekly_yield_is_separate_for_each_week(tmp_path) -> None:
    storage = FocusStorage(tmp_path / "focus.sqlite3")
    growing = storage.create_session()
    storage.save_progress(growing, 8 * 60 * 60, "paused")
    storage.complete_session(growing, 8 * 60 * 60)
    storage.set_current_tree_species("oak")
    tree_id = storage.collect_mature_tree("Дуб")
    assert tree_id is not None

    first_week = date(2026, 11, 2)
    second_week = first_week + timedelta(days=7)
    with storage._connection:
        storage._add_tree_focus_rewards(first_week, 4 * 60 * 60)
    assert storage.weekly_tree_rewards(first_week)["rating"] == 8
    assert storage.weekly_tree_rewards(second_week)["rating"] == 0

    with storage._connection:
        storage._add_tree_focus_rewards(second_week, 4 * 60 * 60)
    assert storage.weekly_tree_rewards(first_week)["rating"] == 8
    assert storage.weekly_tree_rewards(second_week)["rating"] == 8
    storage.close()


def test_species_can_change_during_growth_without_losing_progress(tmp_path) -> None:
    database = tmp_path / "focus.sqlite3"
    storage = FocusStorage(database)
    storage.set_current_tree_species("pine")
    growing = storage.create_session()
    storage.save_progress(growing, 3 * 60 * 60, "paused")

    assert not storage.current_tree_species_locked()
    storage.set_current_tree_species("cherry")
    assert storage.current_tree_species() == "cherry"
    assert storage.tree_growth_seconds() == 3 * 60 * 60

    storage.save_progress(growing, 8 * 60 * 60, "paused")
    tree_id = storage.collect_mature_tree("Вишня")
    assert tree_id is not None
    tree = storage.tree_collection()[0]
    assert tree["species"] == "cherry"
    assert not storage.current_tree_species_locked()
    storage.close()



def test_weekly_goals_are_frozen_for_each_week(tmp_path) -> None:
    storage = FocusStorage(tmp_path / "focus.sqlite3")
    current_week = storage.week_start()
    previous_week = current_week - timedelta(days=7)

    storage.set_weekly_goal_seconds(22 * 60 * 60, current_week)
    assert storage.weekly_goal_seconds(current_week) == 22 * 60 * 60

    # First view of an older week takes the default in effect at that time.
    assert storage.weekly_goal_seconds(previous_week) == 22 * 60 * 60

    # Updating this week's goal must not rewrite the earlier week's snapshot.
    storage.set_weekly_goal_seconds(25 * 60 * 60, current_week)
    assert storage.weekly_goal_seconds(current_week) == 25 * 60 * 60
    assert storage.weekly_goal_seconds(previous_week) == 22 * 60 * 60

    # Editing an older report is local to that week, not the future default.
    storage.set_weekly_goal_seconds(18 * 60 * 60, previous_week)
    assert storage.weekly_goal_seconds(previous_week) == 18 * 60 * 60
    assert storage.weekly_goal_seconds(current_week) == 25 * 60 * 60
    storage.close()

def test_schema_upgrade_preserves_progress_toward_next_harvest(tmp_path) -> None:
    database = tmp_path / "legacy-fruit-progress.sqlite3"
    storage = FocusStorage(database)
    growing = storage.create_session()
    storage.save_progress(growing, 8 * 60 * 60, "paused")
    storage.set_current_tree_species("cherry")
    tree_id = storage.collect_mature_tree("Старая вишня")
    assert tree_id is not None

    with storage._connection:
        storage._connection.execute(
            """
            UPDATE tree_collection
            SET focus_age_seconds = ?, fruit_progress_seconds = 0
            WHERE id = ?
            """,
            (17 * 60 * 60, tree_id),
        )
        storage._connection.execute("PRAGMA user_version = 10")
    storage.close()

    upgraded = FocusStorage(database)
    tree = upgraded.tree_collection()[0]
    assert tree["focus_age_seconds"] == 17 * 60 * 60
    assert tree["fruit_progress_seconds"] == 60 * 60
    upgraded.close()


def test_every_collected_tree_tracks_its_own_harvest_clock(tmp_path) -> None:
    storage = FocusStorage(tmp_path / "focus.sqlite3")
    grow = storage.create_session()
    storage.save_progress(grow, 8 * 60 * 60, "paused")
    storage.set_current_tree_species("oak")
    oak_id = storage.collect_mature_tree("Дуб")

    storage.save_progress(grow, 16 * 60 * 60, "paused")
    storage.set_current_tree_species("apple")
    apple_id = storage.collect_mature_tree("Яблоня")
    assert oak_id is not None and apple_id is not None

    session = storage.create_session()
    storage.save_progress(session, 2 * 60 * 60, "paused")

    trees = {item["id"]: item for item in storage.tree_collection()}
    assert trees[oak_id]["lifetime_fruits"] == 20
    assert trees[apple_id]["lifetime_fruits"] == 1
    assert trees[oak_id]["fruit_progress_seconds"] == 0
    assert trees[apple_id]["fruit_progress_seconds"] == 0
    storage.close()
