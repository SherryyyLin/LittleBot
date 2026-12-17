"""Easing, blinks, gaze, and subtle movements independent of the display driver."""

import math
import random

CELEBRATION_STEPS = (("glee", 0.60), ("awe", 0.60), ("happy", 0.90))

_BLINK_INTERVAL = (2.0, 5.0)
_GLANCE_INTERVAL = (1.5, 3.5)
_BLINK_CLOSE, _BLINK_HOLD, _BLINK_OPEN, _CLOSED = 0.10, 0.05, 0.10, 0.08
_STARTUP_OPEN_SECONDS = 0.50
_STARTUP_LOOK_DELAY, _STARTUP_BLINK_DELAY = 5.0, 8.0
_SLEEP_GAZE_SECONDS = 0.50
_VARIATION_FADE = 0.15

_ACTIVE_LOOK = (0.70, 1.10, 0.28)
_ALERT_LOOK = (0.62, 1.05, 0.35)
_CAUTIOUS_LOOK = (0.82, 0.95, 0.26)
_LOOK_ACTIVITY = {
    "sleepy": (1.80, 0.45, 0.03), "sad": (1.45, 0.70, 0.07),
    "unimpressed": (1.60, 0.60, 0.05), "focused": (1.25, 0.75, 0.08),
    "squint": (1.25, 0.75, 0.08), "happy": _ACTIVE_LOOK, "glee": _ACTIVE_LOOK,
    "coquette": _ACTIVE_LOOK, "surprised": _ALERT_LOOK, "scared": _ALERT_LOOK,
    "awe": _ALERT_LOOK, "worried": _CAUTIOUS_LOOK, "suspicious": _CAUTIOUS_LOOK,
    "skeptic": _CAUTIOUS_LOOK, "angry": (0.95, 0.82, 0.20), "furious": (0.95, 0.82, 0.20),
    "annoyed": (0.90, 0.68, 0.12), "frustrated": (0.90, 0.68, 0.12),
}
_VARIATIONS = {
    "neutral": (0.04, 0.05, -1, 2.0),
    "angry": (0, 0, 2, 0.60),
    "glee": (0, 0, -4, 0.72),
    "coquette": (0, 0, -3, 0.86),
    "squint": (0.03, 0, 1, 1.10),
    "sleepy": (0, 0.09, 1, 3.2),
    "sleep": (0, 0, 2, 4.0),
    "love": (0.03, 0.04, -2, 1.6),
}


def ease(ratio):
    ratio = max(0.0, min(1.0, ratio))
    return ratio * ratio * (3.0 - 2.0 * ratio)


def mix(first, second, ratio):
    return first + (second - first) * ratio


def mix_color(first, second, ratio):
    color = 0
    for shift in (16, 8, 0):
        color |= round(mix((first >> shift) & 255, (second >> shift) & 255, ratio)) << shift
    return color


