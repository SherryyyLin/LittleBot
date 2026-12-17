BCLK_GPIO = 39
LRC_GPIO = 40
DIN_GPIO = 42
DEFAULT_VOLUME = 60
AUDIO_DIRECTORY = '/robot/speaker/assets'
DEFAULT_SOUND = 'ding'
AUDIO_FILES = {name: 'knn_' + name + '.wav' for name in (
    'listen', 'learn', 'blip', 'ding', 'unknown', 'clear', 'forget'
)}
for name in ('dance', 'nap'):
    AUDIO_FILES[name] = name + '.wav'
