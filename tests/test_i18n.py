"""Check the bundled catalogs and the real first-run and Settings controls."""

from __future__ import annotations

import ast
from collections import Counter
import json
import os
from pathlib import Path
from string import Formatter

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings  # noqa: E402
from PySide6.QtWidgets import QComboBox, QPushButton  # noqa: E402

from opencareyes import i18n  # noqa: E402
from opencareyes.config.settings import Settings  # noqa: E402
from opencareyes.controller import AppController  # noqa: E402
from opencareyes.ui import settings_page  # noqa: E402
from opencareyes.ui.break_prompt import BreakPrompt  # noqa: E402
from opencareyes.ui.language import LanguageWelcome  # noqa: E402
from opencareyes.ui.main_panel import MainPanel  # noqa: E402
from opencareyes.ui.pet_bubble import PetBubble  # noqa: E402
from opencareyes.ui.tray_icon import TrayIcon  # noqa: E402


ROOT = Path(__file__).resolve().parents[1]


def unique_catalog_entries(items):
    result = dict(items)
    assert len(result) == len(items)
    return result


def placeholders(value):
    return Counter(
        (field, spec, conversion)
        for _, field, spec, conversion in Formatter().parse(value)
        if field is not None
    )


def test_catalogs_cover_code_and_preserve_message_arguments():
    required = set()
    for path in (ROOT / "src/opencareyes").rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_bytes(), filename=str(path))):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id == "tr"
                and node.args
                and isinstance(node.args[0], ast.Constant)
                and isinstance(node.args[0].value, str)
            ):
                required.add(node.args[0].value)
    for locale in i18n.LANGUAGES.keys() - {"zh-CN"}:
        catalog = json.loads(
            (ROOT / f"assets/i18n/{locale}.json").read_text(encoding="utf-8"),
            object_pairs_hook=unique_catalog_entries,
        )
        assert required <= catalog.keys(), (locale, required - catalog.keys())
        for source, text in catalog.items():
            assert text.strip() and "ZXQ" not in text, (locale, source, text)
            assert placeholders(source) == placeholders(text), (locale, source, text)


@pytest.fixture
def profile(tmp_path):
    path = str(tmp_path / "profile.ini")
    store = QSettings(path, QSettings.IniFormat)
    store.setValue("meta/schema_version", 9)
    store.setValue("general/theme", "dark")
    store.setValue("break/fullscreen_mode", "pause")
    store.sync()
    yield path, Settings(store)
    i18n.configure_language("zh-CN")


@pytest.mark.parametrize("locale", sorted(i18n.LANGUAGES))
def test_welcome_defaults_to_english_and_saves_a_choice(qtbot, profile, locale):
    path, settings = profile
    assert settings.ui_language == "en-US"
    assert not settings.language_welcome_seen
    i18n.configure_language(settings.ui_language)
    dialog = LanguageWelcome(settings)
    qtbot.addWidget(dialog)
    combo = dialog.findChild(QComboBox, "uiLanguageCombo")
    assert combo.currentData() == "en-US"
    assert combo.count() == 7
    assert "Settings" in dialog._hint.text()
    combo.setCurrentIndex(combo.findData(locale))
    assert i18n.active_language() == locale
    assert dialog._hint.text() == i18n.tr("选择界面语言。以后可以在「设置 → 常规」中更改。")
    dialog._confirm.click()
    reopened = Settings(QSettings(path, QSettings.IniFormat))
    assert reopened.language_welcome_seen
    assert reopened.ui_language == locale
    assert reopened.theme == "dark"
    assert reopened.fullscreen_break_mode == "pause"
    assert reopened.schema_version == 9


def test_tray_routes_to_settings_and_choice_applies_on_next_start(qtbot, profile, monkeypatch):
    path, settings = profile
    monkeypatch.setattr(settings_page, "multilingual_edition", lambda: True)
    i18n.configure_language("en-US")
    controller = AppController(settings, manual_dimming_only=True)
    panel = MainPanel(controller)
    qtbot.addWidget(panel)
    tray = TrayIcon(controller, panel)
    menu = tray.contextMenu()
    settings_actions = [
        action for submenu in tray._submenu_refs for action in submenu.actions()
        if action.text() == "Settings…"
    ]
    assert len(settings_actions) == 1
    assert menu.actions()[-1].text() == "Quit OpenCareEyes"
    settings_actions[0].trigger()
    combo = panel.findChild(QComboBox, "uiLanguageCombo")
    assert combo is not None and combo.currentData() == "en-US"
    combo.setCurrentIndex(combo.findData("pt-BR"))
    assert i18n.active_language() == "en-US"
    assert panel._pages[-1].tabs.currentWidget()._language_notice.isVisible()
    reopened = Settings(QSettings(path, QSettings.IniFormat))
    i18n.configure_language(reopened.ui_language)
    assert i18n.tr("屏幕调暗") == "Escurecer tela"
    assert i18n.tr("稍后提醒") == "Adiar lembrete"
    bubble = PetBubble()
    qtbot.addWidget(bubble)
    bubble.show_rest_prompt(panel)
    assert bubble._title.text() == i18n.tr("该休息一下眼睛了")
    prompt = BreakPrompt(controller)
    qtbot.addWidget(prompt)
    prompt.show_prompt("short", "prominent")
    assert prompt._start.text() == "Iniciar pausa"
    assert prompt._snooze_button.text() == "Adiar lembrete"
    tray.deleteLater()


@pytest.mark.parametrize("locale", sorted(i18n.LANGUAGES))
def test_home_actions_open_the_requested_section_in_every_language(qtbot, profile, locale):
    _, settings = profile
    i18n.configure_language(locale)
    controller = AppController(settings, manual_dimming_only=True)
    panel = MainPanel(controller)
    qtbot.addWidget(panel)
    panel.show()
    home = panel._pages[0]
    buttons = home.findChildren(QPushButton)
    for label, section in (("专注", "专注"), ("屏幕调暗", "屏幕"), ("调整休息节奏", "休息")):
        panel._navigation.setCurrentRow(0)
        if section == "休息":
            button, = [b for b in buttons if b.text() == i18n.tr(label)]
        else:
            name = i18n.tr("打开{0}设置", i18n.tr(label))
            button, = [b for b in buttons if b.accessibleName() == name]
        button.click()
        assert panel._stack.currentIndex() == 2, (locale, label)
        tabs = panel._pages[2].tabs
        assert tabs.tabText(tabs.currentIndex()) == i18n.tr(section)
        assert tabs.currentWidget().isVisible()


def test_primary_edition_always_uses_original_text(qtbot, profile, monkeypatch):
    _, settings = profile
    settings.save_ui_language("ja-JP")
    monkeypatch.setattr(settings_page, "multilingual_edition", lambda: False)
    i18n.configure_language("zh-CN")
    page = settings_page.SettingsPage(AppController(settings, manual_dimming_only=True))
    qtbot.addWidget(page)
    assert page.findChild(QComboBox, "uiLanguageCombo") is None
    assert i18n.tr("屏幕调暗") == "屏幕调暗"
