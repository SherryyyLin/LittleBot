"""Move two servos in small steps with software limits and a single-axis interlock."""

import time

from microcontroller import pin

from . import config as _motion_config
from ._servo_axis import _Axis, _PWM_HZ, _config_number, _number


_TICK_S = 1.0 / _PWM_HZ
_MAX_STEP_S = 0.06


class RobotMotion:
    """Use one main loop so only one axis updates its target at a time."""

    def __init__(self):
        self._yaw = _Axis("yaw")
        self._pitch = _Axis("pitch")
        self._startup_settle = _config_number("STARTUP_SETTLE_S")
        self._waypoint_settle = _config_number("WAYPOINT_SETTLE_S")
        if self._startup_settle <= 0 or self._waypoint_settle <= 0:
            raise ValueError("settle intervals must be positive")

        yaw_gpio = _motion_config.YAW_GPIO
        pitch_gpio = _motion_config.PITCH_GPIO
        if yaw_gpio == pitch_gpio:
            raise ValueError("YAW_GPIO and PITCH_GPIO must be different pins")
        self._yaw.attach(getattr(pin, "GPIO%d" % yaw_gpio))
        try:
            self._pitch.attach(getattr(pin, "GPIO%d" % pitch_gpio))
        except Exception:
            self._yaw.deinit()
            raise
        self._armed = self._closed = False
        self._clear_route()

    @property
    def armed(self):
        return self._armed

    @property
    def busy(self):
        return self._route is not None

    @property
    def active_axis(self):
        return self._route[self._index][0].name if self.busy else None

    @property
    def angles(self):
        return self._yaw.angle, self._pitch.angle

    def arm(self):
        """Enable future moves without sending pulses or changing angles."""
        if self._closed:
            raise RuntimeError("RobotMotion has been deinitialized")
        self._armed = True

    def _clear_route(self):
        self._route, self._wait_until = None, None
        self._index = 0
        self._advance_after_wait = False

    def _start(self, route):
        if not self._armed or self.busy:
            return False
        self._index = 0
        self._last_tick = time.monotonic()
        self._route = route
        return True

    def _advance(self):
        self._index += 1
        if self._index == len(self._route):
            self._clear_route()

    def yaw_to(self, angle_deg):
        angle = self._yaw.clamp(_number(angle_deg, "yaw angle"))
        return self._start(((self._yaw, angle),))

    def pitch_to(self, angle_deg):
        angle = self._pitch.clamp(_number(angle_deg, "pitch angle"))
        return self._start(((self._pitch, angle),))

    def home_yaw(self):
        return self.yaw_to(self._yaw.home)

    def home_pitch(self):
        return self.pitch_to(self._pitch.home)

    def home(self):
        """Hold the interlock until yaw and then pitch have returned home."""
        return self._start(((self._yaw, self._yaw.home), (self._pitch, self._pitch.home)))

    def _gesture(self, axis, amplitude_deg, cycles, *, shake):
        if type(cycles) is not int or not 1 <= cycles <= 10:
            raise ValueError("cycles must be an integer from 1 through 10")
        downward = axis.home - axis.minimum
        upward = axis.maximum - axis.home
        span = (min(downward, upward) or max(downward, upward)) if shake else downward
        amplitude = 0.7 * span if amplitude_deg is None else _number(amplitude_deg, "amplitude_deg")
        if amplitude <= 0:
            raise ValueError("amplitude_deg must be positive and the gesture needs travel from home")

        lower = axis.clamp(axis.home - amplitude)
        upper = axis.clamp(axis.home + amplitude) if shake else axis.home
        if lower == upper:
            raise ValueError("no gesture travel within limits")
        route = (axis.home,) + (lower, upper) * cycles
        if route[-1] != axis.home:
            route += (axis.home,)
        return self._start(tuple((axis, angle) for angle in route))

    def shake_head(self, amplitude_deg=None, cycles=1):
        """Swing either side of the yaw home angle and return to it."""
        return self._gesture(self._yaw, amplitude_deg, cycles, shake=True)

    def nod(self, amplitude_deg=None, cycles=1):
        """Move toward negative pitch and back. Calibrate physical direction in config."""
        return self._gesture(self._pitch, amplitude_deg, cycles, shake=False)

    def update(self):
        """Advance without blocking. Return True while moving or settling."""
        if not self.busy:
            return False
        now = time.monotonic()
        elapsed = now - self._last_tick
        if elapsed < _TICK_S:
            return True
        self._last_tick = now

        if self._wait_until is not None:
            if now < self._wait_until:
                return True
            self._wait_until = None
            if self._advance_after_wait:
                self._advance_after_wait = False
                self._advance()
                return self.busy

        axis, target = self._route[self._index]
        if axis.angle is None:
            axis.command(axis.home)
            self._wait_until = now + self._startup_settle
        elif axis.angle == target:
            self._advance()
        else:
            delta = target - axis.angle
            step = axis.speed * min(elapsed, _MAX_STEP_S)
            if abs(delta) <= step:
                axis.command(target)
                self._wait_until = now + self._waypoint_settle
                self._advance_after_wait = True
            else:
                axis.command(axis.angle + (step if delta > 0 else -step))
        return self.busy

    def stop(self):
        """Cancel remaining moves, hold the pulse width, and unlock after settling."""
        if not self.busy:
            return False
        axis = self._route[self._index][0]
        if axis.angle is None:
            self._clear_route()
        else:
            now = time.monotonic()
            self._route, self._index = ((axis, axis.angle),), 0
            self._wait_until = max(self._wait_until or now, now + self._waypoint_settle)
            self._advance_after_wait = True
        return True

    def disarm(self):
        """Cancel motion and hold both outputs low. Call arm() before moving again."""
        self._armed = False
        self._clear_route()
        if self._closed:
            return
        try:
            self._yaw.off()
        finally:
            self._pitch.off()

    def deinit(self):
        """Stop sending pulses and release the PWM channels."""
        if self._closed:
            return
        try:
            self.disarm()
        finally:
            self._closed = True
            try:
                self._yaw.deinit()
            finally:
                self._pitch.deinit()
