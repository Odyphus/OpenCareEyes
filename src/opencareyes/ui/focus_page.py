"""Focus mode page."""

from __future__ import annotations

from datetime import datetime
import math

from PySide6.QtCore import QRectF, QSignalBlocker, Qt, QTimer
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import (
    QApplication, QBoxLayout, QComboBox, QHBoxLayout, QLabel, QPushButton, QVBoxLayout,
)

from opencareyes.ui.choices import ChoiceStrip

from opencareyes.i18n import tr
from opencareyes.ui.widgets import Card, LevelSlider, PageHeader, ScrollPage, first_state_value, set_accessible
from opencareyes.application.status_presenter import StatusPresenter


_FOCUS_DIM_MAX = 255


class _SessionDial(QLabel):
    """Read the existing session deadline. This view never ends a session."""

    def __init__(self):
        super().__init__()
        self.setObjectName("focusDial")
        self.setAlignment(Qt.AlignCenter)
        self.setFixedSize(184, 184)
        self._fraction = 1.0

    def display(self, seconds, total):
        self._fraction = min(1.0, seconds / total) if total else 1.0
        self.setText(f"{seconds // 60:02d}:{seconds % 60:02d}" if seconds is not None else "∞")
        self.setAccessibleName(tr("专注时长") + " " + (
            self.text() if seconds is not None else tr("持续开启")
        ))
        self.update()

    def paintEvent(self, event):
        theme = getattr(QApplication.instance(), "theme_snapshot", None)
        night = getattr(theme, "resolved", "light") == "dark"
        contrast = getattr(theme, "high_contrast", False)
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            box = QRectF(self.rect()).adjusted(9, 9, -9, -9)
            if not contrast:
                p.setPen(QPen(QColor("#30435f" if night else "#e2eafb"), 10))
                p.drawEllipse(box)
            gradient = QLinearGradient(box.topLeft(), box.bottomRight())
            gradient.setColorAt(0, QColor("#79e3cc" if night else "#2fb8a4"))
            gradient.setColorAt(1, QColor("#9db9ff" if night else "#395dc9"))
            pen = QPen(self.palette().windowText() if contrast else gradient, 10)
            pen.setCapStyle(Qt.RoundCap)
            p.setPen(pen)
            p.drawArc(box, 90 * 16, -round(360 * 16 * self._fraction))
        super().paintEvent(event)


