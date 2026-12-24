"""Local drag recognition in screen-independent pixels. No global mouse hooks."""

from collections import deque


class HorizontalShake:
    """Recognise four substantial alternating sweeps within one short drag."""

    def __init__(self, width: int, x: int, y: int, now: float):
        self._span = max(32, min(64, round(width * 0.17)))
        self._sweeps: deque[float] = deque(maxlen=4)
        self._x, self._y, self._time = x, y, now
        self._direction = 0
        self.triggered = False

    def move(self, x: int, y: int, now: float) -> bool:
        """Return True once, then latch until the button is released."""
        if self.triggered:
            return False
        dx, dy = x - self._x, y - self._y
        if now - self._time > 0.38 or abs(dy) > max(self._span, abs(dx)):
            self._sweeps.clear()
            self._direction = 0
            self._x, self._y, self._time = x, y, now
            return False
        if dx * self._direction > 0:
            # Count travel from the furthest point of each sweep, not each sample.
            self._x, self._y, self._time = x, y, now
            return False
        if abs(dx) < self._span or abs(dy) * 1.5 > abs(dx):
            return False
        self._sweeps.append(self._time)
        self._direction = 1 if dx > 0 else -1
        self._x, self._y, self._time = x, y, now
        self.triggered = len(self._sweeps) == 4 and now - self._sweeps[0] <= 1.15
        return self.triggered
