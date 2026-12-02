from collections.abc import Callable
from math import ceil, isfinite
from time import monotonic, time


class FocusTimer:
    def __init__(
        self, clock: Callable[[], float] = monotonic, *, wall_clock: Callable[[], float] = time
    ):
        self._clock = clock
        self._wall_clock = wall_clock
        self._deadline: float | None = None
        self._paused_seconds: float | None = None

    @property
    def active(self) -> bool:
        return self._deadline is not None or self.paused

    @property
    def paused(self) -> bool:
        return self._paused_seconds is not None

    @property
    def remaining_seconds(self) -> int:
        if self._paused_seconds is not None:
            return ceil(self._paused_seconds)
        if self._deadline is not None:
            return max(0, ceil(self._deadline - self._clock()))
        return 0

    def start(self, seconds: int) -> None:
        self._deadline = self._clock() + seconds
        self._paused_seconds = None

    def pause(self) -> None:
        if self._deadline is not None:
            remaining = self._deadline - self._clock()
            if remaining > 0:
                self._paused_seconds = remaining
                self._deadline = None

    def resume(self) -> None:
        if self._paused_seconds is not None:
            self._deadline = self._clock() + self._paused_seconds
            self._paused_seconds = None

    def cancel(self) -> None:
        self._deadline = None
        self._paused_seconds = None

    def snapshot(self) -> dict | None:
        if self._paused_seconds is not None:
            return {"paused_seconds": self._paused_seconds}
        if self._deadline is not None:
            return {"ends_at": self._wall_clock() + self._deadline - self._clock()}
        return None

    def restore(self, snapshot: object) -> None:
        if not isinstance(snapshot, dict):
            return
        paused = snapshot.get("paused_seconds")
        deadline = snapshot.get("ends_at")
        if type(paused) in (int, float) and 0 < paused <= 86400:
            self._paused_seconds = paused
        elif type(deadline) in (int, float) and abs(deadline) < 1e12 and isfinite(deadline):
            self._deadline = self._clock() + deadline - self._wall_clock()

    def poll(self) -> bool:
        if self._deadline is None or self._clock() < self._deadline:
            return False
        self._deadline = None
        return True
