from . import geometry as art

ARTWORK = art.face(
    eye=art.eye(54, 24, corners=(12, 10), tilt=(0.25, -0.25), offset=(0, 6)),
    mouth=art.stroke(22, (-5, -1, 3, 6, 8, 8, 5, 1, -5), 3), colors=art.PINK,
)
