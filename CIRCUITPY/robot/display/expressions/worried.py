from . import geometry as art

ARTWORK = art.face(
    eye=art.eye(60, 52, corners=(11, 15), tilt=(-0.22, 0)),
    other_eye=art.eye(60, 36, corners=(10, 14), tilt=(0.14, 0)),
    mouth=art.FROWN, colors=art.BLUE,
)
