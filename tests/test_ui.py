import json
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication, QTreeWidgetItem

from src.tidycore import config_manager
from src.tidycore.database import StatisticsDatabase
from src.tidycore.engine import TidyCoreEngine
from src.tidycore.gui import TidyCoreGUI
from src.tidycore.startup_manager import startup_manager, get_application_path


@pytest.fixture(scope='module')
def app():
    instance = QApplication.instance() or QApplication([])
    instance.setStyle('Fusion')
    instance.setPalette(instance.style().standardPalette())
    return instance


@pytest.fixture
def window(app, tmp_path, monkeypatch):
    monkeypatch.setenv('TIDYCORE_DATA_DIR', str(tmp_path))
    monkeypatch.setattr(config_manager, 'CONFIG_PATH', None)
    watch = tmp_path / 'watch'
    watch.mkdir()
    config = {'target_folder': str(watch), 'cooldown_period_seconds': 1,
              'folder_handling_strategy': 'ignore', 'rules': {'Text': ['.txt']},
              'ignore_list': [], 'start_paused': True}
    config_manager.save_config(config)
    engine = TidyCoreEngine(config, StatisticsDatabase(tmp_path / 'history.db'))
    widget = TidyCoreGUI(engine, app)
    widget.show()
    app.processEvents()
    yield widget
    engine.stop()
    widget.tray_icon.hide()
    widget._force_exit = True
    widget.close()
    widget.deleteLater()
    app.processEvents()


def test_ui_persisted_counts_and_truthful_selection(window, app):
    engine = window.engine
    source = engine.target_folder / 'notes.txt'
    source.write_bytes(b'notes')
    engine.is_running = True
    engine._organize_item(str(source))
    window.refresh_history()
    assert window.total_value.text() == '1'
    window.history_table.selectRow(0)
    window.show_selection()
    assert window.undo_button.isEnabled()
    assert engine.undo_operation(window.operations[0]['id'])
    window.refresh_history()
    assert window.total_value.text() == '0'
    assert window.history_table.item(0,3).text() == 'Undone'
    assert not window.undo_button.isEnabled()


def test_settings_roundtrip_empty_subcategory_and_reject_duplicate(window):
    settings = window.settings_page
    settings.rules_tree.clear()
    category = QTreeWidgetItem(settings.rules_tree, ['Docs'])
    QTreeWidgetItem(category, ['Empty'])
    settings.cooldown_spin.setValue(7)
    settings._save_settings()
    saved = config_manager.load_config()
    assert saved['rules'] == {'Docs': {'Empty': []}}
    assert saved['cooldown_period_seconds'] == 7
    before = config_manager.config_path().read_bytes()
    QTreeWidgetItem(settings.rules_tree, ['docs'])
    settings._save_settings()
    assert config_manager.config_path().read_bytes() == before
    assert 'unique' in settings.save_feedback.text()


def test_test_mode_disables_startup_and_external_target(window, tmp_path):
    assert not window.settings_page.startup_checkbox.isEnabled()
    with pytest.raises(RuntimeError, match='disabled'):
        startup_manager.enable()
    with pytest.raises(RuntimeError, match='disabled'):
        startup_manager.disable()
    before = config_manager.config_path().read_bytes()
    window.settings_page.folder_path_edit.setText(str(tmp_path.parent))
    window.settings_page._save_settings()
    assert config_manager.config_path().read_bytes() == before


def test_startup_source_command_has_one_quoted_interpreter():
    command = get_application_path()
    assert 'main.py' in command
    assert not command.startswith('""')


@pytest.mark.parametrize('quiet,folder,attention,tray,visible', [
    (True, True, False, True, False),
    (False, True, False, True, True),
    (True, False, False, True, True),
    (True, True, True, True, True),
    (True, True, False, False, True),
])
def test_launch_visibility_policy(window, app, monkeypatch, quiet, folder, attention, tray, visible):
    from PySide6.QtWidgets import QSystemTrayIcon
    monkeypatch.setattr(QSystemTrayIcon, 'isSystemTrayAvailable', lambda: tray)
    monkeypatch.setattr(window.tray_icon, 'isVisible', lambda: tray)
    config = dict(window.engine.config, start_in_tray=quiet)
    if not folder:
        config['target_folder'] = ''
    window.apply_launch_preferences(config, needs_attention=attention)
    app.processEvents()
    assert window.isVisible() is visible


