"""End-to-end checks for the built-in frame pack, menus and desktop gestures."""

from dataclasses import replace
import json
from pathlib import Path

import numpy as np
import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QImage, QMouseEvent
from PySide6.QtTest import QSignalSpy
from PySide6.QtWidgets import QApplication

from opencareyes.application.companion_coordinator import CompanionCoordinator
from opencareyes.application.companion_runtime import CompanionRuntime
from opencareyes.application.pet_pack_registry import PetPackRegistry
from opencareyes.config.settings import Settings
from opencareyes.constants import PETS_DIR
from opencareyes.controller import AppController
from opencareyes.domain.companion_actions import FISH_EVENTS, FISH_GROUPS, FISH_TRICKS
from opencareyes.domain.pet_gestures import HorizontalShake
from opencareyes.ui.main_panel import MainPanel
from opencareyes.ui.pet_surface import PetSurface
from tests.test_companion_runtime import FakeBubble, MemoryStore, RuntimeApplication


@pytest.fixture(scope='module')
def registry():
    return PetPackRegistry(PETS_DIR)


@pytest.fixture
def fish(qtbot, registry):
    settings = Settings(MemoryStore())
    settings.active_pet_id = 'tide_whale'
    settings.companion_enabled = True
    settings.motion_mode = 'standard'
    companion = CompanionCoordinator(registry, 'tide_whale')
    controller = AppController(settings, companion=companion)
    surface = PetSurface(registry)
    qtbot.addWidget(surface)
    runtime = CompanionRuntime(controller, companion, surface, FakeBubble(),
                               application=RuntimeApplication())
    runtime.start()
    try:
        yield runtime, controller, surface
    finally:
        runtime.shutdown()
        surface.hide()


def test_gallery_matches_pack_attribution_and_locales(registry):
    pack = registry.load('tide_whale')
    assert pack.display_name == '蓝色大肥鱼'
    assert pack.author == 'YunYueSama'
    assert [t.title for t in FISH_TRICKS[:6]] == [
        '伸懒腰', '整理裙摆', '哼歌', '得意', '鼓脸', '星星眼'
    ]
    grouped = [command for _, commands in FISH_GROUPS for command in commands]
    assert len(grouped) == len(set(grouped)) == len(set(FISH_EVENTS.values())) == 30
    assert set(grouped) == {t.command for t in FISH_TRICKS}
    assert FISH_EVENTS.items() <= pack.event_bindings.items()
    for path in (Path(PETS_DIR).parent / 'i18n').glob('*.json'):
        catalog = json.loads(path.read_text('utf-8'))
        assert all(catalog[t.title] for t in FISH_TRICKS)
        assert all(catalog[title] for title, _ in FISH_GROUPS)
        assert catalog['蓝色大肥鱼'] == '蓝色大肥鱼'
    root = Path(__file__).parents[1]
    notice = (root / 'licenses/blue-fish-LICENSE.txt').read_text('utf-8')
    assert 'https://github.com/YunYueSama/codex-deepseek-pet' in notice


def test_every_fish_frame_has_visible_art_and_a_transparent_margin(registry):
    pack = registry.load('tide_whale')
    sheets = {}
    for action in pack.actions.values():
        assert 0 <= action.static_frame < len(action.frames)
        for frame in action.frames:
            sheets.setdefault(frame.path, set()).add(frame.source_rect)
    folder = Path(PETS_DIR) / pack.pet_id
    assert set(sheets) == {p.relative_to(folder).as_posix() for p in (folder / 'sprites').glob('*.png')}
    for path, rects in sheets.items():
        image = QImage(str(folder / path)).convertToFormat(QImage.Format_RGBA8888)
        assert not image.isNull()
        pixels = np.frombuffer(image.constBits(), np.uint8).reshape(image.height(), image.width(), 4)
        for x, y, w, h in rects:
            assert w == h and w in (384, 512)
            a = pixels[y:y + h, x:x + w, 3]
            assert np.count_nonzero(a > 32) > 0.08 * w * h, (path, x, y)
            assert max(a[0].max(), a[-1].max(), a[:, 0].max(), a[:, -1].max()) < 8, path


def test_schema_four_reuses_pages_but_bounds_frames_and_static_pose(registry):
    data = json.loads((Path(PETS_DIR) / 'tide_whale/manifest.json').read_text('utf-8'))
    assert sum(len(a['frames']) for a in data['actions'].values()) > 256
    data['actions']['hum']['static_frame'] = 999
    with pytest.raises(ValueError, match='static_frame'):
        registry._parse_manifest(data)
    data['actions']['hum']['static_frame'] = 0
    for i in range(5):
        data['actions'][f'extra{i}'] = data['actions']['dizzy']
    with pytest.raises(ValueError, match='512'):
        registry._parse_manifest(data)
    data['schema_version'] = 3
    for action in data['actions'].values():
        action.pop('static_frame', None)
    with pytest.raises(ValueError, match='256'):
        registry._parse_manifest(data)


