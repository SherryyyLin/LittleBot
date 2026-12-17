"""Keep the existing faces. Leave GPIO16 undriven and never use GPIO17 as an output."""

import time

import displayio

from . import bitmap_assets
from .expressions import ARTWORK, EXPRESSION_ALIASES
from .face_animation import CELEBRATION_STEPS, IdleMotion
from .face_view import FaceView
from .idle_cycle import IdleCycle
from .transitions import FaceTransitions


START_EXPRESSION = "neutral"
DEMO_CYCLE = False
SCREEN_ROTATION = 180  # At 0 degrees, the installed screen is upside down.
USE_GPIO_BACKLIGHT = False  # J1-9 is pulled low. Driving it blanks the image. The backlight stays on.

_FRAME_INTERVAL = 0.05
_CELEBRATION_IDLE_DELAY = 6.0

_ILI9341_SETUP = (
    b"\x01\x80\x96"
    b"\xcf\x03\x00\xc1\x30"
    b"\xed\x04\x64\x03\x12\x81"
    b"\xe8\x03\x85\x00\x78"
    b"\xcb\x05\x39\x2c\x00\x34\x02"
    b"\xf7\x01\x20"
    b"\xea\x02\x00\x00"
    b"\xc0\x01\x23"
    b"\xc1\x01\x10"
    b"\xc5\x02\x3e\x28"
    b"\xc7\x01\x86"
    b"\x3a\x01\x55"
    b"\xb1\x02\x00\x18"
    b"\xb6\x03\x08\x82\x27"
    b"\xf2\x01\x00"
    b"\x26\x01\x01"
)


def init_display(*, rotation=0, use_backlight_pin=USE_GPIO_BACKLIGHT, baudrate=8_000_000):
    """Initialize a new display without releasing any others. Use 0 or 180 for landscape.

    Lower the SPI baudrate (e.g. to 2_000_000) for long or unreliable jumper wires.
    """
    from busdisplay import BusDisplay
    from busio import SPI
    from fourwire import FourWire
    from microcontroller import pin

    if rotation not in (0, 90, 180, 270):
        raise ValueError("rotation must be 0, 90, 180 or 270")

    spi = SPI(pin.GPIO15, MOSI=pin.GPIO7)
    bus = FourWire(
        spi, command=pin.GPIO6, chip_select=pin.GPIO4, reset=pin.GPIO5,
        baudrate=baudrate,
    )
    time.sleep(0.120)
    sequence = _ILI9341_SETUP + b"\x36\x01\x28\x11\x80\x78\x13\x00\x29\x80\x14"
    return BusDisplay(
        bus, sequence, width=320, height=240, rotation=rotation,
        backlight_pin=pin.GPIO16 if use_backlight_pin else None,
    )


