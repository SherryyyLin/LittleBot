from . import geometry as art

ARTWORK = art.face(
    eye=art.eye(60, 46, corners=(2, 12), tilt=(0.42, 0), offset=(2, 0)),
    mouth=art.outline(26, (5, -3, -9, -13, -14, -13, -9, -3, 5),
                      (9, 8, 7, 6, 6, 6, 7, 8, 9)),
    colors=art.RED, gap=5,
)
