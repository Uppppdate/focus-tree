from focus_tree.timer import FocusTimer


class FakeClock:
    def __init__(self) -> None:
        self.value = 100.0

    def __call__(self) -> float:
        return self.value

    def advance(self, seconds: float) -> None:
        self.value += seconds


def test_timer_counts_only_active_time() -> None:
    clock = FakeClock()
    timer = FocusTimer(clock=clock)

    timer.start()
    clock.advance(12.8)
    assert timer.elapsed_seconds() == 12

    timer.pause()
    clock.advance(100)
    assert timer.elapsed_seconds() == 12

    timer.start()
    clock.advance(3.5)
    assert timer.pause() == 16


def test_timer_can_restore_saved_time_in_paused_state() -> None:
    clock = FakeClock()
    timer = FocusTimer(elapsed_seconds=245, clock=clock)

    assert timer.is_running is False
    assert timer.elapsed_seconds() == 245

    timer.start()
    clock.advance(2)
    assert timer.elapsed_seconds() == 247


def test_start_while_running_does_not_reset_start_time() -> None:
    clock = FakeClock()
    timer = FocusTimer(clock=clock)

    timer.start()
    clock.advance(4)
    timer.start()
    clock.advance(3)

    assert timer.elapsed_seconds() == 7