def test_launch_preferences_roundtrip_and_automatic_watching(window):
    import time
    settings = window.settings_page
    settings.start_in_tray_checkbox.setChecked(True)
    settings.auto_watch_checkbox.setChecked(True)
    settings._save_settings()
    saved = config_manager.load_config()
    assert saved['start_in_tray'] and not saved['start_paused']
    settings.refresh_settings()
    assert settings.start_in_tray_checkbox.isChecked() and settings.auto_watch_checkbox.isChecked()
    source = window.engine.target_folder / 'on-launch.txt'
    contents = b'Automatically watched after restart\x00\xff'
    source.write_bytes(contents)
    restarted = TidyCoreEngine(saved, window.db)
    assert restarted.is_running
    restarted.start()
    try:
        destination = restarted.target_folder / 'Text/on-launch.txt'
        deadline = time.monotonic() + 8
        while not destination.exists() and time.monotonic() < deadline:
            time.sleep(.05)
        assert destination.read_bytes() == contents
        assert not source.exists()
    finally:
        restarted.stop()
        restarted.join()
    settings.auto_watch_checkbox.setChecked(False)
    settings.start_in_tray_checkbox.setChecked(False)
    settings._save_settings()
    saved = config_manager.load_config()
    assert saved['start_paused'] and not saved['start_in_tray']
    assert not TidyCoreEngine(saved, window.db).is_running


def test_startup_ping_does_not_raise_hidden_window(window, app):
    import time
    import uuid
    from PySide6.QtNetwork import QLocalSocket
    from src.tidycore.instance import InstanceServer
    name = 'TidyCore-test-' + uuid.uuid4().hex
    server = InstanceServer(name, window)
    window.hide()
    socket = QLocalSocket()
    socket.connectToServer(name)
    assert socket.waitForConnected(1000)
    socket.write(b'pi')
    socket.flush()
    for _ in range(5):
        app.processEvents()
        time.sleep(.01)
    assert not window.isVisible()
    socket.write(b'ng')
    socket.flush()
    for _ in range(30):
        app.processEvents()
        time.sleep(.01)
    assert bytes(socket.readAll()) == b'ok'
    assert not window.isVisible()
    socket.abort()
    server.close()


def test_existing_instance_channel_restores_hidden_window(window, app):
    import time
    import uuid
    from PySide6.QtNetwork import QLocalSocket
    from src.tidycore.instance import InstanceServer
    name = 'TidyCore-test-' + uuid.uuid4().hex
    server = InstanceServer(name, window)
    window.hide()
    app.processEvents()
    socket = QLocalSocket()
    socket.connectToServer(name)
    assert socket.waitForConnected(1000)
    socket.write(b'sh')
    socket.flush()
    for _ in range(10):
        app.processEvents()
        time.sleep(.01)
    assert not window.isVisible()
    socket.write(b'ow')
    socket.flush()
    for _ in range(30):
        app.processEvents()
        time.sleep(.01)
        if window.isVisible() and socket.bytesAvailable():
            break
    assert window.isVisible()
    assert bytes(socket.readAll()) == b'ok'
    server.close()


def test_history_search_filters_without_changing_totals_or_undo_identity(window):
    engine=window.engine
    engine.is_running=True
    for name in ('alpha.txt','beta.txt'):
        source=engine.target_folder/name
        source.write_bytes(name.encode())
        engine._organize_item(str(source))
    window.refresh_history()
    window.history_search.setText('alpha')
    assert window.history_table.rowCount()==1
    assert window.displayed_operations[0]['filename']=='alpha.txt'
    window.history_table.selectRow(0)
    selected=window.selected_operation()
    assert selected['filename']=='alpha.txt'
    assert window.total_value.text()=='2'
    assert engine.undo_operation(selected['id'])
    window.refresh_history()
    assert window.history_table.item(0,3).text()=='Undone'
    window.history_filter.setCurrentIndex(1)
    assert window.history_table.rowCount()==0
    assert not window.undo_button.isEnabled()
    assert 'No matching' in window.empty_label.text()
    window.history_filter.setCurrentIndex(2)
    assert window.history_table.rowCount()==1
    window.history_search.clear()
    assert window.total_value.text()=='1'


