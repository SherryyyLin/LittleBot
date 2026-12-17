"""Close the top and bottom curtains, change the face, then reopen them."""

import vectorio

from ..face_animation import ease, mix
from ..face_view import move_shape


WIPE_SECONDS = 0.76


class Wipe:
    aperture = None

    def __init__(self, view, frame_interval):
        self._width, self._height = view.width, view.height
        self._frame_interval = frame_interval
        self._coverage, self._size = 0.0, (0, 0)
        self._target = None
        self.done = True
        self._shutters = tuple(vectorio.Rectangle(pixel_shader=view.background, width=1, height=1)
                               for _ in range(2))
        for shutter in self._shutters:
            shutter.hidden = True
            view.group.append(shutter)

    def start(self, view, target, now, duration):
        size = tuple(max(old, new) for old, new in zip(view.visible_size, target[1]))
        if not self.done:
            previous_size = self._size
            size = tuple(max(old, new) for old, new in zip(previous_size, size))
            self._coverage = 1.0 - (1.0 - self._coverage) * previous_size[1] / size[1]
        self._target, self._size = target, size
        self._initial = self._coverage
        self._start = now
        self._half = max(self._frame_interval, duration / 2)
        self._reveal_at = None
        self.done = False

    def reset(self):
        self._cover(0.0)
        self._target = None
        self.done = True

    def _cover(self, coverage):
        self._coverage = coverage
        width, height = self._size
        left, top = (self._width - width) // 2, (self._height - height) // 2
        upper = round(((height + 1) // 2) * coverage)
        lower = round((height // 2) * coverage)
        for shutter, rows, start_y in zip(self._shutters, (upper, lower), (top, top + height - lower)):
            if rows > 0:
                move_shape(shutter, left, start_y)
                if shutter.width != width:
                    shutter.width = width
                if shutter.height != rows:
                    shutter.height = rows
            hidden = rows == 0
            if shutter.hidden != hidden:
                shutter.hidden = hidden

    def advance(self, view, now):
        if self._reveal_at is None:
            progress = (now - self._start) / self._half
            self._cover(mix(self._initial, 1.0, ease(progress)))
            if progress >= 1.0:
                view.show(self._target)
                self._target = None
                self._reveal_at = now
                return True
        else:
            progress = (now - self._reveal_at) / self._half
            self._cover(1.0 - ease(progress))
            self.done = progress >= 1.0
        return False