class FocusPage(ScrollPage):
    """Configure background dimming and start a focus session."""

    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self._controller = controller
        self._build_ui()
        self._connect_signals()
        self.render(controller.state)

    def _build_ui(self) -> None:
        self.layout.addWidget(PageHeader(
            tr("专注模式"),
            tr("柔和暗化非活动区域，降低视觉干扰。可随时退出，不会锁定正在使用的窗口。"),
        ))

        start_card = Card()
        row = self._session_row = QBoxLayout(QBoxLayout.LeftToRight)
        self._duration_combo = QComboBox()
        for text, minutes in (
            (tr("25 分钟"), 25),
            (tr("45 分钟"), 45),
            (tr("60 分钟"), 60),
            (tr("持续开启"), 0),
        ):
            self._duration_combo.addItem(text, minutes)
        set_accessible(self._duration_combo, tr("专注时长"))
        self._start_button = QPushButton(tr("开始专注"))
        self._start_button.setObjectName("primaryButton")
        set_accessible(self._start_button, tr("开始专注"))
        row.setSpacing(24)
        self._dial = _SessionDial()
        row.addWidget(self._dial, 0, Qt.AlignCenter)
        self._ticker = QTimer(self)
        self._ticker.setInterval(1000)
        self._ticker.timeout.connect(self._refresh_time)
        controls = QVBoxLayout()
        controls.setSpacing(12)
        self._duration_title = QLabel(tr("专注时长"))
        self._duration_title.setObjectName("cardTitle")
        controls.addWidget(self._duration_title)
        self._durations = ChoiceStrip(self._duration_combo)
        controls.addWidget(self._durations)
        self._session_status = QLabel()
        self._session_status.setWordWrap(True)
        self._session_status.setObjectName('statusDetail')
        self._session_status.setAccessibleName(tr('专注实际状态'))
        controls.addWidget(self._session_status)
        controls.addWidget(self._start_button)
        row.addLayout(controls, 1)
        start_card.body.addLayout(row)
        self.layout.addWidget(start_card)

        dim_card = Card(tr("背景暗化"), tr("仅调节周边区域的暗化强度。"))
        value_row = QHBoxLayout()
        value_row.addWidget(QLabel(tr("暗化程度")))
        value_row.addStretch()
        self._dim_value = QLabel("0%")
        self._dim_value.setObjectName("accentValue")
        value_row.addWidget(self._dim_value)
        dim_card.body.addLayout(value_row)
        self._dim_slider = LevelSlider()
        self._dim_slider.setRange(0, 100)
        self._dim_slider.setPageStep(10)
        set_accessible(self._dim_slider, tr("专注背景暗化百分比"))
        dim_card.body.addWidget(self._dim_slider)
        range_row = QHBoxLayout()
        range_row.addWidget(QLabel(tr("0%  不暗化")))
        range_row.addStretch()
        range_row.addWidget(QLabel(tr("100%  最暗")))
        dim_card.body.addLayout(range_row)
        self.layout.addWidget(dim_card)

        note_card = Card(tr("使用提示"))
        note = QLabel(tr("切换窗口或任务视图时，专注遮罩会自动让出；遇到全屏应用也可从托盘快速关闭。"))
        note.setObjectName("cardDescription")
        note.setWordWrap(True)
        note_card.body.addWidget(note)
        self.layout.addWidget(note_card)
        self.layout.addStretch()

    def _connect_signals(self) -> None:
        self._duration_combo.currentIndexChanged.connect(self._refresh_time)
        self._start_button.clicked.connect(self._start_focus)
        self._dim_slider.valueChanged.connect(self._on_dim_changed)
        self._dim_slider.sliderReleased.connect(self._commit_dim)
        self._controller.state_changed.connect(self.render)

    def _refresh_time(self):
        running = self._enabled
        timed = running and self._deadline is not None
        if timed:
            delta = self._deadline - datetime.now(self._deadline.tzinfo)
            seconds = max(0, math.ceil(delta.total_seconds()))
            self._dial.display(seconds, self._duration_seconds)
        else:
            seconds = 0 if running else self._duration_combo.currentData() * 60
            self._dial.display(seconds or None, seconds)
        if timed and self.isVisible() and seconds:
            if not self._ticker.isActive():
                self._ticker.start()
        else:
            self._ticker.stop()

    def showEvent(self, event):
        super().showEvent(event)
        self._refresh_time()

    def hideEvent(self, event):
        self._ticker.stop()
        super().hideEvent(event)

    def _start_focus(self) -> None:
        if bool(first_state_value(self._controller.state, 'focus.enabled', default=False)):
            self._controller.set_feature_enabled('focus', False)
            return
        minutes = int(self._duration_combo.currentData())
        start_session = getattr(self._controller, "start_focus_session", None)
        if minutes and callable(start_session):
            start_session(minutes)
        else:
            self._controller.set_feature_enabled("focus", True)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        compact = self.viewport().width() < 610
        self._session_row.setDirection(QBoxLayout.TopToBottom if compact else QBoxLayout.LeftToRight)

    def _on_dim_changed(self, value: int) -> None:
        self._dim_value.setText(f'{value}%')
        if not self._dim_slider.isSliderDown():
            self._commit_dim()

    def _commit_dim(self) -> None:
        level = round(self._dim_slider.value() * _FOCUS_DIM_MAX / 100)
        self._controller.set_focus_dim_level(level)

    def render(self, state) -> None:
        enabled = bool(first_state_value(state, "focus.enabled", default=False))
        level = int(first_state_value(state, "focus.dim_level", default=150))
        available = bool(first_state_value(state, "capabilities.focus_available", default=True))
        percent = round(level * 100 / _FOCUS_DIM_MAX)
        if not self._dim_slider.isSliderDown():
            with QSignalBlocker(self._dim_slider):
                self._dim_slider.setValue(percent)
            self._dim_value.setText(f"{percent}%")
        self._start_button.setText(tr("结束专注") if enabled else tr("开始专注"))
        self._start_button.setAccessibleName(self._start_button.text())
        self._start_button.setEnabled(available or enabled)
        self._duration_combo.setEnabled(available and not enabled)
        status = StatusPresenter.project(state).focus
        end = first_state_value(state, 'focus.session_ends_at')
        self._enabled = enabled
        self._deadline = end
        self._duration_seconds = first_state_value(state, "focus.session_seconds", default=0)
        self._durations.setVisible(not enabled)
        self._duration_title.setText(tr("专注模式") if enabled else tr("专注时长"))
        self._refresh_time()
        if enabled:
            timing = tr('预计 {0} 结束', end.astimezone().strftime("%H:%M")) if end is not None else tr('持续开启，可随时结束')
            self._session_status.setText(f'{status.detail} · {timing}')
        else:
            self._session_status.setText(tr('选择时长后开始；结束专注后恢复原来的显示。'))
        self._dim_slider.setEnabled(available)
