"""Small environmental effects sharing the companion's existing animation clock."""

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen


def paint_stars(painter: QPainter, rect: QRectF, progress: float) -> None:
    """Three twinkling stars orbit the head and gently fade out."""
    painter.save()
    painter.setRenderHint(QPainter.Antialiasing)
    painter.translate(rect.topLeft())
    painter.scale(rect.width() / 192.0, rect.height() / 192.0)
    painter.setOpacity(painter.opacity() * max(0., min(1., (1 - progress) * 5)))
    rotation = progress * 4 * math.pi
    for i, color in enumerate(('#FFCC39', '#6ED5FF', '#FFAC44')):
        angle = rotation + i * 2 * math.pi / 3
        x = 96 + 60 * math.cos(angle)
        y = 34 + 15 * math.sin(angle) + 3 * math.sin(rotation * 1.5)
        radius = 8.2 + 1.9 * math.sin(angle)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(color))
        for j in (1, 2):
            trail = angle - j * 0.21
            painter.drawEllipse(QPointF(96 + 60 * math.cos(trail), 34 + 15 * math.sin(trail)),
                                2.8 - j * 0.75, 2.8 - j * 0.75)
        star = QPainterPath()
        for n in range(10):
            theta = n * math.pi / 5 - math.pi / 2 + angle * 0.45
            size = radius if n % 2 == 0 else radius * 0.52
            point = QPointF(x + size * math.cos(theta), y + size * math.sin(theta))
            if n == 0:
                star.moveTo(point)
            else:
                star.lineTo(point)
        star.closeSubpath()
        for outline, width in (('#425383', 2.6), ('#FFFDF0', 1.25)):
            pen = QPen(QColor(outline), width)
            pen.setJoinStyle(Qt.RoundJoin)
            painter.setPen(pen)
            painter.drawPath(star)
    painter.restore()
