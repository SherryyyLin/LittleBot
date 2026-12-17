from . import geometry as art

ARTWORK = art.face(
    eye=art.round_outline(22, 33, -4, 11),
    other_eye=art.round_outline(22, 17, 5),
    mouth=art.SIDE_MOUTH,
    colors=art.VIOLET,
    shine=3, gleam_y=(-16, 1),
    accents=(
        ((152, 46), (164, 35), (178, 32), (192, 36), (194, 41), (178, 38), (166, 41), (154, 51)),
    ),
)
