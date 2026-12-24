"""Unit tests for Settings class."""

from unittest.mock import MagicMock, patch

import pytest

from opencareyes.config.defaults import DEFAULT_PREFERENCES
from opencareyes.config.settings import SCHEMA_VERSION, SettingsMigrationError, SettingsReadOnlyError


class MemoryStore:
    def __init__(
        self,
        values=None,
        *,
        fail_sync_count=0,
        fail_sync_calls=(),
        fail_set_key=None,
        status_value=0,
    ):
        self.values = dict(values or {})
        self.fail_sync_count = fail_sync_count
        self.fail_sync_calls = set(fail_sync_calls)
        self.fail_set_key = fail_set_key
        self.status_value = status_value
        self.writes = []
        self.events = []
        self.sync_calls = 0

    def value(self, key, default=None, type=None):
        value = self.values.get(key, default)
        if type is not None and value is not None:
            return type(value)
        return value

    def setValue(self, key, value):
        if key == self.fail_set_key:
            self.fail_set_key = None
            raise OSError("simulated write failure")
        self.values[key] = value
        self.writes.append((key, value))
        self.events.append(("set", key, value))

    def allKeys(self):
        return list(self.values)

    def sync(self):
        self.sync_calls += 1
        self.events.append(("sync", self.sync_calls))
        if self.sync_calls in self.fail_sync_calls:
            raise OSError("simulated sync failure")
        if self.fail_sync_count:
            self.fail_sync_count -= 1
            raise OSError("simulated sync failure")

    def clear(self):
        self.values.clear()

    def remove(self, key):
        self.values.pop(key, None)
        self.events.append(("remove", key))

    def status(self):
        return self.status_value


@pytest.fixture
def mock_qsettings():
    """Patch QSettings so tests don't touch the real registry."""
    store = {}

    def fake_value(key, default=None, type=None):
        return store.get(key, default)

    def fake_set(key, value):
        store[key] = value

    def fake_remove(key):
        store.pop(key, None)

    with patch("opencareyes.config.settings.QSettings") as mock_cls:
        instance = MagicMock()
        instance.value.side_effect = fake_value
        instance.setValue.side_effect = fake_set
        instance.remove.side_effect = fake_remove
        instance.allKeys.side_effect = lambda: list(store)
        mock_cls.return_value = instance
        yield instance, store


@pytest.fixture
def settings(mock_qsettings):
    from opencareyes.config.settings import Settings
    return Settings()


