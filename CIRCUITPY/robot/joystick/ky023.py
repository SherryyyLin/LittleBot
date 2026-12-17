"""Read both axes, apply the center dead zone, and map joystick travel onto a grid."""


def _deflection(value, center, limits, deadzone):
    low, high = limits
    negative = value < center
    span = center - low if negative else high - center
    magnitude = min(1.0, abs(value - center) / span)
    if magnitude <= deadzone:
        return 0.0
    fraction = (magnitude - deadzone) / (1.0 - deadzone)
    return -fraction if negative else fraction


def _quantize(deflection, grid):
    middle = grid // 2
    if deflection == 0:
        return middle
    negative = deflection < 0
    steps = middle if negative else grid - 1 - middle
    offset = min(steps, 1 + int(abs(deflection) * steps))
    return middle - offset if negative else middle + offset


class KY023:
    def __init__(self, read_xy, *, x_range=(0.0, 3.3), y_range=(0.0, 3.3), deadzone=0.12):
        if not callable(read_xy):
            raise TypeError("read_xy must be callable")
        if not 0 <= deadzone < 1 or not (x_range[0] < x_range[1] and y_range[0] < y_range[1]):
            raise ValueError("invalid joystick range or deadzone")
        self._read_xy = read_xy
        self._ranges = (tuple(x_range), tuple(y_range))
        self._deadzone = deadzone
        self._centers = tuple((low + high) / 2 for low, high in self._ranges)

    @classmethod
    def from_ads1115(cls, i2c, *, address=0x48, **calibration):
        """Reuse an I2C bus. Connect VRx to A0 and VRy to A1."""
        from adafruit_ads1x15 import ADS1115, AnalogIn, ads1x15

        adc = ADS1115(i2c, address=address, gain=1, data_rate=475)
        horizontal = AnalogIn(adc, ads1x15.Pin.A0)
        vertical = AnalogIn(adc, ads1x15.Pin.A1)
        return cls(lambda: (horizontal.voltage, vertical.voltage), **calibration)

    def read_raw(self):
        """Return the raw X and Y readings before grid mapping."""
        return self._read_xy()

    def calibrate_center(self, samples=16):
        """With the stick released, measure and return the center of each axis."""
        if type(samples) is not int or not 1 <= samples <= 64:
            raise ValueError("center calibration needs 1 to 64 samples")
        x_total = y_total = 0.0
        for _ in range(samples):
            horizontal, vertical = self.read_raw()
            x_total += horizontal
            y_total += vertical
        centers = (x_total / samples, y_total / samples)
        for center, (low, high) in zip(centers, self._ranges):
            margin = (high - low) * 0.1
            if not low + margin < center < high - margin:
                raise ValueError("joystick center close to a rail; release stick and check wiring")
        self._centers = centers
        return centers

    def _read_deflections(self, grid):
        if type(grid) is not int or grid not in (8, 16):
            raise ValueError("grid must be 8 or 16")
        horizontal, vertical = (
            _deflection(value, center, limits, self._deadzone)
            for value, center, limits in zip(self.read_raw(), self._centers, self._ranges)
        )
        # Map the square of independent axis readings smoothly into a disk.
        # This cannot recover physical travel lost to ADC saturation.
        return (horizontal * (1 - vertical * vertical / 2) ** 0.5,
                vertical * (1 - horizontal * horizontal / 2) ** 0.5)

    def read_grid(self, grid=8):
        return tuple(_quantize(axis, grid) for axis in self._read_deflections(grid))

    def position(self):
        return self._read_deflections(16)

    def read_grid_with_position(self, grid=8):
        """Read once and return integer recording coordinates and fractional display coordinates."""
        axes = self._read_deflections(grid)
        middle = grid // 2
        recorded = tuple(_quantize(axis, grid) for axis in axes)
        displayed = tuple(middle + axis * (middle if axis < 0 else grid - 1 - middle) for axis in axes)
        return recorded, displayed
