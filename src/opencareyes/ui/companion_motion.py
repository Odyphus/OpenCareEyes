"""Joint animation for the two bundled companions. No timer or app state here.

All layers use a 384 px stage. A pose holds joint angles, not rendered frames.
Only a switch loads the artwork. Cursor offsets never leave this renderer.
"""

from __future__ import annotations

from dataclasses import dataclass, fields
import math
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPolygonF,
)
from PySide6.QtSvg import QSvgRenderer

from opencareyes.constants import BASE_DIR

ROOT = Path(BASE_DIR)
FORMAT = QImage.Format_ARGB32_Premultiplied
CONTINUOUS = {"idle", "sleep", "move", "look_cursor", "drag_hold"}
ACTIVE = CONTINUOUS | {
    "play",
    "click_reaction",
    "drag_release",
    "yawn",
    "rest_prompt",
    "edge_paw",
    "right_click_reaction",
}


def _smooth(value: float) -> float:
    x = min(1.0, max(0.0, value))
    return x * x * (3 - 2 * x)


def _hold(t: float, start: float, end: float, ease: float) -> float:
    return _smooth((t - start) / ease) * _smooth((end - t) / ease)


@dataclass(slots=True)
class Pose:
    lift: float = 0.0
    tilt: float = 0.0
    head: float = 0.0
    tail: float = 0.0
    left: float = 0.0
    right: float = 0.0
    stride: float = 0.0
    shut: float = 0.0
    smile: float = 0.0
    reach: float = 0.0
    throw: float = 0.0
    sparkle: float = 0.0
    sleep: float = 0.0
    gaze_x: float = 0.0
    gaze_y: float = 0.0

    def mix(self, other: Pose, alpha: float) -> Pose:
        return Pose(
            *(getattr(self, name) * (1 - alpha) + getattr(other, name) * alpha for name in AXES)
        )


AXES = tuple(field.name for field in fields(Pose))


def pose_at(action: str, seconds: float, elapsed: float, length: float) -> Pose:
    """Secondary motion keeps its own phase across attention and interaction."""
    u = min(1.0, elapsed / max(length, 0.01))
    wave = math.sin(seconds * math.tau / 3.4)
    blink = seconds % 5.7
    pose = Pose(
        lift=2.6 * wave,
        head=1.8 * math.sin(seconds * 1.55),
        tail=5.7 * math.sin(seconds * 2.2 - 0.45),
        left=1.6 * wave,
        right=-1.6 * wave,
        shut=max(_hold(blink, 1.8, 2.06, 0.105), _hold(blink, 4.9, 5.14, 0.1)),
    )
    if action == "sleep":
        pose.sleep = pose.shut = 1.0
        pose.head = -13 + wave
        pose.lift -= 8
        pose.tail *= 0.24
        pose.left, pose.right = -15, 15
    elif action == "move":
        phase = math.tau * elapsed / 0.64
        pose.stride = math.sin(phase)
        pose.lift = 5 * abs(pose.stride)
        pose.tilt = 3.2 * pose.stride
        pose.head = -2 * pose.stride
        pose.left = 20 * pose.stride
        pose.right = -pose.left
        pose.tail = 8 * math.sin(phase - 0.68)
    elif action == "drag_hold":
        pose.tilt = math.cos(elapsed * 5.7) * 7.5
        pose.stride = math.sin(elapsed * 7.4) * 0.75
        pose.left, pose.right = 54 + pose.tilt, -54 + pose.tilt
        pose.smile = 0.6
    elif action == "drag_release":
        recoil = math.sin(3.4 * math.pi * u) * (1 - u) ** 2
        pose.lift -= 18 * recoil
        pose.tail += 14 * recoil
        pose.head += 10 * recoil
        pose.left += 22 * recoil
        pose.right -= 22 * recoil
    elif action == "click_reaction":
        affection = _hold(u, 0.02, 0.96, 0.21)
        pose.shut = max(pose.shut, affection)
        pose.head += affection * (8 + 5 * math.sin(u * math.tau))
        pose.lift += affection * (3 - 6 * math.sin(u * math.tau * 2))
        pose.left -= 7 * affection
        pose.right += 7 * affection
        pose.tail += 5 * math.sin(u * 13) * affection
        pose.sparkle = pose.smile = affection
    elif action == "play":
        pose.reach = _hold(u, 0.03, 0.96, 0.21)
        pose.throw = 2 * min(1.0, max(0.0, (u - 0.22) / 0.56))
        bite = _hold(u, 0.26, 0.63, 0.14)
        pose.head += pose.reach * (-5 + 6 * math.sin(u * math.tau * 2))
        pose.shut = max(pose.shut, bite)
        pose.lift += pose.reach * (4 * math.sin(u * 17) - 4 * bite)
        pose.left -= 16 * pose.reach
        pose.right += 16 * pose.reach
        pose.tail += 5 * math.sin(15 * u) * pose.reach
        pose.smile = pose.reach
        pose.sparkle = _hold(u, 0.51, 0.96, 0.17)
    elif action == "yawn":
        stretch = _hold(u, 0.01, 1, 0.35)
        pose.left, pose.right = 101 * stretch, -101 * stretch
        pose.lift += 10 * stretch
        pose.head -= 9 * stretch
        pose.shut = pose.smile = stretch
    elif action in {"edge_paw", "right_click_reaction", "rest_prompt"}:
        wave_arm = _hold(u, 0, 1, 0.24)
        pose.left = wave_arm * (103 + 19 * math.sin(6 * math.pi * u))
        pose.head += 8 * wave_arm
        pose.smile = wave_arm
        pose.sparkle = wave_arm
    return pose


