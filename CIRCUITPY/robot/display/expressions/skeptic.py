from . import geometry as art

ARTWORK = art.face(
    eye=art.eye(60, 38, corners=(1, 14), tilt=(0.32, 0), offset=(0, 8)),
    other_eye=art.eye(60, 60, corners=(14, 14)),
    mouth=art.SIDE_MOUTH, colors=art.VIOLET,
)
