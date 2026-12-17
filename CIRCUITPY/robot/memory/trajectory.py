"""Pack actual sample times and both grid coordinates into compact frames."""

MIN_DURATION_MS = 500
MAX_DURATION_MS = 15_000
MIN_SAMPLE_MS = 20


def append_frame(buffer, elapsed_ms, horizontal, vertical):
    buffer.append(elapsed_ms & 255)
    buffer.append(elapsed_ms >> 8)
    buffer.append((horizontal << 4) | vertical)


class Trajectory:
    def __init__(self, grid, duration_ms, packed):
        if type(duration_ms) is not int or not MIN_DURATION_MS <= duration_ms <= MAX_DURATION_MS:
            raise ValueError("invalid trajectory duration")
        if len(packed) % 3 or len(packed) > 3 * (MAX_DURATION_MS // MIN_SAMPLE_MS):
            raise ValueError("invalid packed trajectory length")
        self._grid = grid
        self._duration_ms = duration_ms
        self._packed = bytes(packed)
        center = grid // 2
        active = 0
        previous = -1
        for elapsed_ms, horizontal, vertical in self.frames():
            if not previous < elapsed_ms < duration_ms or max(horizontal, vertical) >= grid:
                raise ValueError("invalid trajectory frame")
            if (horizontal, vertical) != (center, center):
                active += 1
            previous = elapsed_ms
        if active < 2:
            raise ValueError("trajectory needs at least two samples outside the deadzone")

    @property
    def grid(self):
        return self._grid

    @property
    def duration_ms(self):
        return self._duration_ms

    def __len__(self):
        return len(self._packed) // 3

    def frames(self):
        """Yield (milliseconds since trigger, x, y) in sampling order."""
        packed = self._packed
        for index in range(0, len(packed), 3):
            elapsed_ms = packed[index] | (packed[index + 1] << 8)
            position = packed[index + 2]
            yield elapsed_ms, position >> 4, position & 15


class TimedPathView:
    """Synthesize timestamps for legacy get_action() calls only. Learning ignores them."""

    def __init__(self, path, grid, duration_ms):
        self._path = path
        self.grid = grid
        self.duration_ms = duration_ms

    def __len__(self):
        return len(self._path)

    def frames(self):
        count = len(self._path)
        for index, (horizontal, vertical) in enumerate(self._path):
            yield index * self.duration_ms // count, int(horizontal + 0.5), int(vertical + 0.5)
