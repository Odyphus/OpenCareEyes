"""Quick choices backed by the same model as the compact combo box."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QButtonGroup, QComboBox, QHBoxLayout, QPushButton, QSizePolicy, QWidget,
)


def theme_icon(mode: str) -> QIcon:
    """A small window swatch, split down the middle for system mode."""
    pixmap = QPixmap(112, 76)
    pixmap.fill(Qt.transparent)
    pixmap.setDevicePixelRatio(2)
    with QPainter(pixmap) as p:
        p.setRenderHint(QPainter.Antialiasing)
        for dark in (False, True):
            if mode != "system" and (mode == "dark") != dark:
                continue
            p.save()
            if mode == "system":
                p.setClipRect(28 if dark else 0, 0, 28, 38)
            p.setPen(QColor("#597493" if dark else "#9fb9de"))
            p.setBrush(QColor("#172338" if dark else "#ffffff"))
            p.drawRoundedRect(1, 2, 54, 34, 5, 5)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#374967" if dark else "#deebfe"))
            p.drawRoundedRect(5, 6, 11, 26, 2, 2)
            p.drawRoundedRect(20, 16, 30, 4, 2, 2)
            p.drawRoundedRect(20, 24, 19, 4, 2, 2)
            p.setBrush(QColor("#9dc8ff" if dark else "#426cd0"))
            p.drawRoundedRect(20, 8, 17, 4, 2, 2)
            p.restore()
    return QIcon(pixmap)


class ChoiceStrip(QWidget):
    """Show all options when they fit. Preserve selection and focus on resize."""

    def __init__(self, combo: QComboBox, *, icon_size: QSize | None = None):
        super().__init__()
        self.setObjectName("choiceStrip")
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.setAccessibleName(combo.accessibleName())
        self.combo = combo
        self._icon_size = icon_size
        self._group = QButtonGroup(self)
        self._group.idClicked.connect(combo.setCurrentIndex)
        self._row = QHBoxLayout(self)
        self._row.setContentsMargins(0, 0, 0, 0)
        self._row.setSpacing(6)
        self._row.addWidget(combo)
        self._buttons = []
        self._compact = None
        combo.currentIndexChanged.connect(self.sync)
        combo.installEventFilter(self)
        self.rebuild()

    def rebuild(self):
        for button in self._buttons:
            self._group.removeButton(button)
            self._row.removeWidget(button)
            button.hide()
            button.deleteLater()
        self._buttons = []
        for i in range(self.combo.count()):
            button = QPushButton(self.combo.itemText(i))
            button.setObjectName("visualChoice" if self._icon_size else "textChoice")
            button.setAccessibleName(f"{self.accessibleName()} · {button.text()}")
            button.setCheckable(True)
            button.setFocusPolicy(Qt.StrongFocus)
            button.setCursor(Qt.PointingHandCursor)
            if self._icon_size:
                button.setIcon(self.combo.itemIcon(i))
                button.setIconSize(self._icon_size)
            self._group.addButton(button, i)
            self._row.addWidget(button, 1)
            self._buttons.append(button)
        self._compact = None
        self.sync()
        self._reflow()

    def sync(self):
        for i, button in enumerate(self._buttons):
            button.setChecked(i == self.combo.currentIndex())
            button.setEnabled(self.combo.isEnabled())

    def eventFilter(self, source, event):
        if source is self.combo and event.type() == QEvent.EnabledChange:
            self.sync()
        return super().eventFilter(source, event)

    def _reflow(self):
        n = len(self._buttons)
        required = sum(b.sizeHint().width() for b in self._buttons) + max(0, n - 1) * 6
        compact = n < 2 or n > 6 or self.width() < required
        if self._compact == compact:
            return
        focused = self.combo.hasFocus() or any(b.hasFocus() for b in self._buttons)
        self._compact = compact
        self.combo.setVisible(compact)
        for button in self._buttons:
            button.setVisible(not compact)
        target = self.combo if compact else self._group.checkedButton() or self._buttons[0]
        self.setFocusProxy(target)
        if focused:
            target.setFocus()

    def showEvent(self, event):
        super().showEvent(event)
        self._reflow()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._reflow()