class TestSettingsDefaults:
    def test_filter_enabled_default(self, settings):
        assert settings.filter_enabled is False

    def test_color_temperature_default(self, settings):
        assert settings.color_temperature == DEFAULT_PREFERENCES.color_temperature

    def test_filter_schedule_default(self, settings):
        assert settings.filter_schedule_enabled is False

    def test_dimmer_enabled_default(self, settings):
        assert settings.dimmer_enabled is False

    def test_dim_level_default(self, settings):
        assert settings.dim_level == DEFAULT_PREFERENCES.dim_level

    def test_break_enabled_default(self, settings):
        assert settings.break_enabled is False

    def test_work_duration_default(self, settings):
        assert settings.work_duration == 20 * 60

    def test_break_duration_default(self, settings):
        assert settings.break_duration == 20

    def test_break_mode_default(self, settings):
        assert settings.break_mode == "20-20-20"

    def test_micro_break_interval_default(self, settings):
        assert (
            settings.micro_break_interval
            == DEFAULT_PREFERENCES.micro_break_interval
        )

    def test_micro_break_duration_default(self, settings):
        assert (
            settings.micro_break_duration
            == DEFAULT_PREFERENCES.micro_break_duration
        )

    def test_force_break_default(self, settings):
        assert settings.force_break is False

    def test_break_countdown_display_default(self, settings):
        assert settings.break_countdown_display == "floating"

    def test_focus_enabled_default(self, settings):
        assert settings.focus_enabled is False

    def test_focus_dim_level_default(self, settings):
        assert settings.focus_dim_level == DEFAULT_PREFERENCES.focus_dim_level

    def test_autostart_default(self, settings):
        assert settings.autostart is False

    def test_theme_default(self, settings):
        assert settings.theme == "system"

    def test_hotkey_defaults(self, settings):
        assert settings.hotkey_filter == DEFAULT_PREFERENCES.hotkey_filter
        assert settings.hotkey_break == DEFAULT_PREFERENCES.hotkey_break
        assert settings.hotkey_dimmer == DEFAULT_PREFERENCES.hotkey_dimmer
        assert settings.hotkey_focus == DEFAULT_PREFERENCES.hotkey_focus

    def test_v3_context_defaults(self, settings):
        assert settings.smart_pause_enabled is True
        assert settings.fullscreen_pause_enabled is True
        assert settings.natural_rest_enabled is True
        assert settings.motion_mode == "system"
        assert settings.app_rules == ()

    def test_v3_schedule_defaults(self, settings):
        assert settings.schedule_mode == "fixed"
        assert settings.schedule_on_time == "19:00"
        assert settings.schedule_off_time == "07:30"
        assert settings.schedule_days == (0, 1, 2, 3, 4)

    def test_v4_defaults(self, settings):
        assert settings.break_reminder_style == "progressive"
        assert settings.cadence_mode == "20-20-20"
        assert settings.cadence_short_interval == 20 * 60
        assert settings.cadence_short_duration == 20
        assert settings.cadence_long_enabled is False
        assert settings.cadence_long_interval == 60 * 60
        assert settings.cadence_long_duration == 5 * 60
        assert settings.pet_x is None
        assert settings.pet_y is None
        assert settings.schedule_day_profile == "office"
        assert settings.schedule_night_profile == "night"
        assert settings.sunrise_offset == 0
        assert settings.sunset_offset == 0

    def test_v5_companion_defaults(self, settings):
        assert settings.companion_enabled is True
        assert settings.active_pet_id == 'tide_whale'
        assert settings.pet_scale_percent == 100
        assert settings.pet_anchor_edge == 'bottom_right'
        assert settings.pet_anchor_offset == 24
        assert settings.follow_active_monitor is True
        assert settings.window_avoidance_enabled is True
        assert settings.companion_sound_enabled is False
        assert settings.hourly_chime_enabled is False
        assert settings.weather_enabled is False
        assert settings.holiday_pack == 'zh-CN'
        assert settings.break_rest_scene == 'gaze'
        assert settings.pet_preferences == {}
        assert settings.app_prop_rules == ()
        assert settings.quick_actions == ('rest', 'timer', 'notes', 'system')


class TestSettingsSetGet:
    def test_set_filter_enabled(self, settings, mock_qsettings):
        settings.filter_enabled = True
        _, store = mock_qsettings
        assert store["filter/enabled"] is True

    def test_set_color_temperature(self, settings, mock_qsettings):
        settings.color_temperature = 3400
        _, store = mock_qsettings
        assert store["filter/temperature"] == 3400

    def test_set_dim_level(self, settings, mock_qsettings):
        settings.dim_level = 100
        _, store = mock_qsettings
        assert store["dimmer/level"] == 100

    def test_set_break_mode(self, settings, mock_qsettings):
        settings.break_mode = "20-20-20"
        _, store = mock_qsettings
        assert store["break/mode"] == "20-20-20"

    def test_set_break_countdown_display(self, settings, mock_qsettings):
        settings.break_countdown_display = "floating"
        _, store = mock_qsettings
        assert store["break/countdown_display"] == "floating"

    def test_reject_invalid_break_countdown_display(self, settings):
        with pytest.raises(ValueError):
            settings.break_countdown_display = "always"

    def test_set_theme(self, settings, mock_qsettings):
        settings.theme = "light"
        _, store = mock_qsettings
        assert store["general/theme"] == "light"

    def test_set_location(self, settings, mock_qsettings):
        settings.latitude = 31.23
        settings.longitude = 121.47
        _, store = mock_qsettings
        assert store["location/latitude"] == 31.23
        assert store["location/longitude"] == 121.47