class RobotFace:
    """Attach group to an existing display. The face itself does not claim GPIO pins."""

    def __init__(self, display, expression="neutral", asset_directory=bitmap_assets.ASSET_DIRECTORY,
                 *, auto_mood=False, show_mouth=True):
        self._asset_directory = asset_directory
        self._expression = None
        self._celebration = None
        now = time.monotonic()
        self._next_frame = now
        self._idle = IdleMotion(now, start_closed=expression in ("neutral", "normal"))
        self._idle_cycle = IdleCycle()
        self._view = FaceView(display.width, display.height, show_mouth=show_mouth)
        self.group = self._view.group
        self._transitions = FaceTransitions(self._view, _FRAME_INTERVAL)
        self.set_expression(expression, duration=0)
        if auto_mood and self._expression == "neutral":
            self.start_idle_cycle()

    @property
    def expression(self):
        """Return the target face, including any face in the idle cycle."""
        return self._expression

    @property
    def idle_cycle_running(self):
        """Return whether the idle cycle is active."""
        return self._idle_cycle.running

    def available_expressions(self):
        return bitmap_assets.available_expressions(self._asset_directory)

    def set_expression(self, name, *, duration=None):
        """End the idle cycle and set a face. Use duration=0 to switch immediately."""
        if isinstance(name, str):
            name = EXPRESSION_ALIASES.get(name, name)
        self._set_expression(name, duration)
        self._celebration = None
        self._idle_cycle.stop()

    def start_idle_cycle(self):
        """Start at the first step. If already active, return False without restarting."""
        name = self._idle_cycle.start(time.monotonic())
        if name is None:
            return False
        self._celebration = None
        self._set_expression(name, None)
        return True

    def stop_idle_cycle(self):
        """If cycling, ease back to neutral. Otherwise keep the current face."""
        if not self._idle_cycle.stop():
            return False
        self._celebration = None
        self._set_expression("neutral", None)
        return True

    def blink(self):
        """Request a blink unless asleep, showing a bitmap, or already moving the eyelids."""
        if (self._view.expression is None or self._transitions.wiping
                or self._transitions.aperture is not None or self._expression == "sleep"):
            return False
        return self._idle.blink(time.monotonic())

    def celebrate(self):
        """Play glee, awe, and happy, then restore the face unless interrupted."""
        if (self._view.expression is None or self._transitions.wiping or self._celebration is not None
                or not CELEBRATION_STEPS or any(step[0] not in ARTWORK for step in CELEBRATION_STEPS)):
            return False
        now = time.monotonic()
        name, duration = CELEBRATION_STEPS[0]
        self._celebration = (self._expression, 0, now + duration)
        self._set_expression(name, None)
        return True

    def _advance_celebration(self, now):
        resume, stage, next_step = self._celebration
        if now < next_step:
            return
        stage += 1
        if stage == len(CELEBRATION_STEPS):
            self._celebration = None
            self._set_expression(resume, None)
            self._idle_cycle.delay_until(now + _CELEBRATION_IDLE_DELAY)
        else:
            name, duration = CELEBRATION_STEPS[stage]
            self._celebration = (resume, stage, now + duration)
            self._set_expression(name, None)

    def _set_expression(self, name, duration):
        if not bitmap_assets.valid_name(name):
            raise ValueError("Expression name must use a-z, 0-9 or underscore")
        if duration is not None and not (
            isinstance(duration, (int, float)) and 0 <= duration < float("inf")
        ):
            raise ValueError("duration must be a finite, non-negative number of seconds")
        if name == self._expression and (duration != 0 or not self._transitions.running):
            return

        if name in ARTWORK:
            target = self._view.vector_target(name)
        else:
            target = bitmap_assets.load_bitmap(self._asset_directory, name, self._view.width, self._view.height)
        now = time.monotonic()
        self._transitions.start(target, now, duration)
        self._expression = name
        if not self._transitions.running:
            self._draw(now, allow_glance=False)

    def _draw(self, now, *, allow_glance):
        if self._view.expression is not None:
            self._view.draw(*self._idle.sample(
                now, self._expression, allow_glance=allow_glance, aperture=self._transitions.aperture,
            ))

    def update(self):
        """Advance one frame without waiting or refreshing SPI directly."""
        now = time.monotonic()
        if now < self._next_frame:
            return
        self._next_frame += _FRAME_INTERVAL
        if self._next_frame <= now:
            self._next_frame = now + _FRAME_INTERVAL
        if self._view.expression is not None and not self._transitions.wiping:
            if self._celebration is not None:
                self._advance_celebration(now)
            elif not self._transitions.running and not self._idle.eyelids_busy:
                mood = self._idle_cycle.advance(now)
                if mood is not None:
                    self._set_expression(mood, None)
        if self._transitions.advance(now):
            self._draw(now, allow_glance=not self._transitions.running)


def run_demo(*, show_mouth=True):
    """Run a standalone preview. This resets the display; stop other display loops first."""
    displayio.release_displays()
    display = init_display(rotation=SCREEN_ROTATION, use_backlight_pin=USE_GPIO_BACKLIGHT)
    face = RobotFace(display, START_EXPRESSION, auto_mood=not DEMO_CYCLE, show_mouth=show_mouth)
    display.root_group = face.group
    names = face.available_expressions() if DEMO_CYCLE else None
    index = names.index(face.expression) if names else 0
    next_change = time.monotonic() + 2.5
    while True:
        face.update()
        now = time.monotonic()
        if names and now >= next_change:
            index = (index + 1) % len(names)
            face.set_expression(names[index])
            next_change = now + 2.5
        time.sleep(0.02)


if __name__ == "__main__":
    run_demo()
