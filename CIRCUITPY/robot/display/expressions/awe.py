from . import geometry as art

ARTWORK = art.face(
    eye=art.eye(67, 53, corners=(18, 18), tilt=(-0.1, 0.14), offset=(-2, 0)),
    mouth=art.round_outline(13, 19, -3), colors=art.GOLD, gap=7,
)