class TestSettingsPropertyTypes:
    def test_filter_enabled_is_bool(self, settings):
        assert isinstance(settings.filter_enabled, bool)

    def test_color_temperature_is_int(self, settings):
        assert isinstance(settings.color_temperature, int)

    def test_dim_level_is_int(self, settings):
        assert isinstance(settings.dim_level, int)

    def test_break_mode_is_str(self, settings):
        assert isinstance(settings.break_mode, str)

    def test_theme_is_str(self, settings):
        assert isinstance(settings.theme, str)

    def test_latitude_is_float(self, settings):
        assert isinstance(settings.latitude, float)

    def test_longitude_is_float(self, settings):
        assert isinstance(settings.longitude, float)

    def test_force_break_is_bool(self, settings):
        assert isinstance(settings.force_break, bool)


def test_environment_can_select_isolated_ini_backend(monkeypatch, tmp_path):
    from opencareyes.config.settings import Settings

    path = tmp_path / "opencareyes-test.ini"
    monkeypatch.setenv("OPENCAREYES_SETTINGS_PATH", str(path))
    first = Settings()
    first.theme = "light"
    first.sync()

    second = Settings()
    assert second.theme == "light"
    assert path.exists()


def test_empty_store_migrates_to_v7_with_new_install_defaults():
    from opencareyes.config.settings import Settings

    store = MemoryStore()
    settings = Settings(store)

    assert store.values == {"meta/schema_version": SCHEMA_VERSION}
    assert settings.stored_schema_version == SCHEMA_VERSION
    assert settings.read_only is False
    assert settings.break_mode == "20-20-20"
    assert settings.break_reminder_style == "progressive"
    assert settings.schedule_off_time == "07:30"


def test_v1_migrates_in_order_and_preserves_legacy_effective_defaults():
    from opencareyes.config.settings import Settings

    store = MemoryStore({"filter/enabled": True})
    settings = Settings(store)

    assert settings.stored_schema_version == SCHEMA_VERSION
    assert settings.onboarding_completed is True
    assert settings.break_mode == "pomodoro"
    assert settings.work_duration == 45 * 60
    assert settings.break_duration == 3 * 60
    assert settings.schedule_mode == "sun"
    assert settings.schedule_off_time == "07:00"
    assert settings.schedule_days == (0, 1, 2, 3, 4, 5, 6)


def test_v2_migration_preserves_explicit_values_and_is_idempotent():
    from opencareyes.config.settings import Settings

    store = MemoryStore(
        {
            "meta/schema_version": 2,
            "general/theme": "dark",
            "break/work_duration": 900,
            "automation/off_time": "06:30",
        }
    )
    settings = Settings(store)
    writes_after_first_migration = tuple(store.writes)

    assert settings.theme == "dark"
    assert settings.work_duration == 900
    assert settings.schedule_off_time == "06:30"

    store.writes.clear()
    second = Settings(store)
    assert second.stored_schema_version == SCHEMA_VERSION
    assert store.writes == []
    assert writes_after_first_migration


def test_schema_marker_only_is_treated_as_an_existing_profile():
    from opencareyes.config.settings import Settings

    settings = Settings(MemoryStore({"meta/schema_version": 2}))

    assert settings.break_mode == "pomodoro"
    assert settings.work_duration == 45 * 60
    assert settings.break_duration == 3 * 60
    assert settings.schedule_off_time == "07:00"
    assert settings.schedule_days == (0, 1, 2, 3, 4, 5, 6)


def test_v3_sun_migration_preserves_behavior_and_materializes_v4_values():
    from opencareyes.config.settings import Settings

    store = MemoryStore(
        {
            "meta/schema_version": 3,
            "automation/mode": "sun",
            "automation/days": [0, 1, 2, 3, 4],
            "break/mode": "custom",
            "break/work_duration": 1800,
            "break/break_duration": 90,
        }
    )
    settings = Settings(store)

    assert settings.stored_schema_version == SCHEMA_VERSION
    assert settings.break_reminder_style == "fullscreen"
    assert settings.cadence_mode == "custom"
    assert settings.cadence_short_interval == 1800
    assert settings.cadence_short_duration == 90
    assert settings.cadence_long_enabled is False
    assert settings.schedule_days == (0, 1, 2, 3, 4, 5, 6)
    assert settings.schedule_day_profile == "office"
    assert settings.schedule_night_profile == "night"


