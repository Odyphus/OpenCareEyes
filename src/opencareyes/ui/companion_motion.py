"""Joint animation for the default ferret. No timer or app state here.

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
    QRadialGradient,
    QPen,
    QPolygonF,
)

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
    mouth: float = 0.0
    affection: float = 0.0
    snooze: float = 0.0
    glance: float = 0.0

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
    if action == "idle":
        # A short look around, then a paw to the cheek. No busy constant looping.
        cycle = seconds % 15.2
        look = _hold(cycle, 2.7, 5.0, .58) - .62 * _hold(cycle, 6.7, 8.2, .47)
        touch = _hold(cycle, 11.6, 13.2, .46)
        pose.glance = look
        pose.head += 7 * look - 8 * touch
        pose.tilt += 1.8 * look
        pose.tail += 5 * look + touch * 9 * math.sin(seconds * 8)
        pose.left += (153 + 10 * math.sin(seconds * 13)) * touch
        pose.shut = max(pose.shut, _hold(cycle, 12.1, 12.8, .18))
        pose.smile = touch
    elif action == "sleep":
        pose.snooze = seconds / 3.4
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
        pose.affection = _hold(u, .08, .98, .22)
        pose.mouth = _hold(u, .22, .86, .15) * .48
    elif action == "play":
        pose.reach = _hold(u, 0.03, 0.96, 0.21)
        pose.throw = 2 * min(1.0, max(0.0, (u - 0.22) / 0.56))
        flight = 1 - abs(1 - pose.throw)
        airborne = 4 * flight * (1 - flight)
        pose.glance = pose.reach * (flight * 2 - 1)
        pose.head += 8 * pose.glance
        pose.tilt += 3 * pose.glance
        pose.lift += pose.reach * (10 * airborne - 6)
        pose.left -= 16 * pose.reach
        pose.right += 16 * pose.reach
        pose.tail += 8 * math.sin(15 * u) * pose.reach
        pose.smile = pose.reach
        pose.sparkle = _hold(u, 0.73, 0.99, 0.09)
    elif action == "yawn":
        stretch = _hold(u, 0.02, .98, .32)
        pose.left, pose.right = 134 * stretch, -134 * stretch
        pose.lift += 13 * stretch - 6 * math.sin(2 * math.pi * u)
        pose.head -= 5 * stretch
        pose.shut = pose.smile = stretch
        pose.mouth = _hold(u, .17, .87, .26)
    elif action == "right_click_reaction":
        curious = _hold(u, 0, 1, .28)
        pose.head -= 12 * curious
        pose.glance = -.86 * curious
        pose.mouth = .42 * curious
        pose.right -= 51 * curious
        pose.tail -= 7 * curious
    elif action == "edge_paw":
        reach = _hold(u, 0, 1, .26)
        pose.right -= reach * (86 + 15 * math.sin(6 * math.pi * u))
        pose.tilt += 4 * reach
        pose.head -= 6 * reach
        pose.glance = reach
    elif action == "rest_prompt":
        wave_arm = _hold(u, 0, 1, 0.24)
        pose.left = wave_arm * (120 + 22 * math.sin(6 * math.pi * u))
        pose.head += 8 * wave_arm
        pose.smile = wave_arm
        pose.sparkle = wave_arm
        pose.mouth = wave_arm * .46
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
        if pet_id != "snow_ferret":
            raise ValueError("Only the default ferret has an articulated rig")
        self._load_ferret()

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
            "curled": ((784, 679, 360, 307), (14, 72, 356, 304)),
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
        if self.action == "idle" and 11.55 < self.seconds % 15.2 < 13.28:
            return 40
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
            if pose.sleep >= .5:
                self._curl_up(p, pose)
            else:
                p.save()
                self._ferret(p, pose)
                p.restore()
            if pose.affection > .02:
                self._heart(p, pose.affection)
            if pose.sparkle > 0.05:
                p.setOpacity(pose.sparkle)
                p.setPen(QPen(QColor("#915425"), 2.5))
                p.setBrush(QColor("#ffde68"))
                for x, y, size in [(41, 95, 12), (309, 130, 10), (329, 101, 6)]:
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

    def _curl_up(self, p, s):
        # The sleeping key pose already includes its tail and paws. Raise only
        # the shoulders during a breath, keeping the resting contour planted.
        p.save()
        p.translate(0, 368)
        p.scale(1, 1 + (s.lift + 8) / 195)
        p.translate(0, -368)
        self._part(p, "curled")
        p.restore()
        for shift in (0, .5):
            phase = (s.snooze + shift) % 1
            p.save()
            p.translate(115 - 34 * phase, 153 - 72 * phase)
            p.scale(.7 + phase * .6, .7 + phase * .6)
            p.setOpacity(math.sin(phase * math.pi))
            z = QPolygonF([QPointF(-8, -9), QPointF(8, -9), QPointF(-8, 9), QPointF(8, 9)])
            for color, width in (("#34456f", 7), ("#c9eeff", 3.5)):
                p.setPen(QPen(QColor(color), width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                p.drawPolyline(z)
            p.restore()

    @staticmethod
    def _heart(p, strength):
        p.save()
        p.translate(310, 82 - 25 * strength)
        p.scale(strength, strength)
        p.rotate(12)
        shape = QPainterPath(QPointF(0, 21))
        shape.cubicTo(-46, -10, -12, -33, 0, -12)
        shape.cubicTo(12, -33, 46, -10, 0, 21)
        p.setPen(QPen(QColor("#9b415b"), 3))
        p.setBrush(QColor("#ff8b9d"))
        p.drawPath(shape)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#ffe4ed"))
        p.drawEllipse(QPointF(-13, -9), 4, 3)
        p.restore()

    def _face(self, p, s):
        p.save()
        x = max(-1., min(1., s.gaze_x + s.glance))
        p.translate(164 + 5 * x, 182 + s.gaze_y * 5 - s.lift)
        p.rotate(s.head)
        p.translate(-164, -182)
        # End the head at the natural jawline. The source also contains a
        # rectangular neck tab which otherwise rotates outside the shoulders.
        face = QPainterPath(QPointF(36, 8))
        face.lineTo(291, 8)
        face.lineTo(291, 172)
        face.lineTo(245, 172)
        face.cubicTo(198, 203, 130, 203, 83, 172)
        face.lineTo(36, 172)
        face.closeSubpath()
        p.setClipPath(face)
        self._part(p, "head")
        # Register the eye patches against one fixed face so blinking never
        # changes the size or position of the ears, muzzle or whiskers.
        lid = "closed" if s.shut > .68 else "half" if s.shut > .24 else "head"
        for side in (-1, 1):
            center = 164 + side * 49
            dx, dy = 5 * x, 3 * s.gaze_y
            if lid != "head" or abs(dx) + abs(dy) > .1:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor("#fffefe"))
                p.drawEllipse(QPointF(center, 121), 23, 25)
                part = self.parts[lid][0]
                eye_x = {"head": 158 + side * 67, "half": 165 + side * 72,
                         "closed": 169 + side * 71}[lid]
                box = QRectF(eye_x - 31, 108, 62, 66)
                target = QRectF(center - 22.75 + dx, 96.4 + dy, 45.5, 48.5)
                p.save()
                if lid != "head":
                    p.setClipRect(QRectF(center - 27, 104, 54, 40), Qt.IntersectClip)
                p.drawImage(target, part, box)
                p.restore()
            cheek = QPointF(164 + side * 60, 149)
            blush = QRadialGradient(cheek, 20)
            blush.setColorAt(0, QColor(255, 115, 134, int(47 + 107 * s.smile)))
            blush.setColorAt(1, QColor(255, 161, 163, 0))
            p.setBrush(blush)
            p.setPen(Qt.NoPen)
            p.drawEllipse(cheek, 20, 12)
        if s.mouth > .1:
            # Start the opening at the junction of the existing mouth lines.
            mouth = QPainterPath(QPointF(153, 168))
            mouth.quadTo(164, 159, 175, 168)
            mouth.cubicTo(174, 168 + 27*s.mouth, 154, 168 + 27*s.mouth, 153, 168)
            p.setBrush(QColor("#863848"))
            p.setPen(QPen(QColor("#382435"), 2.6))
            p.drawPath(mouth)
            p.setClipPath(mouth)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#ff9da1"))
            p.drawEllipse(QPointF(164, 169 + 20*s.mouth), 9, 9*s.mouth)
        p.restore()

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
        # A soft throat shadow follows the body, independent of head rotation.
        p.save()
        p.translate(0, -s.lift * .6)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#dceaff"))
        p.drawEllipse(QPointF(164, 184), 45, 20)
        p.restore()
        # The ball passes from paw to paw under a constant vertical acceleration.
        t = s.throw
        flight = t if t < 1 else 2 - t
        catch = 4 * flight * (1 - flight)
        arm = s.reach * (34 + 13 * catch)
        if s.left < 132:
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
        self._face(p, s)
        if s.left >= 132:
            part(p, "paw", (120, 222), s.left + arm, (0, -s.lift * 0.76))
