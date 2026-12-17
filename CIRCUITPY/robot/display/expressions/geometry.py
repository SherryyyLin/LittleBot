"""Shared outlines and colors for vector faces.

On the 240 x 180 canvas, eyes and mouth use local centers. Positive Y points down.
Decorations use the top left as their origin. Colors: main, accent, highlight.
"""

import math


ART_WIDTH, ART_HEIGHT = 240, 180
EYE_ORIGINS = ((65, 65), (175, 65))
MOUTH_ORIGIN = (120, 131)
BACKGROUND = 0x080D17

_EYE_COLUMNS = (-1.0, -0.94, -0.80, -0.55, 0, 0.55, 0.80, 0.94, 1.0)


def _corner_inset(radius, from_edge):
    if from_edge >= radius:
        return 0.0
    return radius - math.sqrt(max(0.0, radius * radius - (radius - from_edge) ** 2))


def eye(width, height, *, corners=(12, 12), tilt=(0, 0), offset=(0, 0)):
    """corners sets the top and bottom radii; tilt slopes each edge down to the right."""
    half_width, half_height = width / 2, height / 2
    top_radius, bottom_radius = (min(half_width, max(0, radius)) for radius in corners)
    top_slant, bottom_slant = (half_height * slope for slope in tilt)
    room = max(0.0, height - abs(top_slant - bottom_slant) - 2)
    radius_sum = top_radius + bottom_radius
    if radius_sum > room:
        top_radius *= room / radius_sum
        bottom_radius *= room / radius_sum

    upper, lower = [], []
    for fraction in _EYE_COLUMNS:
        column = fraction * half_width
        inset = half_width - abs(column)
        point_x = round(offset[0] + column)
        upper.append((point_x, round(offset[1] - half_height + top_slant * fraction
                                     + _corner_inset(top_radius, inset))))
        lower.append((point_x, round(offset[1] + half_height + bottom_slant * fraction
                                     - _corner_inset(bottom_radius, inset))))
    return tuple(upper) + tuple(reversed(lower))


def _mirror_eye(profile):
    middle = len(profile) // 2
    return (tuple((-point_x, point_y) for point_x, point_y in reversed(profile[:middle]))
            + tuple((-point_x, point_y) for point_x, point_y in reversed(profile[middle:])))


def outline(half_width, upper, lower):
    """Use nine Y values per edge, from left to right, so faces can morph point by point."""
    if len(upper) != 9 or len(lower) != 9:
        raise ValueError("Expression outlines require nine samples per edge")
    columns = [round(half_width * (index - 4) / 4) for index in range(9)]
    return tuple(zip(columns, upper)) + tuple(reversed(tuple(zip(columns, lower))))


def round_outline(half_width, half_height, shift=0, straight=0):
    """Round the outline. shift moves it down; straight lengthens the straight edges."""
    profile = (0, 66, 87, 97, 100, 97, 87, 66, 0)
    heights = [max(1, straight + ((half_height - straight) * step + 50) // 100)
               for step in profile]
    return outline(half_width, [shift - size for size in heights],
                   [shift + size for size in heights])


def stroke(half_width, path, thickness):
    """Thicken a nine-point arc to draw a smile or a curved eye."""
    return outline(half_width, [point - thickness for point in path],
                   [point + thickness for point in path])


def face(*, eye, mouth, colors, other_eye=None, shine=0, pupil=0, gap=0,
         gleam_y=(-16, -16), accents=()):
    """Mirror the left eye unless other_eye supplies explicit screen coordinates."""
    if other_eye is None:
        mirrored = _mirror_eye(eye)
        other_eye = eye if mirrored == eye else mirrored
    primary, accent_color, highlight = colors
    pose = ((eye, other_eye, mouth), (shine, pupil, gap) + gleam_y, (primary, highlight))
    return pose, accents, accent_color


GRIN = outline(35, (-17,) * 9, (-14, -1, 10, 16, 19, 16, 10, -1, -14))
FROWN = stroke(21, (10, 4, -1, -5, -6, -5, -1, 4, 10), 3)
FLAT_MOUTH = round_outline(18, 4, 2)
SIDE_MOUTH = stroke(17, (0, -3, -6, -8, -6, -3, 0, 3, 5), 3)
SLEEP_ACCENTS = (
    ((180, 31), (199, 31), (199, 35), (186, 46), (199, 46), (199, 50),
     (180, 50), (180, 46), (193, 35), (180, 35)),
    ((211, 16), (225, 16), (225, 19), (216, 27), (225, 27), (225, 30),
     (211, 30), (211, 27), (220, 19), (211, 19)),
)

MINT = (0x61EBCD, 0x245D65, 0xDBFFF5)
BLUE = (0x6BB5FF, 0x2E69AE, 0xE5F5FF)
PINK = (0xFF719E, 0xAC426B, 0xFFE4EE)
RED = (0xFF7567, 0xA23D46, 0xFFE3D9)
GOLD = (0xFFD371, 0x9B653D, 0xFFF2CE)
VIOLET = (0xAC9BFF, 0x6556AF, 0xEFE9FF)
