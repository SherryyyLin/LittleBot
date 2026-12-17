from . import geometry as art

ARTWORK = art.face(
    eye=art.stroke(28, (-3, 0, 2, 3, 4, 3, 2, 0, -3), 2),
    mouth=art.round_outline(8, 6, 2),
    colors=art.VIOLET,
    gap=2,
    accents=art.SLEEP_ACCENTS,
)
