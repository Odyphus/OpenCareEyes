"""Regression tests for idle detection during active rest."""

from types import SimpleNamespace

import pytest
from PySide6.QtCore import QObject, Signal

from opencareyes.application.context_coordinator import ContextCoordinator
from opencareyes.application.effect_coordinator import EffectCoordinator
from opencareyes.core.break_reminder import BreakReminder
from opencareyes.domain.context import ContextSnapshot


class FakeSensor(QObject):
    """Provide deterministic context snapshots without Windows APIs."""

    snapshot_changed = Signal(object)
    availability_changed = Signal(bool, str)

    def __init__(self):
        super().__init__()
        self.current_snapshot = ContextSnapshot(
            notification_mode="normal",
        )


@pytest.mark.parametrize("automatic", [False, True])
def test_active_rest_survives_idle_timeout(qapp, automatic):
    now = [0.0]

    settings = SimpleNamespace(
        break_enabled=True,
        filter_enabled=False,
        dimmer_enabled=False,
        focus_enabled=False,
        smart_pause_enabled=True,
        fullscreen_pause_enabled=True,
        fullscreen_break_mode="continue",
        natural_rest_enabled=True,
        global_pause_mode="none",
        app_rules=[],
    )

    sensor = FakeSensor()
    reminder = BreakReminder(clock=lambda: now[0])

    reminder.configure_cadence(
        short_interval=1500,
        short_duration=600,
    )

    effects = EffectCoordinator(
        settings,
        break_reminder=reminder,
    )

    coordinator = ContextCoordinator(
        settings,
        sensor,
        effects,
    )

    def update_idle(seconds):
        sensor.current_snapshot = ContextSnapshot(
            notification_mode="normal",
            idle_seconds=seconds,
        )
        coordinator.recompute()
        assert coordinator.last_result.succeeded

    try:
        coordinator.recompute()
        assert coordinator.last_result.succeeded
        assert reminder.enabled

        # Start a manual or automatic break.
        if automatic:
            now[0] = 1500.0
            reminder._on_tick()
        else:
            assert reminder.start_break_now()

        assert reminder.is_on_break
        assert reminder.remaining == 600

        started_at = now[0]

        # Verify the timer before the idle threshold.
        now[0] = started_at + 119
        update_idle(119)

        assert not reminder.suspended
        assert reminder.remaining == 481

        # A running break must survive both idle thresholds.
        for elapsed in (120, 121, 300, 301, 599):
            now[0] = started_at + elapsed
            update_idle(elapsed)

            assert reminder.is_on_break
            assert not reminder.suspended, (
                f"Active rest suspended at {elapsed}s idle"
            )
            assert not reminder.paused
            assert reminder.remaining == 600 - elapsed

        # Finish the scheduled break normally.
        now[0] = started_at + 600
        reminder._on_tick()

        assert not reminder.is_on_break

        # Idle suppression must apply again during work.
        update_idle(600)
        assert reminder.suspended

        # Returning to the computer restores work timing.
        update_idle(0)

        assert reminder.enabled
        assert not reminder.suspended
        assert not reminder.paused

    finally:
        reminder.stop()