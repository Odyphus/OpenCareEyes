"""Keep an ongoing rest separate from work-cadence idle accounting."""

from dataclasses import replace

import pytest

from opencareyes.application.context_coordinator import ContextCoordinator
from opencareyes.config.settings import Settings
from opencareyes.controller import AppController
from opencareyes.core.break_reminder import BreakReminder
from opencareyes.core.system_color import SystemManagedColor
from opencareyes.ui.break_overlay import BreakOverlay
from tests.test_context_sensor import FakeBackend, FakeClock, make_sensor
from tests.test_controller import FakeDisplayEffect, FakeFocus
from tests.test_settings import MemoryStore


@pytest.fixture
def rest_timer(qtbot):
    clock = FakeClock()
    settings = Settings(MemoryStore())
    settings.break_enabled = True
    settings.smart_pause_enabled = False
    settings.fullscreen_break_mode = "continue"
    reminder = BreakReminder(clock=clock)
    controller = AppController(
        settings, SystemManagedColor(), FakeDisplayEffect(), reminder, FakeFocus(),
        manual_dimming_only=True,
    )
    backend = FakeBackend()
    # The app's own foreground window is excluded from fullscreen detection.
    backend.snapshot = replace(backend.snapshot, foreground_app_id="")
    sensor = make_sensor(backend, clock)
    runtime = ContextCoordinator(settings, sensor, controller._effects)
    controller.attach_context_runtime(runtime)
    assert controller.restore()
    assert controller.set_break_mode("pomodoro")
    runtime.start()
    yield controller, reminder, clock, backend, sensor, runtime
    runtime.stop()
    reminder.stop()
    controller._pause_timer.stop()
    controller._focus_timer.stop()


def sample_idle(backend, sensor, seconds):
    backend.snapshot = replace(backend.snapshot, idle_seconds=seconds)
    sensor._sample_now()


def expire_debounce(runtime):
    # Deliver the timeout explicitly so the fake clock controls the whole test.
    runtime._timer.stop()
    runtime._apply_pending()


@pytest.mark.parametrize("entry", ["automatic", "start_now", "start_due"])
def test_rest_counts_past_idle_threshold_and_on_mouse_return(qtbot, rest_timer, entry):
    controller, reminder, clock, backend, sensor, runtime = rest_timer
    overlay = BreakOverlay(controller)
    qtbot.addWidget(overlay)
    if entry == "start_now":
        assert controller.start_break_now()
    else:
        if entry == "automatic":
            assert controller.set_break_reminder_style("fullscreen")
        clock.now += reminder.work_duration
        reminder._on_tick()
        if entry == "start_due":
            assert reminder.phase == "prompting"
            assert controller.start_due_break()
    assert reminder.phase == "resting"
    assert reminder.remaining == 300
    assert overlay.isVisible()

    rest_started = clock.now
    for idle_seconds, display in [(119, "3:01"), (120, "3:00"), (180, "2:00")]:
        clock.now = rest_started + idle_seconds
        sample_idle(backend, sensor, idle_seconds)
        assert reminder.remaining == 300 - idle_seconds
        clock.now += runtime.ENTER_DELAY_MS / 1000
        expire_debounce(runtime)
        reminder._on_tick()
        assert reminder.phase == "resting", f"rest interrupted at {idle_seconds}s idle"
        assert reminder.remaining == 300 - idle_seconds
        assert overlay.isVisible()
        assert overlay._countdown_label.text() == display

    clock.now += 1
    sample_idle(backend, sensor, 0)
    expire_debounce(runtime)
    reminder._on_tick()
    assert controller.state.effective_policy.breaks.suppressed_by == ()
    assert reminder.remaining == 119
    assert overlay._countdown_label.text() == "1:59"


def test_idle_decision_is_rechecked_if_automatic_rest_starts_during_debounce(rest_timer):
    controller, reminder, clock, backend, sensor, runtime = rest_timer
    assert controller.set_break_cadence(120, 300, False, 3600, 300)
    assert controller.set_break_reminder_style("fullscreen")
    clock.now += 120
    sample_idle(backend, sensor, 120)
    assert runtime._timer.isActive()
    reminder._on_tick()
    assert reminder.phase == "resting"

    clock.now += runtime.ENTER_DELAY_MS / 1000
    expire_debounce(runtime)
    assert not reminder.suspended
    assert reminder.phase == "resting"


def test_long_rest_survives_natural_rest_threshold_then_work_pauses_if_still_idle(rest_timer):
    controller, reminder, clock, backend, sensor, runtime = rest_timer
    assert controller.set_break_cadence(1500, 300, True, 3600, 420)
    assert controller.start_break_now("long")

    clock.now += 301
    sample_idle(backend, sensor, 301)
    expire_debounce(runtime)
    assert reminder.phase == "resting"
    assert reminder.remaining == 119
    assert runtime.effects.current_intent.suppression.focus.suppressed_by == ("natural_rest",)

    clock.now += 119
    reminder._on_tick()
    assert reminder.phase == "working"
    sample_idle(backend, sensor, 420)
    expire_debounce(runtime)
    assert reminder.suspended
    assert controller.state.effective_policy.breaks.suppressed_by == ("idle",)

    clock.now += 1
    sample_idle(backend, sensor, 0)
    expire_debounce(runtime)
    assert reminder.phase == "working"
    assert reminder.remaining == 1500


@pytest.mark.parametrize("pause_kind", ["locked", "suspended", "manual"])
def test_other_pauses_hold_active_rest_across_idle_threshold(qtbot, rest_timer, pause_kind):
    controller, reminder, clock, backend, sensor, runtime = rest_timer
    assert controller.start_break_now()
    clock.now += 119
    sample_idle(backend, sensor, 119)
    if pause_kind == "manual":
        assert controller.pause_break()
    else:
        set_pause = (
            sensor.set_session_locked if pause_kind == "locked"
            else sensor.set_system_suspended
        )
        set_pause(True)
        qtbot.waitUntil(lambda: reminder.suspended)
        assert controller.state.effective_policy.breaks.suppressed_by == (pause_kind,)

    clock.now += 61
    sample_idle(backend, sensor, 180)
    expire_debounce(runtime)
    assert reminder.paused and reminder.remaining == 181

    if pause_kind == "manual":
        sample_idle(backend, sensor, 0)
        expire_debounce(runtime)
        assert reminder.paused and reminder.remaining == 181
        assert controller.resume_break()
    else:
        set_pause(False)
        qtbot.waitUntil(lambda: sensor.current_snapshot.session == "active")
        expire_debounce(runtime)
    assert reminder.phase == "resting"
    assert not reminder.paused
    clock.now += 1
    assert reminder.remaining == 180
