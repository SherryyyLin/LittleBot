from . import geometry as art

ARTWORK = art.face(
    eye=art.eye(67, 67, corners=(24, 24), offset=(2, 0)),
    mouth=art.round_outline(17, 22, -4),
    colors=art.GOLD,
    gap=9,
)