def test_v3_fixed_migration_keeps_selected_days_and_explicit_style():
    from opencareyes.config.settings import Settings

    store = MemoryStore(
        {
            "meta/schema_version": 3,
            "automation/mode": "fixed",
            "automation/days": [1, 3],
            "break/reminder_style": "progressive",
            "ui/pet_x": -240,
            "ui/pet_y": 96,
        }
    )
    settings = Settings(store)
    writes_after_migration = tuple(store.writes)

    assert settings.schedule_days == (1, 3)
    assert settings.break_reminder_style == "progressive"
    assert settings.pet_x == -240
    assert settings.pet_y == 96
    store.writes.clear()
    Settings(store)
    assert store.writes == []
    assert writes_after_migration


@pytest.mark.parametrize(
    ('countdown_display', 'expected_enabled'),
    [('floating', True), ('tray', False), ('hidden', False)],
)
def test_v4_to_v5_migration_preserves_previous_pet_visibility(
    countdown_display,
    expected_enabled,
):
    from opencareyes.config.settings import Settings

    store = MemoryStore(
        {
            'meta/schema_version': 4,
            'break/countdown_display': countdown_display,
            'ui/pet_x': -240,
            'ui/pet_y': 96,
        }
    )
    settings = Settings(store)

    assert settings.stored_schema_version == SCHEMA_VERSION
    assert settings.companion_enabled is expected_enabled
    assert settings.active_pet_id == 'tide_whale'
    assert settings.pet_x == -240
    assert settings.pet_y == 96
    assert settings.pet_anchor_edge == 'free'
    assert settings.pet_anchor_offset == 0
    assert settings.weather_enabled is False
    assert settings.companion_sound_enabled is False


@pytest.mark.parametrize('version', [1, 4])
def test_migration_without_explicit_countdown_keeps_legacy_tray_only(version):
    from opencareyes.config.settings import Settings

    store = MemoryStore({'meta/schema_version': version})
    for _ in range(2):
        profile = Settings(store)
        assert not profile.companion_enabled
        assert profile.break_countdown_display == 'tray'
    fresh = Settings(MemoryStore())
    assert fresh.companion_enabled and fresh.break_countdown_display == 'floating'


def test_v5_companion_accessors_validate_and_round_trip():
    from opencareyes.config.settings import Settings

    settings = Settings(MemoryStore())
    settings.active_pet_id = 'snow_ferret'
    settings.recovery_pet_id = 'tiny_bird'
    settings.pet_scale_percent = 125
    settings.pet_anchor_edge = 'bottom_left'
    settings.pet_preferences = {
        'snow_ferret': {'neckwear': 'red_scarf', 'effect': 'snow'},
    }
    settings.app_prop_rules = (
        {'app_id': 'WINWORD.EXE', 'prop_id': 'pencil'},
    )
    settings.quiet_hours_start = '22:30'
    settings.quiet_hours_end = '07:15'
    settings.break_rest_scene = 'stretch'
    settings.quick_actions = ('rest', 'notes', 'timer')

    assert settings.pet_scale_percent == 125
    assert settings.recovery_pet_id == 'tiny_bird'
    assert settings.pet_anchor_edge == 'bottom_left'
    assert settings.pet_preferences['snow_ferret']['neckwear'] == 'red_scarf'
    assert settings.app_prop_rules == (
        {'app_id': 'winword.exe', 'prop_id': 'pencil'},
    )
    assert settings.quiet_hours_start == '22:30'
    assert settings.quiet_hours_end == '07:15'
    assert settings.break_rest_scene == 'stretch'
    assert settings.quick_actions == ('rest', 'notes', 'timer')

    with pytest.raises(ValueError):
        settings.active_pet_id = '../unsafe'
    with pytest.raises(ValueError):
        settings.recovery_pet_id = '../unsafe'
    with pytest.raises(ValueError):
        settings.pet_scale_percent = 20
    with pytest.raises(ValueError):
        settings.quiet_hours_start = '24:00'
    with pytest.raises(ValueError):
        settings.app_prop_rules = (
            {'app_id': r'C:\\Windows\\calc.exe', 'prop_id': 'calculator'},
        )
    with pytest.raises(ValueError):
        settings.quick_actions = ('rest', 'unknown')