class IdleMotion:
    def __init__(self, now, *, start_closed=False):
        self._wake_at = now + 0.50 if start_closed else None
        self._next_blink = now + (_STARTUP_BLINK_DELAY if start_closed else random.uniform(*_BLINK_INTERVAL))
        self._blink_start = None
        self._next_glance = now + (_STARTUP_LOOK_DELAY if start_closed else random.uniform(*_GLANCE_INTERVAL))
        self._glance = None
        self._gaze_position = (0.0, 0.0)
        self._gaze_followup = None
        self._sleeping = False
        self._variation_name = None
        self._last_variation = (0.0, 0.0, 0.0)

    @property
    def eyelids_busy(self):
        return self._blink_start is not None or self._wake_at is not None

    def blink(self, now):
        if self.eyelids_busy:
            return False
        self._blink_start = now
        self._next_blink = now + random.uniform(*_BLINK_INTERVAL)
        return True

    def _aperture(self, now, *, allow_blink):
        if self._wake_at is not None:
            progress = (now - self._wake_at) / _STARTUP_OPEN_SECONDS
            if progress < 1.0:
                return mix(_CLOSED, 1.0, ease(progress))
            self._wake_at = None
        if self._blink_start is None:
            if not allow_blink or now < self._next_blink:
                return 1.0
            self.blink(now)
        elapsed = now - self._blink_start
        if elapsed < _BLINK_CLOSE:
            return mix(1.0, _CLOSED, ease(elapsed / _BLINK_CLOSE))
        if elapsed < _BLINK_CLOSE + _BLINK_HOLD:
            return _CLOSED
        if elapsed < _BLINK_CLOSE + _BLINK_HOLD + _BLINK_OPEN:
            return mix(_CLOSED, 1.0, ease((elapsed - _BLINK_CLOSE - _BLINK_HOLD) / _BLINK_OPEN))
        self._blink_start = None
        return 1.0

    def _begin_glance(self, now, name):
        interval_scale, movement_scale, sweep_chance = _LOOK_ACTIVITY.get(name, (1.0, 1.0, 0.15))
        current_x, current_y = self._gaze_position
        followup, self._gaze_followup = self._gaze_followup, None
        wait = random.uniform(*_GLANCE_INTERVAL) * interval_scale
        if followup == "center":
            target = (0.0, 0.0)
            duration = random.uniform(0.14, 0.20)
        elif followup == "adjust":
            target = (current_x * 0.55, current_y * 0.55)
            duration = random.uniform(0.20, 0.28)
        elif random.random() < sweep_chance:
            angle = random.uniform(0.0, 2 * math.pi)
            reach = random.uniform(8.0, 11.0) * movement_scale
            target = (math.cos(angle) * reach, math.sin(angle) * reach * 0.72)
            duration = random.uniform(0.11, 0.17)
            wait = random.uniform(0.70, 1.60)
            self._gaze_followup = "center"
        else:
            offset_x = (random.random() + random.random() - 1.0) * 3.0 * movement_scale
            offset_y = (random.random() + random.random() - 1.0) * 2.4 * movement_scale
            target = (current_x * 0.35 + offset_x, current_y * 0.35 + offset_y)
            duration = random.uniform(0.24, 0.36)
            if random.random() < 0.25:
                self._gaze_followup = "adjust"
                wait = random.uniform(0.45, 1.0) * interval_scale
        self._glance = (self._gaze_position, target, now, duration)
        self._next_glance = now + wait

    def _gaze(self, now, name, allow_glance):
        if self._glance is not None:
            origin, target, start, duration = self._glance
            progress = ease((now - start) / duration)
            self._gaze_position = (mix(origin[0], target[0], progress), mix(origin[1], target[1], progress))
            if progress == 1.0:
                self._glance = None
        if self._glance is None and allow_glance and now >= self._next_glance:
            self._begin_glance(now, name)
        return self._gaze_position

    def _variation(self, now, name):
        if name != self._variation_name:
            self._variation_name = name
            self._variation_at = now
            self._variation_from = self._last_variation
        elapsed = now - self._variation_at
        width, height, lift, period = _VARIATIONS.get(name, (0.0, 0.0, 0.0, 0.0))
        pulse = (1.0 - math.cos(elapsed * 2 * math.pi / period)) * 0.5 if period else 0.0
        ratio = ease(elapsed / _VARIATION_FADE)
        self._last_variation = tuple(mix(previous, change * pulse, ratio)
                                     for previous, change in zip(self._variation_from, (width, height, lift)))
        return self._last_variation

    def sample(self, now, name, *, allow_glance=True, aperture=None):
        sleeping = name == "sleep"
        if sleeping != self._sleeping:
            self._sleeping = sleeping
            if sleeping:
                self._glance = (self._gaze_position, (0.0, 0.0), now, _SLEEP_GAZE_SECONDS)
                self._gaze_followup = None
            else:
                self._next_blink = now + random.uniform(*_BLINK_INTERVAL)
                self._next_glance = now + random.uniform(*_GLANCE_INTERVAL)
        if aperture is None:
            aperture = self._aperture(now, allow_blink=not sleeping)
        else:
            self._wake_at = self._blink_start = None
            self._next_blink = max(self._next_blink, now + _BLINK_INTERVAL[0])
        can_move = allow_glance and not sleeping and not self.eyelids_busy
        gaze_x, gaze_y = self._gaze(now, name, can_move)
        width, height, lift = self._variation(now, name)
        squint = min(0.09, (abs(gaze_x) + 1.4 * abs(gaze_y)) / 180)
        return (round(gaze_x), round(gaze_y), round(1.0 + width, 2),
                round(1.0 + height - squint, 2), round(lift), aperture)
