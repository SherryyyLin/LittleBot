from . import geometry as art

ARTWORK = art.face(
    eye=art.eye(60, 8, corners=(0, 6)),
    other_eye=art.eye(60, 18, corners=(0, 14)),
    mouth=art.SIDE_MOUTH, colors=art.RED,
)
