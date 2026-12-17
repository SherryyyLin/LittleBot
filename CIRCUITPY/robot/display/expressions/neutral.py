from . import geometry as art

ARTWORK = art.face(
    eye=art.eye(60, 60),
    mouth=art.stroke(19, (-4, 1, 5, 7, 8, 7, 5, 1, -4), 3),
    colors=art.MINT,
    accents=(
        ((38, 111), (55, 111), (57, 114), (55, 116), (38, 116), (36, 114)),
        ((185, 111), (202, 111), (204, 114), (202, 116), (185, 116), (183, 114)),
    ),
)