def test_error_log_expands_and_rule_actions_follow_selection(window):
    assert not window.log_toggle.isChecked()
    window.add_log_message('[ERROR] fixture error')
    assert window.log_toggle.isChecked()
    assert not window.activity_feed.isHidden()
    rules=window.settings_page
    rules.rules_tree.setCurrentItem(rules.rules_tree.topLevelItem(0))
    assert rules.rule_add_extension.isEnabled()
    assert rules.rule_add_subcategory.isEnabled()
    rules.rules_tree.setCurrentItem(rules.rules_tree.topLevelItem(0).child(0))
    assert not rules.rule_add_extension.isEnabled()
    assert not rules.rule_add_subcategory.isEnabled()
    assert rules.rule_remove.isEnabled()


def test_compact_selection_keeps_history_row_and_undo_visible(window, app):
    engine=window.engine
    engine.is_running=True
    source=engine.target_folder/'long descriptive file name.txt'
    source.write_bytes(b'compact fixture')
    engine._organize_item(str(source))
    window.refresh_history()
    window.history_table.selectRow(0)
    window.resize(860,600)
    app.processEvents()
    assert window.metrics_container.isHidden()
    assert window.history_table.viewport().height() >= window.history_table.rowHeight(0)
    assert window.undo_button.isVisible() and window.undo_button.isEnabled()
    assert window.details_label.toolTip().endswith(source.name)


def test_update_preference_roundtrip_and_test_mode(window):
    settings = window.settings_page
    assert not settings.update_check_checkbox.isChecked()
    assert not settings.update_check_checkbox.isEnabled()
    assert not window.check_updates_button.isEnabled()
    settings.update_check_checkbox.setChecked(True)
    settings._save_settings()
    saved = config_manager.load_config()
    assert saved['check_updates_on_launch'] is True
    window.apply_launch_preferences(saved)
    assert window.update_checker._reply is None
    settings.refresh_settings()
    assert settings.update_check_checkbox.isChecked()
    with pytest.raises(ValueError, match='check_updates_on_launch'):
        config_manager.validate_config(dict(saved, check_updates_on_launch='true'))


def test_update_controls_use_saved_opt_in_and_show_results(window, monkeypatch):
    checks = []
    monkeypatch.delenv('TIDYCORE_TEST_MODE')
    monkeypatch.setattr(window.update_checker, 'check', lambda: checks.append(True) or True)
    config = config_manager.load_config()
    window.apply_launch_preferences(config)
    assert checks == []
    window.apply_launch_preferences(dict(config, check_updates_on_launch=True))
    assert checks == [True]
    assert not window.check_updates_button.isEnabled()
    window.update_checker.completed.emit('2.10.0', '')
    assert window.check_updates_button.isEnabled()
    assert '2.10.0' in window.release_status.text()
    window.check_updates_button.click()
    assert checks == [True, True]
    window.update_checker.completed.emit('', '')
    assert window.release_status.text() == 'TidyCore is up to date.'


def test_theme_validation_and_live_switching(window):
    settings = window.settings_page
    idx_dark = settings.theme_combo.findData('dark')
    idx_light = settings.theme_combo.findData('light')
    idx_system = settings.theme_combo.findData('system')
    assert idx_dark >= 0 and idx_light >= 0 and idx_system >= 0

    settings.theme_combo.setCurrentIndex(idx_dark)
    settings._save_settings()
    assert config_manager.load_config()['theme'] == 'dark'
    assert window._theme_mode == 'dark'

    settings.theme_combo.setCurrentIndex(idx_light)
    settings._save_settings()
    assert config_manager.load_config()['theme'] == 'light'
    assert window._theme_mode == 'light'

    with pytest.raises(ValueError, match='Theme'):
        config_manager.validate_config({'target_folder': '', 'theme': 'neon'})


def test_restored_exclusions_ui_lists_and_removes(window):
    engine = window.engine
    source = engine.target_folder / 'restore-me.txt'
    source.write_bytes(b'restore fixture')
    engine.is_running = True
    engine._organize_item(str(source))
    op_id = window.db.get_recent_operations(1)[0]['id']
    assert engine.undo_operation(op_id)
    assert window.db.is_restored(str(source))

    settings = window.settings_page
    settings.refresh_restored_exclusions()
    assert settings.restored_list_widget.count() == 1
    assert settings.restored_list_widget.item(0).text() == str(source)

    settings.restored_list_widget.setCurrentRow(0)
    settings.restored_list_widget.item(0).setSelected(True)
    assert settings.remove_restored_button.isEnabled()
    settings._remove_restored_exclusion()

    assert settings.restored_list_widget.count() == 0
    assert not window.db.is_restored(str(source))


