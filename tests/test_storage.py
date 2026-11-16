from focus_tree.storage import FocusStorage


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
