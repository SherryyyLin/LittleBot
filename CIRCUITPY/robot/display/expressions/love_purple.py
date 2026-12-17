"""Reuse the heart eyes and smile from love in purple for Lani’s card."""

from . import geometry as art

PURPLE = (0xB45CFF, 0x6A2FA8, 0xF2E6FF)   # Main, shadow, highlight, as in geometry.

ARTWORK = art.face(
    eye=art.outline(31, (-15, -28, -31, -25, -15, -25, -31, -28, -15),
                    (-9, 4, 14, 24, 31, 24, 14, 4, -9)),
    mouth=art.stroke(25, (-7, 1, 7, 10, 11, 10, 7, 1, -7), 4),
    colors=PURPLE,
    shine=4,
    accents=(
        ((43, 112), (48, 106), (53, 112), (48, 118)),
        ((187, 112), (192, 106), (197, 112), (192, 118)),
    ),
)