def test_drag_and_drop_and_update_banner(window, tmp_path):
    from PySide6.QtCore import QMimeData, QPointF, Qt, QUrl
    from PySide6.QtGui import QDropEvent

    folder = tmp_path / 'dropped'
    folder.mkdir()
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(folder))])
    event = QDropEvent(QPointF(10, 10), Qt.DropAction.CopyAction, mime, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    window.dropEvent(event)
    assert window.stacked_widget.currentIndex() == 1
    assert window.settings_page.folder_path_edit.text() == str(folder)

    window.update_checker.latest_release = {'version': '2.9.0', 'installer_name': 'TidyCore-Setup-v2.9.0.exe', 'installer_url': '', 'checksums_url': ''}
    window.update_checker.completed.emit('2.9.0', '')
    assert not window.update_banner.isHidden()
    assert '2.9.0' in window.update_banner_label.text()
    assert window.install_update_button.isHidden()  # Hidden in test mode / non-frozen.


def test_preview_pending_moves_is_read_only_and_skips_ignored(window):
    engine = window.engine
    note = engine.target_folder / 'draft.txt'
    temp = engine.target_folder / 'download.tmp'
    restored = engine.target_folder / 'keep-here.txt'
    note.write_bytes(b'hello')
    temp.write_bytes(b'partial')
    restored.write_bytes(b'restored')
    engine.is_running = True
    engine._organize_item(str(restored))
    op_id = window.db.get_recent_operations(1)[0]['id']
    assert engine.undo_operation(op_id)
    engine.is_running = False

    planned = engine.preview_pending_moves()
    assert len(planned) == 1
    assert planned[0]['filename'] == 'draft.txt'
    assert planned[0]['category'] == 'Text'
    assert planned[0]['destination_relative'] == str(Path('Text') / 'draft.txt')
    assert note.exists() and temp.exists() and restored.exists()
    assert not (engine.target_folder / 'Text' / 'draft.txt').exists()


def test_tray_open_folder_mirrors_valid_target(window):
    assert window.tray_open_folder_action.isEnabled()
    assert window.preview_button.isEnabled()
    saved_target = window.engine.target_folder
    window.engine.target_folder = None
    window.refresh_status()
    assert not window.tray_open_folder_action.isEnabled()
    assert not window.preview_button.isEnabled()
    window.engine.target_folder = saved_target
    window.refresh_status()
    assert window.tray_open_folder_action.isEnabled()
    assert window.preview_button.isEnabled()


def test_live_system_color_scheme_sync(window):
    from PySide6.QtCore import Qt

    window.engine.config['theme'] = 'system'
    window._on_system_color_scheme_changed(Qt.ColorScheme.Dark)
    assert window._theme_mode == 'dark'
    window._on_system_color_scheme_changed(Qt.ColorScheme.Light)
    assert window._theme_mode == 'light'

    window.engine.config['theme'] = 'light'
    window._on_system_color_scheme_changed(Qt.ColorScheme.Dark)
    assert window._theme_mode == 'light'


def test_rules_export_import_roundtrip_and_invalid_rejection(window, tmp_path):
    settings = window.settings_page
    export_file = tmp_path / 'rules.json'
    settings.export_rules_to_file(export_file)
    exported = json.loads(export_file.read_text(encoding='utf-8'))
    assert exported['rules'] == {'Text': ['.txt']}

    # Import valid rules with ignore list.
    custom = {'rules': {'Documents': {'Notes': ['.md', '.txt']}, 'Images': ['.png']}, 'ignore_list': ['.bak']}
    import_file = tmp_path / 'custom-rules.json'
    import_file.write_text(json.dumps(custom), encoding='utf-8')
    settings.import_rules_from_file(import_file)
    assert settings._collect_rules_from_tree() == custom['rules']
    assert settings.ignore_list_widget.count() == 1
    assert settings.ignore_list_widget.item(0).text() == '.bak'

    # Invalid rules file must raise without mutating current UI.
    bad_file = tmp_path / 'bad-rules.json'
    bad_file.write_text(json.dumps({'rules': {'Bad/Name': ['.pdf']}}), encoding='utf-8')
    with pytest.raises(ValueError):
        settings.import_rules_from_file(bad_file)
    assert settings._collect_rules_from_tree() == custom['rules']
