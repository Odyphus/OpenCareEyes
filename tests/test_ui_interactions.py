"""Exercise the public UI through real controller state and isolated settings."""
from __future__ import annotations

import os

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest  # noqa: E402
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from opencareyes import i18n  # noqa: E402
from opencareyes.config.settings import Settings  # noqa: E402
from opencareyes.constants import DIM_MAX  # noqa: E402
from opencareyes.controller import AppController  # noqa: E402
from opencareyes.core.break_reminder import BreakReminder  # noqa: E402
from opencareyes.ui.blue_light_page import BlueLightPage  # noqa: E402
from opencareyes.ui.automation_page import AutomationPage  # noqa: E402
from opencareyes.ui.companion_pages import CompanionHomePage, PetCatalogPage  # noqa: E402
from opencareyes.ui.focus_page import FocusPage  # noqa: E402
from opencareyes.ui.main_panel import MainPanel  # noqa: E402
from opencareyes.ui.settings_page import SettingsPage  # noqa: E402
from tests.test_controller import FakeCompanion, FakeDisplayEffect, FakeFocus, FakeHotkeys, MemoryStore  # noqa: E402


@pytest.fixture
def controller(qtbot):
    store = MemoryStore()
    settings = Settings(store)
    reminder = BreakReminder()
    hotkeys = FakeHotkeys()
    hotkeys.available = True
    instance = AppController(settings, FakeDisplayEffect(), FakeDisplayEffect(), reminder, FakeFocus(), companion=FakeCompanion(), hotkeys=hotkeys)
    yield instance, store
    reminder.stop()
    instance._pause_timer.stop()
    instance._focus_timer.stop()


@pytest.mark.parametrize('kind', ('dimmer', 'pet_scale', 'focus_dim'))
def test_keyboard_slider_changes_survive_settings_reload(qtbot, controller, kind):
    instance, store = controller
    if kind == 'pet_scale':
        page = PetCatalogPage(instance)
        page._behavior_section.set_expanded(True)
        slider = page._scale
    elif kind == 'focus_dim':
        page = FocusPage(instance)
        slider = page._dim_slider
    else:
        page = BlueLightPage(instance)
        slider = page._dim_slider
    qtbot.addWidget(page)
    page.resize(760, 650)
    page.show()
    slider.setFocus()
    before = slider.value()
    QTest.keyClick(slider, Qt.Key_Left if before == slider.maximum() else Qt.Key_Right)
    assert slider.value() != before
    value = slider.value()
    persisted = Settings(store)
    if kind == 'dimmer':
        assert persisted.dim_level == round(value * DIM_MAX / 100)
    elif kind == 'pet_scale':
        assert persisted.pet_scale_percent == value
        assert instance.state.companion.scale_percent == value
    else:
        assert persisted.focus_dim_level == round(value * 255 / 100)


def test_home_can_enable_rest_and_pause_then_resume(qtbot, controller):
    instance, _store = controller
    instance.set_feature_enabled('breaks', False)
    page = CompanionHomePage(instance)
    qtbot.addWidget(page)
    page.show()
    assert page._rest_button.text() == '开启休息提醒'
    QTest.mouseClick(page._rest_button, Qt.LeftButton)
    assert instance.state.breaks.enabled
    assert page._rest_button.text() == '现在休息'
    QTest.mouseClick(page._rest_button, Qt.LeftButton)
    assert instance.state.breaks.phase == 'resting'
    assert page._rest_button.text() == '结束本次休息'
    QTest.mouseClick(page._rest_button, Qt.LeftButton)
    assert instance.state.breaks.phase == 'working'
    QTest.mouseClick(page._pause_button, Qt.LeftButton)
    assert instance.state.global_pause.active
    assert page._pause_button.text() == '恢复全部'
    QTest.mouseClick(page._pause_button, Qt.LeftButton)
    assert not instance.state.global_pause.active
    assert instance.state.breaks.enabled


