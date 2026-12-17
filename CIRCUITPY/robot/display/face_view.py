"""Build the display layers and draw the current pose as a vector face."""

import displayio
import vectorio

from .expressions import ARTWORK, ART_HEIGHT, ART_WIDTH, BACKGROUND, EYE_ORIGINS, MOUTH_ORIGIN
from .face_animation import mix, mix_color


_BLINK_WIDTH = 60
_SHINE, _INK = 1, 2


def move_shape(item, left, top):
    if item.x != left:
        item.x = left
    if item.y != top:
        item.y = top


def _resize_circle(circle, radius):
    if radius > 0 and circle.radius != radius:
        circle.radius = radius
    hidden = radius == 0
    if circle.hidden != hidden:
        circle.hidden = hidden


class _Contour:
    def __init__(self, group, palette):
        self._shape = vectorio.Polygon(pixel_shader=palette, points=[(0, 0), (1, 0), (0, 1)])
        self._shape.hidden = True
        group.append(self._shape)
        self._profile, self._scale, self._points = None, None, None

    def draw(self, profile, scale_x=1.0, scale_y=1.0):
        scale = (scale_x, scale_y)
        if profile == self._profile and scale == self._scale:
            return
        points = profile if scale == (1.0, 1.0) else tuple(
            (round(point_x * scale_x), round(point_y * scale_y)) for point_x, point_y in profile
        )
        if points != self._points:
            self._shape.points = list(points)
            self._shape.hidden = False
            self._points = points
        self._profile, self._scale = profile, scale


class FaceView:
    def __init__(self, width, height, *, show_mouth):
        self.width, self.height = width, height
        self.group = displayio.Group()
        self.background = displayio.Palette(1)
        self.background[0] = BACKGROUND
        self.group.append(vectorio.Rectangle(pixel_shader=self.background, width=width, height=height))
        self._stage = displayio.Group()
        self.group.append(self._stage)
        self.visible_size = (0, 0)
        self.expression, self.pose, self.aperture = None, None, 1.0
        self._art = displayio.Group(x=(width - ART_WIDTH) // 2, y=(height - ART_HEIGHT) // 2)
        self._art_size = (min(width, ART_WIDTH), min(height, ART_HEIGHT))
        self._eye_offset_y = 0 if show_mouth else ART_HEIGHT // 2 - EYE_ORIGINS[0][1]
        self._palette = displayio.Palette(3)
        self._palette[_INK] = BACKGROUND
        self._accents = displayio.Group()
        self._art.append(self._accents)
        self._accent_palette = displayio.Palette(1)
        self.accent_name, self.accent_strength = None, 0.0
        self._eyes = []
        for center_x, center_y in EYE_ORIGINS:
            eye = displayio.Group(x=center_x, y=center_y)
            self._art.append(eye)
            contour = _Contour(eye, self._palette)
            pupil = self._circle(eye, _INK)
            gleam = self._circle(eye, _SHINE)
            self._eyes.append((eye, contour, pupil, gleam))
        self._mouth = displayio.Group(x=MOUTH_ORIGIN[0], y=MOUTH_ORIGIN[1])
        self._mouth.hidden = not show_mouth
        self._art.append(self._mouth)
        self._mouth_contour = _Contour(self._mouth, self._palette)
        self._gap = self._circle(self._mouth, _INK)

    def vector_target(self, name):
        return self._art, self._art_size, name

    def show(self, target):
        frame, self.visible_size, self.expression = target
        if self.expression is not None:
            self.pose = ARTWORK[self.expression][0]
            self.set_accent(self.expression, 1.0)
        if not len(self._stage):
            self._stage.append(frame)
        elif self._stage[0] is not frame:
            self._stage[0] = frame

    def _circle(self, group, color):
        shape = vectorio.Circle(pixel_shader=self._palette, radius=1, color_index=color)
        shape.hidden = True
        group.append(shape)
        return shape

    def set_accent(self, name, strength):
        _, accents, accent_color = ARTWORK[name]
        if name != self.accent_name:
            while len(self._accents):
                self._accents.pop()
            for points in accents:
                self._accents.append(vectorio.Polygon(pixel_shader=self._accent_palette, points=list(points)))
            self.accent_name = name
        self.accent_strength = strength
        color = mix_color(BACKGROUND, accent_color, strength)
        if self._accent_palette[0] != color:
            self._accent_palette[0] = color
        hidden = not strength
        if self._accents.hidden != hidden:
            self._accents.hidden = hidden

    def draw(self, gaze_x, gaze_y, stretch_x, stretch_y, lift, aperture):
        self.aperture = aperture
        profiles, features, colors = self.pose
        shine, pupil_size, gap, left_glint, right_glint = features
        glint_levels = left_glint, right_glint
        for index, color in enumerate(colors):
            if self._palette[index] != color:
                self._palette[index] = color
        hidden = aperture == 0.0
        for index, (eye, contour, pupil, gleam) in enumerate(self._eyes):
            if eye.hidden != hidden:
                eye.hidden = hidden
            if hidden:
                continue
            center_x, center_y = EYE_ORIGINS[index]
            move_shape(eye, center_x + gaze_x, center_y + self._eye_offset_y + gaze_y + lift)
            profile = profiles[index]
            eye_scale_x = stretch_x
            if aperture < 1.0:
                open_width = max(1, profile[len(profile) // 2 - 1][0] - profile[0][0])
                eye_scale_x = mix(_BLINK_WIDTH / open_width, stretch_x, aperture)
            contour.draw(profile, eye_scale_x, stretch_y * aperture)
            move_shape(pupil, 0, round(-9 * aperture))
            _resize_circle(pupil, round(pupil_size * aperture))
            move_shape(gleam, round(mix(-9, -5, pupil_size / 12)), round(glint_levels[index] * aperture))
            _resize_circle(gleam, round(shine * aperture))
        if not self._mouth.hidden:
            move_shape(self._mouth, MOUTH_ORIGIN[0], MOUTH_ORIGIN[1] + lift)
            self._mouth_contour.draw(profiles[2])
            _resize_circle(self._gap, round(gap))
        move_shape(self._accents, gaze_x // 2, self._eye_offset_y + lift + gaze_y // 2)
