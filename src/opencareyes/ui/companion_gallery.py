"""One responsive, keyboard-accessible gallery for the home and pet pages."""

from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QIcon, QImage, QPainter, QPixmap
from PySide6.QtWidgets import (
    QComboBox, QGridLayout, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QToolButton,
)

from opencareyes.constants import PETS_DIR
from opencareyes.domain.companion_actions import FISH_GROUPS, FISH_TRICKS
from opencareyes.i18n import tr
from opencareyes.ui.pet_effects import paint_stars
from opencareyes.ui.widgets import Card, first_state_value


@lru_cache(maxsize=1)
def _thumbnails() -> QImage:
    # One sheet, independent of the desktop animator's working set.
    return QImage(str(Path(PETS_DIR) / 'tide_whale' / 'gallery.png'))


class _TrickButton(QToolButton):
    def __init__(self, trick, index, parent):
        super().__init__(parent)
        self.trick = trick
        self.setObjectName('petTrick')
        self.setProperty('command', trick.command)
        self.setAccessibleName(tr(trick.title))
        self.setToolTip(self.accessibleName())
        self.setFocusPolicy(Qt.StrongFocus)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.setMinimumWidth(0)
        self._featured = parent._featured
        self.setFixedHeight(110 if self._featured else 124)
        self.setCheckable(True)
        image = _thumbnails().copy(index % 6 * 192, index // 6 * 192, 192, 192)
        if trick.action == 'dizzy' and not image.isNull():
            with QPainter(image) as painter:
                paint_stars(painter, QRectF(image.rect()), 0.1)
        self.setIcon(QIcon(QPixmap.fromImage(image)))

    def nextCheckState(self):
        # The runtime owns the highlight. Clicking a playing clip replays it.
        pass

    def resizeEvent(self, event):
        super().resizeEvent(event)
        side = max(36, min(74 if self._featured else 90, self.width() - 10))
        self.setIconSize(QSize(side, side))
        self.setText(self.fontMetrics().elidedText(
            self.accessibleName(), Qt.ElideRight, max(1, self.width() - 10)
        ))


class CompanionGallery(Card):
    open_all = Signal()

    def __init__(self, controller, *, featured=False):
        super().__init__()
        self._controller = controller
        self._featured = featured
        self._buttons = []
        self._columns = 0
        self._available = False
        self._playing = ''
        self.body.setContentsMargins(16, 12, 16, 16)
        self.body.setSpacing(8)
        bar = QHBoxLayout()
        bar.setSpacing(6)
        self._title = QLabel(tr('小动作') if featured else tr('动作集'))
        self._title.setObjectName('cardTitle')
        self._title.setWordWrap(True)
        bar.addWidget(self._title, 1)
        if featured:
            self._more = QPushButton(tr('全部动作'))
            self._more.setObjectName('quietButton')
            self._more.setCursor(Qt.PointingHandCursor)
            self._more.clicked.connect(self.open_all)
            bar.addWidget(self._more)
        else:
            self._filter = QComboBox()
            self._filter.setAccessibleName(tr('动作分类'))
            self._filter.addItem(tr('全部动作') + f'  ·  {len(FISH_TRICKS)}')
            for label, _ in FISH_GROUPS:
                self._filter.addItem(tr(label))
            self._filter.currentIndexChanged.connect(self._layout_grid)
            bar.addWidget(self._filter)
        self.body.addLayout(bar)
        self._message = QLabel()
        self._message.setObjectName('cardDescription')
        self._message.setWordWrap(True)
        self.body.addWidget(self._message)
        self._show = QPushButton(tr('显示桌面伙伴'))
        self._show.setObjectName('secondaryButton')
        self._show.clicked.connect(lambda: controller.set_companion_enabled(True))
        self.body.addWidget(self._show, 0, Qt.AlignLeft)
        self._grid = QGridLayout()
        self._grid.setSpacing(8)
        self.body.addLayout(self._grid)
        signal = getattr(controller, 'companion_presentation_changed', None)
        if hasattr(signal, 'connect'):
            signal.connect(self._presentation)
        self.hide()

    def _build(self):
        for index, trick in enumerate(FISH_TRICKS[:6] if self._featured else FISH_TRICKS):
            button = _TrickButton(trick, index, self)
            button.clicked.connect(
                lambda checked=False, key=trick.event:
                    self._controller.companion_interaction_requested.emit(key)
            )
            self._buttons.append(button)
        self._layout_grid()

    def _column_count(self):
        width = self.width() - 34
        return 6 if width >= 542 else 3 if width >= 266 else 2

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self._buttons and self._columns != self._column_count():
            self._layout_grid()

    def _layout_grid(self):
        index = 0 if self._featured else self._filter.currentIndex()
        commands = FISH_GROUPS[index - 1][1] if index > 0 else ()
        while self._grid.count():
            self._grid.takeAt(0)
        self._columns = self._column_count()
        for col in range(6):
            self._grid.setColumnStretch(col, int(col < self._columns))
        visible = 0
        for button in self._buttons:
            include = not commands or button.trick.command in commands
            button.setVisible(include)
            if include:
                row, col = divmod(visible, self._columns)
                self._grid.addWidget(button, row, col)
                visible += 1

    def show_all(self):
        self._filter.setCurrentIndex(0)
        if self._buttons:
            (self._buttons[0] if self._available else self._filter).setFocus()

    def _presentation(self, snapshot):
        playing = snapshot.action_id if snapshot.pet_id == 'tide_whale' and snapshot.visible else ''
        if self._playing != playing:
            self._playing = playing
            for button in self._buttons:
                button.setChecked(self._available and button.trick.action == playing)

    def render(self, state, pet_id):
        active = pet_id == 'tide_whale'
        self.setVisible(active)
        if not active:
            return
        if not self._buttons:
            self._build()
        enabled = bool(first_state_value(state, 'companion.enabled', default=False))
        self._show.setVisible(not enabled)
        blocked = (
            not first_state_value(state, 'companion.visible', default=enabled)
            or first_state_value(state, 'global_pause.active', default=False)
            or first_state_value(state, 'companion.suppressed_by', default=())
            or first_state_value(state, 'breaks.phase') == 'resting'
            or first_state_value(state, 'break_prompt.stage', default='none') not in {'none', 'hidden'}
        )
        available = enabled and not blocked
        if not enabled:
            message = tr('打开桌面伙伴，就能点播动作。')
        elif blocked:
            message = tr('伙伴正在休息或暂停，稍后再来玩吧。')
        elif self._featured:
            message = ''
        else:
            message = tr('双击跳起来，点尾巴摆尾。按住左右快摇，松手后她会晕乎乎。')
        self._message.setText(message)
        self._message.setVisible(bool(message))
        self._available = available
        for button in self._buttons:
            button.setEnabled(available)
            button.setChecked(available and button.trick.action == self._playing)
