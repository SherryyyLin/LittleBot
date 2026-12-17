import time
import storage
import usb_cdc
import usb_hid
import usb_midi
from digitalio import DigitalInOut
from microcontroller import pin
from robot.config import IR_LEFT, IR_RIGHT


def maintenance_requested():
    with DigitalInOut(getattr(pin, 'GPIO%d' % IR_LEFT)) as left, DigitalInOut(getattr(pin, 'GPIO%d' % IR_RIGHT)) as right:
        left.switch_to_input()
        right.switch_to_input()
        time.sleep(.25)
        for index in range(20):
            if left.value or right.value:
                return False
            time.sleep(.05)
        return True


usb_hid.disable()
usb_midi.disable()
if maintenance_requested():
    usb_cdc.enable(console=True, data=False)
else:
    storage.disable_usb_drive()
    storage.remount('/', readonly=False)
    usb_cdc.enable(console=True, data=True)
