"""Language selection shared by the multilingual welcome and Settings."""

from __future__ import annotations

import logging

from PySide6.QtWidgets import QComboBox, QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from opencareyes.i18n import LANGUAGES, active_language, configure_language, tr


_log = logging.getLogger(__name__)


def language_combo(locale: str) -> QComboBox:
    combo = QComboBox()
    combo.setObjectName("uiLanguageCombo")
    for code, label in LANGUAGES.items():
        combo.addItem(label, code)
    combo.setCurrentIndex(max(0, combo.findData(locale)))
    combo.setAccessibleName(tr("界面语言") + " / Language")
    return combo


class LanguageWelcome(QDialog):
    """Offer languages before services or other windows are created."""

    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self.setObjectName("languageWelcome")
        self.setWindowTitle("OpenCareEyes")
        self._settings = settings
        self._original = active_language()
        self._heading = QLabel("OpenCareEyes")
        self._heading.setObjectName("brandTitle")
        self._hint = QLabel()
        self._hint.setWordWrap(True)
        self._combo = language_combo(self._original)
        self._confirm = QPushButton()
        self._confirm.setObjectName("primaryButton")
        self._confirm.setDefault(True)
        self._error = QLabel()
        self._error.setWordWrap(True)
        self._error.setObjectName("messageBanner")
        self._error.setProperty("kind", "error")
        self._error.hide()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.addWidget(self._heading)
        layout.addWidget(self._hint)
        layout.addWidget(self._combo)
        layout.addWidget(self._error)
        actions = QHBoxLayout()
        actions.addStretch()
        actions.addWidget(self._confirm)
        layout.addLayout(actions)
        self.resize(396, self.sizeHint().height())

        self._combo.currentIndexChanged.connect(self._preview)
        self._confirm.clicked.connect(self._save)
        self._preview()

    def _preview(self) -> None:
        configure_language(self._combo.currentData())
        self._hint.setText(tr("选择界面语言。以后可以在「设置 → 常规」中更改。"))
        self._combo.setAccessibleName(tr("界面语言") + " / Language")
        self._confirm.setText(tr("继续"))
        self._error.hide()

    def _save(self) -> None:
        try:
            self._settings.save_ui_language(active_language())
        except Exception:
            _log.exception("Could not save the selected UI language")
            self._error.setText(tr("无法保存语言设置。你可以重试，或关闭窗口继续。"))
            self._error.show()
            return
        self.accept()

    def reject(self) -> None:
        configure_language(self._original)
        super().reject()
