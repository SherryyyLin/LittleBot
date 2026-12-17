"""Find and load BMP files named after facial expressions."""

import os

import displayio

from .expressions import ARTWORK, EXPRESSIONS, EXPRESSION_ALIASES


ASSET_DIRECTORY = "/robot/display/assets/robot_faces"
_ASSET_NAME_CHARS = "abcdefghijklmnopqrstuvwxyz0123456789_"


def valid_name(name):
    return isinstance(name, str) and bool(name) and all(
        character in _ASSET_NAME_CHARS for character in name
    )


def available_expressions(asset_directory):
    if not asset_directory:
        return EXPRESSIONS
    try:
        files = os.listdir(asset_directory)
    except OSError:
        return EXPRESSIONS
    extra = sorted(
        filename[:-4] for filename in files
        if filename.endswith(".bmp") and valid_name(filename[:-4])
        and filename[:-4] not in ARTWORK and filename[:-4] not in EXPRESSION_ALIASES
    )
    return EXPRESSIONS + tuple(extra)


def load_bitmap(asset_directory, name, width, height):
    if not asset_directory:
        raise ValueError("Unknown expression: " + name)
    path = asset_directory.rstrip("/") + "/" + name + ".bmp"
    try:
        bitmap = displayio.OnDiskBitmap(path)
    except OSError as error:
        if error.args and error.args[0] == 2:
            raise ValueError("Unknown expression: " + name)
        raise
    if bitmap.width > width or bitmap.height > height:
        raise ValueError("Expression bitmap is larger than the display: " + path)
    frame = displayio.Group()
    frame.append(displayio.TileGrid(
        bitmap, pixel_shader=bitmap.pixel_shader,
        x=(width - bitmap.width) // 2, y=(height - bitmap.height) // 2,
    ))
    return frame, (bitmap.width, bitmap.height), None
