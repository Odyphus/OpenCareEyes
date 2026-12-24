"""Desktop companion and break controls."""

from __future__ import annotations

import os

from PySide6.QtCore import (
    QAbstractListModel,
    QModelIndex,
    QPointF,
    QRectF,
    QSignalBlocker,
    QSize,
    Qt,
    Signal,
    QTimer,
)
from PySide6.QtGui import (
    QAccessible,
    QAccessibleEvent,
    QColor,
    QImage,
    QIcon,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QBoxLayout,
    QCheckBox,
    QComboBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QListView,
    QMenu,
    QToolButton,
    QPushButton,
    QProgressBar,
    QSizePolicy,
    QStyle,
    QStyledItemDelegate,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from pathlib import Path

from opencareyes.constants import ICONS_DIR, PETS_DIR
from opencareyes.ui.choices import ChoiceStrip
from opencareyes.ui.pet_animator import PetAnimator
from opencareyes.i18n import tr
from opencareyes.ui.companion_scene import seascape
from opencareyes.application.status_presenter import StatusPresenter
from opencareyes.ui.blue_light_page import BlueLightPage
from opencareyes.ui.break_page import BreakPage
from opencareyes.ui.companion_gallery import CompanionGallery
from opencareyes.ui.focus_page import FocusPage
from opencareyes.ui.widgets import (
    Card, Disclosure, LevelSlider, PageHeader, ScrollPage, first_state_value, format_duration,
)


def companion_hint(pet_id: str) -> str:
    if pet_id == "tide_whale":
        return tr("右键选「玩一会儿」，看蓝色大肥鱼吃饭团。")
    if pet_id == "snow_ferret":
        return tr("右键选「玩一会儿」，看原版鼬鼬抛球。")
    return tr("动作与性格由当前官方宠物包定义。")


class CompanionHero(Card):
    """Keep the horizon behind the companion and the clock on a solid surface."""

    def __init__(self, preview):
        super().__init__()
        self.setObjectName('companionHeroCard')
        self._preview = preview
        self._scene_key = None

    def paintEvent(self, event):
        super().paintEvent(event)
        theme = getattr(QApplication.instance(), 'theme_snapshot', None)
        if getattr(theme, 'high_contrast', False):
            return
        stage = self._preview.geometry()
        wide = stage.width() < self.width() * .8
        size = QSize(stage.width() + (40 if wide else 0), stage.height())
        if size.isEmpty():
            return
        night = getattr(theme, 'resolved', 'light') == 'dark'
        key = size, self.devicePixelRatioF(), night, wide
        if self._scene_key != key:
            self._scene = seascape(size, key[1], night=night, fade=wide)
            self._scene_key = key
        with QPainter(self) as p:
            p.drawPixmap(stage.topLeft(), self._scene)


class FerretPreview(QWidget):
    """Pet-pack preview stage with a species-neutral painted fallback."""

    playing = Signal(str)

    def __init__(self, parent=None, *, asset_repository=None):
        super().__init__(parent)
        self._asset_repository = asset_repository
        self._sample = None
        self._sample_image = QImage()
        self._sample_timeout = QTimer(self)
        self._sample_timeout.setSingleShot(True)
        self._sample_timeout.timeout.connect(self.stop_sample)
        self.setMinimumSize(240, 220)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setAccessibleName(tr('桌面伙伴预览'))
        self._preview_path = ''
        self._preview_pet_id = ''
        self._surface = None
        self._preview_image = QImage()
        if asset_repository is not None:
            resource_ready = getattr(asset_repository, 'resource_ready', None)
            resource_failed = getattr(asset_repository, 'resource_failed', None)
            if resource_ready is not None:
                resource_ready.connect(self._on_preview_ready)
            if resource_failed is not None:
                resource_failed.connect(self._on_preview_failed)

    def set_preview(
        self,
        path: str,
        display_name: str,
        *,
        pet_id: str = '',
    ) -> None:
        path = str(path or '')
        pet_id = str(pet_id or '')
        if (pet_id, path) != (self._preview_pet_id, self._preview_path):
            self.stop_sample()
            self._preview_pet_id = pet_id
            self._preview_path = path
            self._preview_image = QImage()
            self._load_preview()
            self.update()
        self.setAccessibleName(tr('{0}预览', display_name or tr("桌面伙伴")))

    def bind_surface(self, surface):
        if surface is self._surface:
            return
        if self._surface is not None:
            self._surface.pose_changed.disconnect(self._frame_changed)
        self._surface = surface
        if surface is not None:
            surface.pose_changed.connect(self._frame_changed)
        self.update()

    def try_action(self, action_id):
        if not self.isVisible() or self._surface is None or self._surface.isVisible():
            return
        if self._sample is None:
            self._sample = PetAnimator(self._asset_repository, self, cache_limit=8)
            self._sample.frame_changed.connect(self._show_sample)
            self._sample.animation_finished.connect(self.stop_sample)
        self.stop_sample()
        if self._surface.preview_once(self._sample, action_id):
            self.playing.emit(action_id)
            # Reduced motion shows a still frame and sends no finished signal.
            self._sample_timeout.start(3000)

    def _show_sample(self, image):
        if isinstance(image, QImage) and not image.isNull():
            self._sample_image = image
            self.update()

    def stop_sample(self):
        if self._sample is not None and self._sample.action_id:
            self._sample_timeout.stop()
            self._sample.stop()
            self._sample.clear_cache()
            self._sample_image = QImage()
            self.playing.emit("")
            self.update()

    def hideEvent(self, event):
        self.stop_sample()
        super().hideEvent(event)

    def _frame_changed(self):
        if self.isVisible():
            self.update()

    def _load_preview(self) -> None:
        if (
            self._asset_repository is None
            or not self._preview_pet_id
            or not self._preview_path
        ):
            return
        image = self._asset_repository.load_frame(
            self._preview_pet_id,
            self._preview_path,
        )
        if isinstance(image, QImage) and not image.isNull():
            self._preview_image = QImage(image)

    def _on_preview_ready(self, pet_id: str, resource_path: str) -> None:
        if (str(pet_id), str(resource_path)) != (
            self._preview_pet_id,
            self._preview_path,
        ):
            return
        self._load_preview()
        self.update()

    def _on_preview_failed(self, pet_id: str, resource_path: str) -> None:
        if (str(pet_id), str(resource_path)) != (
            self._preview_pet_id,
            self._preview_path,
        ):
            return
        self._preview_image = QImage()
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        area = QRectF(self.rect())
        surface = self._surface
        if (surface is not None and surface.has_asset_frame
                and surface.pet_id == self._preview_pet_id
                and (surface.isVisible() or (
                    getattr(surface, "outfit_id", "") and self._sample_image.isNull()
                ))):
            side = min(area.width(), area.height())
            painter.setRenderHint(QPainter.SmoothPixmapTransform)
            surface.draw_current_frame(painter, QRectF(
                area.center().x() - side / 2, area.center().y() - side / 2, side, side
            ))
            return
        image = self._sample_image if not self._sample_image.isNull() else self._preview_image
        if not image.isNull():
            size = image.size()
            scale = min(area.width() / size.width(), area.height() / size.height())
            width = size.width() * scale
            height = size.height() * scale
            target = QRectF(
                area.center().x() - width / 2,
                area.center().y() - height / 2,
                width,
                height,
            )
            painter.setRenderHint(QPainter.SmoothPixmapTransform)
            painter.drawImage(target, image)
            return
        centre = area.center()
        scale = min(area.width() / 190.0, area.height() / 150.0)
        painter.translate(centre)
        painter.scale(scale, scale)
        painter.translate(-95, -75)

        tail = QPainterPath(QPointF(65, 112))
        tail.cubicTo(28, 135, 18, 90, 46, 82)
        painter.setPen(QPen(QColor('#111827'), 15, Qt.SolidLine, Qt.RoundCap))
        painter.drawPath(tail)

        painter.setPen(QPen(QColor('#D8E2EC'), 2))
        painter.setBrush(QColor('#F8FAFC'))
        painter.drawEllipse(QRectF(48, 54, 94, 70))
        painter.drawEllipse(QRectF(93, 20, 62, 62))
        painter.drawEllipse(QRectF(101, 13, 18, 24))
        painter.drawEllipse(QRectF(132, 13, 18, 24))

        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor('#111827'))
        painter.drawEllipse(QRectF(112, 43, 7, 8))
        painter.drawEllipse(QRectF(137, 43, 7, 8))
        painter.drawEllipse(QRectF(151, 54, 8, 6))
        painter.setBrush(QColor('#F2A6B3'))
        painter.drawEllipse(QRectF(105, 56, 11, 6))
        painter.drawEllipse(QRectF(137, 56, 11, 6))


