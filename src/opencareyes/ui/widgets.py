"""Small reusable widgets shared by the OpenCareEyes settings pages.

The module intentionally contains no application logic.  Pages read the immutable
``AppState`` and send commands to ``AppController``; these helpers only keep the
visual hierarchy and accessibility metadata consistent.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QApplication,
    QBoxLayout,
    QFrame,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QStyle,
    QStyleOptionSlider,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from opencareyes.i18n import tr


def state_value(state: object, path: str, default: Any = None) -> Any:
    """Read a dotted path from dataclasses, mappings, or simple namespaces."""

    value: Any = state
    for name in path.split("."):
        if value is None:
            return default
        if isinstance(value, Mapping):
            value = value.get(name, default)
        else:
            value = getattr(value, name, default)
    return default if value is None else value


def first_state_value(state: object, *paths: str, default: Any = None) -> Any:
    """Return the first state value present among several compatible paths."""

    sentinel = object()
    for path in paths:
        value = state_value(state, path, sentinel)
        if value is not sentinel and value is not None:
            return value
    return default


def format_duration(seconds: int | float | None, fallback: str = "--") -> str:
    """Format a duration for compact UI labels."""

    if seconds is None:
        return fallback
    seconds = max(0, int(seconds))
    if seconds >= 3600:
        hours, remainder = divmod(seconds, 3600)
        minutes = remainder // 60
        return tr('{0} 小时 {1} 分', hours, minutes) if minutes else tr('{0} 小时', hours)
    minutes, secs = divmod(seconds, 60)
    return f"{minutes}:{secs:02d}"


def temperature_description(kelvin: int) -> str:
    """Translate a Kelvin value into a calm, non-medical description."""

    if kelvin <= 3200:
        return tr("暖色")
    if kelvin <= 4300:
        return tr("偏暖")
    if kelvin <= 5600:
        return tr("自然")
    return tr("清爽")


def schedule_event_description(event: str) -> str:
    """Return the user-facing display-profile action for a schedule boundary."""

    return {
        "sunset": tr("切换到夜间方案"),
        "sunrise": tr("切换到日间方案"),
        "on": tr("切换到夜间方案"),
        "off": tr("切换到日间方案"),
        "enable": tr("切换到夜间方案"),
        "disable": tr("切换到日间方案"),
    }.get(event, tr("执行自动化切换"))


def display_backend_description(backend: str) -> str:
    """Return a readable label without exposing an internal backend code."""

    return {
        "gamma_ramp": tr("Windows 显示色彩调节"),
        "windows_night_light": tr("Windows 夜间模式"),
        "gdi_gamma": tr("Windows 显示色彩调节"),
        "overlay": tr("屏幕覆盖层"),
        "GDI Gamma + 覆盖层": tr("Windows 显示色彩调节与屏幕覆盖层"),
    }.get(str(backend), tr("系统显示接口"))


def suppression_reason_description(reason: str) -> str:
    """Translate a runtime suppression reason for every user-facing surface."""

    value = str(reason)
    if value.startswith("app:"):
        app_id = value.removeprefix("app:")
        return tr('应用 {0}', app_id) if app_id else tr("应用规则")
    return {
        "global_pause": tr("全局暂停"),
        "fullscreen": tr("全屏应用"),
        "presentation": tr("演示模式"),
        "d3d_fullscreen": tr("全屏游戏"),
        "app_rule": tr("应用规则"),
        "idle": tr("离开电脑"),
        "natural_rest": tr("自然休息"),
        "locked": tr("锁屏"),
        "session_locked": tr("锁屏"),
        "suspended": tr("系统睡眠"),
        "system_suspended": tr("系统睡眠"),
        "hdr_active": tr("HDR 已开启"),
    }.get(value, tr("未知情境"))


def feature_description(feature: str) -> str:
    """Translate a feature identifier for status and accessibility text."""

    return {
        "breaks": tr("暂停休息"),
        "focus": tr("隐藏专注"),
        "filter": tr("暂停色温"),
        "dimmer": tr("暂停调暗"),
    }.get(str(feature), tr("未知功能"))


def set_accessible(widget: QWidget, name: str, description: str = "") -> QWidget:
    widget.setAccessibleName(name)
    if description:
        widget.setAccessibleDescription(description)
    return widget


def fit_action_row(row: QBoxLayout, width: int) -> None:
    """Stack action buttons when translated labels need more room."""
    row.setDirection(QBoxLayout.LeftToRight)
    if row.sizeHint().width() > width:
        row.setDirection(QBoxLayout.TopToBottom)


class LevelSlider(QSlider):
    """Native range, keyboard and dragging with a transparent, clickable track."""

    def __init__(self):
        super().__init__(Qt.Horizontal)
        self.setMinimumHeight(30)
        self.setCursor(Qt.PointingHandCursor)

    def _track(self):
        option = QStyleOptionSlider()
        self.initStyleOption(option)
        handle = self.style().subControlRect(
            QStyle.CC_Slider, option, QStyle.SC_SliderHandle, self
        )
        margin = max(11, handle.width() // 2)
        return margin, max(1, self.width() - 2 * margin - 1), option.upsideDown, handle

    def mousePressEvent(self, event):
        margin, width, inverted, handle = self._track()
        if event.button() == Qt.LeftButton and not handle.contains(event.position().toPoint()):
            value = QStyle.sliderValueFromPosition(
                self.minimum(), self.maximum(), round(event.position().x()) - margin,
                width, inverted,
            )
            self.setValue(value)
        super().mousePressEvent(event)

    def paintEvent(self, event):
        theme = getattr(QApplication.instance(), "theme_snapshot", None)
        if getattr(theme, "high_contrast", False):
            return super().paintEvent(event)
        dark = getattr(theme, "resolved", "light") == "dark"
        margin, length, inverted, handle = self._track()
        y = self.height() / 2
        start, end = QPointF(margin, y), QPointF(margin + length, y)
        thumb = QPointF(handle.center().x(), y)
        color = QColor("#98baff" if dark else "#3964c9")
        if not self.isEnabled():
            color = QColor("#8493aa")
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(QPen(QColor("#384c68" if dark else "#dbe5f6"), 6, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(start, end)
            p.setPen(QPen(color, 6, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(end if inverted else start, thumb)
            if self.hasFocus() or self.underMouse():
                halo = QColor(color)
                halo.setAlpha(58)
                p.setBrush(halo)
                p.setPen(Qt.NoPen)
                p.drawEllipse(thumb, 14, 14)
            p.setBrush(QColor("#f8fbff"))
            p.setPen(QPen(color, 3))
            p.drawEllipse(thumb, 8, 8)


class PageHeader(QWidget):
    """Consistent title and supporting copy used at the top of each page."""

    def __init__(self, title: str, description: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("pageHeader")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 3)
        layout.setSpacing(4)

        title_label = QLabel(title)
        title_label.setObjectName("pageTitle")
        title_label.setAccessibleName(tr('页面标题：{0}', title))
        layout.addWidget(title_label)

        description_label = QLabel(description)
        description_label.setObjectName("pageDescription")
        description_label.setWordWrap(True)
        layout.addWidget(description_label)


class Card(QFrame):
    """Soft Fluent content card with an optional heading and description."""

    def __init__(
        self,
        title: str = "",
        description: str = "",
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self.setObjectName("card")
        self.setFrameShape(QFrame.NoFrame)
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(20, 16, 20, 16)
        self.body.setSpacing(12)

        if title:
            heading = QLabel(title)
            heading.setObjectName("cardTitle")
            heading.setAccessibleName(tr('分区：{0}', title))
            self.body.addWidget(heading)
        if description:
            copy = QLabel(description)
            copy.setObjectName("cardDescription")
            copy.setWordWrap(True)
            self.body.addWidget(copy)


class Disclosure(QFrame):
    """An explicit, keyboard-operable reveal for occasional settings."""

    def __init__(self, title: str, description: str = '', parent=None):
        super().__init__(parent)
        self.setObjectName('disclosure')
        self._title = title
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.toggle = QToolButton()
        self.toggle.setObjectName('disclosureButton')
        self.toggle.setText(title)
        self.toggle.setCheckable(True)
        self.toggle.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.toggle.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.toggle.setMinimumHeight(44)
        self.toggle.setToolTip(description)
        layout.addWidget(self.toggle)
        self.contents = QWidget()
        self.contents.setObjectName('disclosureContent')
        self.body = QVBoxLayout(self.contents)
        self.body.setContentsMargins(20, 12, 20, 18)
        self.body.setSpacing(12)
        if description:
            copy = QLabel(description)
            copy.setObjectName('cardDescription')
            copy.setWordWrap(True)
            self.body.addWidget(copy)
        layout.addWidget(self.contents)
        self.toggle.toggled.connect(self.set_expanded)
        self.set_expanded(False)

    def set_expanded(self, expanded: bool) -> None:
        self.toggle.setChecked(expanded)
        self.toggle.setArrowType(Qt.DownArrow if expanded else Qt.RightArrow)
        self.toggle.setAccessibleName(f'{tr("收起") if expanded else tr("展开")}{self._title}')
        self.contents.setVisible(expanded)


class StatusCard(Card):
    """Compact summary card with a status badge and a primary value."""

    def __init__(self, title: str, parent: QWidget | None = None):
        super().__init__(parent=parent)
        heading_row = QHBoxLayout()
        heading_row.setSpacing(8)
        heading = QLabel(title)
        heading.setObjectName("statusCardTitle")
        self.badge = QLabel(tr("未启用"))
        self.badge.setObjectName("statusBadge")
        heading_row.addWidget(heading)
        heading_row.addStretch()
        heading_row.addWidget(self.badge)
        self.body.addLayout(heading_row)

        self.value = QLabel("--")
        self.value.setObjectName("statusValue")
        self.value.setWordWrap(True)
        self.body.addWidget(self.value)

        self.detail = QLabel("")
        self.detail.setObjectName("statusDetail")
        self.detail.setWordWrap(True)
        self.body.addWidget(self.detail)

    def set_status(
        self,
        enabled: bool,
        value: str,
        detail: str = "",
        active_text: str = "运行中",
        inactive_text: str = "未启用",
    ) -> None:
        self.badge.setText(tr(active_text if enabled else inactive_text))
        self.badge.setProperty("active", enabled)
        self.badge.style().unpolish(self.badge)
        self.badge.style().polish(self.badge)
        self.value.setText(value)
        self.detail.setText(detail)
        self.setAccessibleName(f"{value}，{self.badge.text()}")


class ScrollPage(QScrollArea):
    """A frameless page whose content remains usable at 200% scaling."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("scrollPage")
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        self.content = QWidget()
        self.content.setObjectName("pageContent")
        self.layout = QVBoxLayout(self.content)
        self.layout.setContentsMargins(28, 24, 28, 28)
        self.layout.setSpacing(16)
        self.setWidget(self.content)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        compact = self.viewport().width() < 600
        self.layout.setContentsMargins(18 if compact else 28, 20, 18 if compact else 28, 24)
        for form in self.content.findChildren(QFormLayout):
            form.setRowWrapPolicy(QFormLayout.WrapAllRows if compact else QFormLayout.WrapLongRows)
            form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)


def refresh_property(widget: QWidget, name: str, value: Any) -> None:
    """Update a dynamic property and immediately repolish the widget."""

    if widget.property(name) == value:
        return
    widget.setProperty(name, value)
    widget.style().unpolish(widget)
    widget.style().polish(widget)
