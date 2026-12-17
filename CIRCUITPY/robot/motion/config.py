"""Servo settings. Restart after edits. Calibrate these defaults with the load detached.

YAW turns the head horizontally. PITCH tilts it vertically. MIN/MAX set software limits.
HOME must lie within those limits. SPEED_DPS caps the command rate in degrees per second.
To change the return position, adjust HOME_DEG alone, not the limits or PWM calibration.

Measure ZERO_US at zero degrees and US_PER_DEG as the pulse change per degree.
Toggle REVERSED to flip direction. Before fitting the horn, verify positional control
and calibrate zero, direction, and scale. Check for binding and pinched wires on small moves.
Increase limits only after testing. Both SETTLE_S delays keep the other axis locked.
"""

YAW_GPIO = 8
PITCH_GPIO = 18

YAW_MIN_DEG = -30.0  # Lower yaw limit in degrees. Range increased from +/-15 to +/-30 on 2026-12-09.
YAW_MAX_DEG = 30.0  # Upper yaw limit in degrees.
YAW_HOME_DEG = 0.0  # Initial and return yaw angle, within the limits.
YAW_SPEED_DPS = 15.0  # Maximum yaw command rate in degrees per second.

PITCH_MIN_DEG = -8.0  # Lower pitch limit in degrees.
PITCH_MAX_DEG = 8.0  # Upper pitch limit in degrees.
PITCH_HOME_DEG = 0.0  # Initial and return pitch angle, within the limits.
PITCH_SPEED_DPS = 2.4  # Maximum pitch command rate in degrees per second.

YAW_ZERO_US = 1500.0  # Pulse width in microseconds at zero yaw.
YAW_US_PER_DEG = 11.1  # Positive change in pulse width per degree of yaw, in microseconds.
YAW_REVERSED = False  # True reverses yaw. Direction changed after a hardware test; retest pending.

PITCH_ZERO_US = 1500.0  # Pulse width in microseconds at zero pitch.
PITCH_US_PER_DEG = 10.0  # Positive change in pulse width per degree of pitch, in microseconds.
PITCH_REVERSED = False  # Set to True to reverse pitch.

STARTUP_SETTLE_S = 0.75  # Seconds to settle after each axis first receives a home command.
WAYPOINT_SETTLE_S = 0.25  # Seconds to settle at a target or after a stop.
