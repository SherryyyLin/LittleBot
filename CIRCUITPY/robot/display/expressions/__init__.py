"""Index built-in faces. Each expression has its own module of the same name."""

from . import (
    angry, annoyed, awe, confused, coquette, focused, frustrated, furious,
    glee, happy, love, love_purple, neutral, sad, scared, skeptic, sleep, sleepy, squint,
    surprised, suspicious, unimpressed, worried,
)
from .geometry import ART_HEIGHT, ART_WIDTH, BACKGROUND, EYE_ORIGINS, MOUTH_ORIGIN

EXPRESSION_ALIASES = {"normal": "neutral"}
_PRESETS = (
    ("neutral", neutral.ARTWORK),
    ("happy", happy.ARTWORK),
    ("love", love.ARTWORK),
    ("love_purple", love_purple.ARTWORK),
    ("sad", sad.ARTWORK),
    ("angry", angry.ARTWORK),
    ("surprised", surprised.ARTWORK),
    ("sleepy", sleepy.ARTWORK),
    ("sleep", sleep.ARTWORK),
    ("confused", confused.ARTWORK),
    ("glee", glee.ARTWORK),
    ("worried", worried.ARTWORK),
    ("focused", focused.ARTWORK),
    ("annoyed", annoyed.ARTWORK),
    ("skeptic", skeptic.ARTWORK),
    ("frustrated", frustrated.ARTWORK),
    ("unimpressed", unimpressed.ARTWORK),
    ("suspicious", suspicious.ARTWORK),
    ("squint", squint.ARTWORK),
    ("furious", furious.ARTWORK),
    ("scared", scared.ARTWORK),
    ("awe", awe.ARTWORK),
    ("coquette", coquette.ARTWORK),
)
EXPRESSIONS = tuple(name for name, _ in _PRESETS)
ARTWORK = dict(_PRESETS)
del _PRESETS