def test_home_tick_updates_clock_without_reloading_pet(qtbot, controller, monkeypatch):
    instance, _store = controller
    instance.set_feature_enabled('breaks', True)
    page = CompanionHomePage(instance)
    qtbot.addWidget(page)
    def unexpected_reload(*args, **kwargs):
        raise AssertionError('A countdown tick must not reload the pet preview')
    monkeypatch.setattr(page._preview, 'set_preview', unexpected_reload)
    instance.break_tick.emit(59, 1200)
    assert page._next_break.text() == '0:59'
    assert page._next_break.accessibleName() == '距离下次休息 0:59'
    assert page._progress.value() == 1141
    instance.break_tick.emit(3671, 7200)
    assert page._next_break.text() == '1:01:11'
    assert page._progress.value() == 3529
    monkeypatch.undo()
    instance.pause_all(minutes=30)
    instance.break_tick.emit(58, 1200)
    assert '暂停' in page._next_break.text()
    assert page._progress.isHidden()


@pytest.mark.parametrize('long_left', [600, 1500])
def test_home_progress_uses_the_next_due_interval(qtbot, controller, long_left):
    instance, _store = controller
    timer = instance._break_reminder
    now = 10000
    timer._clock = lambda: now
    instance.set_feature_enabled('breaks', True)
    total = 3000 + long_left
    assert instance.set_break_cadence(1500, 20, True, total, 300)
    timer.start()
    page = CompanionHomePage(instance)
    qtbot.addWidget(page)
    assert page._progress.maximum() == 1500
    # After a short break, the long timer continues instead of restarting.
    for _ in range(2):
        now += 1500
        timer._on_tick()
        assert instance.skip_break()
    assert page._next_break.text() == f'{long_left // 60}:00'
    assert page._progress.maximum() == total
    assert page._progress.value() == 3000
    assert '长休息' in page._detail.text() and '5:00' in page._detail.text()
    now += 1
    timer._on_tick()
    assert page._next_break.text() == f'{long_left // 60 - 1}:59'
    assert page._progress.maximum() == total
    assert page._progress.value() == 3001


def test_home_shortcuts_open_the_right_controls_by_mouse_and_keyboard(qtbot, controller, monkeypatch):
    instance, _store = controller
    opened = []
    monkeypatch.setattr(instance, 'open_windows_night_light', lambda: opened.append('night'))
    panel = MainPanel(instance)
    qtbot.addWidget(panel)
    panel._fit_available_geometry = lambda: None
    panel.show()
    page = panel._stack.currentWidget()
    qtbot.waitUntil(page._quick_card.isVisible)
    assert page.verticalScrollBar().maximum() == 0
    qtbot.mouseClick(page._effect_buttons['focus'], Qt.LeftButton)
    assert isinstance(panel._stack.currentWidget().tabs.currentWidget(), FocusPage)
    panel.show_page('首页')
    page._effect_buttons['dimmer'].setFocus()
    qtbot.keyClick(page._effect_buttons['dimmer'], Qt.Key_Space)
    assert isinstance(panel._stack.currentWidget().tabs.currentWidget(), BlueLightPage)
    panel.show_page('首页')
    qtbot.mouseClick(page._effect_buttons['filter'], Qt.LeftButton)
    assert opened == ['night']


def test_focus_primary_button_starts_and_ends_same_session(qtbot, controller):
    instance, _store = controller
    page = FocusPage(instance)
    qtbot.addWidget(page)
    page.show()
    QTest.mouseClick(page._start_button, Qt.LeftButton)
    assert instance.state.focus.enabled
    assert instance.state.focus.session_ends_at is not None
    assert page._start_button.text() == '结束专注'
    assert not page._duration_combo.isEnabled()
    QTest.mouseClick(page._start_button, Qt.LeftButton)
    assert not instance.state.focus.enabled
    assert instance.state.focus.session_ends_at is None
    assert page._start_button.text() == '开始专注'


def test_home_shortcuts_route_to_details_and_escape_dismisses_feedback_first(qtbot, controller):
    instance, _store = controller
    panel = MainPanel(instance)
    qtbot.addWidget(panel)
    panel._fit_available_geometry = lambda: None
    panel.show()
    home = panel._pages[0]
    home.page_requested.emit('屏幕舒适')
    assert panel._navigation.currentRow() == 2
    assert panel._stack.currentWidget().tabs.tabText(0) == '屏幕'
    panel._show_error('test', '测试错误提示')
    panel.activateWindow()
    panel.setFocus()
    qtbot.wait(20)
    QTest.keyClick(panel, Qt.Key_Escape)
    assert not panel._message.isVisible()
    assert panel.isVisible()
    QTest.keyClick(panel, Qt.Key_Escape)
    assert not panel.isVisible()


