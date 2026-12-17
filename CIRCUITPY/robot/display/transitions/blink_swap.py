"""Swap eye shapes mid-blink while the mouth, colors, and decorations keep changing."""

from ..face_animation import ease, mix
from .morph import Morph


BLINK_SWAP_SECONDS = 0.35
BLINK_SWAP_PAIRS = (("glee", "awe"),)


class BlinkSwap(Morph):
    def __init__(self, view, target, now, duration, frame_interval):
        super().__init__(view, target, now, duration)
        self.aperture = self._initial = view.aperture
        self._half = max(frame_interval, (duration - frame_interval) / 2)
        self._hold = frame_interval
        self._closed_at = None
        self._origin_eyes = self._origin[0][:2]
        self._goal_eyes = self._goal[0][:2]

    def advance(self, view, now):
        if self._closed_at is None:
            progress = min(1.0, (now - self._start) / self._half)
            self.aperture = mix(self._initial, 0.0, ease(progress))
            if progress >= 1.0:
                self._closed_at = now
            eyes = self._origin_eyes if self._closed_at is None else self._goal_eyes
            self._blend(view, progress * 0.5, eyes)
        else:
            progress = max(0.0, (now - self._closed_at - self._hold) / self._half)
            self.aperture = ease(progress)
            self._blend(view, 0.5 + progress * 0.5, self._goal_eyes)
        return True
