from . import geometry as art

ARTWORK = art.face(
    eye=art.eye(60, 12, corners=(5, 5), tilt=(-0.5, -0.5), offset=(0, 2)),
    other_eye=art.eye(60, 22, corners=(5, 5), tilt=(0.5, 0.5), offset=(0, 2)),
    mouth=art.round_outline(12, 8, 1),
    colors=(0xBCA9FA, 0x615286, 0xEDE4FF),
    gap=4,
    accents=art.SLEEP_ACCENTS,
)
