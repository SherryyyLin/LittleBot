# GPIO numbers for the two infrared sensors and the powered joystick.
IR_LEFT = 1
IR_RIGHT = 2
STICK_X = 9
STICK_Y = 10
STICK_POWER = 21
INVERT_X = False
INVERT_Y = False
SCREEN_BAUD = 2_000_000
# Motion targets are in degrees. A negative pitch tilts the head down.
FOLLOW_ANGLE = 18
DANCE_ANGLE = 6
THINK_ANGLE = -4
IDLE_SLEEP = 45
DEVICE_NAME = 'LittleBot'
MEMORY_PATH = '/littlebot_v6.json'
# Enable servo commands only after checking the wiring and mechanical limits.
ENABLE_MOTION = True
STARTUP_DELAY = 5.0
