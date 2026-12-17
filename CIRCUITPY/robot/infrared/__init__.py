from digitalio import DigitalInOut
from microcontroller import pin
from .. import config


class Hands:
    def __init__(self):
        self.left = DigitalInOut(getattr(pin, 'GPIO%d' % config.IR_LEFT))
        self.right = DigitalInOut(getattr(pin, 'GPIO%d' % config.IR_RIGHT))
        self.left.switch_to_input()
        self.right.switch_to_input()

    # Both inputs are active low. Bit 0 represents left and bit 1 represents right.
    def read(self):
        return int(not self.left.value) + 2*int(not self.right.value)