def test_v5_to_v7_materializes_quick_actions_without_changing_preferences():
    from opencareyes.config.settings import Settings

    store = MemoryStore(
        {
            'meta/schema_version': 5,
            'companion/enabled': False,
            'general/theme': 'dark',
        }
    )
    settings = Settings(store)

    assert settings.stored_schema_version == SCHEMA_VERSION
    assert settings.companion_enabled is False
    assert settings.theme == 'dark'
    assert settings.quick_actions == ('rest', 'timer', 'notes', 'system')
    assert store.values['companion/quick_actions_json'] == (
        '["rest","timer","notes","system"]'
    )


def test_v6_to_v7_ignores_removed_manual_accessories_and_uses_default_mode():
    from opencareyes.config.settings import Settings

    store = MemoryStore(
        {
            'meta/schema_version': 6,
            'companion/pet_preferences_json': (
                '{"snow_ferret":{"neckwear":"red_scarf"}}'
            ),
        }
    )

    settings = Settings(store)

    assert settings.stored_schema_version == SCHEMA_VERSION
    assert settings.wardrobe_mode == 'automatic'
    assert settings.outfit_preferences == {}
    assert settings.pet_preferences == {
        'snow_ferret': {'neckwear': 'red_scarf'},
    }


def test_v6_to_v7_uses_automatic_mode_without_manual_accessories():
    from opencareyes.config.settings import Settings

    settings = Settings(
        MemoryStore(
            {
                'meta/schema_version': 6,
                'companion/pet_preferences_json': '{"snow_ferret":{}}',
            }
        )
    )

    assert settings.stored_schema_version == SCHEMA_VERSION
    assert settings.wardrobe_mode == 'automatic'
    assert settings.outfit_preferences == {}


def test_v7_wardrobe_accessors_validate_and_round_trip():
    from opencareyes.config.settings import Settings

    settings = Settings(MemoryStore())
    settings.wardrobe_mode = 'outfit'
    settings.outfit_preferences = {'snow_ferret': 'snow_slope_skier'}

    assert settings.wardrobe_mode == 'outfit'
    assert settings.outfit_preferences == {
        'snow_ferret': 'snow_slope_skier',
    }

    with pytest.raises(ValueError, match='wardrobe mode'):
        settings.wardrobe_mode = 'mixed'
    with pytest.raises(ValueError):
        settings.outfit_preferences = {'snow_ferret': '../unsafe'}


def test_preferences_repository_keeps_settings_compatibility():
    from opencareyes.config.settings import PreferencesRepository, Settings

    repository = PreferencesRepository(MemoryStore())

    assert isinstance(repository, Settings)
    assert repository.stored_schema_version == SCHEMA_VERSION


def test_migration_sync_failure_restores_exact_snapshot():
    from opencareyes.config.settings import Settings

    original = {"meta/schema_version": 2, "general/theme": "dark"}
    store = MemoryStore(original, fail_sync_calls={2})

    with pytest.raises(SettingsMigrationError, match="previous settings were restored"):
        Settings(store)

    assert store.values == original


def test_migration_write_failure_restores_exact_snapshot():
    from opencareyes.config.settings import Settings

    original = {"meta/schema_version": 2, "general/theme": "dark"}
    store = MemoryStore(original, fail_set_key="break/mode")

    with pytest.raises(SettingsMigrationError):
        Settings(store)

    assert store.values == original


def test_future_schema_is_read_only_and_never_migrated():
    from opencareyes.config.settings import Settings

    original = {"meta/schema_version": 10, "general/theme": "future"}
    store = MemoryStore(original)
    settings = Settings(store)

    assert settings.read_only is True
    assert settings.stored_schema_version == 10
    assert settings.schema_version == 10
    assert store.writes == []
    with pytest.raises(SettingsReadOnlyError, match="schema v10"):
        settings.theme = "dark"
    with pytest.raises(SettingsReadOnlyError, match="schema v10"):
        settings.reset()
    assert store.values == original