@pytest.mark.parametrize('width', [115, 192, 384])
def test_shake_is_independent_of_mouse_sampling_frequency_and_latches_once(width):
    for step in (1, 5, 80):
        drag = HorizontalShake(width, 0, 0, 0.)
        triggers = []
        for sweep in range(6):
            for x in range(step, 81, step):
                t = (sweep + x / 80) * .16
                if drag.move(80 - x if sweep % 2 else x, 3, t):
                    triggers.append(sweep)
        assert drag.triggered and triggers == [3]


@pytest.mark.parametrize('xs,dy,dt', [
    ([80, 160, 240, 320, 400], 0, .1),
    ([10, -5, 10, -8, 8], 0, .1),
    ([90, 0, 90, 0, 90], 135, .1),
    ([90, 0, 90, 0, 90], 0, .33),
    ([90, 0, 90], 0, .08),
])
def test_single_drags_small_jitter_vertical_and_slow_movements_are_not_shakes(xs, dy, dt):
    drag = HorizontalShake(192, 0, 0, 0.)
    for n, x in enumerate(xs, 1):
        assert not drag.move(x, n * dy, n * dt)
    assert not drag.triggered


def _drag(surface, offsets, *, tick=lambda: None):
    center = surface.rect().center()
    start = surface.mapToGlobal(center)
    def send(kind, global_pos, button, held):
        event = QMouseEvent(kind, QPointF(surface.mapFromGlobal(global_pos)),
                            QPointF(global_pos), button, held, Qt.NoModifier)
        QApplication.sendEvent(surface, event)
    send(QEvent.MouseButtonPress, start, Qt.LeftButton, Qt.LeftButton)
    for dx in offsets:
        tick()
        end = start + QPoint(dx, 0)
        send(QEvent.MouseMove, end, Qt.NoButton, Qt.LeftButton)
    send(QEvent.MouseButtonRelease, end, Qt.LeftButton, Qt.NoButton)


@pytest.mark.parametrize('hold, offsets', [
    (0.30, [0, -3, -12, -26, -43, -61, -78, -92, -101, -104, 0, -104, 0]),
    (1.25, [-104, 0, -104, 0]),
])
def test_holding_before_two_quick_round_trips_does_not_consume_first_sweep(
    fish, monkeypatch, hold, offsets
):
    from types import SimpleNamespace
    from opencareyes.ui import pet_surface

    _, controller, surface = fish
    controller.set_pet_scale(200)
    assert surface.width() == 384
    now = [0.]
    monkeypatch.setattr(pet_surface, 'time', SimpleNamespace(monotonic=lambda: now[0]))

    def tick():
        if not now[0]:
            now[0] = hold
            surface._begin_drag()
        else:
            now[0] += .016

    _drag(surface, offsets, tick=tick)
    assert surface.action_id == 'dizzy'


def test_shake_preserves_drop_position_and_normal_drag_does_not_retrigger(fish):
    runtime, controller, surface = fish
    before = controller.state.breaks
    start = surface.pos()
    dropped = QSignalSpy(surface.position_changed)
    _drag(surface, [-80, 20, -90, -15])
    assert dropped.count() == 1 and dropped.at(0) == [start.x() - 15, start.y()]
    assert surface.action_id == 'dizzy'
    assert not surface.is_dragging and controller.state.breaks == before
    assert runtime._companion.state.behavior.event_kind == 'item.dizzy'
    runtime._finish_pet_action('dizzy')
    _drag(surface, [-30, -60, -80])
    assert dropped.count() == 2 and surface.action_id == 'drag_release'
    runtime._finish_pet_action('drag_release')
    runtime.set_motion_reduced(True)
    _drag(surface, [-80, 20, -90, -15])
    assert surface.action_id == 'drag_release'
    assert surface._shake is None


def test_double_click_jump_then_tail_and_nap_wake(fish, qtbot):
    runtime, _, surface = fish
    pos = surface.rect().center()
    qtbot.mouseDClick(surface, Qt.LeftButton, pos=pos)
    qtbot.mouseRelease(surface, Qt.LeftButton, pos=pos)
    assert surface.action_id == 'jump'
    qtbot.waitUntil(lambda: surface._lift > .3, timeout=1600)
    assert surface._contains_visible_pixel(QPointF(pos))
    assert runtime.interact('item.hum')
    assert surface._lift == 0 and not surface._airborne
    runtime._finish_pet_action('hum')
    tail = next(QPoint(x, y) for y in range(125, 155) for x in range(149, 131, -1)
                if surface._contains_visible_pixel(QPointF(x, y)))
    qtbot.mouseClick(surface, Qt.LeftButton, pos=tail)
    assert surface.action_id == 'edge_paw'
    assert runtime.interact('item.curl')
    qtbot.mouseClick(surface, Qt.LeftButton, pos=pos)
    assert surface.action_id == 'wake'


