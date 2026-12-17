from . import geometry as art

ARTWORK = art.face(
    eye=art.eye(32, 30, corners=(7, 7), offset=(-6, 0)),
    other_eye=art.eye(53, 53, corners=(12, 12), offset=(-12, 4)),
    mouth=art.FLAT_MOUTH, colors=art.BLUE,
)
