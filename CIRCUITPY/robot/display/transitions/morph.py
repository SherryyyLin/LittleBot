"""Interpolate matching points to blend one vector face into another."""

from ..expressions import ARTWORK
from ..face_animation import ease, mix, mix_color


MORPH_SECONDS = 0.50


def _mix_points(first, second, ratio):
    if first is second:
        return first
    return tuple((round(mix(from_x, to_x, ratio)), round(mix(from_y, to_y, ratio)))
                 for (from_x, from_y), (to_x, to_y) in zip(first, second))


def _mix_pose(first, second, ratio, eyes):
    if eyes is None:
        profiles = tuple(_mix_points(old, new, ratio) for old, new in zip(first[0], second[0]))
    else:
        profiles = eyes + (_mix_points(first[0][2], second[0][2], ratio),)
    return (profiles, tuple(mix(old, new, ratio) for old, new in zip(first[1], second[1])),
            tuple(mix_color(old, new, ratio) for old, new in zip(first[2], second[2])))


class Morph:
    aperture = None

    def __init__(self, view, target, now, duration):
        self.done = False
        self._target = target
        self._name = target[2]
        self._start = now
        self._duration = duration
        self._origin, self._goal = view.pose, ARTWORK[self._name][0]
        self._accent, self._strength = view.accent_name, view.accent_strength

    def _blend(self, view, progress, eyes=None):
        if progress >= 1.0:
            view.show(self._target)
            self.done = True
            return
        ratio = ease(progress)
        view.pose = _mix_pose(self._origin, self._goal, ratio, eyes)
        if self._accent == self._name:
            view.set_accent(self._accent, mix(self._strength, 1.0, ratio))
        elif progress < 0.5:
            view.set_accent(self._accent, self._strength * (1.0 - ease(progress * 2)))
        else:
            view.set_accent(self._name, ease(progress * 2 - 1.0))

    def advance(self, view, now):
        self._blend(view, (now - self._start) / self._duration)
        return True