def test_all_actions_replay_and_return_to_idle_without_resetting_the_break(fish):
    runtime, controller, surface = fish
    before = controller.state.breaks
    now = [0.]
    animator = surface.animator
    animator._clock = lambda: now[0]
    for trick in FISH_TRICKS:
        assert runtime.interact(trick.event)
        assert surface.action_id == trick.action and surface.has_asset_frame
        now[0] += .22
        animator._advance()
        assert animator.frame_index > 0
        assert runtime.interact(trick.event) and animator.frame_index == 0
        now[0] += 6
        animator._advance()
        assert surface.action_id == 'idle' and animator.is_running
        assert surface._lift == 0
    assert controller.state.breaks == before
    assert not runtime.interact('item.unknown')


def test_gallery_controls_route_filter_desktop_menu_and_hidden_state(fish, qtbot):
    runtime, controller, surface = fish
    panel = MainPanel(controller)
    qtbot.addWidget(panel)
    panel.show()
    home = panel._pages[0]
    assert len(home._tricks._buttons) == 6
    home._tricks._buttons[1].click()
    assert surface.action_id == 'curtsy'
    home._tricks._more.click()
    page = panel._stack.currentWidget()
    gallery = page._tricks
    qtbot.waitUntil(lambda: len(gallery._buttons) == 30)
    assert page._wardrobe_card.isHidden()
    for index, (_, group) in enumerate(FISH_GROUPS, 1):
        gallery._filter.setCurrentIndex(index)
        assert {b.trick.command for b in gallery._buttons if not b.isHidden()} == set(group)
    gallery._filter.setCurrentIndex(0)
    for button in gallery._buttons:
        button.click()
        assert surface.action_id == button.trick.action and button.isChecked()
    runtime._finish_pet_action(surface.action_id)
    qtbot.mouseClick(surface, Qt.RightButton, pos=surface.rect().center())
    actions = [action for group in surface._trick_menu.actions()
               for action in group.menu().actions()]
    assert {a.data() for a in actions} == set(FISH_EVENTS)
    surface._context_menu.hide()
    next(a for a in actions if a.data() == 'item.dance').trigger()
    assert surface.action_id == 'dance'
    for _ in range(2):
        qtbot.mouseClick(surface, Qt.RightButton, pos=surface.rect().center())
        assert len(surface._trick_menu.actions()) == len(FISH_GROUPS)
        assert all(group.menu().actions() for group in surface._trick_menu.actions())
        surface._context_menu.hide()
    controller.set_companion_enabled(False)
    assert not surface.isVisible() and gallery._show.isVisible()
    assert not runtime.interact('item.jump') and all(not b.isEnabled() for b in gallery._buttons)
    gallery._show.click()
    assert surface.isVisible() and all(b.isEnabled() for b in gallery._buttons)
    assert controller.set_active_pet('snow_ferret')
    qtbot.waitUntil(lambda: surface.pet_id == 'snow_ferret')
    assert gallery.isHidden() and not page._wardrobe_card.isHidden()
    assert not runtime.interact('item.jump')


def test_gallery_respects_rest_and_static_motion(fish):
    runtime, controller, surface = fish
    runtime._application.motion_enabled = False
    runtime.set_motion_reduced(True)
    assert runtime.interact('item.dance')
    assert surface.animator.frame_index == runtime._companion.current_action.static_frame > 0
    assert not surface.animator.is_running and runtime._interaction_end.isActive()
    runtime._finish_interaction()
    assert surface.action_id == 'idle'
    state = controller.state
    controller._state = replace(state, breaks=replace(state.breaks, phase='resting'))
    runtime.sync_state(controller.state)
    assert not runtime.interact('item.jump')
    assert surface.action_id == 'sleep'
    runtime._finish_pet_action('sleep')
    assert surface.action_id == 'sleep'


def test_focus_reading_resumes_but_rest_and_motion_changes_win(fish):
    runtime, controller, surface = fish
    state = controller.state
    controller._state = replace(state, focus=replace(state.focus, enabled=True))
    runtime.sync_state(controller.state)
    assert surface.action_id == 'read'
    assert runtime.interact('item.dizzy')
    runtime._application.motion_enabled = False
    runtime.set_motion_reduced(True)
    assert runtime._interaction_end.isActive() and not surface.animator.is_running
    runtime._finish_interaction()
    assert surface.action_id == 'read'
    controller._state = replace(state, breaks=replace(state.breaks, phase='resting'))
    runtime.sync_state(controller.state)
    runtime._finish_autonomous_action()
    assert surface.action_id == 'sleep'