def test_v3_accessors_and_application_rules_round_trip():
    from opencareyes.config.settings import Settings

    store = MemoryStore()
    settings = Settings(store)
    settings.smart_pause_enabled = False
    settings.fullscreen_pause_enabled = False
    settings.natural_rest_enabled = False
    settings.motion_mode = "reduced"
    settings.app_rules = (
        {
            "app_id": "POWERPNT.EXE",
            "breaks": True,
            "focus": True,
            "filter": False,
            "dimmer": False,
        },
    )

    assert settings.smart_pause_enabled is False
    assert settings.fullscreen_pause_enabled is False
    assert settings.natural_rest_enabled is False
    assert settings.motion_mode == "reduced"
    assert settings.app_rules == (
        {
            "app_id": "powerpnt.exe",
            "breaks": True,
            "focus": True,
            "filter": False,
            "dimmer": False,
        },
    )
    assert store.values["context/app_rules_json"].startswith("[{")


@pytest.mark.parametrize(
    "rule",
    [
        {
            "app_id": r"C:\\Windows\\powerpnt.exe",
            "breaks": True,
            "focus": True,
            "filter": False,
            "dimmer": False,
        },
        {
            "app_id": "powerpnt.exe",
            "breaks": "yes",
            "focus": True,
            "filter": False,
            "dimmer": False,
        },
    ],
)
def test_application_rules_reject_paths_and_non_boolean_flags(rule):
    from opencareyes.config.settings import Settings

    settings = Settings(MemoryStore())
    with pytest.raises(ValueError):
        settings.app_rules = (rule,)


def test_motion_mode_rejects_unknown_value():
    from opencareyes.config.settings import Settings

    settings = Settings(MemoryStore())
    with pytest.raises(ValueError, match="Unknown motion mode"):
        settings.motion_mode = "fast"


def test_application_rules_limit_and_duplicate_validation():
    from opencareyes.config.settings import Settings

    settings = Settings(MemoryStore())
    rule = {
        "app_id": "same.exe",
        "breaks": True,
        "focus": False,
        "filter": False,
        "dimmer": False,
    }
    with pytest.raises(ValueError, match="unique"):
        settings.app_rules = (rule, rule)

    too_many = tuple({**rule, "app_id": f"app-{index}.exe"} for index in range(101))
    with pytest.raises(ValueError, match="100"):
        settings.app_rules = too_many


def test_upsert_and_remove_application_rule():
    from opencareyes.config.settings import Settings

    settings = Settings(MemoryStore())
    first = {
        "app_id": "POWERPNT.EXE",
        "breaks": True,
        "focus": False,
        "filter": False,
        "dimmer": False,
    }
    settings.upsert_app_rule(first)
    settings.upsert_app_rule({**first, "breaks": False, "focus": True})

    assert len(settings.app_rules) == 1
    assert settings.app_rules[0]["focus"] is True
    settings.remove_app_rule("PowerPnt.exe")
    assert settings.app_rules == ()


def test_v4_accessors_round_trip_and_keep_legacy_break_keys_in_sync():
    from opencareyes.config.settings import Settings

    store = MemoryStore()
    settings = Settings(store)
    settings.break_reminder_style = "fullscreen"
    settings.cadence_mode = "balanced"
    settings.cadence_short_interval = 1200
    settings.cadence_short_duration = 20
    settings.cadence_long_enabled = True
    settings.cadence_long_interval = 3600
    settings.cadence_long_duration = 300
    settings.pet_x = -320
    settings.pet_y = 144
    settings.schedule_day_profile = "reading"
    settings.schedule_night_profile = "night"
    settings.sunrise_offset = -30
    settings.sunset_offset = 45

    assert settings.work_duration == 1200
    assert settings.break_duration == 20
    assert store.values["break/work_duration"] == 1200
    assert store.values["break/cadence_short_interval"] == 1200
    assert settings.pet_x == -320
    assert settings.pet_y == 144
    assert settings.schedule_day_profile == "reading"
    assert settings.sunrise_offset == -30
    assert settings.sunset_offset == 45


def test_v4_accessors_reject_invalid_values():
    from opencareyes.config.settings import Settings

    settings = Settings(MemoryStore())
    with pytest.raises(ValueError, match="reminder style"):
        settings.break_reminder_style = "surprise"
    with pytest.raises(ValueError, match="display profile"):
        settings.schedule_day_profile = "unknown"
    with pytest.raises(ValueError, match="between -120 and 120"):
        settings.sunset_offset = 121
    with pytest.raises(ValueError, match="positive"):
        settings.cadence_long_duration = 0


