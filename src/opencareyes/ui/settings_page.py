"""General, hotkey, privacy, and diagnostics settings."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSize, QSignalBlocker, QStandardPaths, QUrl
from PySide6.QtGui import QDesktopServices, QKeySequence
from PySide6.QtWidgets import (
    QCheckBox,
    QBoxLayout,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QKeySequenceEdit,
    QMessageBox,
    QPushButton,
)

from opencareyes.ui.choices import ChoiceStrip, theme_icon
from opencareyes.i18n import active_language, multilingual_edition, tr
from opencareyes.constants import APP_NAME, APP_VERSION
from opencareyes.ui.language import language_combo
from opencareyes.ui.widgets import Card, Disclosure, PageHeader, ScrollPage, first_state_value, set_accessible


_HOTKEY_FIELDS = (
    ("filter", "打开 Windows 夜间模式"),
    ("dimmer", "屏幕调暗"),
    ("breaks", "休息提醒"),
    ("focus", "专注模式"),
)


class SettingsPage(ScrollPage):
    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self._controller = controller
        self._rendering = False
        self._hotkeys_dirty = False
        self._build_ui()
        self._connect_signals()
        self.render(controller.state)

    def _build_ui(self) -> None:
        self.layout.addWidget(PageHeader(
            tr("设置"),
            tr("按你的习惯调整。常规选项修改后会自动保存。"),
        ))

        general_card = Card(tr("外观与启动"))
        general_form = QFormLayout()
        general_form.setHorizontalSpacing(24)
        general_form.setVerticalSpacing(12)
        self._language_combo = None
        if multilingual_edition():
            self._language_combo = language_combo(active_language())
            general_form.addRow(tr("界面语言"), self._language_combo)
            self._language_notice = QLabel(tr("退出并重新打开 OpenCareEyes 后，语言设置会生效。"))
            self._language_notice.setWordWrap(True)
            self._language_notice.setObjectName("statusDetail")
            general_form.addRow(self._language_notice)
        self._theme_combo = QComboBox()
        self._theme_combo.addItem(tr("跟随系统"), "system")
        self._theme_combo.addItem(tr("亮色"), "light")
        self._theme_combo.addItem(tr("暗色"), "dark")
        set_accessible(self._theme_combo, tr("应用主题"))
        for i in range(self._theme_combo.count()):
            self._theme_combo.setItemIcon(i, theme_icon(self._theme_combo.itemData(i)))
        self._themes = ChoiceStrip(self._theme_combo, icon_size=QSize(56, 38))
        general_form.addRow(tr("主题"), self._themes)
        self._motion_combo = QComboBox()
        self._motion_combo.addItem(tr("跟随系统"), "system")
        self._motion_combo.addItem(tr("标准动画"), "standard")
        self._motion_combo.addItem(tr("减少动画"), "reduced")
        set_accessible(self._motion_combo, tr("动画效果"))
        self._motions = ChoiceStrip(self._motion_combo)
        general_form.addRow(tr("动画效果"), self._motions)
        self._autostart_toggle = QCheckBox(tr("登录 Windows 后自动启动"))
        set_accessible(self._autostart_toggle, tr("开机自动启动"))
        general_form.addRow(tr("开机启动"), self._autostart_toggle)
        general_card.body.addLayout(general_form)
        self.layout.addWidget(general_card)

        hotkey_card = self._hotkey_section = Disclosure(tr("快捷键"), tr("点击输入框后按下组合键，再保存。"))
        hotkey_form = QFormLayout()
        hotkey_form.setHorizontalSpacing(24)
        hotkey_form.setVerticalSpacing(10)
        self._hotkey_edits: dict[str, QKeySequenceEdit] = {}
        for key, label in _HOTKEY_FIELDS:
            edit = QKeySequenceEdit()
            edit.setClearButtonEnabled(True)
            set_accessible(edit, tr('{0}快捷键', tr(label)))
            hotkey_form.addRow(tr(label), edit)
            self._hotkey_edits[key] = edit
            edit.keySequenceChanged.connect(self._hotkeys_edited)
        hotkey_card.body.addLayout(hotkey_form)
        hotkey_actions = self._hotkey_actions = QBoxLayout(QBoxLayout.LeftToRight)
        self._hotkey_notice = QLabel('')
        self._hotkey_notice.setObjectName('statusDetail')
        self._hotkey_notice.setWordWrap(True)
        self._reset_hotkeys_button = QPushButton(tr("恢复默认"))
        self._reset_hotkeys_button.setObjectName("quietButton")
        self._save_hotkeys_button = QPushButton(tr("保存快捷键"))
        self._save_hotkeys_button.setObjectName("primaryButton")
        set_accessible(self._reset_hotkeys_button, tr("恢复默认快捷键"))
        set_accessible(self._save_hotkeys_button, tr("保存快捷键"))
        hotkey_actions.addWidget(self._hotkey_notice, 1)
        hotkey_actions.addWidget(self._reset_hotkeys_button)
        hotkey_actions.addWidget(self._save_hotkeys_button)
        hotkey_card.body.addLayout(hotkey_actions)
        self.layout.addWidget(hotkey_card)

        data_card = self._data_section = Disclosure(
            tr("隐私与诊断"),
            tr("无账号、无遥测。诊断文件不包含窗口标题、前台程序完整路径或位置坐标。"),
        )
        data_actions = QHBoxLayout()
        self._export_button = QPushButton(tr("导出诊断信息"))
        self._export_button.setObjectName("secondaryButton")
        self._reset_button = QPushButton(tr("清除本地设置"))
        self._reset_button.setObjectName("dangerButton")
        set_accessible(self._export_button, tr("导出诊断信息"))
        set_accessible(self._reset_button, tr("清除全部本地设置"))
        data_actions.addWidget(self._export_button)
        data_actions.addWidget(self._reset_button)
        data_actions.addStretch()
        data_card.body.addLayout(data_actions)
        self.layout.addWidget(data_card)

        about_card = Card(tr("关于"))
        app_label = QLabel(f"{APP_NAME}  v{APP_VERSION}")
        app_label.setObjectName("sectionLead")
        description = QLabel(
            tr("本地优先、低打扰的 Windows 护眼助手。\n"
            "Apache-2.0 开源许可 · 核心功能完全离线")
        )
        description.setObjectName("cardDescription")
        description.setWordWrap(True)
        about_card.body.addWidget(app_label)
        about_card.body.addWidget(description)
        update_row = QHBoxLayout()
        self._update_status = QLabel(tr("仅在你点击按钮时访问 GitHub 发布信息。"))
        self._update_status.setObjectName("cardDescription")
        self._update_status.setWordWrap(True)
        self._check_update_button = QPushButton(tr("检查更新"))
        self._check_update_button.setObjectName("secondaryButton")
        self._open_release_button = QPushButton(tr("打开发布页"))
        self._open_release_button.setObjectName("quietButton")
        self._open_release_button.hide()
        self._release_url = ""
        set_accessible(self._check_update_button, tr("手动检查 OpenCareEyes 更新"))
        set_accessible(self._open_release_button, tr("打开 OpenCareEyes 官方发布页"))
        update_row.addWidget(self._update_status, 1)
        update_row.addWidget(self._check_update_button)
        update_row.addWidget(self._open_release_button)
        about_card.body.addLayout(update_row)
        self.layout.addWidget(about_card)
        self.layout.addStretch()

    def _connect_signals(self) -> None:
        if self._language_combo is not None:
            self._language_combo.currentIndexChanged.connect(self._language_changed)
        self._theme_combo.currentIndexChanged.connect(self._theme_changed)
        self._motion_combo.currentIndexChanged.connect(self._motion_changed)
        self._autostart_toggle.toggled.connect(self._autostart_changed)
        self._save_hotkeys_button.clicked.connect(self._save_hotkeys)
        self._reset_hotkeys_button.clicked.connect(self._reset_hotkeys)
        self._check_update_button.clicked.connect(self._check_updates)
        self._open_release_button.clicked.connect(self._open_release)
        self._export_button.clicked.connect(self._export_diagnostics)
        self._reset_button.clicked.connect(self._reset_settings)
        self._controller.state_changed.connect(self.render)

    def _theme_changed(self, index: int) -> None:
        if not self._rendering:
            self._controller.set_theme(self._theme_combo.itemData(index))

    def _motion_changed(self, index: int) -> None:
        if not self._rendering:
            self._controller.set_motion_mode(self._motion_combo.itemData(index))

    def _autostart_changed(self, enabled: bool) -> None:
        if not self._rendering:
            self._controller.set_autostart(enabled)

    def _save_hotkeys(self) -> None:
        mapping = {
            action: edit.keySequence().toString(QKeySequence.PortableText).strip()
            for action, edit in self._hotkey_edits.items()
        }
        values = list(mapping.values())
        normalized = [value.lower() for value in values if value]
        duplicates = {value for value in normalized if normalized.count(value) > 1}
        if duplicates:
            QMessageBox.warning(self, tr("快捷键冲突"), tr("同一个组合键不能分配给多个功能。"))
            return
        setter = getattr(self._controller, "set_hotkeys", None)
        if callable(setter):
            success = setter(mapping)
        else:
            results = [self._controller.set_hotkey(action, value) for action, value in mapping.items()]
            success = all(results)
        if success:
            self._hotkeys_dirty = False
            self._hotkey_notice.setText(tr('快捷键已保存'))
            self.render(self._controller.state)

    def _hotkeys_edited(self, _sequence) -> None:
        if not self._rendering:
            self._hotkeys_dirty = True
            self._hotkey_notice.setText(tr('修改尚未保存'))

    def _reset_hotkeys(self) -> None:
        if self._controller.reset_hotkeys():
            self._hotkeys_dirty = False
            self._hotkey_notice.setText(tr('已恢复默认快捷键'))
            self.render(self._controller.state)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._hotkey_actions.setDirection(QBoxLayout.TopToBottom if self.viewport().width() < 580 else QBoxLayout.LeftToRight)

    def _check_updates(self) -> None:
        checker = getattr(self._controller, "check_for_updates", None)
        if not callable(checker):
            self._update_status.setText(tr("当前版本暂不支持检查更新。"))
            return
        self._check_update_button.setEnabled(False)
        self._update_status.setText(tr("正在检查官方 GitHub 发布信息…"))
        if checker() is False:
            self._check_update_button.setEnabled(True)

    def _open_release(self) -> None:
        if self._release_url:
            QDesktopServices.openUrl(QUrl(self._release_url))

    def _export_diagnostics(self) -> None:
        exporter = getattr(self._controller, "export_diagnostics", None)
        if not callable(exporter):
            return
        documents = QStandardPaths.writableLocation(QStandardPaths.DocumentsLocation)
        suggested = str(Path(documents) / "OpenCareEyes-diagnostics.zip")
        path, _ = QFileDialog.getSaveFileName(
            self,
            tr("导出诊断信息"),
            suggested,
            tr("ZIP 压缩包 (*.zip)"),
        )
        if path:
            exporter(path)

    def _reset_settings(self) -> None:
        resetter = getattr(self._controller, "reset_settings", None)
        if not callable(resetter):
            return
        title = tr("清除本地设置？")
        message = tr("这会恢复所有显示、休息、自动化和快捷键设置。此操作无法撤销。")
        buttons = QMessageBox.Reset | QMessageBox.Cancel
        if self._language_combo is None:
            answer = QMessageBox.question(self, title, message, buttons, QMessageBox.Cancel)
        else:
            dialog = QMessageBox(QMessageBox.Question, title, message, buttons, self)
            dialog.button(QMessageBox.Reset).setText(tr("重置"))
            dialog.button(QMessageBox.Cancel).setText(tr("取消"))
            dialog.setDefaultButton(QMessageBox.Cancel)
            answer = dialog.exec()
        if answer == QMessageBox.Reset:
            resetter()

    def _language_changed(self) -> None:
        if not self._rendering and self._language_combo is not None:
            if not self._controller.set_ui_language(self._language_combo.currentData()):
                self.render(self._controller.state)

    def render(self, state) -> None:
        self._rendering = True
        try:
            theme = str(first_state_value(state, "general.theme", default="system"))
            autostart = bool(first_state_value(state, "general.autostart", default=False))
            index = self._theme_combo.findData(theme)
            if index >= 0:
                with QSignalBlocker(self._theme_combo):
                    self._theme_combo.setCurrentIndex(index)
            motion_mode = str(first_state_value(
                state, "general.motion_mode", default="system"
            ))
            motion_index = self._motion_combo.findData(motion_mode)
            if motion_index >= 0:
                with QSignalBlocker(self._motion_combo):
                    self._motion_combo.setCurrentIndex(motion_index)
            self._themes.sync()
            self._motions.sync()
            with QSignalBlocker(self._autostart_toggle):
                self._autostart_toggle.setChecked(autostart)
            for action, edit in self._hotkey_edits.items():
                value = str(first_state_value(
                    state,
                    f"general.hotkeys.{action}",
                    f"hotkeys.{action}",
                    default="",
                ))
                if not self._hotkeys_dirty and not edit.hasFocus():
                    with QSignalBlocker(edit):
                        edit.setKeySequence(QKeySequence(value))
            hotkeys_available = bool(first_state_value(
                state, "capabilities.hotkeys_available", default=True
            ))
            self._save_hotkeys_button.setEnabled(hotkeys_available)
            for edit in self._hotkey_edits.values():
                edit.setEnabled(hotkeys_available)
            exporter_available = callable(getattr(self._controller, "export_diagnostics", None))
            self._export_button.setEnabled(exporter_available)
            if not exporter_available:
                self._export_button.setToolTip(tr("当前运行环境不支持导出诊断信息"))
            reset_available = callable(getattr(self._controller, "reset_settings", None))
            self._reset_button.setEnabled(reset_available)
            update_status = str(first_state_value(
                state,
                "update.status",
                default="idle",
            ))
            latest = str(first_state_value(
                state,
                "update.latest_version",
                default="",
            ))
            self._release_url = str(first_state_value(
                state,
                "update.release_url",
                default="",
            ))
            if update_status == "checking":
                self._update_status.setText(tr("正在检查官方 GitHub 发布信息…"))
            elif update_status == "available":
                self._update_status.setText(tr('发现新版本 v{0}。', latest))
            elif update_status == "up_to_date":
                self._update_status.setText(tr("没有发现更新的版本。"))
            elif update_status == "failed":
                self._update_status.setText(tr("检查失败，请检查网络后重试。"))
            else:
                self._update_status.setText(tr("仅在你点击按钮时访问 GitHub 发布信息。"))
            self._check_update_button.setEnabled(update_status != "checking")
            self._open_release_button.setVisible(
                update_status == "available" and bool(self._release_url)
            )

            read_only = bool(first_state_value(
                state,
                "general.settings_read_only",
                default=False,
            ))
            if self._language_combo is not None:
                stored = first_state_value(state, "general.ui_language", default=active_language())
                with QSignalBlocker(self._language_combo):
                    index = self._language_combo.findData(stored)
                    self._language_combo.setCurrentIndex(max(0, index))
                self._language_combo.setEnabled(not read_only)
                self._language_notice.setVisible(
                    self._language_combo.currentData() != active_language()
                )
            if read_only:
                for control in (
                    self._theme_combo,
                    self._motion_combo,
                    self._autostart_toggle,
                    self._save_hotkeys_button,
                    self._reset_hotkeys_button,
                    self._reset_button,
                ):
                    control.setEnabled(False)
                    control.setToolTip(tr("设置来自更新版本，当前以只读模式运行"))
        finally:
            self._rendering = False
