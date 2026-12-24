"""Exercise real desktop hit testing and the single authoritative break clock."""

import pytest
from PySide6.QtCore import QEvent, QPointF, QRect, Qt
from PySide6.QtGui import QEnterEvent, QMouseEvent
from PySide6.QtTest import QSignalSpy
from PySide6.QtWidgets import QApplication

from opencareyes.application.companion_coordinator import CompanionCoordinator
from opencareyes.application.companion_runtime import CompanionRuntime
from opencareyes.application.pet_pack_registry import PetPackRegistry
from opencareyes.config.settings import Settings
from opencareyes.constants import PETS_DIR
from opencareyes.controller import AppController
from opencareyes.core.break_reminder import BreakReminder
from opencareyes.ui.pet_break_hint import PetBreakHint
from opencareyes.ui.pet_surface import PetSurface
from tests.test_companion_runtime import FakeBubble, MemoryStore, RuntimeApplication


def _hover(pet):
    center = pet.rect().center()
    local = QPointF(center)
    QApplication.sendEvent(pet, QEnterEvent(local, local, QPointF(pet.mapToGlobal(center))))


def _leave(pet):
    QApplication.sendEvent(pet, QEvent(QEvent.Leave))


@pytest.fixture(params=['tide_whale', 'snow_ferret'])
def desktop(qtbot, request):
    now = [0.0]
    settings = Settings(MemoryStore())
    settings.active_pet_id = request.param
    settings.break_enabled = True
    reg = PetPackRegistry(PETS_DIR)
    companion = CompanionCoordinator(reg, request.param)
    reminder = BreakReminder(clock=lambda: now[0])
    reminder.set_mode('20-20-20')
    controller = AppController(settings, companion=companion, break_reminder=reminder)
    surface = PetSurface(reg)
    qtbot.addWidget(surface)
    runtime = CompanionRuntime(controller, companion, surface, FakeBubble(),
                               application=RuntimeApplication())
    runtime.start()
    reminder.start()
    surface.move(280, 240)
    try:
        yield surface, surface._break_hint, reminder, now, controller, runtime
    finally:
        runtime.shutdown()
        reminder.stop()
        surface.hide()


def test_hover_tracks_ticks_without_stealing_clicks_or_resetting_breaks(desktop, qtbot):
    pet, hint, reminder, now, controller, runtime = desktop
    clicks = QSignalSpy(pet.short_clicked)
    changed = QSignalSpy(controller.state_changed)
    _hover(pet)
    assert not hint.isVisible()
    qtbot.waitUntil(hint.isVisible, timeout=1500)
    assert hint.accessibleName() == '距离下次休息 20:00'
    assert hint.windowFlags() & Qt.WindowTransparentForInput
    assert hint.windowFlags() & Qt.WindowDoesNotAcceptFocus
    assert not hint.geometry().intersects(pet.geometry())
    assert not runtime._bubble.isVisible()
    assert not runtime.can_move_for_window_avoidance()
    bounds = hint.geometry()
    now[0] = 2.0
    reminder._on_tick()
    assert hint.accessibleName() == '距离下次休息 19:58'
    assert hint.geometry() == bounds
    assert clicks.count() == changed.count() == 0
    _leave(pet)
    assert not hint.isVisible()
    now[0] = 5.0
    reminder._on_tick()
    _hover(pet)
    qtbot.waitUntil(hint.isVisible)
    assert hint.accessibleName() == '距离下次休息 19:55'
    qtbot.mouseClick(pet, Qt.LeftButton, pos=pet.rect().center())
    assert not hint.isVisible()
    assert clicks.count() == 1
    assert reminder.remaining == 1195


def test_countdown_preferences_clear_the_hint_without_stopping_the_clock(desktop, qtbot):
    pet, hint, reminder, now, controller, runtime = desktop
    _hover(pet)
    qtbot.waitUntil(hint.isVisible)
    for mode in ('tray', 'hidden'):
        assert controller.set_break_countdown_display(mode)
        assert not hint.isVisible()
        now[0] += 1
        reminder._on_tick()
        assert not hint.isVisible()
    assert controller.set_break_countdown_display('floating')
    _leave(pet)
    _hover(pet)
    qtbot.waitUntil(hint.isVisible)
    assert hint.accessibleName() == '距离下次休息 19:58'


def test_hover_obeys_pause_rest_snooze_and_disable(desktop, qtbot):
    pet, hint, reminder, now, controller, runtime = desktop
    pet.set_reduced_motion(True)
    _hover(pet)
    qtbot.waitUntil(hint.isVisible)
    reminder.pause()
    assert hint.accessibleName() == '休息计时已暂停'
    reminder.resume()
    assert reminder.start_break_now('short')
    now[0] += 1
    reminder._on_tick()
    assert hint.accessibleName() == '本次休息剩余 0:19'
    reminder.snooze(300)
    now[0] += 1
    reminder._on_tick()
    assert hint.accessibleName() == '已延后 · 4:59 后提醒'
    assert controller.set_feature_enabled('breaks', False)
    assert hint.accessibleName() == '休息提醒未开启'
    runtime.shutdown()
    assert not hint.isVisible()


def test_flyby_transparent_pixels_menu_and_hide_cancel_pending_hint(desktop, qtbot):
    pet, hint, *_ = desktop
    _hover(pet)
    _leave(pet)
    assert not hint._dwell.isActive()
    _hover(pet)
    blank = QPointF(1, 1)
    QApplication.sendEvent(pet, QMouseEvent(
        QEvent.MouseMove, blank, QPointF(pet.mapToGlobal(blank.toPoint())),
        Qt.NoButton, Qt.NoButton, Qt.NoModifier,
    ))
    assert not hint._dwell.isActive()
    _hover(pet)
    qtbot.waitUntil(hint.isVisible)
    qtbot.mouseClick(pet, Qt.RightButton, pos=pet.rect().center())
    assert pet._context_menu.isVisible() and not hint.isVisible()
    pet._context_menu.hide()
    _hover(pet)
    pet.hide()
    assert not hint._dwell.isActive() and not hint.isVisible()


@pytest.mark.parametrize("left,top", [
    (-1920, -200), (-220, -200), (-1920, 660), (-220, 660), (-1000, 200),
])
def test_hint_keeps_clear_of_the_pet_at_monitor_edges(left, top):
    screen = QRect(-1920, -200, 1920, 1080)
    pet = QRect(left, top, 220, 220)
    rect = PetBreakHint.placement(pet, screen, 324, 34)
    assert screen.contains(rect) and not pet.intersects(rect)
    assert (rect.top() > pet.bottom()) == (top == screen.top())