def test_repository_transaction_rolls_back_after_checked_sync_failure():
    from opencareyes.config.settings import PreferencesRepository

    original = {"meta/schema_version": SCHEMA_VERSION, "general/theme": "dark"}
    store = MemoryStore(original, fail_sync_count=1)
    repository = PreferencesRepository(store)

    with pytest.raises(OSError, match="simulated sync failure"):
        with repository.transaction():
            repository.theme = "light"

    assert store.values == original


def test_transaction_persists_snapshot_marker_before_user_writes():
    from opencareyes.config.settings import PreferencesRepository

    store = MemoryStore({"meta/schema_version": SCHEMA_VERSION, "general/theme": "dark"})
    repository = PreferencesRepository(store)

    with repository.transaction():
        repository.theme = "light"

    first_sync = store.events.index(("sync", 1))
    theme_write = store.events.index(("set", "general/theme", "light"))
    assert first_sync < theme_write
    assert "meta/pending_settings" not in store.values
    assert "meta/pending_settings_snapshot" not in store.values
    assert "meta/pending_settings_operation" not in store.values


def test_startup_recovers_pending_transaction_snapshot():
    from opencareyes.config.settings import Settings

    store = MemoryStore(
        {
            "meta/schema_version": SCHEMA_VERSION,
            "general/theme": "light",
            "meta/pending_settings": True,
            "meta/pending_settings_operation": "transaction",
            "meta/pending_settings_snapshot": (
                '{"general/theme":"dark","meta/schema_version":9}'
            ),
        }
    )

    settings = Settings(store)

    assert settings.read_only is False
    assert settings.theme == "dark"
    assert store.values == {
        "general/theme": "dark",
        "meta/schema_version": SCHEMA_VERSION,
    }


def test_startup_recovery_sync_failure_enters_read_only_mode():
    from opencareyes.config.settings import Settings, SettingsReadOnlyError

    store = MemoryStore(
        {
            "meta/schema_version": SCHEMA_VERSION,
            "general/theme": "light",
            "meta/pending_settings": True,
            "meta/pending_settings_operation": "transaction",
            "meta/pending_settings_snapshot": (
                '{"general/theme":"dark","meta/schema_version":9}'
            ),
        },
        fail_sync_calls={1},
    )

    settings = Settings(store)

    assert settings.read_only is True
    with pytest.raises(SettingsReadOnlyError, match="recovery"):
        settings.theme = "light"


def test_transaction_rollback_sync_failure_enters_read_only_mode():
    from opencareyes.config.settings import (
        PreferencesRepository,
        SettingsReadOnlyError,
        SettingsTransactionError,
    )

    store = MemoryStore(
        {"meta/schema_version": SCHEMA_VERSION, "general/theme": "dark"},
        fail_sync_calls={2, 3},
    )
    repository = PreferencesRepository(store)

    with pytest.raises(SettingsTransactionError, match="rollback"):
        with repository.transaction():
            repository.theme = "light"

    assert repository.read_only is True
    with pytest.raises(SettingsReadOnlyError, match="recovery"):
        repository.theme = "dark"


def test_migration_persists_recovery_marker_and_logs_schema_change(caplog):
    from opencareyes.config.settings import Settings

    store = MemoryStore({"meta/schema_version": 5, "general/theme": "dark"})

    with caplog.at_level("INFO", logger="opencareyes.config.settings"):
        settings = Settings(store)

    first_sync = store.events.index(("sync", 1))
    migration_write = next(
        index
        for index, event in enumerate(store.events)
        if event[:2] == ("set", "companion/quick_actions_json")
    )
    assert first_sync < migration_write
    assert settings.stored_schema_version == SCHEMA_VERSION
    assert f"settings migration from schema v5 to v{SCHEMA_VERSION}" in caplog.text.lower()
    assert "general/theme" not in caplog.text


def test_sync_checks_backend_status():
    from opencareyes.config.settings import PreferencesRepository

    repository = PreferencesRepository(
        MemoryStore({"meta/schema_version": SCHEMA_VERSION}, status_value=1)
    )
    with pytest.raises(OSError, match="sync failed"):
        repository.sync()