class _WardrobeModel(QAbstractListModel):
    """Small manifest projection with on-paint thumbnail loading."""

    EntryRole = Qt.UserRole + 1
    EffectiveRole = Qt.UserRole + 2
    AvailableRole = Qt.UserRole + 3
    LoadingRole = Qt.UserRole + 4

    def __init__(self, parent=None, *, asset_repository=None):
        super().__init__(parent)
        self._asset_repository = asset_repository
        self._pet_id = ''
        self._entries: tuple[object, ...] = ()
        self._effective_id = ''
        self._loading_id = ''
        self._images: dict[str, QImage] = {}
        self._requested: set[str] = set()
        self._failed: set[str] = set()
        if asset_repository is not None:
            resource_ready = getattr(asset_repository, 'resource_ready', None)
            resource_failed = getattr(asset_repository, 'resource_failed', None)
            if resource_ready is not None:
                resource_ready.connect(self._on_resource_ready)
            if resource_failed is not None:
                resource_failed.connect(self._on_resource_failed)

    def rowCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._entries)

    def data(self, index, role=Qt.DisplayRole):
        entry = self.entry(index)
        if entry is None:
            return None
        outfit_id = str(getattr(entry, 'outfit_id', ''))
        display_name = str(getattr(entry, 'display_name', outfit_id or tr('未命名造型')))
        description = str(getattr(entry, 'description', ''))
        available = self.is_available(index)
        effective = bool(outfit_id and outfit_id == self._effective_id)
        loading = bool(outfit_id and outfit_id == self._loading_id)
        if role == Qt.DisplayRole:
            return display_name
        if role == Qt.ToolTipRole:
            return description
        if role == Qt.AccessibleTextRole:
            status = tr('正在穿戴') if loading else (tr('已穿戴') if effective else tr('未穿戴'))
            return tr('装扮：{0}，{1}', display_name, status)
        if role == Qt.AccessibleDescriptionRole:
            suffix = tr('资源可用') if available else tr('资源不可用')
            return f'{description}；{suffix}' if description else suffix
        if role == self.EntryRole:
            return entry
        if role == self.EffectiveRole:
            return effective
        if role == self.AvailableRole:
            return available
        if role == self.LoadingRole:
            return loading
        return None

    def set_context(
        self,
        pet_id: str,
        entries: tuple[object, ...],
        *,
        effective_id: str,
        loading_id: str,
    ) -> None:
        entries = tuple(entries)
        signature = tuple(
            (
                str(getattr(entry, 'outfit_id', '')),
                str(getattr(entry, 'display_name', '')),
                str(getattr(entry, 'description', '')),
                str(getattr(entry, 'thumbnail_path', '')),
                bool(getattr(entry, 'available', True)),
            )
            for entry in entries
        )
        current_signature = tuple(
            (
                str(getattr(entry, 'outfit_id', '')),
                str(getattr(entry, 'display_name', '')),
                str(getattr(entry, 'description', '')),
                str(getattr(entry, 'thumbnail_path', '')),
                bool(getattr(entry, 'available', True)),
            )
            for entry in self._entries
        )
        pet_changed = str(pet_id) != self._pet_id
        if pet_changed or signature != current_signature:
            self.beginResetModel()
            self._pet_id = str(pet_id)
            self._entries = entries
            self._images.clear()
            self._requested.clear()
            self._failed.clear()
            self._effective_id = str(effective_id)
            self._loading_id = str(loading_id)
            self.endResetModel()
            return
        changed = (
            self._effective_id != str(effective_id)
            or self._loading_id != str(loading_id)
        )
        self._effective_id = str(effective_id)
        self._loading_id = str(loading_id)
        if changed and self._entries:
            self.dataChanged.emit(
                self.index(0, 0),
                self.index(len(self._entries) - 1, 0),
                [self.EffectiveRole, self.LoadingRole, Qt.AccessibleTextRole],
            )

    def entry(self, index) -> object | None:
        row = index.row() if isinstance(index, QModelIndex) else int(index)
        return self._entries[row] if 0 <= row < len(self._entries) else None

    def index_for_outfit(self, outfit_id: str) -> QModelIndex:
        for row, entry in enumerate(self._entries):
            if str(getattr(entry, 'outfit_id', '')) == str(outfit_id):
                return self.index(row, 0)
        return QModelIndex()

    def is_available(self, index) -> bool:
        entry = self.entry(index)
        if entry is None:
            return False
        path = str(getattr(entry, 'thumbnail_path', ''))
        return bool(getattr(entry, 'available', True)) and path not in self._failed

    def thumbnail(self, index) -> QImage:
        entry = self.entry(index)
        if entry is None:
            return QImage()
        return QImage(self._images.get(str(getattr(entry, 'thumbnail_path', '')), QImage()))

    def thumbnail_placeholder(self, index) -> str:
        entry = self.entry(index)
        if entry is None:
            return tr('资源不可用')
        path = str(getattr(entry, 'thumbnail_path', ''))
        if (
            self._asset_repository is None
            or not bool(getattr(entry, 'available', True))
            or path in self._failed
        ):
            return tr('资源不可用')
        return tr('预览加载中')

    def ensure_thumbnail(self, index) -> None:
        entry = self.entry(index)
        if entry is None or self._asset_repository is None:
            return
        path = str(getattr(entry, 'thumbnail_path', ''))
        if not path or not bool(getattr(entry, 'available', True)):
            return
        if path in self._images or path in self._requested or path in self._failed:
            return
        self._requested.add(path)
        image = self._asset_repository.load_frame(self._pet_id, path)
        if isinstance(image, QImage) and not image.isNull():
            self._images[path] = QImage(image)
            self._emit_path_changed(path)

    def _on_resource_ready(self, pet_id: str, resource_path: str) -> None:
        path = str(resource_path)
        if str(pet_id) != self._pet_id or path not in self._requested:
            return
        image = self._asset_repository.load_frame(self._pet_id, path)
        if isinstance(image, QImage) and not image.isNull():
            self._images[path] = QImage(image)
            self._failed.discard(path)
            self._emit_path_changed(path)

    def _on_resource_failed(self, pet_id: str, resource_path: str) -> None:
        path = str(resource_path)
        if str(pet_id) != self._pet_id or path not in self._requested:
            return
        self._failed.add(path)
        self._emit_path_changed(path)

    def _emit_path_changed(self, path: str) -> None:
        for row, entry in enumerate(self._entries):
            if str(getattr(entry, 'thumbnail_path', '')) == path:
                index = self.index(row, 0)
                self.dataChanged.emit(
                    index,
                    index,
                    [self.AvailableRole, Qt.AccessibleDescriptionRole],
                )