def test_settings_disclosure_is_keyboard_operable(qtbot, controller):
    instance, _store = controller
    page = SettingsPage(instance)
    qtbot.addWidget(page)
    page.show()
    section = page._hotkey_section
    assert section.contents.isHidden()
    section.toggle.setFocus()
    QTest.keyClick(section.toggle, Qt.Key_Space)
    assert section.contents.isVisible()
    assert '收起' in section.toggle.accessibleName()
    QTest.keyClick(section.toggle, Qt.Key_Space)
    assert section.contents.isHidden()


def test_unsaved_hotkeys_survive_other_setting_changes(qtbot, controller):
    instance, store = controller
    page = SettingsPage(instance)
    qtbot.addWidget(page)
    page.show()
    page._hotkey_section.set_expanded(True)
    edit = page._hotkey_edits['filter']
    edit.setKeySequence('Ctrl+Shift+9')
    page._theme_combo.setFocus()
    instance.set_theme('dark')
    assert edit.keySequence().toString() == 'Ctrl+Shift+9'
    assert '尚未保存' in page._hotkey_notice.text()
    assert page._save_hotkeys_button.isEnabled()
    page.ensureWidgetVisible(page._save_hotkeys_button, 0, 16)
    page._save_hotkeys_button.setFocus()
    qtbot.wait(20)
    QTest.keyClick(page._save_hotkeys_button, Qt.Key_Space)
    assert Settings(store).hotkey_filter == 'ctrl+shift+9'
    assert '已保存' in page._hotkey_notice.text()


def test_automation_settings_fit_the_narrow_window_without_horizontal_clipping(qtbot, controller):
    instance, _store = controller
    page = AutomationPage(instance)
    qtbot.addWidget(page)
    page.resize(448, 520)
    page.show()
    qtbot.waitUntil(lambda: page.content.width() <= page.viewport().width())
    assert page._rules_table.columnCount() == 4


@pytest.fixture(scope="module")
def navigation_fonts(qapp):
    """The offscreen Windows plugin may otherwise measure Latin text as square glyphs."""
    from pathlib import Path
    from PySide6.QtGui import QFontDatabase

    registered = []
    if os.name == 'nt' and qapp.platformName() == 'offscreen':
        directory = Path(os.environ["WINDIR"]) / "Fonts"
        for family, file in (('Segoe UI', 'segoeui.ttf'), ('Microsoft YaHei UI', 'msyh.ttc')):
            if family not in QFontDatabase.families() and (directory / file).is_file():
                font_id = QFontDatabase.addApplicationFont(str(directory / file))
                assert font_id >= 0
                registered.append(font_id)
    yield
    for font_id in registered:
        QFontDatabase.removeApplicationFont(font_id)


@pytest.mark.usefixtures('navigation_fonts')
@pytest.mark.parametrize('theme', ('light', 'dark'))
@pytest.mark.parametrize('locale', sorted(i18n.LANGUAGES))
def test_compact_navigation_keeps_every_destination_visible(qtbot, controller, theme, locale):
    from pathlib import Path
    from PySide6.QtWidgets import QApplication, QStyle, QStyleOptionViewItem

    app = QApplication.instance()
    previous = app.styleSheet()
    previous_language = i18n.active_language()
    i18n.configure_language(locale)
    instance, _store = controller
    panel = MainPanel(instance)
    qtbot.addWidget(panel)
    panel._fit_available_geometry = lambda: None
    try:
        style_path = Path(__file__).resolve().parents[1] / f'assets/styles/{theme}.qss'
        app.setStyleSheet(style_path.read_text(encoding='utf-8'))
        panel.show()
        for width in (480, 560, 760, 980):
            panel.resize(width, 520)
            qtbot.wait(30)
            navigation = panel._navigation
            assert navigation.horizontalScrollBar().maximum() == 0
            if panel._subtitle.isVisible():
                assert panel._subtitle.sizeHint().width() <= panel._subtitle.width()
            for index in range(navigation.count()):
                rect = navigation.visualItemRect(navigation.item(index))
                assert rect.left() >= 0
                assert rect.right() < navigation.viewport().width()
                option = QStyleOptionViewItem()
                navigation.initViewItemOption(option)
                navigation.itemDelegate().initStyleOption(option, navigation.model().index(index, 0))
                option.rect = rect
                text_rect = navigation.style().subElementRect(QStyle.SE_ItemViewItemText, option, navigation)
                assert option.fontMetrics.horizontalAdvance(option.text) <= text_rect.width()
    finally:
        app.setStyleSheet(previous)
        i18n.configure_language(previous_language)


