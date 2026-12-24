"""Pet-first first-run welcome dialog."""

from __future__ import annotations

from PySide6.QtCore import QRect, Qt
from PySide6.QtWidgets import (
    QApplication,
    QBoxLayout,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from opencareyes.config.defaults import DEFAULT_PET_ID
from opencareyes.i18n import tr
from opencareyes.ui.widgets import Card, set_accessible
from opencareyes.ui.choices import ChoiceStrip
from opencareyes.ui.companion_pages import CompanionHero, FerretPreview, companion_hint


class OnboardingDialog(QDialog):
    """A sub-minute setup flow; changes are committed only on completion."""

    def __init__(self, controller, parent=None, *, asset_repository=None):
        super().__init__(parent)
        self._controller = controller
        self._asset_repository = asset_repository
        catalog = getattr(getattr(controller, "state", None), "pet_catalog", None)
        self._initial_pet = getattr(catalog, "active_pet_id", DEFAULT_PET_ID)
        self.setObjectName("onboardingDialog")
        self.setWindowTitle(tr("欢迎使用 OpenCareEyes"))
        self.setModal(True)
        self.setMinimumSize(360, 320)
        self.resize(720, 520)
        self.setWindowFlag(Qt.WindowContextHelpButtonHint, False)
        self._build_ui()
        self._fit_to_available_geometry()
        self._update_responsive_layout()
        failed = getattr(self._controller, "operation_failed", None)
        if failed is not None:
            failed.connect(self._show_error)
        self._update_navigation()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        self._root_layout = root
        root.setContentsMargins(32, 28, 32, 24)
        root.setSpacing(18)

        brand = QLabel("OpenCareEyes")
        brand.setObjectName("brandTitle")
        header = QHBoxLayout()
        header.addWidget(brand, 1)
        self._step_label = QLabel()
        self._step_label.setObjectName("stepLabel")
        header.addWidget(self._step_label)
        root.addLayout(header)
        self._steps = QProgressBar()
        self._steps.setObjectName("workProgress")
        self._steps.setTextVisible(False)
        self._steps.setFixedHeight(6)
        root.addWidget(self._steps)

        self._stack = QStackedWidget()
        self._stack.addWidget(self._companion_step())
        self._stack.addWidget(self._break_step())
        self._stack.addWidget(self._startup_step())
        self._stack.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self._stack.currentChanged.connect(self._update_navigation)
        self._content_scroll = QScrollArea()
        self._content_scroll.setObjectName("onboardingContentScroll")
        self._content_scroll.setFrameShape(QFrame.NoFrame)
        self._content_scroll.setWidgetResizable(True)
        self._content_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._content_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self._content_scroll.setWidget(self._stack)
        root.addWidget(self._content_scroll, 1)

        navigation = QHBoxLayout()
        self._back_button = QPushButton(tr("上一步"))
        self._back_button.setObjectName("quietButton")
        self._back_button.clicked.connect(
            lambda: self._stack.setCurrentIndex(self._stack.currentIndex() - 1)
        )
        self._next_button = QPushButton(tr("下一步"))
        self._next_button.setObjectName("primaryButton")
        self._next_button.clicked.connect(self._advance)
        set_accessible(self._back_button, tr("返回上一步"))
        set_accessible(self._next_button, tr("进入下一步"))
        navigation.addStretch()
        navigation.addWidget(self._back_button)
        navigation.addWidget(self._next_button)

        self._error_label = QLabel()
        self._error_label.setObjectName("messageBanner")
        self._error_label.setProperty("kind", "error")
        self._error_label.setWordWrap(True)
        self._error_label.setAccessibleName(tr("首次设置错误提示"))
        self._error_label.hide()
        root.addWidget(self._error_label)
        root.addLayout(navigation)

    def apply_theme(self, snapshot) -> None:
        """Apply the shared presentation snapshot without owning theme policy."""

        if snapshot is None:
            return
        self.setProperty("resolvedTheme", str(snapshot.resolved))
        self.setProperty("highContrast", bool(snapshot.high_contrast))
        if snapshot.high_contrast:
            self.setPalette(QApplication.palette())
        style = self.style()
        style.unpolish(self)
        style.polish(self)
        self.update()

    def _companion_step(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        title = QLabel(tr("先认识你的桌面伙伴"))
        title.setObjectName("onboardingTitle")
        description = QLabel(tr("选一位桌面伙伴，试试摸摸头或一起玩。"))
        description.setObjectName("pageDescription")
        description.setWordWrap(True)
        layout.addWidget(title)
        layout.addWidget(description)

        preview = FerretPreview(asset_repository=self._asset_repository)
        card = CompanionHero(preview)
        row = QHBoxLayout()
        self._companion_layout = row
        self._companion_preview = preview
        preview.setMinimumSize(220, 180)
        row.addWidget(preview, 3)
        copy = QVBoxLayout()
        self._pet_choice = QComboBox()
        self._pet_choice.setAccessibleName(tr("选择桌面宠物"))
        self._pet_choice.addItem(tr("蓝色大肥鱼"), "tide_whale")
        self._pet_choice.addItem(tr("鼬鼬 · 白鼬"), "snow_ferret")
        self._pet_choice.setCurrentIndex(max(0, self._pet_choice.findData(self._initial_pet)))
        self._pet_detail = QLabel()
        self._pet_detail.setObjectName("statusDetail")
        self._pet_detail.setWordWrap(True)
        self._pet_choice.currentIndexChanged.connect(self._preview_choice)
        self._preview_choice()
        self._pet_toggle = QCheckBox(tr("在桌面显示伙伴"))
        self._pet_toggle.setChecked(True)
        self._pet_toggle.setToolTip(tr("可随时从托盘显示或隐藏"))
        set_accessible(
            self._pet_toggle,
            tr("显示桌面伙伴"),
            tr("可随时从托盘显示或隐藏"),
        )
        copy.addWidget(ChoiceStrip(self._pet_choice))
        copy.addWidget(self._pet_detail)
        copy.addStretch()
        copy.addWidget(self._pet_toggle)
        row.addLayout(copy, 2)
        card.body.addLayout(row)
        layout.addWidget(card)
        layout.addStretch()
        return page

    def _preview_choice(self) -> None:
        pet_id = self._pet_choice.currentData()
        self._companion_preview.set_preview(
            "preview.png", self._pet_choice.currentText(), pet_id=pet_id
        )
        self._pet_detail.setText(companion_hint(pet_id))

    def _break_step(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        title = QLabel(tr("选择适合你的休息节奏"))
        title.setObjectName("onboardingTitle")
        description = QLabel(tr("默认使用温和提醒，不会突然锁定屏幕。"))
        description.setObjectName("pageDescription")
        description.setWordWrap(True)
        layout.addWidget(title)
        layout.addWidget(description)

        card = Card()
        self._break_group = QButtonGroup(self)
        options = QHBoxLayout()
        self._break_layout = options
        self._option_columns = (QVBoxLayout(), QVBoxLayout())
        for column in self._option_columns:
            options.addLayout(column, 1)
        for key, label, detail in (
            ("20-20-20", "20-20-20", tr("每 20 分钟远眺 20 秒")),
            ("pomodoro", tr("番茄钟"), tr("专注 25 分钟，休息 5 分钟")),
            ("balanced", tr("平衡节奏"), tr("短休息 + 每小时长休息")),
            ("custom", tr("暂不启用"), tr("以后在休息节奏中设置")),
        ):
            choice = QRadioButton(f"{label}\n{detail}")
            choice.setObjectName("choiceButton")
            choice.setProperty("mode", key)
            choice.setMinimumHeight(78)
            choice.setCursor(Qt.PointingHandCursor)
            set_accessible(choice, f"{label}，{detail}")
            self._break_group.addButton(choice)
            self._option_columns[(len(self._break_group.buttons()) - 1) // 2].addWidget(choice)
            if key == "20-20-20":
                choice.setChecked(True)
        card.body.addLayout(options)
        layout.addWidget(card)
        layout.addStretch()
        return page

    def _startup_step(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        title = QLabel(tr("最后，选择启动方式"))
        title.setObjectName("onboardingTitle")
        description = QLabel(tr("屏幕调暗默认关闭，需要时手动开启；色温在 Windows 夜间模式中设置。"))
        description.setObjectName("pageDescription")
        description.setWordWrap(True)
        layout.addWidget(title)
        layout.addWidget(description)

        card = Card()
        self._autostart_toggle = QCheckBox(tr("登录 Windows 后自动启动"))
        self._autostart_toggle.setChecked(True)
        set_accessible(self._autostart_toggle, tr("开机自动启动"))
        card.body.addWidget(self._autostart_toggle)
        layout.addWidget(card)
        layout.addStretch()
        return page

    def _available_geometry(self) -> QRect:
        screen = self.screen() or QApplication.primaryScreen()
        if screen is None:
            return QRect(0, 0, self.width(), self.height())
        return screen.availableGeometry()

    def _fit_to_available_geometry(self) -> None:
        geometry = self._available_geometry()
        inset = 16
        usable_width = max(1, geometry.width() - inset * 2)
        usable_height = max(1, geometry.height() - inset * 2)
        minimum_width = min(360, usable_width)
        minimum_height = min(320, usable_height)
        self.setMinimumSize(minimum_width, minimum_height)
        self.resize(
            max(minimum_width, min(self.width(), usable_width)),
            max(minimum_height, min(self.height(), usable_height)),
        )

    def _update_responsive_layout(self) -> None:
        if not hasattr(self, "_content_scroll"):
            return
        content_width = self._content_scroll.viewport().width()
        if content_width <= 0:
            content_width = max(0, self.width() - 64)
        narrow = content_width < 640
        direction = QBoxLayout.TopToBottom if narrow else QBoxLayout.LeftToRight
        self._companion_layout.setDirection(direction)
        choices = self._break_group.buttons()
        required = 2 * max(choice.sizeHint().width() for choice in choices) + 58
        self._break_layout.setDirection(
            QBoxLayout.TopToBottom if narrow or content_width < required else QBoxLayout.LeftToRight
        )
        self._companion_preview.setMinimumSize(
            160 if narrow else 220,
            120 if narrow else 180,
        )
        self._root_layout.setContentsMargins(
            16 if narrow else 32,
            16 if narrow else 28,
            16 if narrow else 32,
            16 if narrow else 24,
        )
        self._stack.updateGeometry()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._update_responsive_layout()

    def showEvent(self, event) -> None:
        self._fit_to_available_geometry()
        super().showEvent(event)
        self._update_responsive_layout()

    def _update_navigation(self, *_args) -> None:
        index = self._stack.currentIndex()
        self._steps.setRange(0, self._stack.count())
        self._steps.setValue(index + 1)
        self._content_scroll.verticalScrollBar().setValue(0)
        self._step_label.setText(tr('步骤 {0} / {1}', index + 1, self._stack.count()))
        self._steps.setAccessibleName(self._step_label.text())
        self._back_button.setVisible(index > 0)
        last = index == self._stack.count() - 1
        self._next_button.setText(tr("完成设置") if last else tr("下一步"))
        self._next_button.setAccessibleName(tr("完成首次设置") if last else tr("进入下一步"))

    def _advance(self) -> None:
        if self._stack.currentIndex() < self._stack.count() - 1:
            self._stack.setCurrentIndex(self._stack.currentIndex() + 1)
            return
        if self._commit():
            self.accept()

    def _commit(self) -> bool:
        self._error_label.clear()
        self._error_label.hide()

        if not self._run_command(
            self._controller.set_feature_enabled, "dimmer", False,
        ):
            return False

        break_button = self._break_group.checkedButton()
        if break_button is None:
            self._show_error("onboarding_break", tr("请选择一个休息节奏后重试。"))
            return False
        mode = break_button.property("mode")
        display_setter = getattr(
            self._controller,
            "set_break_countdown_display",
            None,
        )
        if callable(display_setter) and not self._run_command(
            display_setter,
            "floating" if self._pet_toggle.isChecked() else "tray",
        ):
            return False
        chosen = self._pet_choice.currentData()
        if chosen != self._initial_pet:
            if not self._run_command(self._controller.set_active_pet, chosen):
                return False
            self._initial_pet = chosen
        companion_setter = getattr(
            self._controller,
            "set_companion_enabled",
            None,
        )
        if callable(companion_setter) and not self._run_command(
            companion_setter,
            self._pet_toggle.isChecked(),
        ):
            return False
        if mode == "custom":
            if not self._run_command(
                self._controller.set_feature_enabled,
                "breaks",
                False,
            ):
                return False
        else:
            if not self._run_command(self._controller.set_break_mode, mode):
                return False
            if not self._run_command(
                self._controller.set_feature_enabled,
                "breaks",
                True,
            ):
                return False

        if not self._run_command(
            self._controller.set_autostart,
            self._autostart_toggle.isChecked(),
        ):
            return False
        complete = getattr(self._controller, "complete_onboarding", None)
        if not callable(complete):
            complete = getattr(self._controller, "mark_onboarding_complete", None)
        if not callable(complete):
            self._show_error("onboarding", tr("无法保存首次设置，请重试。"))
            return False
        return self._run_command(complete)

    def _run_command(self, command, *args, **kwargs) -> bool:
        if command(*args, **kwargs):
            return True
        if self._error_label.isHidden():
            self._show_error("onboarding", tr("设置未能应用，请检查后重试。"))
        return False

    def _show_error(self, _code: str, message: str) -> None:
        self._error_label.setText(tr('设置未能完成：{0}', message))
        self._error_label.show()


# Both names are kept because integration branches used each while v0.2 was built.
WelcomeWizard = OnboardingDialog