class CompanionRig:
    """An in-memory rig using only first-party, fixed resource locations."""

    def __init__(self, pet_id: str):
        self.pet_id = pet_id
        self.parts: dict[str, tuple[QImage, QRectF]] = {}
        self.current = self.origin = Pose()
        self.target = (0.0, 0.0)
        self.gaze = (0.0, 0.0)
        self.seconds = self.elapsed = 0.0
        self.action = "idle"
        self.length = 1.0
        self.extent = 384
        if pet_id == "tide_whale":
            self._load_whale()
        else:
            self._load_ferret()

    def _load_whale(self):
        art = QSvgRenderer(str(ROOT / "assets/motion/xiaoxi.svg"))
        for part in (
            "tail",
            "boot",
            "coat",
            "sleeve",
            "backHair",
            "face",
            "fringe",
            "lock",
            "cap",
            "pin",
            "rice",
            "mitt",
        ):
            if not art.elementExists(part):
                raise ValueError("Missing companion layer: " + part)
            rect = art.boundsOnElement(part)
            image = QImage(math.ceil(rect.width() * 1.5), math.ceil(rect.height() * 1.5), FORMAT)
            image.fill(Qt.transparent)
            with QPainter(image) as painter:
                painter.setRenderHint(QPainter.Antialiasing)
                art.render(painter, part, QRectF(image.rect()))
            self.parts[part] = image, rect

    def _load_ferret(self):
        sheet = QImage(str(ROOT / "artwork/companion/rig-parts.png"))
        if sheet.width() != 1536 or sheet.height() != 1024:
            raise ValueError("Missing ferret joint sheet")
        parts = {
            "head": ((48, 36, 316, 272), (48, 17, 232, 200)),
            "half": ((410, 36, 332, 272), (44, 17, 240, 200)),
            "closed": ((790, 36, 336, 272), (44, 17, 240, 200)),
            "body": ((60, 342, 278, 322), (74, 155, 180, 200)),
            "tail": ((414, 382, 349, 266), (175, 190, 192, 146)),
            "paw": ((882, 389, 149, 229), (105, 207, 62, 96)),
            "foot": ((102, 828, 178, 112), (81, 324, 80, 50)),
        }
        for name, (clip, box) in parts.items():
            self.parts[name] = sheet.copy(*clip).convertToFormat(FORMAT), QRectF(*box)

    @property
    def resident_bytes(self) -> int:
        return sum(part.sizeInBytes() for part, _ in self.parts.values())

    def begin(self, name: str, duration: float):
        self.origin = self.current
        self.action, self.length = name, duration
        self.elapsed = 0.0

    def interval(self) -> int:
        # Wake only for the current movement. Sleep and a stationary pointer
        # do not need the interactive rate.
        if self.elapsed < 0.24 or self.action not in {"idle", "sleep", "look_cursor"}:
            return 33
        if self.action == "sleep":
            return 160
        if math.dist(self.target, self.gaze) > 0.02 and self.action == "look_cursor":
            return 33
        t = self.seconds % 5.7
        return 40 if 1.69 < t < 2.09 or 4.77 < t < 5.17 else 83

    def advance(self, delta: float) -> QImage:
        self.elapsed += delta
        self.seconds += delta
        pose = pose_at(self.action, self.seconds, self.elapsed, self.length)
        target = self.target if self.action == "look_cursor" else (0.0, 0.0)
        k = 1 - math.exp(-12 * delta)
        x, y = self.gaze = tuple(a + (b - a) * k for a, b in zip(self.gaze, target))
        pose.gaze_x, pose.gaze_y = x, y
        pose.head += 5.5 * x
        pose.tilt += 2.2 * x
        pose.lift -= 2 * y
        self.current = self.origin.mix(pose, _smooth(self.elapsed / 0.16))
        return self.render(self.current)

    def _part(self, painter, name, pivot=(0, 0), angle=0.0, offset=(0, 0), mirror=0):
        image, rect = self.parts[name]
        painter.save()
        painter.translate(*offset)
        painter.translate(*pivot)
        painter.rotate(angle)
        painter.translate(-pivot[0], -pivot[1])
        if mirror:
            painter.translate(mirror * 2, 0)
            painter.scale(-1, 1)
        painter.drawImage(rect, image)
        painter.restore()

    def render(self, pose: Pose) -> QImage:
        image = QImage(self.extent, self.extent, FORMAT)
        image.fill(Qt.transparent)
        with QPainter(image) as p:
            p.setRenderHint(QPainter.Antialiasing)
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            p.scale(self.extent / 384, self.extent / 384)
            p.translate(16, 16)
            p.scale(352 / 384, 352 / 384)
            if self.pet_id == "tide_whale":
                self._whale(p, pose)
            else:
                self._ferret(p, pose)
            if pose.sparkle > 0.05:
                p.setOpacity(pose.sparkle)
                p.setPen(QPen(QColor("#915425"), 2.5))
                p.setBrush(QColor("#ffde68"))
                for x, y, size in [(48, 95, 14), (322, 58, 15), (343, 91, 8)]:
                    r = size * (0.65 + 0.35 * pose.sparkle)
                    y -= 8 * pose.sparkle
                    p.drawPolygon(
                        QPolygonF(
                            [
                                QPointF(x + a * r, y + b * r)
                                for a, b in (
                                    (0, -1.4),
                                    (0.3, -0.28),
                                    (1, 0),
                                    (0.3, 0.28),
                                    (0, 1.4),
                                    (-0.3, 0.28),
                                    (-1, 0),
                                    (-0.3, -0.28),
                                )
                            ]
                        )
                    )
        return image

    def _ferret(self, p, s):
        part = self._part
        p.translate(164, 327)
        p.rotate(s.tilt)
        p.translate(-164, -327)
        part(p, "tail", (215, 286), s.tail, (0, -s.lift * 0.25))
        for side in (1, -1):
            part(
                p,
                "foot",
                offset=(side * s.stride * 9, -max(0, s.stride * side) * 14),
                mirror=164 if side < 0 else 0,
            )
        part(p, "body", offset=(0, -s.lift * 0.6))
        # The ball passes from paw to paw under a constant vertical acceleration.
        t = s.throw
        flight = t if t < 1 else 2 - t
        catch = 4 * flight * (1 - flight)
        arm = s.reach * (34 + 13 * catch)
        part(p, "paw", (120, 222), s.left + arm, (0, -s.lift * 0.76))
        part(p, "paw", (208, 222), s.right - arm, (0, -s.lift * 0.76), mirror=164)
        if s.reach > 0.01:
            p.save()
            p.translate(113 + 102 * flight, 286 - 55 * catch - s.lift)
            p.scale(s.reach, s.reach)
            p.rotate(300 * t)
            ball = QLinearGradient(0, -22, 0, 22)
            ball.setColorAt(0, QColor("#cffd8d"))
            ball.setColorAt(1, QColor("#4fbb85"))
            p.setBrush(ball)
            p.setPen(QPen(QColor("#265d53"), 3))
            p.drawEllipse(QPointF(), 22, 22)
            p.setPen(QPen(QColor("#fffdc4"), 4))
            p.drawLine(-19, -7, 19, -7)
            p.restore()
        head = "closed" if s.shut > 0.68 else "half" if s.shut > 0.24 else "head"
        part(p, head, (164, 182), s.head, (s.gaze_x * 5, s.gaze_y * 5 - s.lift))

    def _whale(self, p, s):
        part = self._part
        p.translate(192, 300)
        p.rotate(s.tilt)
        p.translate(-192, -300)
        part(p, "tail", (250, 301), s.tail * 0.78, (-4, -s.lift * 0.35))
        for side in (1, -1):
            part(
                p,
                "boot",
                (192 - side * 24, 302),
                s.stride * side * 13,
                (0, -max(0, side * s.stride) * 18),
                192 if side < 0 else 0,
            )
        p.translate(0, -s.lift * 0.7)
        part(p, "backHair", (192, 159), 0.55 * s.head + 0.22 * s.tail)
        part(p, "coat")
        p.save()
        p.translate(192 + s.gaze_x * 4, 202 + s.gaze_y * 3 - s.lift * 0.3)
        p.rotate(s.head)
        p.translate(-192, -202)
        for name in ("face", "fringe"):
            part(p, name)
        part(p, "lock", (102, 128), s.tail * 0.45)
        part(p, "lock", (282, 128), s.tail * 0.45, mirror=192)
        part(p, "pin")
        part(p, "cap", (146, 58), s.tail * 0.24)
        self._expression(p, s)
        p.restore()
        if s.reach <= 0.001:
            part(p, "sleeve", (148, 230), s.left * 0.79)
            part(p, "sleeve", (236, 230), s.right * 0.79, mirror=192)
            return

        # Rotate the forearm from the elbow. One opaque hand per side stays
        # attached while the shoulders carry the snack up to the mouth.
        r = s.reach
        lift = -8 * s.shut * r
        ink = QColor("#1c3267")
        pearl = QLinearGradient(140, 223, 127, 276)
        pearl.setColorAt(0, QColor("#ffffff"))
        pearl.setColorAt(1, QColor("#bfdeff"))
        dx = -18 * (1 - r)
        dy = -2 * (1 - r) + lift
        for side in (1, -1):
            p.save()
            if side < 0:
                p.translate(384, 0)
                p.scale(-1, 1)
            shoulder = QPainterPath(QPointF(155, 224))
            shoulder.cubicTo(129, 210, 119 + dx, 238, 117 + dx, 266 + dy)
            shoulder.quadTo(142 + dx, 283 + dy, 152, 255 + dy)
            p.setPen(QPen(ink, 4.3, Qt.SolidLine, Qt.RoundCap))
            p.setBrush(pearl)
            p.drawPath(shoulder)
            p.restore()
        p.save()
        p.translate(192, 250 + 46 * (1 - r) + lift)
        p.scale(r, r)
        p.translate(-192, -250)
        part(p, "rice", (192, 245), s.head * 0.6)
        p.restore()
        swing = 148 * (1 - r)
        part(p, "mitt", (131, 268), swing, (dx, dy))
        part(p, "mitt", (253, 268), -swing, (-dx, dy), mirror=192)

    @staticmethod
    def _expression(p, s):
        ink = QColor("#19264f")
        for x in (147, 237):
            p.save()
            p.translate(x, 166)
            p.setPen(QPen(ink, 5.2, Qt.SolidLine, Qt.RoundCap))
            lash = QPainterPath()
            if s.shut > 0.80:
                lash.moveTo(-14, 4)
                lash.quadTo(0, 4 + (12 if s.sleep else -16), 14, 4)
                p.drawPath(lash)
            else:
                p.scale(1, 1 - s.shut)
                iris = QLinearGradient(0, -18, 0, 18)
                iris.setColorAt(0, QColor("#142554"))
                iris.setColorAt(0.58, QColor("#286eda"))
                iris.setColorAt(1, QColor("#66f4fa"))
                p.setBrush(iris)
                p.translate(s.gaze_x * 5, s.gaze_y * 4)
                p.drawEllipse(QPointF(), 14, 18)
                p.setPen(Qt.NoPen)
                p.setBrush(ink)
                p.drawEllipse(QPointF(0, -3), 8, 12)
                p.setBrush(QColor("#ffffff"))
                p.drawEllipse(QPointF(-5, -9), 5.5, 5.5)
                p.drawEllipse(QPointF(6, 7), 2.8, 2.8)
                p.setBrush(Qt.NoBrush)
                p.setPen(QPen(ink, 5.5, Qt.SolidLine, Qt.RoundCap))
                lash.moveTo(-16, -10)
                lash.quadTo(0, -27, 16, -10)
                p.drawPath(lash)
            p.restore()
        p.setPen(QPen(QColor("#793448"), 3.8, Qt.SolidLine, Qt.RoundCap))
        p.setBrush(QColor("#ff9b97"))
        lip = QPainterPath()
        lip.moveTo(182, 197)
        lip.quadTo(192, 206 + 14 * s.smile, 202, 197)
        if s.smile > 0.18:
            lip.quadTo(192, 199, 182, 197)
        p.drawPath(lip)
