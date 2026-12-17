from ..memory.path_learning import SpatialPath
from ..memory.trajectory import Trajectory, append_frame
from ..joystick.ky023 import _quantize
from .store import Store


# Start every recording at grid center. Store elapsed milliseconds with each sample.
class Recorder:
    def __init__(self, now, automatic):
        self.automatic = automatic
        self.start = now - .05
        self.last = now - .05
        self.returned = None
        self.active = 0
        self.frames = bytearray()
        append_frame(self.frames, 0, 8, 8)

    def sample(self, now, position):
        elapsed = round((now-self.start)*1000)
        if elapsed >= 10000:
            return True
        if now - self.last > .24:
            raise ValueError('gap')
        if now - self.last < .035 or len(self.frames) >= 606:
            return False
        self.last = now
        horizontal, vertical = (_quantize(axis, 16) for axis in position)
        append_frame(self.frames, elapsed, horizontal, vertical)
        if (horizontal, vertical) == (8, 8):
            if self.returned is None:
                self.returned = now
            return self.automatic and now-self.returned >= 1.0
        self.active += 1
        self.returned = None
        return False

    # Reject recordings with too few active samples or too little travel.
    def finish(self, now):
        if self.active < 4:
            raise ValueError('short')
        duration = min(10000, max(500, round((max(now, self.last)-self.start)*1000)+1))
        trace = Trajectory(16, duration, self.frames)
        if SpatialPath.from_trajectory(trace).length < 5:
            raise ValueError('short')
        return trace
