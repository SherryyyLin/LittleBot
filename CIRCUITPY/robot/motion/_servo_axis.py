"""Calibrate a servo axis, enforce software limits, and generate PWM pulses."""

# Use math to validate values and PWMOut to drive the servo.
import math

from pwmio import PWMOut

# The local config.py holds calibration values for both axes.
from . import config as _config


# Frequency is in hertz. Pulse width limits are in microseconds.
_PWM_HZ = 50
_MIN_PULSE_US = 1000.0
_MAX_PULSE_US = 2000.0


def _number(value, name):
    # Accept finite integers and floats only. Exclude booleans, NaN, and infinity.
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(name + " must be a finite number")
    return float(value)


def _config_number(name):
    # Look up the setting by name and apply the same numeric checks.
    return _number(getattr(_config, name), name)


# Each axis keeps its own calibration and last commanded angle.
class _Axis:
    def __init__(self, name):
        # Read YAW_ or PITCH_ settings without allocating a PWM channel yet.
        self.name = name
        prefix = name.upper() + "_"
        self.minimum, self.maximum, self.home, self.speed, self._zero_us, scale = (
            _config_number(prefix + suffix)
            for suffix in ("MIN_DEG", "MAX_DEG", "HOME_DEG", "SPEED_DPS", "ZERO_US", "US_PER_DEG")
        )

        # Check the limit order and home position. Speed and scale must be positive.
        if not self.minimum < self.maximum or not self.minimum <= self.home <= self.maximum:
            raise ValueError(prefix + "HOME_DEG must be inside increasing MIN_DEG/MAX_DEG limits")
        if self.speed <= 0 or scale <= 0:
            raise ValueError(prefix + "SPEED_DPS and US_PER_DEG must be positive")

        # A negative slope makes pulses shorter as the commanded angle increases.
        reversed_direction = getattr(_config, prefix + "REVERSED")
        if not isinstance(reversed_direction, bool):
            raise ValueError(prefix + "REVERSED must be True or False")
        self._slope = -scale if reversed_direction else scale

        # The mapping is linear. Check both endpoints and the zero reference pulse.
        for angle in (self.minimum, 0.0, self.maximum):
            if not _MIN_PULSE_US <= self._pulse(angle) <= _MAX_PULSE_US:
                raise ValueError(prefix + "angle limits/zero must map to 1000–2000 us")

        # No command yet. This field tracks the requested angle, not measured position.
        self.angle = None

    def attach(self, gpio):
        # Start at zero duty cycle so initialization sends no servo pulses.
        self._pwm = PWMOut(gpio, frequency=_PWM_HZ, duty_cycle=0)

        # Use the actual PWM frequency to convert microseconds to 16-bit duty units.
        self._duty_per_us = self._pwm.frequency * 65535 / 1_000_000
        self._duty = 0

    def clamp(self, angle):
        # Clip the angle to the nearest software limit.
        return min(self.maximum, max(self.minimum, angle))

    def _pulse(self, angle):
        # Add the angle offset to the zero reference pulse, in microseconds.
        return self._zero_us + self._slope * angle

    def command(self, angle):
        # Clamp angle and pulse width before rounding the duty cycle.
        angle = self.clamp(angle)
        pulse = min(_MAX_PULSE_US, max(_MIN_PULSE_US, self._pulse(angle)))
        duty = round(pulse * self._duty_per_us)

        # Skip duplicate writes but always record the clamped command.
        if self._duty != duty:
            self._pwm.duty_cycle = duty
            self._duty = duty
        self.angle = angle

    def off(self):
        # Keep PWM allocated. Clear the angle so the next move starts at home.
        self._pwm.duty_cycle = 0
        self._duty = 0
        self.angle = None

    def deinit(self):
        # Release this axis’s PWM channel.
        self._pwm.deinit()
