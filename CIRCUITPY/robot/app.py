import time
import displayio
from microcontroller import pin
from . import config
from .behavior import Brain
from .communication.link import Link
from .display import RobotFace, init_display
from .display.robot_face import SCREEN_ROTATION
from .infrared import Hands
from .joystick.gpio_input import GPIOJoystick
from .learning import Store
from .motion import RobotMotion
from .speaker import RobotSpeaker


def screen():
    displayio.release_displays()
    display = init_display(rotation=SCREEN_ROTATION, use_backlight_pin=False, baudrate=config.SCREEN_BAUD)
    face = RobotFace(display)
    display.root_group = face.group
    return face


def stick():
    return GPIOJoystick(*(getattr(pin, 'GPIO%d' % number) for number in (
        config.STICK_X, config.STICK_Y, config.STICK_POWER)))


# Connect the shared behavior logic to the physical devices.
class Hardware:
    def __init__(self):
        self.faults = []
        self.ready = False
        self.attempted = False
        self.stick = self._make('stick', stick)
        self.hands = self._make('ir', Hands)
        self.display = self._make('screen', screen)
        self.speaker = self._make('audio', RobotSpeaker)
        self.motion = self._make('motion', RobotMotion) if config.ENABLE_MOTION and self.hands else None
        self.arm_at = time.monotonic() + config.STARTUP_DELAY

    def _make(self, name, factory):
        try:
            return factory()
        except Exception as error:
            print(name, error)
            self.faults.append(name)
            return None

    def calibrate(self):
        if not self.stick or not self.stick.ready:
            raise ValueError('not_ready')
        self.attempted = True
        try:
            self.stick.calibrate_center()
        except (OSError, ValueError):
            self.ready = False
            if 'calibration' not in self.faults:
                self.faults.append('calibration')
            raise ValueError('calibration')
        self.ready = True
        if 'calibration' in self.faults:
            self.faults.remove('calibration')

    def position(self):
        if not self.stick or not self.stick.update():
            return None
        if not self.attempted:
            try:
                self.calibrate()
            except ValueError:
                return None
        if self.ready:
            horizontal, vertical = self.stick.position()
            return (-horizontal if config.INVERT_X else horizontal, -vertical if config.INVERT_Y else vertical)

    @property
    def busy(self):
        return self.motion is not None and (not self.motion.armed or self.motion.busy)

    # Return the axis needed for this performance to its home position first.
    def prepare(self, action):
        if not self.motion:
            return True
        axis = 0 if action == 'dance' else 1
        if self.motion.angles[axis] == 0:
            return True
        if axis == 0:
            self.motion.home_yaw()
        else:
            self.motion.home_pitch()
        return False

    def move(self, command):
        if not self.motion:
            return
        if command == 'sway':
            self.motion.shake_head(config.DANCE_ANGLE, cycles=2)
        elif command in ('up', 'down'):
            self.motion.pitch_to(config.THINK_ANGLE if command == 'down' else 0)
        else:
            self.motion.yaw_to({'left': -1, 'right': 1, 'center': 0}[command] * config.FOLLOW_ANGLE)

    def face(self, name):
        if self.display:
            self.display.set_expression(name)

    def sound(self, name):
        if self.speaker:
            try:
                if name:
                    self.speaker.play(name)
                else:
                    self.speaker.stop()
            except (ValueError, OSError, RuntimeError) as error:
                print('Audio:', error)
                if 'audio' not in self.faults:
                    self.faults.append('audio')

    def stop(self):
        if self.motion:
            self.motion.stop()
        self.sound(None)

    def update(self, now):
        if self.motion:
            if not self.motion.armed and now >= self.arm_at:
                self.motion.arm()
            self.motion.update()
        if self.display:
            self.display.update()


# Sample the joystick at about 20 Hz and service other devices between samples.
def run():
    hardware = Hardware()
    try:
        brain = Brain(Store(config.MEMORY_PATH), hardware, time.monotonic())
        link = Link(brain)
        next_sample = 0
        while True:
            now = time.monotonic()
            position = None
            if now >= next_sample:
                next_sample = max(now + .04, next_sample + .05)
                position = hardware.position()
            link.poll(now, position)
            brain.tick(now, position, hardware.hands.read() if hardware.hands else 0)
            hardware.update(now)
            time.sleep(.002)
    finally:
        if hardware.motion:
            hardware.motion.deinit()
        if hardware.speaker:
            hardware.speaker.deinit()
        if hardware.stick:
            hardware.stick.deinit()
