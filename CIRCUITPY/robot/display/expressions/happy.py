from . import geometry as art

ARTWORK = art.face(
    eye=art.eye(60, 14, corners=(14, 0)),
    mouth=art.GRIN,
    colors=(0xA3F57D, 0x356A4B, 0xE9FFD6),
    accents=(
        ((54, 101), (75, 101), (75, 106), (54, 106)),
        ((165, 101), (186, 101), (186, 106), (165, 106)),
    ),
)
