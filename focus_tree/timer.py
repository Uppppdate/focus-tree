"""Small monotonic focus timer, independent from the user interface."""

from __future__ import annotations

import time
from collections.abc import Callable


class FocusTimer:
    """Track elapsed active seconds without counting time spent paused.

    The timer uses a monotonic clock while the process is running. Persisted
    elapsed seconds are supplied to the constructor, so time between app
    launches is never added to a session.
    """

    def __init__(
        self,
        elapsed_seconds: int = 0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._clock = clock
        self._elapsed_before_run = float(max(0, int(elapsed_seconds)))
        self._started_at: float | None = None

    @property
    def is_running(self) -> bool:
        return self._started_at is not None

    def elapsed_seconds(self) -> int:
        """Return whole accumulated seconds, including the current run."""
        elapsed = self._elapsed_before_run
        if self._started_at is not None:
            elapsed += max(0.0, self._clock() - self._started_at)
        return int(elapsed)

    def start(self) -> None:
        """Start or resume the timer. Calling this while running is harmless."""
        if self._started_at is None:
            self._started_at = self._clock()

    def pause(self) -> int:
        """Pause the timer and return the frozen elapsed time."""
        if self._started_at is not None:
            self._elapsed_before_run += max(0.0, self._clock() - self._started_at)
            self._started_at = None
        return int(self._elapsed_before_run)

    def reset(self) -> None:
        """Reset to zero and stop the timer."""
        self._elapsed_before_run = 0.0
        self._started_at = None
