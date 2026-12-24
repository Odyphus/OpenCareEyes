"""Exercise the shipped companion packs through the real Qt surface."""

from pathlib import Path

import numpy as np
import pytest
from PySide6.QtCore import QPointF
from PySide6.QtTest import QSignalSpy

from opencareyes.application.pet_pack_registry import PetPackRegistry
from opencareyes.constants import PETS_DIR
from opencareyes.ui.companion_motion import ACTIVE, CompanionRig, pose_at
from opencareyes.ui.pet_surface import PetSurface
from opencareyes.ui.rest_scene import RestScene


@pytest.fixture(scope="module")
def registry():
    return PetPackRegistry(Path(PETS_DIR))


@pytest.mark.parametrize("pet", ["snow_ferret", "tide_whale"])
def test_interactive_motion_uses_one_clock_and_no_hidden_time(qtbot, registry, pet):
    surface = PetSurface(registry)
    qtbot.addWidget(surface)
    now = [0.0]
    animator = surface.animator
    animator._clock = lambda: now[0]
    assert surface.set_pack(pet, registry.load(pet))
    assert animator.joint_motion == (pet == 'snow_ferret')
    assert not animator.is_running
    surface.show()
    assert surface.play_action("look_cursor")
    surface.set_gaze_target(800, -200)
    frames = set()
    for _ in range(16):
        now[0] += 1 / 30
        if pet == 'snow_ferret':
            animator._advance()
        else:
            surface._advance_gaze()
        frames.add(surface._frame.cacheKey())
    if pet == 'snow_ferret':
        assert len(frames) == 16 and animator._rig.gaze[0] > 0.95
    else:
        assert len(frames) == 4 and surface._turn_step == 4
        surface.set_gaze_target(0, 0)
        for _ in range(4):
            surface._advance_gaze()
        assert surface._turn_step == 0
    assert not surface._gaze_timer.isActive()
    assert not surface._contains_visible_pixel(QPointF(0, 0))
    assert surface._contains_visible_pixel(QPointF(96, 86))
    assert surface.play_action("play")
    finished = QSignalSpy(animator.animation_finished)
    surface.hide()
    assert not animator.is_running
    now[0] += 60
    surface.show()
    now[0] += 0.25
    animator._advance()
    assert animator.is_running and finished.count() == 0
    now[0] += 5
    animator._advance()
    assert finished.count() == 1 and not animator.is_running
    surface.hide()
    surface.show()
    assert not animator.is_running
    surface.play_action("idle")
    surface.set_reduced_motion(True)
    assert not animator.is_running and surface.has_asset_frame
    surface.set_reduced_motion(False)
    assert animator.is_running
    surface.set_suppressed(True)
    assert not animator.is_running
    surface.hide()


def test_all_joint_actions_have_finite_visible_frames_inside_the_stage(qapp, registry):
    pet = 'snow_ferret'
    pack = registry.load(pet)
    rig = CompanionRig(pet)
    assert rig.resident_bytes < 3 * 1024 * 1024
    assert set(pack.actions) == ACTIVE
    for name, action in pack.actions.items():
        seconds = sum(f.duration_ms for f in action.frames) / 1000.0
        for i in range(21):
            t = i / 20 * seconds
            pose = pose_at(name, t, t, seconds)
            image = rig.render(pose)
            pixels = np.frombuffer(image.constBits(), np.uint8).reshape(384, 384, 4)
            a = pixels[:, :, 3]
            assert np.count_nonzero(a > 32) > 24000, (pet, name, t)
            assert max(a[:2].max(), a[-2:].max(), a[:, :2].max(), a[:, -2:].max()) < 8, (
                pet,
                name,
                t,
            )