def test_choices_follow_state_across_layouts_and_keyboard(qtbot, controller):
    instance, store = controller
    page = SettingsPage(instance)
    qtbot.addWidget(page)
    page.resize(880, 680)
    page.show()
    choices = page._themes
    dark = choices._buttons[page._theme_combo.findData("dark")]
    qtbot.waitUntil(dark.isVisible)
    qtbot.mouseClick(dark, Qt.LeftButton)
    assert dark.isChecked() and Settings(store).theme == "dark"
    instance.set_theme("light")
    assert choices._buttons[page._theme_combo.findData("light")].isChecked()
    choices.setFixedWidth(130)
    qtbot.waitUntil(page._theme_combo.isVisible)
    assert page._theme_combo.currentData() == "light"
    page._theme_combo.setCurrentIndex(0)
    choices.setFixedWidth(590)
    qtbot.waitUntil(choices._buttons[0].isVisible)
    assert choices._buttons[0].isChecked()
    assert Settings(store).theme == "system"


def test_focus_dial_tracks_one_session_only_when_visible(qtbot, controller):
    instance, _ = controller
    page = FocusPage(instance)
    qtbot.addWidget(page)
    page.resize(880, 680)
    page.show()
    qtbot.mouseClick(page._durations._buttons[3], Qt.LeftButton)
    assert page._dial.text() == "∞"
    page._start_button.click()
    assert not page._ticker.isActive() and instance.state.focus.session_ends_at is None
    page._start_button.click()
    page._durations._buttons[1].click()
    assert page._dial.text() == "45:00"
    page._start_button.click()
    assert page._ticker.isActive() and instance.state.focus.session_seconds == 2700
    deadline = instance.state.focus.session_ends_at
    page.hide()
    assert not page._ticker.isActive()
    page.show()
    assert page._ticker.isActive() and instance.state.focus.session_ends_at == deadline
    page._start_button.click()
    assert not page._ticker.isActive() and instance.state.focus.session_seconds == 0


def test_dim_presets_preview_without_enabling_the_screen_effect(qtbot, controller):
    instance, store = controller
    instance.set_feature_enabled("dimmer", False)
    page = BlueLightPage(instance)
    qtbot.addWidget(page)
    page.resize(850, 680)
    page.show()
    for level, button in page._levels.items():
        qtbot.mouseClick(button, Qt.LeftButton)
        assert page._dim_slider.value() == level and button.isChecked()
        assert page._sample._opacity == round(level * DIM_MAX / 100)
        assert not instance.state.display.dimmer_enabled
        assert Settings(store).dim_level == page._sample._opacity
    slider = page._dim_slider
    pt = slider.rect().center()
    pt.setX(round(slider.width() * .75))
    qtbot.mouseClick(slider, Qt.LeftButton, pos=pt)
    assert 72 <= slider.value() <= 78
    assert not any(b.isChecked() for b in page._levels.values())


def test_sidebar_clock_and_break_settings_share_the_home_tick(qtbot, controller):
    instance, _ = controller
    instance.set_feature_enabled("breaks", True)
    instance._break_reminder.start()
    panel = MainPanel(instance)
    qtbot.addWidget(panel)
    panel._fit_available_geometry = lambda: None
    panel.resize(980, 720)
    panel.show_page("设置")
    instance.set_companion_enabled(False)
    instance.break_tick.emit(113, 1200)
    assert '短休息' in panel._pages[0]._detail.text()
    assert panel._clock_link.isVisible() and "1:53" in panel._clock_link.text()
    panel._clock_link.click()
    page = panel._stack.currentWidget().tabs.currentWidget()
    assert not panel._clock_link.isVisible()
    instance.break_tick.emit(112, 1200)
    assert page._progress.value() == 1088
    page._modes._buttons[-1].click()
    assert page._work_spin.isVisible() and page._break_spin.isEnabled()
    page._modes._buttons[0].click()
    assert not page._work_spin.isVisible() and page._preset_text.isVisible()
    assert "20" in page._preset_text.text()
