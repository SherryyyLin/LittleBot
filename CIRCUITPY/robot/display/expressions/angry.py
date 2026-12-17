from . import geometry as art

ARTWORK = art.face(
    eye=art.eye(60, 30, corners=(2, 18), tilt=(0.3, 0), offset=(3, 0)),
    mouth=art.round_outline(21, 5, 2),
    colors=art.RED,
    accents=(
        ((204, 34), (210, 22), (214, 24), (209, 36)),
        ((214, 42), (225, 35), (227, 39), (216, 46)),
    ),
)