def test_switch_outfit_and_character_then_restore_original(qtbot, registry):
    surface = PetSurface(registry)
    qtbot.addWidget(surface)
    ferret = registry.load("snow_ferret")
    assert surface.set_pack("snow_ferret", ferret)
    assert surface.animator.joint_motion
    for outfit in ferret.outfits:
        assert surface.set_outfit(outfit)
        assert surface.has_asset_frame and not surface.animator.joint_motion
        assert surface.set_outfit("")
        assert surface.animator.joint_motion
    surface.set_reduced_motion(True)
    assert surface.set_pack("tide_whale", registry.load("tide_whale"))
    assert surface.pet_id == "tide_whale" and surface.has_asset_frame
    surface.set_reduced_motion(False)
    assert not surface.animator.joint_motion and surface.play_action('curtsy')
    assert surface.action_id == 'curtsy' and surface.has_asset_frame
    assert surface.set_pack("snow_ferret", ferret)
    assert surface.animator.joint_motion
    scene = RestScene()
    qtbot.addWidget(scene)
    assert scene._pet_id == "tide_whale"
    original = scene._pet
    scene.set_pet("snow_ferret")
    assert not scene._pet.isNull() and scene._pet != original
    scene.set_pet("../unknown")
    assert scene._pet == original


def test_preview_switches_both_real_assets_but_only_commits_on_finish(qtbot, registry):
    from opencareyes.application.pet_asset_repository import PetAssetRepository
    from opencareyes.ui.onboarding import OnboardingDialog
    from unittest.mock import Mock

    controller = Mock()
    controller.state.pet_catalog.active_pet_id = "snow_ferret"
    assets = PetAssetRepository(registry)
    try:
        dialog = OnboardingDialog(controller, asset_repository=assets)
        qtbot.addWidget(dialog)
        dialog.show()
        preview = dialog._companion_preview
        qtbot.waitUntil(lambda: not preview._preview_image.isNull(), timeout=4000)
        original = preview._preview_image
        assert dialog._pet_choice.currentData() == "snow_ferret"
        dialog._pet_choice.setCurrentIndex(dialog._pet_choice.findData("tide_whale"))
        qtbot.waitUntil(lambda: not preview._preview_image.isNull(), timeout=4000)
        assert preview._preview_image != original and preview._preview_pet_id == "tide_whale"
        dialog._advance()
        dialog._advance()
        controller.set_active_pet.assert_not_called()
        controller.set_active_pet.return_value = False
        dialog._advance()
        controller.complete_onboarding.assert_not_called()
        assert dialog.isVisible()
        controller.set_active_pet.return_value = True
        dialog._advance()
        controller.set_active_pet.assert_called_with("tide_whale")
        controller.complete_onboarding.assert_called_once()
        assert not dialog.isVisible()
    finally:
        assert assets.shutdown()


def test_ferret_idle_gesture_and_curled_rest_have_distinct_silhouettes(qapp):
    rig = CompanionRig("snow_ferret")

    def alpha(pose):
        frame = rig.render(pose)
        return np.frombuffer(frame.constBits(), np.uint8).reshape(384, 384, 4)[:, :, 3].copy()

    upright = alpha(pose_at("idle", 0., 0., 4.76))
    scratch = alpha(pose_at("idle", 12.32, 12.32, 4.76))
    asleep = alpha(pose_at("sleep", .63, .63, 1.6))
    # Measure the change in silhouette, not individual pixels in the moving Zs.
    up_y, up_x = np.where(upright > 100)
    sleep_y, sleep_x = np.where(asleep > 100)
    assert np.ptp(up_y) > np.ptp(up_x)
    assert np.ptp(sleep_y) < np.ptp(sleep_x)
    assert sleep_y.mean() > up_y.mean() + 20
    assert abs(int(up_y.max()) - int(sleep_y.max())) < 8
    assert np.count_nonzero((upright > 120) != (scratch > 120)) > 2200
    for seconds in np.arange(11.55, 13.26, .04):
        a = alpha(pose_at("idle", seconds, seconds, 4.76))
        assert max(a[0].max(), a[-1].max(), a[:, 0].max(), a[:, -1].max()) < 8
