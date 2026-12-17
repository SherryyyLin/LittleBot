"""Define the order and duration of idle faces. The caller decides when to start."""

IDLE_MOOD_SEQUENCE = (
    ("neutral", 20.0),
    ("happy", 2.0),
    ("neutral", 12.0),
    ("sleepy", 3.0),
    ("sleep", 20.0),
)


class IdleCycle:
    def __init__(self):
        self._index = None
        self._next_at = None

    @property
    def running(self):
        return self._index is not None

    def start(self, now):
        if self.running or not IDLE_MOOD_SEQUENCE:
            return None
        return self._enter_step(now, 0)

    def stop(self):
        was_running = self.running
        self._index = self._next_at = None
        return was_running

    def delay_until(self, deadline):
        if self.running:
            self._next_at = max(self._next_at, deadline)

    def advance(self, now):
        if not self.running or now < self._next_at:
            return None
        return self._enter_step(now, (self._index + 1) % len(IDLE_MOOD_SEQUENCE))

    def _enter_step(self, now, index):
        name, seconds = IDLE_MOOD_SEQUENCE[index]
        self._index = index
        self._next_at = now + seconds
        return name
