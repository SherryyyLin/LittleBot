"""Read both joystick axes with the ESP32 ADC after a power-on delay."""

import time

from .ky023 import KY023


_POWER_DELAY_NS = 3_000_000_000
_SETTLE_NS = 50_000_000


class GPIOJoystick(KY023):
    """The power pin is active high. Call update() in the main loop."""

    def __init__(
        self, x_pin, y_pin, power_pin, *, x_range=(0, 65535), y_range=(0, 65535), deadzone=0.12
    ):
        if x_pin == y_pin or power_pin in (x_pin, y_pin):
            raise ValueError("joystick needs three distinct GPIO pins")
        super().__init__(self._read_gpio, x_range=x_range, y_range=y_range, deadzone=deadzone)

        from analogio import AnalogIn
        from digitalio import DigitalInOut

        power = DigitalInOut(power_pin)
        adc_x = None
        try:
            power.switch_to_output(value=False)
            self._enable_at_ns = time.monotonic_ns() + _POWER_DELAY_NS
            adc_x = AnalogIn(x_pin)
            self._adc_y = AnalogIn(y_pin)
        except Exception:
            if adc_x is not None:
                adc_x.deinit()
            power.deinit()
            raise
        self._adc_x = adc_x
        self._power = power
        self._ready_at_ns = None

    @property
    def ready(self):
        return self._ready_at_ns is not None and time.monotonic_ns() >= self._ready_at_ns

    def update(self):
        """Power on after three seconds and return True once the pin has been high for 50 ms."""
        if self._power is not None and self._ready_at_ns is None:
            if time.monotonic_ns() >= self._enable_at_ns:
                self._power.value = True
                self._ready_at_ns = time.monotonic_ns() + _SETTLE_NS
        return self.ready

    def _read_gpio(self):
        if not self.ready:
            raise OSError("joystick power is off or not settled")
        return self._adc_x.value, self._adc_y.value

    def deinit(self):
        """Power down the joystick and release the GPIO and ADC resources."""
        if self._power is not None:
            self._power.value = False
            self._ready_at_ns = None
            self._adc_x.deinit()
            self._adc_y.deinit()
            self._power.deinit()
            self._power = None
