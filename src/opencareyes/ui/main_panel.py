"""OpenCareEyes v0.2 main window with Soft Fluent side navigation."""

from __future__ import annotations

import os

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QBoxLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QListView,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from opencareyes.i18n import tr
from opencareyes.constants import ICONS_DIR
from opencareyes.ui.companion_pages import (
    CompanionHomePage,
    PetCatalogPage,
    ScreenRestPage,
    PreferencesPage,
)
from opencareyes.ui.widgets import first_state_value


_PAGES = (
    ('首页', CompanionHomePage, 'nav-overview.svg'),
    ('伙伴', PetCatalogPage, 'nav-companion.svg'),
    ('屏幕与休息', ScreenRestPage, 'nav-display.svg'),
    ('设置', PreferencesPage, 'nav-settings.svg'),
)

_PAGE_ROUTES = {
    'pet_actions': ('伙伴', 'actions'),
    'settings': ('设置', '常规'), 'quiet_rules': ('设置', '免打扰'),
    '陪伴屋': ('首页', ''), '宠物图鉴': ('伙伴', ''),
    '学习桌': ('屏幕与休息', '专注'), '屏幕舒适': ('屏幕与休息', '屏幕'),
    '休息角': ('屏幕与休息', '休息'), '自动日程': ('设置', '免打扰'), '免打扰': ('设置', '免打扰'),
}


