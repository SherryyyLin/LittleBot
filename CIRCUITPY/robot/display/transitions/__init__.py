"""Choose and advance the current facial transition."""

from .blink_swap import BLINK_SWAP_PAIRS, BLINK_SWAP_SECONDS, BlinkSwap
from .morph import MORPH_SECONDS, Morph
from .wipe import WIPE_SECONDS, Wipe


class FaceTransitions:
    def __init__(self, view, frame_interval):
        self._view = view
        self._frame_interval = frame_interval
        self._wipe = Wipe(view, frame_interval)
        self._active = None

    @property
    def running(self):
        return self._active is not None

    @property
    def wiping(self):
        return self._active is self._wipe

    @property
    def aperture(self):
        return self._active.aperture if self.running else None

    def start(self, target, now, duration):
        view = self._view
        name = target[2]
        if duration == 0 or view.visible_size == (0, 0):
            if self.wiping:
                self._wipe.reset()
            self._active = None
            view.show(target)
        elif self.wiping or view.expression is None or name is None:
            self._wipe.start(view, target, now, duration or WIPE_SECONDS)
            self._active = self._wipe
        elif (isinstance(self._active, BlinkSwap)
              or (not self.running and (view.expression, name) in BLINK_SWAP_PAIRS)):
            self._active = BlinkSwap(view, target, now, duration or BLINK_SWAP_SECONDS, self._frame_interval)
        else:
            self._active = Morph(view, target, now, duration or MORPH_SECONDS)

    def advance(self, now):
        """Advance the transition and report whether the vector face needs redrawing."""
        active = self._active
        if active is None:
            return True
        draw = active.advance(self._view, now)
        if active.done:
            self._active = None
        return draw
