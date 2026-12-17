from . import geometry as art

ARTWORK = art.face(
    eye=art.eye(60, 60, corners=(18, 12), tilt=(-0.15, 0), offset=(4, 0)),
    mouth=art.round_outline(14, 15), colors=art.BLUE, gap=6,
)