def test_stroll_turns_and_returns_without_moving_the_permanent_anchor(fish, monkeypatch):
    runtime, controller, surface = fish
    companion = runtime._companion
    monkeypatch.setattr(companion, 'choose_autonomous_action',
                        lambda: companion.manifest.actions['move'])
    start = surface.pos()
    anchor = runtime.permanent_pet_rect()
    runtime._run_autonomous_action()
    assert surface.action_id == 'move'
    assert surface.property('autonomousMoving')
    motion = runtime._autonomous_motion
    assert motion.duration() == 2950
    motion.setCurrentTime(1400)
    away = surface.pos()
    assert away.y() == start.y() and abs(away.x() - start.x()) > 25
    motion.setCurrentTime(2800)
    assert surface.pos() == start
    motion.setCurrentTime(motion.duration())
    assert surface.action_id == 'idle' and not surface.property('autonomousMoving')
    assert runtime.permanent_pet_rect() == anchor
    assert not controller.state.focus.enabled


def test_autonomous_nap_wakes_and_gaze_returns_to_blink(fish):
    runtime, _, surface = fish
    assert runtime.dispatch_pet_event('autonomous.sleep')
    runtime._finish_autonomous_action()
    assert surface.action_id == 'wake'
    runtime._finish_pet_action('wake')
    origin = surface.geometry().center()
    now = [0.]
    runtime._monotonic = lambda: now[0]
    runtime._cursor_position = lambda: origin + QPoint(-400, 0)
    runtime._probe_cursor()
    assert surface.action_id == 'look_cursor'
    for _ in range(4):
        surface._advance_gaze()
    assert surface._turn_step == -4
    now[0] = 1.7
    runtime._probe_cursor()
    for _ in range(4):
        surface._advance_gaze()
    assert surface._turn_step == 0
    now[0] = 2.1
    runtime._probe_cursor()
    assert surface.action_id == 'idle' and surface.animator.is_running


def test_hidden_desktop_pet_can_be_previewed_without_enabling_it(qtbot, registry):
    from opencareyes.application.pet_asset_repository import PetAssetRepository

    assets = PetAssetRepository(registry)
    settings = Settings(MemoryStore())
    settings.active_pet_id = 'tide_whale'
    settings.companion_enabled = False
    settings.motion_mode = 'standard'
    companion = CompanionCoordinator(registry, 'tide_whale')
    controller = AppController(settings, companion=companion, pet_asset_repository=assets)
    surface = PetSurface(assets)
    qtbot.addWidget(surface)
    runtime = CompanionRuntime(controller, companion, surface, FakeBubble(),
                               application=RuntimeApplication(), asset_repository=assets)
    runtime.start()
    panel = MainPanel(controller, asset_repository=assets)
    qtbot.addWidget(panel)
    try:
        panel.show()
        home = panel._pages[0]
        assert home._tricks.previewing and not surface.isVisible()
        home._tricks._buttons[1].click()
        qtbot.waitUntil(lambda: not home._preview._sample_image.isNull())
        assert home._preview._sample.action_id == "curtsy"
        assert not controller.state.companion.enabled and not surface.animator.is_running
        panel.show_page("伙伴")
        assert not home._preview._sample.is_running and home._preview._sample_image.isNull()
        catalog = panel._pages[1]
        qtbot.waitUntil(lambda: catalog._pet_combo.count() == 2)
        ferret = catalog._pet_combo.findData("snow_ferret")
        catalog._portraits._buttons[ferret].click()
        qtbot.waitUntil(lambda: surface.pet_id == "snow_ferret")
        panel.show_page("首页")
        assert home._ferret_actions.previewing
        home._ferret_actions._buttons[1].click()
        qtbot.waitUntil(lambda: not home._preview._sample_image.isNull())
        assert home._preview._sample.action_id == "play"
        assert not controller.state.companion.enabled
        home._ferret_actions._show.click()
        assert not home._preview._sample.is_running and surface.isVisible()
        for button in home._ferret_actions._buttons:
            button.click()
            assert surface.action_id == button.trick.action
        assert controller.set_pet_outfit("navy_scarf")
        qtbot.waitUntil(lambda: surface.outfit_id == "navy_scarf")
        assert not home._ferret_actions._buttons[2].isEnabled()
        assert home._ferret_actions._buttons[2].isHidden()
        assert home._ferret_actions._columns == 3
        assert controller.set_pet_outfit(None)
        qtbot.waitUntil(home._ferret_actions._buttons[2].isEnabled)
    finally:
        panel.hide()
        runtime.shutdown()
        surface.hide()
        assets.shutdown()
