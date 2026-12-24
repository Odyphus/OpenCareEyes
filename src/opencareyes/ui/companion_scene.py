"""A cached window over the sea for the companion preview."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap


def seascape(size: QSize, scale: float, *, night: bool, fade: bool = False, shadow: bool = True) -> QPixmap:
    """Draw once per theme and viewport. The pet can change frames independently."""
    image = QPixmap(size * scale)
    image.setDevicePixelRatio(scale)
    image.fill(Qt.transparent)
    width, height = size.width(), size.height()
    with QPainter(image) as p:
        p.setRenderHint(QPainter.Antialiasing)
        mask = QPainterPath()
        mask.addRoundedRect(QRectF(0, 0, width, height), 14, 14)
        p.setClipPath(mask)
        p.scale(width / 260, height / 210)
        p.setPen(Qt.NoPen)
        sky = QLinearGradient(0, 0, 0, 143)
        sky.setColorAt(0, QColor('#213968' if night else '#acd9fa'))
        sky.setColorAt(.74, QColor('#526aaa' if night else '#d7f1fc'))
        sky.setColorAt(1, QColor('#ad9ec3' if night else '#fff1c6'))
        p.fillRect(0, 0, 260, 210, sky)
        sun = QColor('#fff0c3' if night else '#ffdf88')
        # Use uniform geometry for the sun and moon on panoramic compact layouts.
        p.save()
        p.scale(height * 260 / (width * 210), 1)
        center = QPointF(51, 44)
        for radius, opacity in ((36, .09), (27, .14), (19, 1)):
            p.setOpacity(opacity)
            p.setBrush(sun)
            p.drawEllipse(center, radius, radius)
        if night:
            p.setBrush(QColor('#324c81'))
            p.drawEllipse(QPointF(59, 38), 16, 16)
        p.restore()
        if night:
            p.setBrush(QColor('#ffefc5'))
            for x, y, r in ((18, 22, 1), (12, 73, 2), (91, 42, 1), (188, 31, 2),
                            (226, 53, 1.5), (247, 23, 1), (215, 88, 1)):
                p.drawEllipse(QPointF(x, y), r, r)
        else:
            p.setPen(QPen(QColor('#567ca6'), 1.5, Qt.SolidLine, Qt.RoundCap))
            for x, y in ((191, 39), (213, 28), (219, 51)):
                bird = QPainterPath(QPointF(x - 6, y - 2))
                bird.quadTo(x - 3, y - 3, x, y + 1)
                bird.quadTo(x + 3, y - 3, x + 6, y - 2)
                p.strokePath(bird, p.pen())
            p.setPen(Qt.NoPen)
        p.setBrush(QColor('#224d71c0' if night else '#90ffffff'))
        for x, y in ((-12, 80), (244, 95)):
            cloud = QPainterPath(QPointF(x - 55, y))
            cloud.cubicTo(x - 49, y - 7, x - 37, y - 7, x - 33, y - 7)
            cloud.cubicTo(x - 21, y - 34, x + 15, y - 40, x + 23, y - 9)
            cloud.quadTo(x + 49, y - 12, x + 55, y)
            p.drawPath(cloud)
        for edge, color in ((0, '#374f87' if night else '#93c0d7'),
                            (260, '#344579' if night else '#88b9d0')):
            side = 1 if not edge else -1
            land = QPainterPath(QPointF(edge, 102))
            land.cubicTo(edge + side*59, 88, edge + side*55, 136, edge + side*149, 138)
            land.lineTo(edge, 138)
            p.fillPath(land, QColor(color))
        sea = QLinearGradient(0, 137, 0, 189)
        sea.setColorAt(0, QColor('#345a91' if night else '#77c7df'))
        sea.setColorAt(1, QColor('#202f59' if night else '#569bc5'))
        p.fillRect(0, 137, 260, 73, sea)
        for i in range(26):
            x = (i * 73 + 9) % 260
            y = 139 + (i * 17) % 42
            p.fillRect(x, y, 9 + i % 4 * 5, 1, QColor('#4affffff'))
        for i in range(6):
            p.fillRect(33 + (i*17) % 23, 140 + 4*i, 26 - i*3, 1, QColor('#94ffedb2'))
        p.fillRect(0, 186, 260, 24, QColor('#776684' if night else '#f5d6ac'))
        p.fillRect(0, 186, 260, 3, QColor('#b59ab4' if night else '#fff1d0'))
        p.setBrush(QColor('#3824335e'))
        if shadow:
            p.drawEllipse(QPointF(130, 192), 53, 5)
        if fade:
            haze = QLinearGradient(0, 0, 260, 0)
            haze.setColorAt(0.48, QColor('#ffffffff'))
            haze.setColorAt(0.76, QColor('#53ffffff'))
            haze.setColorAt(1, QColor('#00ffffff'))
            p.setClipping(False)
            p.setCompositionMode(QPainter.CompositionMode_DestinationIn)
            p.fillRect(0, 0, 260, 210, haze)
    return image
