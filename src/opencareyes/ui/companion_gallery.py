"""One responsive, keyboard-accessible gallery for the home and pet pages."""

from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QIcon, QImage, QPainter, QPixmap
from PySide6.QtWidgets import (
    QComboBox, QGridLayout, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QToolButton,
)

from opencareyes.constants import PETS_DIR
from opencareyes.domain.companion_actions import FISH_GROUPS, FISH_TRICKS, PetTrick
from opencareyes.i18n import tr
from opencareyes.ui.choices import ChoiceStrip
from opencareyes.ui.companion_motion import CompanionRig, pose_at
from opencareyes.ui.pet_effects import paint_stars
from opencareyes.ui.widgets import Card, first_state_value


_FERRET_TRICKS = (
    PetTrick('click', '摸摸头', 'click_reaction', ''),
    PetTrick('play', '玩一会儿', 'play', ''),
    PetTrick('stretch', '伸个懒腰', 'yawn', ''),
    PetTrick('wave', '打个招呼', 'rest_prompt', ''),
)


@lru_cache(maxsize=1)
def _ferret_thumbnails():
    try:
        rig = CompanionRig('snow_ferret')
    except (OSError, ValueError):
        return [QImage(str(Path(PETS_DIR) / 'snow_ferret' / 'preview.png'))] * 4
    rig.extent = 192
    return tuple(
        rig.render(pose_at(trick.action, 1, t, 1))
        for trick, t in zip(_FERRET_TRICKS, (.36, .36, .48, .4))
    )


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
        image = (_ferret_thumbnails()[index] if parent._ferret else
                 _thumbnails().copy(index % 6 * 192, index // 6 * 192, 192, 192))
        if trick.action == 'dizzy' and not image.isNull():
            with QPainter(image) as painter:
                paint_stars(painter, QRectF(image.rect()), 0.1)
        self.set_thumbnail(image)

    def set_thumbnail(self, image):
        pixmap = QPixmap.fromImage(image)
        icon = QIcon(pixmap)
        icon.addPixmap(pixmap, QIcon.Disabled)
        self.setIcon(icon)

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
    preview_requested = Signal(str)

    def __init__(self, controller, *, featured=False, ferret=False, assets=None):
        super().__init__()
        self._controller = controller
        self._featured = featured
        self._ferret = ferret
        self._pet_id = 'snow_ferret' if ferret else 'tide_whale'
        self._buttons = []
        self._columns = 0
        self._available = False
        self._outfit = ""
        self._assets = assets
        self._pending_icons = {}
        ready = getattr(assets, "resource_ready", None)
        if ready is not None:
            ready.connect(self._load_icons)
        self._playing = ''
        self.previewing = False
        self.body.setContentsMargins(16, 12, 16, 16)
        self.body.setSpacing(8)
        bar = QHBoxLayout()
        bar.setSpacing(6)
        self._title = QLabel(tr('小动作') if featured else tr('动作集'))
        self._title.setObjectName('cardTitle')
        self._title.setWordWrap(True)
        bar.addWidget(self._title, 1)
        self._show = QPushButton(tr('显示桌面伙伴'))
        self._show.setObjectName('secondaryButton')
        self._show.clicked.connect(lambda: controller.set_companion_enabled(True))
        bar.addWidget(self._show)
        if featured:
            self._more = QPushButton(tr('百变衣橱') if ferret else tr('全部动作'))
            self._more.setObjectName('quietButton')
            self._more.setCursor(Qt.PointingHandCursor)
            self._more.clicked.connect(self.open_all)
            bar.addWidget(self._more)
        elif not ferret:
            self._filter = QComboBox()
            self._filter.setAccessibleName(tr('动作分类'))
            self._filter.addItem(tr('全部动作') + f'  ·  {len(FISH_TRICKS)}')
            for label, _ in FISH_GROUPS:
                self._filter.addItem(tr(label))
            self._filter.currentIndexChanged.connect(self._layout_grid)
            self._categories = ChoiceStrip(self._filter)
        self.body.addLayout(bar)
        self._message = QLabel()
        self._message.setObjectName('cardDescription')
        self._message.setWordWrap(True)
        self.body.addWidget(self._message)
        if not featured and not ferret:
            self.body.addWidget(self._categories)
        self._grid = QGridLayout()
        self._grid.setSpacing(8)
        self.body.addLayout(self._grid)
        signal = getattr(controller, 'companion_presentation_changed', None)
        if hasattr(signal, 'connect'):
            signal.connect(self._presentation)
        surface = getattr(controller, 'companion_surface', None)
        switched = getattr(surface, 'pack_switched', None)
        if hasattr(switched, 'connect'):
            switched.connect(self._pack_ready)
        self.hide()

    def _pack_ready(self, pet_id):
        if self._pet_id == pet_id and not self.isHidden():
            self.render(self._controller.state, pet_id)

    def _build(self):
        tricks = _FERRET_TRICKS if self._ferret else FISH_TRICKS
        for index, trick in enumerate(tricks[:6] if self._featured else tricks):
            button = _TrickButton(trick, index, self)
            button.clicked.connect(lambda checked=False, item=trick: self._play(item))
            self._buttons.append(button)
        self._layout_grid()

    def _play(self, trick):
        if self.previewing:
            self.preview_requested.emit(trick.action)
        else:
            key = 'click' if trick.command == 'click' else trick.event
            self._controller.companion_interaction_requested.emit(key)

    def _column_count(self):
        width = self.width() - 34
        if self._ferret:
            count = sum(not b.property("unsupported") for b in self._buttons)
            return max(1, count) if width >= 380 else 2
        return 6 if width >= 542 else 3 if width >= 266 else 2

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self._buttons and self._columns != self._column_count():
            self._layout_grid()

    def _layout_grid(self):
        index = 0 if self._featured or self._ferret else self._filter.currentIndex()
        commands = FISH_GROUPS[index - 1][1] if index > 0 else ()
        while self._grid.count():
            self._grid.takeAt(0)
        self._columns = self._column_count()
        for col in range(6):
            self._grid.setColumnStretch(col, int(col < self._columns))
        visible = 0
        for button in self._buttons:
            include = not commands or button.trick.command in commands
            if self._ferret and button.property("unsupported"):
                include = False
            button.setVisible(include)
            if include:
                row, col = divmod(visible, self._columns)
                self._grid.addWidget(button, row, col)
                visible += 1

    def show_all(self):
        self._filter.setCurrentIndex(0)
        if self._buttons:
            target = self._buttons[0] if self._available else (
                self._show if self._show.isVisible() else self._categories
            )
            target.setFocus()

    def _presentation(self, snapshot):
        if not self.previewing:
            self.highlight(snapshot.action_id if snapshot.pet_id == self._pet_id and snapshot.visible else '')
        if self._ferret and snapshot.pet_id == self._pet_id:
            self._sync_capabilities()

    def highlight(self, playing):
        if self._playing != playing:
            self._playing = playing
            for button in self._buttons:
                button.setChecked(self._available and button.trick.action == playing)

    def _load_icons(self, pet_id, path):
        if pet_id != self._pet_id or path not in self._pending_icons:
            return
        sheet = self._assets.load_frame(pet_id, path)
        if sheet is None or sheet.isNull():
            return
        for button, rect in self._pending_icons.pop(path):
            image = sheet.copy(*rect) if rect else sheet
            button.set_thumbnail(image.scaledToHeight(192, Qt.SmoothTransformation))

    def _update_outfit(self, surface, outfit):
        self._outfit = outfit
        self._pending_icons.clear()
        for index, button in enumerate(self._buttons):
            button.setProperty("unsupported", bool(outfit and not surface.has_action(button.trick.action)))
            button.set_thumbnail(_ferret_thumbnails()[index])
            if outfit and self._assets is not None:
                frame = surface.outfit_preview_frame(button.trick.action)
                if frame is not None:
                    self._pending_icons.setdefault(frame.path, []).append((button, frame.source_rect))
        for path in tuple(self._pending_icons):
            self._load_icons(self._pet_id, path)
        self._layout_grid()

    def _sync_capabilities(self):
        surface = getattr(self._controller, 'companion_surface', None)
        current = getattr(surface, 'pet_id', None) == self._pet_id
        outfit = getattr(surface, "outfit_id", "") if current and self._ferret else ""
        if self._buttons and self._outfit != outfit:
            self._update_outfit(surface, outfit)
        for button in self._buttons:
            button.setEnabled(self._available and not button.property("unsupported"))
            button.setChecked(button.isEnabled() and button.trick.action == self._playing)

    def render(self, state, pet_id):
        active = pet_id == self._pet_id
        self.setVisible(active)
        self.previewing = False
        if not active:
            return
        if not self._buttons:
            self._build()
        enabled = bool(first_state_value(state, 'companion.enabled', default=False))
        self._show.setVisible(not enabled)
        blocked = (
            (enabled and not first_state_value(state, 'companion.visible', default=enabled))
            or first_state_value(state, 'global_pause.active', default=False)
            or first_state_value(state, 'companion.suppressed_by', default=())
            or first_state_value(state, 'breaks.phase') == 'resting'
            or first_state_value(state, 'break_prompt.stage', default='none') not in {'none', 'hidden'}
        )
        surface = getattr(self._controller, "companion_surface", None)
        self.previewing = bool(self._featured and not enabled and not blocked
                               and callable(getattr(surface, "preview_once", None))
                               and surface.pet_id == self._pet_id)
        if self._featured:
            self._title.setText(tr("预览动作") if self.previewing else tr("小动作"))
        available = (enabled or self.previewing) and not blocked
        if not enabled:
            message = '' if self._featured else tr('打开桌面伙伴，就能点播动作。')
        elif blocked:
            message = tr('伙伴正在休息或暂停，稍后再来玩吧。')
        elif self._featured or self._ferret:
            message = ''
        else:
            message = tr('双击跳起来，点尾巴摆尾。按住左右快摇，松手后她会晕乎乎。')
        self._message.setText(message)
        self._message.setVisible(bool(message))
        self._available = available
        self._sync_capabilities()
