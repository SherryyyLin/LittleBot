from . import geometry as art

ARTWORK = art.face(
    eye=art.eye(60, 34, corners=(1, 22), offset=(-4, 4)),
    other_eye=art.eye(60, 18, corners=(1, 14), offset=(4, 0)),
    mouth=art.FLAT_MOUTH, colors=art.VIOLET,
)
