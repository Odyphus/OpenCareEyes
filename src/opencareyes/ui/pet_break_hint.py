"""Non-interactive break readout anchored to the desktop companion."""

from __future__ import annotations

import math
import re

from PySide6.QtCore import QPointF, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import (
    QColor, QFont, QPainter, QPalette, QPen, QTextCharFormat, QTextLayout,
)
from PySide6.QtWidgets import QApplication, QWidget


class PetBreakHint(QWidget):
    """Show the last published text after a short dwell, without owning a break clock."""

    def __init__(self, surface: QWidget):
        super().__init__(
            surface,
            Qt.ToolTip | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint
            | Qt.WindowDoesNotAcceptFocus | Qt.WindowTransparentForInput
            | Qt.WindowStaysOnTopHint,
        )
        self.setObjectName('petBreakHint')
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setFocusPolicy(Qt.NoFocus)
        self._dwell = QTimer(self, singleShot=True, interval=180)
        self._dwell.timeout.connect(self._show_hint)
        self._text = ''
        self._layout = None
        self.apply_theme(None)

    def apply_theme(self, snapshot) -> None:
        if getattr(snapshot, 'high_contrast', False):
            palette = QApplication.palette()
            self._background = palette.color(QPalette.Window)
            self._ink = self._edge = self._accent = palette.color(QPalette.WindowText)
        elif getattr(snapshot, 'resolved', 'dark') == 'dark':
            self._background, self._edge = QColor('#1E2635'), QColor('#475467')
            self._ink, self._accent = QColor('#F5F8FE'), QColor('#8DE4D1')
        else:
            self._background, self._edge = QColor('#FFFFFF'), QColor('#CAD6E2')
            self._ink, self._accent = QColor('#1E3045'), QColor('#087666')
        self.update()

    def set_text(self, text: str) -> None:
        if text == self._text:
            return
        self._text = text
        self._layout = None
        if not text:
            self.dismiss()
        elif self.isVisible():
            self._arrange()

    def request(self) -> None:
        if self._text and not self.isVisible() and not self._dwell.isActive():
            self._dwell.start()

    def dismiss(self) -> None:
        self._dwell.stop()
        if self.isVisible():
            self.hide()

    def _show_hint(self) -> None:
        if self._text and self.parentWidget().isVisible():
            self._arrange()
            self.show()

    def _arrange(self) -> None:
        font = QFont('Microsoft YaHei UI')
        font.setPixelSize(13)
        layout = QTextLayout(self._text, font)
        clock = re.search(r'\d+(?::\d\d){1,2}', self._text)
        if clock:
            fmt = QTextCharFormat()
            # Tabular digits keep the pointer target and the pill edges still.
            digits = QFont(['Consolas', 'Courier New'], weight=QFont.Bold)
            digits.setPixelSize(16)
            fmt.setFont(digits)
            span = QTextLayout.FormatRange()
            span.start, span.length = clock.start(), len(clock.group())
            span.format = fmt
            layout.setFormats([span])
        layout.beginLayout()
        line = layout.createLine()
        line.setNumColumns(len(self._text))
        layout.endLayout()
        self._layout = layout
        self.setAccessibleName(self._text)
        self.setFixedSize(44 + math.ceil(line.naturalTextWidth()), max(34, math.ceil(line.height()) + 10))
        self.reposition()
        self.update()

    @staticmethod
    def placement(pet: QRect, available: QRect, width: int, height: int) -> QRect:
        """Prefer the space above the pet. Screen coordinates may be negative."""
        gap = 5
        left = pet.center().x() - width // 2
        top = pet.top() - height - gap
        if top < available.top():
            top = pet.bottom() + 1 + gap
        left = max(available.left(), min(left, available.right() + 1 - width))
        top = max(available.top(), min(top, available.bottom() + 1 - height))
        return QRect(left, top, width, height)

    def reposition(self) -> None:
        surface = self.parentWidget()
        pet = surface.frameGeometry()
        screen = QApplication.screenAt(pet.center()) or surface.screen()
        if screen is not None:
            target = self.placement(pet, screen.availableGeometry(), self.width(), self.height())
            if target.topLeft() != self.pos():
                self.move(target.topLeft())

    def paintEvent(self, event) -> None:
        if self._layout is None:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(QPen(self._edge, 1))
        painter.setBrush(self._background)
        radius = self.height() / 2
        painter.drawRoundedRect(QRectF(self.rect()).adjusted(.5, .5, -.5, -.5), radius, radius)
        painter.setPen(QPen(self._accent, 1.6, Qt.SolidLine, Qt.RoundCap))
        painter.drawEllipse(QPointF(18, radius), 6.5, 6.5)
        painter.drawLine(QPointF(18, radius - 3.5), QPointF(18, radius))
        painter.drawLine(QPointF(18, radius), QPointF(21, radius + 1.5))
        painter.setPen(self._ink)
        self._layout.draw(painter, QPointF(32, radius - self._layout.lineAt(0).height() / 2))
        painter.end()
