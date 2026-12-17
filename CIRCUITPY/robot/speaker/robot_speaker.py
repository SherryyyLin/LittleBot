"""Play audio through the MAX98357A using CircuitPython I2S.

Based on the CircuitPython Tip Sheet examples for WAV playback and DAC output:
    audio = audiobusio.I2SOut(bit_clock, word_select, data)
    wave = WaveFile(open(filename, "rb"))
    audio.play(wave)
Send WAV samples directly to the amplifier without an audiomixer stage.
Set volume when generating the WAV files in robot/speaker/assets/, not during playback.
"""

from . import config


class RobotSpeaker:
    """Play WAV files through the MAX98357A. Initialization is silent."""

    def __init__(self):
        try:
            from audiobusio import I2SOut
            from audiocore import WaveFile
            from microcontroller import pin
        except ImportError:
            raise RuntimeError("Use CircuitPython with audiobusio and audiocore")

        self._wave_file = WaveFile
        self._file = None
        self._volume = config.DEFAULT_VOLUME

        pins = []
        for number in (config.BCLK_GPIO, config.LRC_GPIO, config.DIN_GPIO):
            gpio = getattr(pin, "GPIO" + str(number), None)
            if gpio is None or gpio in pins:
                raise ValueError("invalid or duplicate speaker GPIO: " + str(number))
            pins.append(gpio)
        # Tip Sheet pin names: bit_clock = BCLK, word_select = LRC, data = DIN.
        self.audio = I2SOut(bit_clock=pins[0], word_select=pins[1], data=pins[2])

    @property
    def volume(self):
        return self._volume

    def set_volume(self, percent):
        """Retain the legacy interface. The WAV file sets the playback level."""
        self._volume = percent

    @property
    def is_playing(self):
        return self.audio is not None and self.audio.playing

    def play(self, name=None):
        """Play a WAV registered in speaker/config.py once and return immediately."""
        if self.audio is None:
            raise RuntimeError("speaker is deinitialized")
        if name is None:
            name = config.DEFAULT_SOUND
        if not isinstance(name, str) or name not in config.AUDIO_FILES:
            raise ValueError("unknown speaker sound: " + str(name))
        self.stop()
        path = config.AUDIO_DIRECTORY.rstrip("/") + "/" + config.AUDIO_FILES[name]
        self._file = open(path, "rb")
        try:
            self.audio.play(self._wave_file(self._file))
        except BaseException:
            self.stop()
            raise

    def play_and_wait(self, name=None, while_playing=None):
        """Wait for playback to finish using the Tip Sheet’s while audio.playing loop.

        Call while_playing repeatedly to keep animations or motor updates running.
        """
        self.play(name)
        while self.audio.playing:
            if while_playing is not None:
                while_playing()
        self.stop()

    def stop(self):
        """Stop playback and close the file. Keep I2S ready for the next sound."""
        if self.audio is not None and self.audio.playing:
            self.audio.stop()
        if self._file is not None:
            self._file.close()
            self._file = None

    def deinit(self):
        """Stop playback and release I2S and its pins."""
        if self.audio is not None:
            self.stop()
            self.audio.deinit()
            self.audio = None