class _WardrobeDelegate(QStyledItemDelegate):
    """Paint an accessible card without relying on colour alone."""

    def paint(self, painter, option, index) -> None:
        model = index.model()
        model.ensure_thumbnail(index)
        entry = index.data(_WardrobeModel.EntryRole)
        if entry is None:
            return
        display_name = str(getattr(entry, 'display_name', tr('未命名造型')))
        effective = bool(index.data(_WardrobeModel.EffectiveRole))
        available = bool(index.data(_WardrobeModel.AvailableRole))
        loading = bool(index.data(_WardrobeModel.LoadingRole))
        current = bool(option.state & QStyle.State_Selected)
        focused = bool(option.state & QStyle.State_HasFocus)
        hovered = bool(option.state & QStyle.State_MouseOver)
        pressed = bool(option.state & QStyle.State_Sunken)

        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)
        card = QRectF(option.rect).adjusted(4, 4, -4, -4)
        palette = option.palette
        theme = getattr(QApplication.instance(), "theme_snapshot", None)
        dark = getattr(theme, 'resolved', 'light') == 'dark'
        background = QColor('#202e45' if dark else '#f3f6fc')
        border = QColor('#344865' if dark else '#dbe4f4')
        accent = QColor('#a1c9ff' if dark else '#345ec5')
        if effective or current or hovered:
            background = QColor('#263e61' if dark else '#e9f2ff')
            border = accent
        if getattr(theme, 'high_contrast', False):
            background = palette.window().color()
            border = palette.highlight().color() if effective or current else palette.mid().color()
        if pressed:
            background = background.darker(106)
        painter.setBrush(background)
        painter.setPen(QPen(border, 3 if effective else (2 if current else 1)))
        painter.drawRoundedRect(card, 12, 12)

        image_size = min(116., card.width() - 16., card.height() - 68.)
        image_rect = QRectF(
            card.center().x() - image_size / 2,
            card.top() + 10,
            image_size,
            image_size,
        )
        image = model.thumbnail(index)
        if not image.isNull():
            painter.setRenderHint(QPainter.SmoothPixmapTransform)
            source = QRectF(image.rect())
            source_ratio = source.width() / max(1.0, source.height())
            target = QRectF(image_rect)
            if source_ratio > 1:
                target.setHeight(target.width() / source_ratio)
            else:
                target.setWidth(target.height() * source_ratio)
            target.moveCenter(image_rect.center())
            painter.drawImage(target, image, source)
        else:
            painter.setPen(QPen(palette.mid().color(), 1))
            painter.setBrush(palette.window().color())
            painter.drawRoundedRect(image_rect, 8, 8)
            painter.setPen(palette.placeholderText().color())
            painter.drawText(
                image_rect,
                Qt.AlignCenter,
                model.thumbnail_placeholder(index),
            )

        font = painter.font()
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(palette.text().color() if available else palette.placeholderText().color())
        name_rect = QRectF(
            card.left() + 10,
            image_rect.bottom() + 8,
            card.width() - 20,
            24,
        )
        painter.drawText(name_rect, Qt.AlignCenter, painter.fontMetrics().elidedText(
            display_name, Qt.ElideRight, round(name_rect.width())
        ))

        status_rect = QRectF(card.left() + 10, name_rect.bottom() + 2, card.width() - 20, 20)
        font.setBold(False)
        painter.setFont(font)
        if loading:
            painter.setPen(palette.highlight().color())
            painter.drawText(status_rect, Qt.AlignCenter, tr('正在穿戴…'))
        elif effective:
            painter.setPen(palette.highlight().color())
            painter.drawText(status_rect, Qt.AlignCenter, tr('✓  已穿戴'))
        elif current and available:
            painter.setPen(palette.highlight().color())
            painter.drawText(status_rect, Qt.AlignCenter, tr('双击立即穿戴'))
        elif not available:
            painter.setPen(palette.placeholderText().color())
            painter.drawText(status_rect, Qt.AlignCenter, tr('资源不可用'))

        if focused:
            focus = card.adjusted(3, 3, -3, -3)
            painter.setBrush(Qt.NoBrush)
            painter.setPen(QPen(palette.highlight().color(), 2, Qt.DashLine))
            painter.drawRoundedRect(focus, 9, 9)
        painter.restore()

    def sizeHint(self, _option, _index) -> QSize:
        return QSize(188, 228)


class _WardrobeListView(QListView):
    wear_requested = Signal()

    def mouseDoubleClickEvent(self, event) -> None:
        index = self.indexAt(event.position().toPoint())
        if index.isValid():
            self.setCurrentIndex(index)
            self.wear_requested.emit()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def keyPressEvent(self, event) -> None:
        if event.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            self.wear_requested.emit()
            event.accept()
            return
        super().keyPressEvent(event)