class MainPanel(QWidget):
    """Top-level settings window; every page observes one ``AppState``."""

    def __init__(self, controller, parent=None, *, asset_repository=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self._controller = controller
        self._asset_repository = asset_repository
        self._applied_theme = ""
        self.setObjectName("mainPanel")
        self.setWindowTitle(tr('OpenCareEyes · 桌面伙伴'))
        self.resize(980, 720)
        # Pages scroll independently, so a compact top-level minimum is safer
        # on 200% DPI laptops than forcing the window below the work area.
        self.setMinimumSize(480, 320)
        self.setWindowFlags(self.windowFlags() | Qt.Window)
        self.setAttribute(Qt.WA_DeleteOnClose, False)
        self._build_ui()
        self._connect_signals()
        self._render(controller.state)

    def _build_ui(self) -> None:
        root = QHBoxLayout(self)
        self._root_layout = root
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self._sidebar = QFrame()
        self._sidebar.setObjectName("sidebar")
        self._sidebar.setAttribute(Qt.WA_StyledBackground, True)
        self._sidebar.setFixedWidth(188)
        sidebar_layout = QVBoxLayout(self._sidebar)
        self._sidebar_layout = sidebar_layout
        sidebar_layout.setContentsMargins(18, 22, 18, 18)
        sidebar_layout.setSpacing(12)

        self._logo = QLabel()
        self._logo.setPixmap(QIcon(os.path.join(ICONS_DIR, 'app-icon.png')).pixmap(QSize(29, 29)))
        self._logo.setAccessibleName("OpenCareEyes")
        wordmark = QHBoxLayout()
        wordmark.setSpacing(6)
        wordmark.addWidget(self._logo)
        self._brand = QLabel("OpenCareEyes")
        self._brand.setObjectName("brandTitle")
        self._brand.setAccessibleName(tr("OpenCareEyes 主导航"))
        self._subtitle = QLabel(tr('陪你专注，也陪你休息'))
        self._subtitle.setObjectName("brandSubtitle")
        self._subtitle.setWordWrap(True)
        wordmark.addWidget(self._brand, 1)
        sidebar_layout.addLayout(wordmark)
        sidebar_layout.addWidget(self._subtitle)

        self._navigation = QListWidget()
        self._navigation.setObjectName("navigation")
        self._navigation.setFrameShape(QFrame.NoFrame)
        self._navigation.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._navigation.setAccessibleName(tr("页面导航"))
        self._navigation.setIconSize(QSize(20, 20))
        self._nav_labels = []
        for index, (label, _, icon_name) in enumerate(_PAGES):
            label = tr(label)
            item = QListWidgetItem(label)
            item.setIcon(QIcon(os.path.join(ICONS_DIR, icon_name)))
            item.setData(Qt.UserRole, index)
            item.setToolTip(f"Ctrl+{index + 1}")
            item.setTextAlignment(Qt.AlignVCenter | Qt.AlignLeft)
            item.setSizeHint(QSize(0, 44))
            item.setData(Qt.AccessibleTextRole, label)
            self._navigation.addItem(item)
            self._nav_labels.append(label)
        sidebar_layout.addWidget(self._navigation, 1)

        self._privacy = QLabel(tr("本地运行 · 无账号 · 无遥测"))
        self._privacy.setObjectName("sidebarFooter")
        self._privacy.setWordWrap(True)
        self._clock_link = QPushButton()
        self._clock_link.setObjectName("sidebarClock")
        self._clock_link.setCursor(Qt.PointingHandCursor)
        self._clock_link.setToolTip(tr("调整休息节奏"))
        self._clock_link.clicked.connect(lambda: self.show_page("休息角"))
        sidebar_layout.addWidget(self._clock_link)
        sidebar_layout.addWidget(self._privacy)
        root.addWidget(self._sidebar)

        content = QFrame()
        self._content_area = content
        content.setObjectName("contentArea")
        content.setAttribute(Qt.WA_StyledBackground, True)
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)

        self._message = QLabel(content)
        self._message.setObjectName("messageBanner")
        self._message.setWordWrap(True)
        self._message.setAccessibleName(tr("操作提示"))
        self._message.setContentsMargins(0, 0, 36, 0)
        self._message.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self._message_close = QPushButton('×', self._message)
        self._message_close.setObjectName('quietButton')
        self._message_close.setAccessibleName(tr('关闭操作提示'))
        self._message_close.setFixedSize(32, 32)
        self._message_close.clicked.connect(self._message.hide)
        self._message.hide()
        self._message_timer = QTimer(self)
        self._message_timer.setSingleShot(True)
        self._message_timer.setInterval(6000)
        self._message_timer.timeout.connect(self._message.hide)

        self._stack = QStackedWidget()
        self._stack.setObjectName("pageStack")
        self._pages = [None] * len(_PAGES)
        for _ in _PAGES:
            self._stack.addWidget(QWidget())
        self._ensure_page(0)
        content_layout.addWidget(self._stack, 1)
        root.addWidget(content, 1)

        self._navigation.currentRowChanged.connect(self._select_page)
        self._navigation.setCurrentRow(0)
        self._shortcuts = []
        for index in range(len(_PAGES)):
            shortcut = QShortcut(QKeySequence(f"Ctrl+{index + 1}"), self)
            shortcut.activated.connect(lambda page=index: self._navigation.setCurrentRow(page))
            self._shortcuts.append(shortcut)
        escape = QShortcut(QKeySequence('Esc'), self)
        escape.activated.connect(self._dismiss_or_hide)
        self._shortcuts.append(escape)
        self._update_responsive_layout()

    def _ensure_page(self, index: int) -> QWidget:
        page = self._pages[index]
        if page is not None:
            return page

        placeholder = self._stack.widget(index)
        _, page_class, _ = _PAGES[index]
        if page_class in {CompanionHomePage, PetCatalogPage}:
            page = page_class(
                self._controller,
                asset_repository=self._asset_repository,
            )
        else:
            page = page_class(self._controller)
        self._stack.removeWidget(placeholder)
        placeholder.deleteLater()
        self._stack.insertWidget(index, page)
        self._pages[index] = page
        if hasattr(page, "clock_changed"):
            page.clock_changed.connect(self._update_clock_link)
        if isinstance(page, ScreenRestPage):
            page.tabs.currentChanged.connect(self._update_clock_link)
        route_requested = getattr(page, 'page_requested', None)
        if route_requested is not None and hasattr(route_requested, 'connect'):
            route_requested.connect(self.show_page)
        return page

    def _select_page(self, index: int) -> None:
        if not 0 <= index < len(_PAGES):
            return
        self._stack.setCurrentWidget(self._ensure_page(index))

        self._update_clock_link()

    def _update_clock_link(self):
        clock = getattr(self._pages[0], "clock", None)
        page = self._stack.currentWidget()
        show = (
            clock is not None and clock.seconds is not None
            and self.width() >= 880 and self.height() >= 540
            and page is not self._pages[0]
            and not (isinstance(page, ScreenRestPage) and page.tabs.currentIndex() == 1)
        )
        self._clock_link.setVisible(show)
        if show:
            self._clock_link.setText(tr("下一次休息") + "\n" + clock.display)
            self._clock_link.setAccessibleName(clock.text)

    def _connect_signals(self) -> None:
        self._controller.state_changed.connect(self._render)
        failed = getattr(self._controller, "operation_failed", None)
        if failed is not None:
            failed.connect(self._show_error)
        notification = getattr(self._controller, "notification_requested", None)
        if notification is not None:
            notification.connect(self._show_notification)

    def _render(self, state) -> None:
        theme = str(first_state_value(state, "general.theme", default="system"))
        pet_name = str(
            first_state_value(
                state,
                'pet_catalog.active_display_name',
                default=tr('伙伴'),
            )
        )
        self.setWindowTitle(tr('OpenCareEyes · {0}桌面伙伴', pet_name))
        self.apply_theme(theme)

    def apply_theme(self, theme: str) -> None:
        app = QApplication.instance()
        if app is None:
            return
        applier = getattr(app, "apply_theme", None)
        resolved = applier(theme) if callable(applier) else theme
        self._applied_theme = str(resolved)

    def _update_responsive_layout(self) -> None:
        narrow = self.width() < 760
        compact = self.width() < 880
        metrics = self._navigation.fontMetrics()
        # Leave room for item padding and the focus outline in both themes.
        slots = [metrics.horizontalAdvance(text) + 32 for text in self._nav_labels]
        if narrow:
            self._root_layout.setDirection(QBoxLayout.TopToBottom)
            self._sidebar.setMinimumWidth(0)
            self._sidebar.setMaximumWidth(16777215)
            self._sidebar.setFixedHeight(64)
            self._sidebar_layout.setContentsMargins(8, 6, 8, 6)
            self._navigation.setFlow(QListView.LeftToRight)
            self._navigation.setWrapping(False)
            self._navigation.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            self._navigation.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
            spare = max(0, self.width() - 16 - sum(slots))
            share, remainder = divmod(spare, len(slots))
            slots = [size + share + int(i < remainder) for i, size in enumerate(slots)]
        else:
            self._root_layout.setDirection(QBoxLayout.LeftToRight)
            self._sidebar.setMinimumHeight(0)
            self._sidebar.setMaximumHeight(16777215)
            margin = 10 if compact else 14
            icon_space = self._navigation.iconSize().width() + 8
            brand_width = self._brand.sizeHint().width() + 36 if not compact else 0
            self._sidebar.setFixedWidth(max(188, max(brand_width, max(slots) + icon_space) + 2 * margin))
            self._sidebar_layout.setContentsMargins(margin, 22, margin, 18)
            self._navigation.setFlow(QListView.TopToBottom)
            self._navigation.setWrapping(False)
            self._navigation.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
            self._navigation.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._logo.setVisible(not compact)
        self._brand.setVisible(not compact)
        self._subtitle.setVisible(not compact)
        self._privacy.setVisible(not compact)
        self._update_clock_link()
        for index, label in enumerate(self._nav_labels):
            item = self._navigation.item(index)
            item.setText(label)
            if narrow:
                item.setIcon(QIcon())
                item.setSizeHint(QSize(slots[index], 44))
            else:
                item.setIcon(QIcon(os.path.join(ICONS_DIR, _PAGES[index][2])))
                item.setSizeHint(QSize(0, 44))
            item.setToolTip(
                f"{label} · Ctrl+{index + 1}" if compact else f"Ctrl+{index + 1}"
            )
        QTimer.singleShot(0, self._position_message)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._update_responsive_layout()
        self._position_message()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._fit_available_geometry()

    def _fit_available_geometry(self) -> None:
        screen = self.screen() or QApplication.primaryScreen()
        if screen is None:
            return
        area = screen.availableGeometry().adjusted(8, 8, -8, -8)
        width = min(self.width(), max(self.minimumWidth(), area.width()))
        height = min(self.height(), max(self.minimumHeight(), area.height()))
        if self.size() != QSize(width, height):
            self.resize(width, height)
        geometry = self.frameGeometry()
        x = min(max(geometry.x(), area.left()), area.right() - geometry.width() + 1)
        y = min(max(geometry.y(), area.top()), area.bottom() - geometry.height() + 1)
        if geometry.x() != x or geometry.y() != y:
            self.move(x, y)

    def _show_error(self, code: str, message: str) -> None:
        self._message.setProperty("kind", "error")
        self._message.setText(tr('操作未完成：{0}', message))
        self._message.style().unpolish(self._message)
        self._message.style().polish(self._message)
        self._message.show()
        self._message.raise_()
        self._message_timer.stop()
        self._position_message()

    def _show_notification(self, title: str, message: str) -> None:
        self._message.setProperty("kind", "info")
        self._message.setText(f"{title}：{message}")
        self._message.style().unpolish(self._message)
        self._message.style().polish(self._message)
        self._message.show()
        self._message.raise_()
        self._position_message()
        self._message_timer.start()

    def _position_message(self) -> None:
        if not hasattr(self, '_message') or not self._message.isVisible():
            return
        available = max(180, self._content_area.width() - 32)
        width = min(520, available)
        self._message.setFixedWidth(width)
        self._message.adjustSize()
        self._message.move(
            max(16, self._content_area.width() - width - 16),
            max(12, self._content_area.height() - self._message.height() - 16),
        )
        self._message_close.move(width - 36, 4)
        self._message_close.raise_()

    def _dismiss_or_hide(self) -> None:
        if self._message.isVisible():
            self._message.hide()
            self._message_timer.stop()
        else:
            self.hide()

    def show_page(self, name: str) -> None:
        """Open a named page; used by tray menu shortcuts."""

        if name == "wardrobe":
            self.focus_wardrobe()
            return
        normalized, section = _PAGE_ROUTES.get(name.strip(), (name.strip(), ""))
        for index, (label, _, _) in enumerate(_PAGES):
            if normalized == label:
                self._navigation.setCurrentRow(index)
                page = self._ensure_page(index)
                if section and hasattr(page, "show_section"):
                    page.show_section(section)
                break
        self.show_and_activate()

    def focus_wardrobe(self) -> None:
        for index, (label, _, _) in enumerate(_PAGES):
            if label != '伙伴':
                continue
            self._navigation.setCurrentRow(index)
            page = self._ensure_page(index)
            focus = getattr(page, 'focus_wardrobe', None)
            if callable(focus):
                QTimer.singleShot(0, focus)
            break
        self.show_and_activate()

    def show_and_activate(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def toggle_visible(self) -> None:
        if self.isVisible() and not self.isMinimized():
            self.hide()
        else:
            self.show_and_activate()

    def closeEvent(self, event) -> None:
        """Keep the app in the tray when the settings window is closed."""

        event.ignore()
        self.hide()


class DeferredMainPanel:
    """Create the settings window only when the user asks to see it."""

    def __init__(self, controller, *, asset_repository=None):
        self._controller = controller
        self._asset_repository = asset_repository
        self._panel: MainPanel | None = None

    @property
    def widget(self) -> MainPanel:
        if self._panel is None:
            if self._asset_repository is None:
                self._panel = MainPanel(self._controller)
            else:
                self._panel = MainPanel(
                    self._controller,
                    asset_repository=self._asset_repository,
                )
        return self._panel

    @property
    def is_created(self) -> bool:
        return self._panel is not None

    def show_and_activate(self) -> None:
        self.widget.show_and_activate()

    def toggle_visible(self) -> None:
        if self._panel is None:
            self.show_and_activate()
            return
        self._panel.toggle_visible()

    def show_page(self, name: str) -> None:
        self.widget.show_page(name)

    def focus_wardrobe(self) -> None:
        self.widget.focus_wardrobe()
