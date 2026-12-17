from . import geometry as art

ARTWORK = art.face(
    eye=art.eye(60, 24, corners=(10, 5), tilt=(0.2, 0), offset=(0, 4)),
    other_eye=art.eye(60, 34, corners=(12, 5)),
    mouth=art.SIDE_MOUTH, colors=art.MINT,
)