class CompanionHomePage(ScrollPage):
    """The companion is the primary product surface, not a break add-on."""

    page_requested = Signal(str)
    clock_changed = Signal()

    def __init__(self, controller, parent=None, *, asset_repository=None):
        super().__init__(parent)
        self._controller = controller
        self.layout.setSpacing(12)
        header = QHBoxLayout()
        header.setSpacing(12)
        self._name = QLabel(tr('伙伴'))
        self._name.setObjectName('pageTitle')
        self._name.setWordWrap(True)
        header.addWidget(self._name)
        self._status = QLabel()
        self._status.setObjectName('statusDetail')
        self._status.setWordWrap(True)
        header.addWidget(self._status)
        header.addStretch()
        configure = QPushButton(tr('调整休息节奏'))
        configure.setObjectName('quietButton')
        configure.setIcon(QIcon(os.path.join(ICONS_DIR, 'nav-breaks.svg')))
        configure.clicked.connect(lambda: self.page_requested.emit('休息角'))
        header.addWidget(configure)
        self.layout.addLayout(header)

        self._compact = None
        self._preview = FerretPreview(asset_repository=asset_repository)
        hero = self._hero = CompanionHero(self._preview)
        self._hero_layout = QBoxLayout(QBoxLayout.LeftToRight)
        self._hero_layout.setSpacing(16)
        self._preview.setObjectName('companionStage')
        self._hero_layout.addWidget(self._preview, 45)
        copy = QVBoxLayout()
        copy.setSpacing(6)
        self._clock_caption = QLabel(tr('下一次休息'))
        self._clock_caption.setObjectName('clockCaption')
        self._next_break = QLabel()
        self._next_break.setObjectName('restStatus')
        self._next_break.setWordWrap(True)
        self._progress = QProgressBar()
        self._progress.setObjectName('workProgress')
        self._progress.setTextVisible(False)
        self._progress.setFixedHeight(6)
        for widget in (self._clock_caption, self._progress):
            policy = widget.sizePolicy()
            policy.setRetainSizeWhenHidden(True)
            widget.setSizePolicy(policy)
        self._progress.setAccessibleName(tr('下一次休息'))
        self._detail = QLabel()
        self._detail.setObjectName('statusDetail')
        self._detail.setWordWrap(True)
        copy.addStretch()
        copy.addWidget(self._clock_caption)
        copy.addWidget(self._next_break)
        copy.addWidget(self._progress)
        copy.addSpacing(3)
        copy.addWidget(self._detail)
        copy.addSpacing(9)
        actions = QBoxLayout(QBoxLayout.LeftToRight)
        actions.setSpacing(10)
        self._rest_actions = actions
        rest = QPushButton(tr('现在休息'))
        self._rest_button = rest
        rest.setObjectName('primaryButton')
        rest.clicked.connect(self._start_rest)
        actions.addWidget(rest)
        self._pause_button = QPushButton(tr('暂停全部'))
        self._pause_button.setObjectName('secondaryButton')
        self._pause_button.setAccessibleName(tr('暂停或恢复全部效果'))
        self._pause_button.clicked.connect(self._toggle_pause)
        actions.addWidget(self._pause_button)
        copy.addLayout(actions)
        copy.addStretch()
        self._hero_layout.addLayout(copy, 55)
        hero.body.addLayout(self._hero_layout)
        self.layout.addWidget(hero)

        self._effect_layout = QBoxLayout(QBoxLayout.LeftToRight)
        self._effect_layout.setSpacing(10)
        self._effect_rows = {}
        self._effect_buttons = {}
        for feature, label, route, icon in (
            ('focus', tr('专注'), '学习桌', 'nav-focus.svg'),
            ('dimmer', tr('屏幕调暗'), '屏幕舒适', 'nav-display.svg'),
            ('filter', tr('Windows 夜间模式'), None, 'nav-moon.svg'),
        ):
            action = QPushButton()
            action.setObjectName('effectShortcut')
            action.setCursor(Qt.PointingHandCursor)
            action.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            action.setAccessibleName(tr('打开{0}设置', label))
            if route is None:
                opener = getattr(self._controller, 'open_windows_night_light', None)
                action.setEnabled(callable(opener))
                if callable(opener):
                    action.clicked.connect(opener)
            else:
                action.clicked.connect(lambda _checked=False, selected=route: self.page_requested.emit(selected))
            row = QHBoxLayout(action)
            row.setContentsMargins(14, 10, 12, 10)
            row.setSpacing(9)
            glyph = QLabel()
            glyph.setPixmap(QIcon(os.path.join(ICONS_DIR, icon)).pixmap(QSize(22, 22)))
            row.addWidget(glyph)
            labels = QVBoxLayout()
            labels.setSpacing(2)
            title = QLabel(label)
            title.setObjectName('effectTitle')
            title.setWordWrap(True)
            labels.addWidget(title)
            status = QLabel()
            status.setObjectName('effectDetail')
            status.setWordWrap(True)
            labels.addWidget(status)
            row.addLayout(labels, 1)
            arrow = QLabel('›')
            arrow.setObjectName('shortcutArrow')
            row.addWidget(arrow)
            for child in action.findChildren(QLabel):
                child.setAttribute(Qt.WA_TransparentForMouseEvents)
            self._effect_layout.addWidget(action, 1)
            self._effect_rows[feature] = status
            self._effect_buttons[feature] = action
        self.layout.addLayout(self._effect_layout)
        self._tricks = CompanionGallery(controller, featured=True)
        self._tricks.open_all.connect(lambda: self.page_requested.emit('pet_actions'))
        self.layout.addWidget(self._tricks)

        self._ferret_actions = CompanionGallery(
            controller, featured=True, ferret=True, assets=asset_repository
        )
        self._ferret_actions.open_all.connect(lambda: self.page_requested.emit('wardrobe'))
        self.layout.addWidget(self._ferret_actions)
        for gallery in (self._tricks, self._ferret_actions):
            gallery.preview_requested.connect(self._preview.try_action)
            self._preview.playing.connect(gallery.highlight)
        self._quick_card = Card()
        self._quick_card.body.setContentsMargins(14, 8, 14, 8)
        self._tools_row = QBoxLayout(QBoxLayout.LeftToRight)
        title = QLabel(tr('常用工具'))
        title.setWordWrap(True)
        title.setObjectName('cardTitle')
        self._tools_row.addWidget(title)
        self._quick_grid = QGridLayout()
        self._tools_row.addLayout(self._quick_grid, 1)
        self._quick_card.body.addLayout(self._tools_row)
        self._quick_grid.setContentsMargins(0, 0, 0, 0)
        self._quick_grid.setSpacing(8)
        for column in range(3):
            self._quick_grid.setColumnStretch(column, 1)
        self._quick_buttons = []
        for label, tool_id in ((tr('倒计时'), 'timer'), (tr('便签'), 'notes')):
            button = QPushButton(label)
            button.setObjectName('toolShortcut')
            button.setMinimumHeight(36)
            button.clicked.connect(
                lambda _checked=False, selected=tool_id: controller.show_quick_tool(selected)
            )
            self._quick_buttons.append(button)
        more = QToolButton()
        more.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        more.setText(tr('更多工具'))
        more.setAccessibleName(tr('更多工具'))
        more.setPopupMode(QToolButton.InstantPopup)
        menu = QMenu(more)
        menu.addAction(tr('电脑状态')).triggered.connect(lambda: controller.show_quick_tool('system'))
        self._wardrobe_shortcut = menu.addAction(tr('衣帽间'))
        self._wardrobe_shortcut.triggered.connect(lambda: controller.show_quick_tool('wardrobe'))
        more.setMenu(menu)
        more.setObjectName('toolShortcut')
        more.setMinimumHeight(36)
        self._quick_buttons.append(more)

        self.layout.addWidget(self._quick_card)
        self.layout.addStretch()

        controller.state_changed.connect(self.render)
        tick = getattr(controller, 'break_tick', None)
        if tick is not None and hasattr(tick, 'connect'):
            tick.connect(self._render_break_tick)
        self.render(controller.state)
        self._apply_compact_layout(self.viewport().width() < 640)

    def _start_rest(self) -> None:
        state = self._controller.state
        if not bool(first_state_value(state, 'breaks.enabled', default=False)):
            self._controller.set_feature_enabled('breaks', True)
            return
        if first_state_value(state, 'breaks.phase') == 'resting':
            self._controller.skip_break()
            return
        starter = getattr(self._controller, 'start_break_now', None)
        if callable(starter):
            starter()

    def _toggle_pause(self) -> None:
        if bool(first_state_value(self._controller.state, 'global_pause.active', default=False)):
            self._controller.resume_all()
        else:
            self._controller.pause_all(minutes=30)

    def _show_clock(self, clock):
        total = clock.total
        counting = clock.seconds is not None
        if self._next_break.property('counting') != counting:
            self._clock_caption.setVisible(counting)
            self._next_break.setProperty('counting', counting)
            style = self._next_break.style()
            style.unpolish(self._next_break)
            style.polish(self._next_break)
            self._next_break.updateGeometry()
        self._next_break.setAccessibleName(clock.text)
        self._next_break.setText(clock.display)
        self.clock = clock
        self.clock_changed.emit()
        if counting:
            state = self._controller.state
            if clock.is_long:
                duration = first_state_value(state, 'break_cadence.long_duration', default=300)
                detail = f"{tr('长休息时长')} {format_duration(duration)}"
            else:
                duration = first_state_value(state, 'breaks.break_duration', default=20)
                detail = tr('短休息 {0} 秒 · 按活跃用眼时间计时', int(duration))
            if self._detail.text() != detail:
                self._detail.setText(detail)
        self._progress.setVisible(counting and total > 0)
        if counting and total > 0:
            self._progress.setRange(0, total)
            self._progress.setValue(max(0, total - clock.seconds))

    def _render_break_tick(self, remaining: int, total: int | None = None) -> None:
        self._show_clock(StatusPresenter.break_clock(
            self._controller.state, remaining=remaining, total=total,
            long_remaining=getattr(self._controller, 'long_break_remaining', None),
        ))

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._apply_compact_layout(self.viewport().width() < 640)

    def _apply_compact_layout(self, compact: bool) -> None:
        # Only stack the actions when the translated buttons cannot share one row.
        required = sum(b.sizeHint().width() for b in (self._rest_button, self._pause_button))
        self._rest_actions.setDirection(
            QBoxLayout.TopToBottom if compact and self.viewport().width() < required + 82
            else QBoxLayout.LeftToRight
        )
        if self._compact is compact:
            return
        self._compact = compact
        self._hero_layout.setDirection(
            QBoxLayout.TopToBottom if compact else QBoxLayout.LeftToRight
        )

        self._effect_layout.setDirection(QBoxLayout.TopToBottom if compact else QBoxLayout.LeftToRight)
        self._tools_row.setDirection(QBoxLayout.TopToBottom if compact else QBoxLayout.LeftToRight)
        self.content.layout().setContentsMargins(
            16 if compact else 28,
            16 if compact else 24,
            16 if compact else 28,
            20 if compact else 28,
        )
        if compact:
            self._hero.body.setContentsMargins(14, 12, 14, 16)
            self._preview.setMinimumSize(180, 160)
            self._preview.setMaximumHeight(180)
        else:
            self._hero.body.setContentsMargins(1, 1, 26, 1)
            self._preview.setMinimumSize(190, 240)
            self._preview.setMaximumHeight(16777215)
        while self._quick_grid.count():
            self._quick_grid.takeAt(0)
        columns = 3
        for index, button in enumerate(self._quick_buttons):
            self._quick_grid.addWidget(button, index // columns, index % columns)

    def render(self, state) -> None:
        pet_name = str(
            first_state_value(
                state,
                'pet_catalog.active_display_name',
                default=tr('伙伴'),
            )
        )
        if self._name.text() != pet_name:
            self._name.setText(pet_name)
        active_pet_id = str(
            first_state_value(state, 'pet_catalog.active_pet_id', default='')
        )
        catalog = tuple(
            first_state_value(state, 'pet_catalog.available_pets', default=()) or ()
        )
        preview_path = next(
            (
                str(getattr(entry, 'preview_path', ''))
                for entry in catalog
                if str(getattr(entry, 'pet_id', '')) == active_pet_id
            ),
            '',
        )
        outfit = first_state_value(state, "pet_wardrobe.effective_outfit_id", default="")
        if outfit and active_pet_id == "snow_ferret":
            outfits = first_state_value(state, "pet_wardrobe.available_outfits", default=())
            preview_path = next((item.preview_path for item in outfits
                                 if item.outfit_id == outfit and item.preview_path), preview_path)
        self._preview.set_preview(
            preview_path,
            pet_name,
            pet_id=active_pet_id,
        )
        self._tricks.render(state, active_pet_id)
        self._ferret_actions.render(state, active_pet_id)
        if not (self._tricks.previewing or self._ferret_actions.previewing):
            self._preview.stop_sample()
        fish = active_pet_id == 'tide_whale'
        self._wardrobe_shortcut.setVisible(not fish)
        surface = getattr(self._controller, 'companion_surface', None)
        self._preview.bind_surface(surface if isinstance(surface, QWidget)
                                   and hasattr(surface, 'pose_changed') else None)
        presentation = StatusPresenter.project(state)
        resting = first_state_value(state, 'breaks.phase') == 'resting'
        can_enable = not presentation.breaks.desired_enabled and bool(first_state_value(state, 'capabilities.breaks_available', default=True))
        self._rest_button.setEnabled(presentation.can_start_rest or resting or can_enable)
        self._rest_button.setText(tr('结束本次休息') if resting else (tr('现在休息') if presentation.breaks.desired_enabled else tr('开启休息提醒')))
        self._rest_button.setAccessibleName(self._rest_button.text())
        self._rest_button.setToolTip(tr('立即开始一次休息') if presentation.can_start_rest else presentation.next_break_text)
        status_text = presentation.headline
        self._status.setVisible(presentation.detail != presentation.next_break_text and status_text != presentation.next_break_text)
        if self._status.text() != status_text:
            self._status.setText(status_text)

        self._show_clock(presentation.clock)
        if presentation.clock.seconds is None:
            detail = presentation.detail if presentation.detail != presentation.next_break_text else ''
            self._detail.setText(detail)

        paused = bool(first_state_value(state, 'global_pause.active', default=False))
        self._pause_button.setText(tr('恢复全部') if paused else tr('暂停 30 分钟'))
        self._pause_button.setToolTip(presentation.pause_text if paused else tr('暂停软件调暗、休息和专注效果，30 分钟后自动恢复'))
        for effect in presentation.effects:
            label = self._effect_rows.get(effect.feature_id)
            if label is None:
                continue
            value = effect.status_text
            if effect.effective_enabled:
                if effect.feature_id == 'filter':
                    value = f'{first_state_value(state, "display.color_temperature", default=6500)} K · {value}'
                elif effect.feature_id == 'dimmer':
                    level = int(first_state_value(state, 'display.dim_level', default=0))
                    from opencareyes.constants import DIM_MAX
                    value = f'{round(level * 100 / DIM_MAX)}% · {value}'
            if effect.resume_condition:
                value += f' · {effect.resume_condition}'
            label.setText(value)
            action = self._effect_buttons[effect.feature_id]
            action.setAccessibleDescription(value)
            action.setToolTip(effect.detail)


class PetCatalogPage(ScrollPage):
    """Pet selection, appearance automation, and motion preferences."""

    def __init__(self, controller, parent=None, *, asset_repository=None):
        super().__init__(parent)
        self._controller = controller
        self._asset_repository = asset_repository
        self._rendering = False
        self._catalog_signature = None
        self._compact = None
        self._active_pet_id = ''
        self._last_wardrobe_state = None
        self._last_wardrobe_announcement = ''
        self._loading_outfit_id = ''
        self.layout.addWidget(
            PageHeader(
                tr('伙伴'),
                tr('选一位桌面伙伴，试试摸摸头或一起玩。'),
            )
        )

        self._wardrobe_card = self._build_wardrobe_card()

        selector = Card()
        row = QBoxLayout(QBoxLayout.LeftToRight)
        self._selector_layout = row
        self._pet_combo = QComboBox()
        self._pet_combo.setAccessibleName(tr('选择桌面宠物'))
        self._portraits = ChoiceStrip(self._pet_combo, icon_size=QSize(62, 62))
        row.addWidget(self._portraits, 1)
        self._enabled = QCheckBox(tr('在桌面显示伙伴'))
        row.addWidget(self._enabled)
        selector.body.addLayout(row)
        self._personality = QLabel(tr('动作与性格由当前官方宠物包定义。'))
        self._personality.setWordWrap(True)
        self._personality.setObjectName('statusDetail')
        selector.body.addWidget(self._personality)
        self.layout.addWidget(selector)

        appearance = self._behavior_section = Disclosure(tr('大小、声音与行为'))
        scale_row = QBoxLayout(QBoxLayout.LeftToRight)
        self._scale_layout = scale_row
        scale_row.addWidget(QLabel(tr('大小')))
        self._scale = LevelSlider()
        self._scale.setRange(60, 200)
        self._scale.setSingleStep(5)
        self._scale.setAccessibleName(tr('桌面伙伴大小'))
        self._scale_value = QLabel('100%')
        scale_row.addWidget(self._scale, 1)
        scale_row.addWidget(self._scale_value)
        appearance.body.addLayout(scale_row)
        self._follow = QCheckBox(tr('跟随当前活动显示器'))
        self._avoid = QCheckBox(tr('窗口靠近时自动让路'))
        self._sound = QCheckBox(tr('允许伙伴音效'))
        self._chime = QCheckBox(tr('允许整点报时'))
        appearance.body.addWidget(self._follow)
        appearance.body.addWidget(self._avoid)
        appearance.body.addWidget(self._sound)
        appearance.body.addWidget(self._chime)
        countdown_row = QBoxLayout(QBoxLayout.LeftToRight)
        self._countdown_layout = countdown_row
        countdown_row.addWidget(QLabel(tr('休息倒计时')))
        self._countdown_display = QComboBox()
        self._countdown_display.addItem(tr('悬停和托盘'), 'floating')
        self._countdown_display.addItem(tr('仅在托盘显示'), 'tray')
        self._countdown_display.addItem(tr('隐藏倒计时'), 'hidden')
        self._countdown_display.setAccessibleName(tr('休息倒计时显示位置'))
        countdown_row.addWidget(self._countdown_display, 1)
        appearance.body.addLayout(countdown_row)
        interaction = QVBoxLayout()
        interaction.addWidget(appearance)
        self._ferret_actions = CompanionGallery(controller, ferret=True, assets=asset_repository)
        interaction.addWidget(self._ferret_actions)
        self.layout.addLayout(interaction)
        self.layout.addWidget(self._wardrobe_card)
        self._tricks = CompanionGallery(controller)
        self.layout.addWidget(self._tricks)

        self.layout.addStretch()
        self._pet_combo.currentIndexChanged.connect(self._select_pet)
        self._enabled.toggled.connect(self._toggle_enabled)
        self._scale.valueChanged.connect(self._preview_scale)
        self._scale.sliderReleased.connect(
            lambda: controller.set_pet_scale(self._scale.value())
        )
        self._follow.toggled.connect(
            lambda value: self._call_unless_rendering(
                controller.set_follow_active_monitor, value
            )
        )
        self._avoid.toggled.connect(
            lambda value: self._call_unless_rendering(
                controller.set_window_avoidance_enabled, value
            )
        )
        self._sound.toggled.connect(
            lambda value: self._call_unless_rendering(
                controller.set_companion_sound_enabled, value
            )
        )
        self._chime.toggled.connect(
            lambda value: self._call_unless_rendering(
                controller.set_hourly_chime_enabled, value
            )
        )
        self._countdown_display.currentIndexChanged.connect(
            self._countdown_display_changed
        )
        controller.state_changed.connect(self.render)
        wardrobe_changed = getattr(controller, 'wardrobe_changed', None)
        if wardrobe_changed is not None and hasattr(wardrobe_changed, 'connect'):
            wardrobe_changed.connect(self.render_wardrobe)
        loader = getattr(controller, 'ensure_pet_catalog_loaded', None)
        if (
            callable(loader)
            and hasattr(type(controller), 'ensure_pet_catalog_loaded')
        ):
            loader()
        self.render(controller.state)
        self._apply_compact_layout(self.viewport().width() < 640)
        self._apply_wardrobe_grid(self.viewport().width())
        QTimer.singleShot(0, lambda: self._apply_wardrobe_grid(self.viewport().width()))

    def _build_wardrobe_card(self) -> Card:
        wardrobe = Card(
            tr('百变衣橱'),
            tr('单击查看大图，双击立即穿戴；也可按 Enter 或 Space 应用当前造型。'),
        )
        self._wardrobe_status = QLabel(tr('当前：默认外观'))
        self._wardrobe_status.setObjectName('statusValue')
        self._wardrobe_status.setAccessibleName(tr('当前造型状态'))
        wardrobe.body.addWidget(self._wardrobe_status)

        self._wardrobe_content = QWidget()
        content_layout = QBoxLayout(QBoxLayout.RightToLeft)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(12)
        self._wardrobe_content.setLayout(content_layout)
        self._wardrobe_content_layout = content_layout

        self._wardrobe_detail_panel = QWidget()
        self._wardrobe_detail_panel.setObjectName('wardrobeDetailPanel')
        self._wardrobe_detail_panel.setMinimumWidth(220)
        self._wardrobe_detail_panel.setMaximumWidth(280)
        detail_layout = QVBoxLayout(self._wardrobe_detail_panel)
        detail_layout.setContentsMargins(16, 16, 16, 16)
        detail_layout.setSpacing(10)
        self._wardrobe_detail_preview = QLabel(tr('选择造型查看大图'))
        self._wardrobe_detail_preview.setObjectName('wardrobeDetailPreview')
        self._wardrobe_detail_preview.setAccessibleName(tr('当前浏览造型预览'))
        self._wardrobe_detail_preview.setAlignment(Qt.AlignCenter)
        self._wardrobe_detail_preview.setMinimumHeight(144)
        self._wardrobe_detail_preview.setSizePolicy(
            QSizePolicy.Expanding,
            QSizePolicy.Fixed,
        )
        self._wardrobe_detail_title = QLabel(tr('选择一套造型查看详情'))
        self._wardrobe_detail_title.setObjectName('cardHeading')
        self._wardrobe_detail_title.setWordWrap(True)
        self._wardrobe_detail = QLabel('')
        self._wardrobe_detail.setObjectName('statusDetail')
        self._wardrobe_detail.setWordWrap(True)
        self._wardrobe_error = QLabel('')
        self._wardrobe_error.setObjectName('errorLabel')
        self._wardrobe_error.setAccessibleName(tr('衣橱资源错误'))
        self._wardrobe_error.setWordWrap(True)
        detail_layout.addWidget(self._wardrobe_detail_preview)
        detail_layout.addWidget(self._wardrobe_detail_title)
        detail_layout.addWidget(self._wardrobe_detail)
        detail_layout.addWidget(self._wardrobe_error)

        action_row = QBoxLayout(QBoxLayout.LeftToRight)
        self._wardrobe_action_layout = action_row
        self._wear_outfit = QPushButton(tr('穿戴这套'))
        self._wear_outfit.setObjectName('primaryButton')
        self._wear_outfit.setAccessibleName(tr('穿戴当前浏览的整套造型'))
        self._wear_outfit.setMinimumHeight(40)
        self._restore_outfit = QPushButton(tr('恢复默认外观'))
        self._restore_outfit.setObjectName('quietButton')
        self._restore_outfit.setAccessibleName(tr('恢复伙伴默认外观'))
        self._restore_outfit.setMinimumHeight(40)
        action_row.addWidget(self._wear_outfit)
        action_row.addWidget(self._restore_outfit)
        detail_layout.addLayout(action_row)
        detail_layout.removeWidget(self._wardrobe_detail)
        detail_layout.removeWidget(self._wardrobe_error)
        detail_layout.addWidget(self._wardrobe_detail)
        detail_layout.addWidget(self._wardrobe_error)

        self._wardrobe_mode_note = QLabel(
            tr('完整造型只改变伙伴外观，不影响休息、专注和互动逻辑。')
        )
        self._wardrobe_mode_note.setObjectName('statusDetail')
        self._wardrobe_mode_note.setWordWrap(True)
        detail_layout.addWidget(self._wardrobe_mode_note)
        detail_layout.addStretch()
        content_layout.addWidget(self._wardrobe_detail_panel)

        self._wardrobe_gallery = QWidget()
        gallery_layout = QVBoxLayout(self._wardrobe_gallery)
        gallery_layout.setContentsMargins(0, 0, 0, 0)
        gallery_layout.setSpacing(8)
        self._wardrobe_model = _WardrobeModel(
            wardrobe,
            asset_repository=self._asset_repository,
        )
        self._wardrobe_view = _WardrobeListView()
        self._wardrobe_view.setObjectName('wardrobeGallery')
        self._wardrobe_view.setAccessibleName(tr('整套造型图鉴'))
        self._wardrobe_view.setAccessibleDescription(
            tr('单击查看大图，双击穿戴；也可用方向键浏览并按 Enter 或 Space 穿戴。')
        )
        self._wardrobe_view.setModel(self._wardrobe_model)
        self._wardrobe_view.setItemDelegate(_WardrobeDelegate(self._wardrobe_view))
        self._wardrobe_view.setViewMode(QListView.IconMode)
        self._wardrobe_view.setFlow(QListView.LeftToRight)
        self._wardrobe_view.setWrapping(True)
        self._wardrobe_view.setResizeMode(QListView.Adjust)
        self._wardrobe_view.setMovement(QListView.Static)
        self._wardrobe_view.setUniformItemSizes(True)
        self._wardrobe_view.setMouseTracking(True)
        self._wardrobe_view.setSelectionMode(QAbstractItemView.SingleSelection)
        self._wardrobe_view.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self._wardrobe_view.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self._wardrobe_view.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._wardrobe_view.setSpacing(8)
        self._wardrobe_empty = QLabel(
            tr('当前伙伴尚未提供完整造型，将继续使用默认外观。')
        )
        self._wardrobe_empty.setObjectName('statusDetail')
        self._wardrobe_empty.setAccessibleName(tr('衣橱空状态'))
        self._wardrobe_empty.setWordWrap(True)
        gallery_layout.addWidget(self._wardrobe_empty)
        gallery_layout.addWidget(self._wardrobe_view)
        content_layout.addWidget(self._wardrobe_gallery, 1)
        wardrobe.body.addWidget(self._wardrobe_content)

        self._wardrobe_view.selectionModel().currentChanged.connect(
            lambda _current, _previous: self._update_wardrobe_detail()
        )
        self._wardrobe_model.dataChanged.connect(
            lambda _top_left, _bottom_right, _roles: (
                self._update_wardrobe_detail()
            )
        )
        self._wardrobe_view.wear_requested.connect(self._wear_selected_outfit)
        self._wear_outfit.clicked.connect(self._wear_selected_outfit)
        self._restore_outfit.clicked.connect(
            lambda: self._controller.set_pet_outfit(None)
        )
        return wardrobe

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._apply_compact_layout(self.viewport().width() < 640)
        self._apply_wardrobe_grid(self.viewport().width())
        QTimer.singleShot(0, lambda: self._apply_wardrobe_grid(self.viewport().width()))

    def _apply_compact_layout(self, compact: bool) -> None:
        if self._compact is compact:
            return
        self._compact = compact
        direction = QBoxLayout.TopToBottom if compact else QBoxLayout.LeftToRight
        for layout in (
            self._selector_layout,
            self._scale_layout,
            self._countdown_layout,
            self._wardrobe_action_layout,
        ):
            layout.setDirection(direction)
        self._wardrobe_content_layout.setDirection(
            QBoxLayout.TopToBottom if compact else QBoxLayout.RightToLeft
        )
        self._wardrobe_detail_panel.setMinimumWidth(0 if compact else 220)
        self._wardrobe_detail_panel.setMaximumWidth(16_777_215 if compact else 280)
        self.content.layout().setContentsMargins(
            16 if compact else 28,
            16 if compact else 24,
            16 if compact else 28,
            20 if compact else 28,
        )

    def _apply_wardrobe_grid(self, available_width: int) -> None:
        has_items = self._wardrobe_model.rowCount() > 0
        self._wardrobe_empty.setVisible(not has_items)
        self._wardrobe_view.setVisible(has_items)
        if not has_items:
            self._wardrobe_columns = 0
            self._wardrobe_view.setFixedHeight(0)
            return

        gallery_width = self._wardrobe_gallery.width()
        if gallery_width < 240:
            reserved = 0 if self._compact else 300
            margins = 32 if self._compact else 56
            gallery_width = max(240, int(available_width) - reserved - margins)
        if self._compact:
            columns = 1 if gallery_width < 380 else 2
        elif gallery_width < 380:
            columns = 1
        elif gallery_width < 620:
            columns = 2
        else:
            columns = 3
        # Keep the preview and wear button beside the list, including its last row.
        # Reserve the scrollbar gutter up front so adding a row never rewraps.
        gutter = self._wardrobe_view.style().pixelMetric(QStyle.PM_ScrollBarExtent)
        cell_width = max(100, (gallery_width - gutter - 4) // columns)
        cell_height = 196
        self._wardrobe_columns = columns
        self._wardrobe_view.setGridSize(QSize(cell_width, cell_height))
        rows = (self._wardrobe_model.rowCount() + columns - 1) // columns
        self._wardrobe_view.setFixedHeight(min(2, rows) * cell_height + 4)

    def show_section(self, name):
        if name == 'actions' and self._active_pet_id == 'tide_whale':
            QTimer.singleShot(0, self._focus_actions)

    def _focus_actions(self):
        self._tricks.show_all()
        self.verticalScrollBar().setValue(self._tricks.y() - 12)

    def focus_wardrobe(self) -> None:
        '''Reveal the wardrobe and focus the effective or first outfit.'''

        if self._active_pet_id == 'tide_whale':
            self._focus_actions()
            return
        self.verticalScrollBar().setValue(self._wardrobe_card.y() - 16)
        if not self._wardrobe_view.currentIndex().isValid():
            effective = str(
                first_state_value(
                    self._controller.state,
                    'pet_wardrobe.effective_outfit_id',
                    'pet_wardrobe.selected_outfit_id',
                    default='',
                )
            )
            target = self._wardrobe_model.index_for_outfit(effective)
            if not target.isValid() and self._wardrobe_model.rowCount():
                target = self._wardrobe_model.index(0, 0)
            if target.isValid():
                self._wardrobe_view.setCurrentIndex(target)
        self._wardrobe_view.setFocus(Qt.ShortcutFocusReason)
        self._wardrobe_view.scrollTo(self._wardrobe_view.currentIndex())

    def _selected_outfit_entry(self) -> object | None:
        return self._wardrobe_model.entry(self._wardrobe_view.currentIndex())

    def _wear_selected_outfit(self) -> None:
        if self._loading_outfit_id:
            return
        entry = self._selected_outfit_entry()
        if entry is None or not self._wardrobe_model.is_available(
            self._wardrobe_view.currentIndex()
        ):
            return
        outfit_id = str(getattr(entry, 'outfit_id', ''))
        if outfit_id:
            self._controller.set_pet_outfit(outfit_id)

    def _update_wardrobe_detail(self) -> None:
        entry = self._selected_outfit_entry()
        if entry is None:
            empty = self._wardrobe_model.rowCount() == 0
            self._wardrobe_detail_preview.clear()
            self._wardrobe_detail_preview.setText(
                tr('暂无造型') if empty else tr('选择造型查看大图')
            )
            self._wardrobe_detail_title.setText(
                tr('暂无整套造型') if empty else tr('选择一套造型查看详情')
            )
            self._wardrobe_detail.setText(
                tr('当前伙伴将继续使用默认外观。') if empty else ''
            )
            self._wear_outfit.setEnabled(False)
            self._wear_outfit.setText(tr('穿戴这套'))
            return
        display_name = str(getattr(entry, 'display_name', tr('未命名造型')))
        description = str(getattr(entry, 'description', tr('暂无造型说明。')))
        current = self._wardrobe_view.currentIndex()
        available = self._wardrobe_model.is_available(current)
        effective = bool(current.data(_WardrobeModel.EffectiveRole))
        loading = bool(self._loading_outfit_id)
        self._wardrobe_model.ensure_thumbnail(current)
        image = self._wardrobe_model.thumbnail(current)
        self._wardrobe_detail_preview.clear()
        if image.isNull():
            self._wardrobe_detail_preview.setText(
                self._wardrobe_model.thumbnail_placeholder(current)
            )
        else:
            pixmap = QPixmap.fromImage(image).scaled(
                220,
                144,
                Qt.KeepAspectRatio,
                Qt.SmoothTransformation,
            )
            self._wardrobe_detail_preview.setPixmap(pixmap)
        self._wardrobe_detail_title.setText(display_name)
        self._wardrobe_detail.setText(
            description if available else tr('{0}\n资源不可用，当前造型不会改变。', description)
        )
        self._wear_outfit.setEnabled(available and not effective and not loading)
        if loading:
            self._wear_outfit.setText(tr('正在应用…'))
        else:
            self._wear_outfit.setText(tr('已穿戴') if effective else tr('穿戴这套'))

    def render_wardrobe(self, wardrobe_state) -> None:
        """Apply a lightweight wardrobe projection without rebuilding the page."""

        previous_rendering = self._rendering
        self._rendering = True
        try:
            self._apply_wardrobe_state(wardrobe_state)
        finally:
            self._rendering = previous_rendering

    def _apply_wardrobe_state(self, wardrobe_state) -> None:
        wardrobe_state = getattr(wardrobe_state, 'pet_wardrobe', wardrobe_state)
        self._last_wardrobe_state = wardrobe_state
        wardrobe_entries = tuple(
            getattr(wardrobe_state, 'available_outfits', ()) or ()
        )
        wardrobe_mode = str(getattr(wardrobe_state, 'mode', 'automatic'))
        selected_outfit = str(
            getattr(wardrobe_state, 'selected_outfit_id', '')
        )
        effective_outfit = str(
            getattr(wardrobe_state, 'effective_outfit_id', '')
        )
        loading_outfit = str(
            getattr(wardrobe_state, 'loading_outfit_id', '')
        )
        self._loading_outfit_id = loading_outfit

        browsed = self._selected_outfit_entry()
        browsed_id = str(getattr(browsed, 'outfit_id', '')) if browsed else ''
        self._wardrobe_model.set_context(
            self._active_pet_id,
            wardrobe_entries,
            effective_id=effective_outfit,
            loading_id=loading_outfit,
        )
        target = self._wardrobe_model.index_for_outfit(browsed_id)
        if not target.isValid():
            target = self._wardrobe_model.index_for_outfit(
                effective_outfit or selected_outfit
            )
        if not target.isValid() and self._wardrobe_model.rowCount():
            target = self._wardrobe_model.index(0, 0)
        if target.isValid() and target != self._wardrobe_view.currentIndex():
            self._wardrobe_view.setCurrentIndex(target)

        names = {
            str(getattr(entry, 'outfit_id', '')): str(
                getattr(entry, 'display_name', tr('未命名造型'))
            )
            for entry in wardrobe_entries
        }
        if loading_outfit:
            wardrobe_status = (
                tr('正在穿戴：{0}', names.get(loading_outfit, loading_outfit))
            )
        elif wardrobe_mode == 'outfit' and effective_outfit:
            wardrobe_status = (
                tr('已锁定：{0}', names.get(effective_outfit, effective_outfit))
            )
        else:
            wardrobe_status = tr('当前：默认外观')
        self._wardrobe_status.setText(wardrobe_status)

        wardrobe_error = str(getattr(wardrobe_state, 'error', ''))
        self._wardrobe_error.setText(wardrobe_error)
        self._wardrobe_error.setVisible(bool(wardrobe_error))
        self._wardrobe_mode_note.setText(
            tr('双击其他造型即可直接切换；休息和互动逻辑保持不变。')
            if wardrobe_mode == 'outfit' and bool(effective_outfit)
            else tr('完整造型只改变伙伴外观，不影响休息、专注和互动逻辑。')
        )
        self._restore_outfit.setEnabled(
            wardrobe_mode != 'automatic' and not loading_outfit
        )
        self._update_wardrobe_detail()
        self._apply_wardrobe_grid(self.viewport().width())

        announcement = wardrobe_error or wardrobe_status
        self._wardrobe_status.setAccessibleDescription(announcement)
        if announcement != self._last_wardrobe_announcement:
            self._last_wardrobe_announcement = announcement
            alert_event = getattr(QAccessible.Event, 'Alert', None)
            if alert_event is not None and self.isVisible():
                QAccessible.updateAccessibility(
                    QAccessibleEvent(self._wardrobe_status, alert_event)
                )

    def _call_unless_rendering(self, command, value) -> None:
        if not self._rendering:
            command(value)

    def _select_pet(self, index: int) -> None:
        if self._rendering or index < 0:
            return
        self._controller.set_active_pet(str(self._pet_combo.itemData(index)))

    def _toggle_enabled(self, enabled: bool) -> None:
        if not self._rendering:
            self._controller.set_companion_enabled(enabled)

    def _preview_scale(self, value: int) -> None:
        self._scale_value.setText(f'{value}%')
        if not self._rendering and not self._scale.isSliderDown():
            self._controller.set_pet_scale(value)

    def _countdown_display_changed(self, _index: int) -> None:
        if self._rendering:
            return
        setter = getattr(self._controller, 'set_break_countdown_display', None)
        if callable(setter):
            setter(str(self._countdown_display.currentData()))

    def render(self, state) -> None:
        previous_rendering = self._rendering
        self._rendering = True
        try:
            self._render_state(state)
        finally:
            self._rendering = previous_rendering

    def _render_state(self, state) -> None:
        entries = tuple(
            first_state_value(state, 'pet_catalog.available_pets', default=()) or ()
        )
        active = str(
            first_state_value(state, 'pet_catalog.active_pet_id', default='')
        )
        self._active_pet_id = active
        self._tricks.render(state, active)
        self._ferret_actions.render(state, active)
        self._wardrobe_card.setVisible(active != 'tide_whale')
        self._apply_wardrobe_state(
            getattr(state, 'pet_wardrobe', state)
        )
        signature = tuple(
            (
                str(getattr(entry, 'pet_id', '')),
                str(getattr(entry, 'display_name', getattr(entry, 'pet_id', tr('伙伴')))),
            )
            for entry in entries
            if str(getattr(entry, 'pet_id', ''))
        )
        if not signature and active:
            signature = ((active, active.replace('_', ' ').strip() or tr('伙伴')),)
        if signature != self._catalog_signature:
            self._catalog_signature = signature
            with QSignalBlocker(self._pet_combo):
                self._pet_combo.clear()
                for pet_id, display_name in signature:
                    image = QIcon()
                    if pet_id in {'snow_ferret', 'tide_whale'}:
                        image = QIcon(str(Path(PETS_DIR) / pet_id / 'preview.png'))
                    self._pet_combo.addItem(image, display_name, pet_id)
            self._portraits.rebuild()
        index = self._pet_combo.findData(active)
        with QSignalBlocker(self._pet_combo):
            self._pet_combo.setCurrentIndex(max(0, index))
        self._portraits.sync()
        self._personality.setText(companion_hint(active))
        with QSignalBlocker(self._enabled):
            self._enabled.setChecked(
                bool(first_state_value(state, 'companion.enabled', default=True))
            )
        scale = int(first_state_value(state, 'companion.scale_percent', default=100))
        with QSignalBlocker(self._scale):
            self._scale.setValue(scale)
        self._preview_scale(scale)
        with QSignalBlocker(self._follow):
            self._follow.setChecked(
                bool(first_state_value(state, 'companion.follow_active_monitor', default=True))
            )
        with QSignalBlocker(self._avoid):
            self._avoid.setChecked(
                bool(
                    first_state_value(
                        state, 'companion.window_avoidance_enabled', default=True
                    )
                )
            )
        with QSignalBlocker(self._sound):
            self._sound.setChecked(
                bool(first_state_value(state, 'companion.sound_enabled', default=False))
            )
        with QSignalBlocker(self._chime):
            self._chime.setChecked(
                bool(
                    first_state_value(
                        state, 'quick_tools.hourly_chime_enabled', default=False
                    )
                )
            )
        countdown_display = str(
            first_state_value(state, 'breaks.countdown_display', default='floating')
        )
        countdown_index = self._countdown_display.findData(countdown_display)
        if countdown_index >= 0:
            with QSignalBlocker(self._countdown_display):
                self._countdown_display.setCurrentIndex(countdown_index)


class CompanionBreakPage(BreakPage):
    """Break page limited to cadence, prompting and scene choices."""

    def __init__(self, controller, parent=None):
        super().__init__(controller, parent)
        self._reminder_card.body.addWidget(self._force_toggle)
        self._pet_card.hide()
        self._advanced_card.hide()


class StudyDeskPage(QWidget):
    """Keep mature display/focus controls while presenting them as pet abilities."""

    def __init__(self, controller, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        tabs = QTabWidget()
        tabs.setAccessibleName(tr('学习桌工具分类'))
        tabs.addTab(FocusPage(controller), tr('专注陪伴'))
        tabs.addTab(BlueLightPage(controller), tr('屏幕舒适'))
        layout.addWidget(tabs)


class _SectionPages(QWidget):
    """Related settings share one navigation destination and retain lazy loading."""

    sections = ()

    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self._controller = controller
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 16, 0, 0)
        self.tabs = QTabWidget()
        self.tabs.setObjectName("sectionTabs")
        self.tabs.tabBar().setObjectName("sectionBar")
        self.tabs.tabBar().setCursor(Qt.PointingHandCursor)
        self.tabs.tabBar().setDrawBase(False)
        self.tabs.setAccessibleName(tr('设置分类'))
        self._loaded = {}
        for name, _factory in self.sections:
            self.tabs.addTab(QWidget(), tr(name))
        self.tabs.currentChanged.connect(self._select)
        layout.addWidget(self.tabs)
        self._select(0)

    def _select(self, index):
        if index < 0 or index in self._loaded:
            return
        name, factory = self.sections[index]
        page = factory(self._controller)
        self._loaded[index] = page
        old = self.tabs.widget(index)
        with QSignalBlocker(self.tabs):
            self.tabs.removeTab(index)
            self.tabs.insertTab(index, page, tr(name))
            self.tabs.setCurrentIndex(index)
        old.deleteLater()

    def show_section(self, name):
        for index, (label, _factory) in enumerate(self.sections):
            if label == name:
                self.tabs.setCurrentIndex(index)
                self._select(index)
                return


class ScreenRestPage(_SectionPages):
    sections = (('屏幕', BlueLightPage), ('休息', CompanionBreakPage), ('专注', FocusPage))


class PreferencesPage(_SectionPages):
    from opencareyes.ui.settings_page import SettingsPage
    from opencareyes.ui.automation_page import AutomationPage

    sections = (('常规', SettingsPage), ('免打扰', AutomationPage))
