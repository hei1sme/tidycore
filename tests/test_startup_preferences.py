from contextlib import nullcontext

import pytest

from src.tidycore import config_manager
from src.tidycore import startup_manager as startup_module


def test_fresh_config_auto_watches_but_has_no_target(tmp_path, monkeypatch):
    monkeypatch.setattr(config_manager, 'CONFIG_PATH', str(tmp_path / 'config.json'))
    config = config_manager.load_config()
    assert config['target_folder'] == ''
    assert not config['start_paused'] and config['start_in_tray']


def test_legacy_paused_preference_is_retained():
    config = config_manager.validate_config({'target_folder': '', 'start_paused': True})
    assert config['start_paused']
    assert config['start_in_tray']


@pytest.mark.parametrize('setting', ['start_paused', 'start_in_tray'])
@pytest.mark.parametrize('value', ['false', 0, None])
def test_invalid_launch_preferences_are_rejected(setting, value):
    with pytest.raises(ValueError, match='true or false'):
        config_manager.validate_config({'target_folder': '', setting: value})


def test_startup_commands_and_legacy_registration(monkeypatch):
    command = startup_module.get_application_path(startup=True)
    assert command.endswith(' --startup')
    legacy = startup_module.get_application_path()
    assert command == legacy + ' --startup'
    monkeypatch.setenv('TIDYCORE_TEST_MODE', '0')
    manager = startup_module.StartupManager()
    registry = {manager.run_key_path: {manager.app_name: legacy}}

    def fake_open(root, path, reserved=0, access=0):
        if path not in registry:
            raise FileNotFoundError(path)
        return nullcontext(path)

    def fake_create(root, path, reserved=0, access=0):
        registry.setdefault(path, {})
        return nullcontext(path)

    def fake_query(path, name):
        if name not in registry.get(path, {}):
            raise FileNotFoundError(name)
        return (registry[path][name], 1)

    def fake_set(path, name, reserved, kind, value):
        registry.setdefault(path, {})[name] = value

    def fake_delete(path, name):
        if name not in registry.get(path, {}):
            raise FileNotFoundError(name)
        registry[path].pop(name)

    # Every registry call is replaced; no real Windows startup entry is touched.
    monkeypatch.setattr(startup_module.winreg, 'OpenKey', fake_open)
    monkeypatch.setattr(startup_module.winreg, 'CreateKeyEx', fake_create)
    monkeypatch.setattr(startup_module.winreg, 'QueryValueEx', fake_query)
    monkeypatch.setattr(startup_module.winreg, 'SetValueEx', fake_set)
    monkeypatch.setattr(startup_module.winreg, 'DeleteValue', fake_delete)
    assert manager.is_enabled()
    assert not manager.is_blocked_by_windows()
    manager.enable()
    assert registry[manager.run_key_path][manager.app_name] == command
    assert registry[manager.approved_key_path][manager.app_name] == startup_module.STARTUP_APPROVED_ENABLED
    assert manager.is_enabled()
    manager.disable()
    assert not registry[manager.run_key_path]
    assert not registry[manager.approved_key_path]


@pytest.mark.parametrize('disabled_prefix', [0x01, 0x03])
def test_startup_approved_disabled_detection_and_reenable(monkeypatch, disabled_prefix):
    monkeypatch.setenv('TIDYCORE_TEST_MODE', '0')
    manager = startup_module.StartupManager()
    disabled_bytes = bytes([disabled_prefix] + [0x00] * 11)
    registry = {
        manager.run_key_path: {manager.app_name: manager.app_path},
        manager.approved_key_path: {manager.app_name: disabled_bytes},
    }

    def fake_open(root, path, reserved=0, access=0):
        if path not in registry:
            raise FileNotFoundError(path)
        return nullcontext(path)

    def fake_create(root, path, reserved=0, access=0):
        registry.setdefault(path, {})
        return nullcontext(path)

    def fake_query(path, name):
        if name not in registry.get(path, {}):
            raise FileNotFoundError(name)
        return (registry[path][name], 3 if path == manager.approved_key_path else 1)

    def fake_set(path, name, reserved, kind, value):
        registry.setdefault(path, {})[name] = value

    def fake_delete(path, name):
        if name not in registry.get(path, {}):
            raise FileNotFoundError(name)
        registry[path].pop(name)

    monkeypatch.setattr(startup_module.winreg, 'OpenKey', fake_open)
    monkeypatch.setattr(startup_module.winreg, 'CreateKeyEx', fake_create)
    monkeypatch.setattr(startup_module.winreg, 'QueryValueEx', fake_query)
    monkeypatch.setattr(startup_module.winreg, 'SetValueEx', fake_set)
    monkeypatch.setattr(startup_module.winreg, 'DeleteValue', fake_delete)

    assert manager.has_run_entry()
    assert not manager.is_approved()
    assert manager.is_blocked_by_windows()
    assert not manager.is_enabled()

    manager.enable()
    assert registry[manager.approved_key_path][manager.app_name] == startup_module.STARTUP_APPROVED_ENABLED
    assert manager.is_approved()
    assert not manager.is_blocked_by_windows()
    assert manager.is_enabled()

    manager.disable()
    assert manager.app_name not in registry[manager.run_key_path]
    assert manager.app_name not in registry[manager.approved_key_path]


def test_packaged_startup_command_preserves_spaces(monkeypatch):
    monkeypatch.setattr(startup_module.sys, 'frozen', True, raising=False)
    monkeypatch.setattr(startup_module.sys, 'executable', r'C:\Apps\Tidy Core\TidyCore.exe')
    assert startup_module.get_application_path(startup=True) == '"C:\\Apps\\Tidy Core\\TidyCore.exe" --startup'
