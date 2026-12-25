# tidycore/settings_page.py
import json
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFileDialog, QFrame, QGridLayout, QHBoxLayout,
    QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMenu,
    QPushButton, QRadioButton, QScrollArea, QSpinBox, QTabWidget, QTreeWidget,
    QTreeWidgetItem, QVBoxLayout, QWidget,
)

from .config_manager import ConfigManager, validate_config
from .signals import signals
from .startup_manager import startup_manager
from .utils import data_root, isolated_mode


def _card(title: str):
    frame = QFrame()
    frame.setObjectName('Card')
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(18, 16, 18, 16)
    layout.setSpacing(10)
    heading = QLabel(title)
    heading.setObjectName('SectionTitle')
    layout.addWidget(heading)
    return frame, layout


class SettingsPage(QWidget):
    """The main settings page for TidyCore."""

    def __init__(self, parent=None, database=None):
        super().__init__(parent)
        self.database = database
        self.config_manager = ConfigManager()
        self.current_config = {}
        self._initializing = True
        self._build_ui()
        self.refresh_settings()
        self._initializing = False
        signals.config_changed.connect(self.refresh_settings)

    def _build_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(28, 26, 28, 16)
        main_layout.setSpacing(16)
        title = QLabel('Settings')
        title.setObjectName('Title')
        main_layout.addWidget(title)
        subtitle = QLabel('Choose what moves, and where it belongs.')
        subtitle.setObjectName('Muted')
        main_layout.addWidget(subtitle)
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.tabs.setAccessibleName('Settings sections')

        general_page = QWidget()
        general_layout = QVBoxLayout(general_page)
        general_layout.setContentsMargins(0, 12, 0, 0)
        general_layout.setSpacing(12)
        self.target_warning = QLabel()
        self.target_warning.setTextFormat(Qt.TextFormat.PlainText)
        self.target_warning.setWordWrap(True)
        self.target_warning.setObjectName('Caption')
        self.target_warning.hide()
        general_layout.addWidget(self.target_warning)
        general_layout.addWidget(self._create_general_settings_section())
        general_layout.addWidget(self._create_folder_strategy_section())
        note = QLabel('Files wait for a quiet period before moving. Partial downloads and links stay in place. Changing the watched folder starts paused.')
        note.setWordWrap(True)
        note.setObjectName('Caption')
        general_layout.addWidget(note)
        general_layout.addStretch()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(general_page)
        self.tabs.addTab(scroll, 'General')

        rules_page = QWidget()
        rules_layout = QVBoxLayout(rules_page)
        rules_layout.setContentsMargins(0, 12, 0, 0)
        rules_layout.addWidget(self._create_rules_editor_section())
        self.tabs.addTab(rules_page, 'File type rules')

        ignore_page = QWidget()
        ignore_layout = QVBoxLayout(ignore_page)
        ignore_layout.setContentsMargins(0, 12, 0, 0)
        ignore_layout.setSpacing(12)
        ignore_layout.addWidget(self._create_ignore_list_section(), 1)
        ignore_layout.addWidget(self._create_restored_exclusions_section(), 1)
        self.tabs.addTab(ignore_page, 'Ignored items')

        main_layout.addWidget(self.tabs, 1)
        footer = QHBoxLayout()
        self.save_feedback = QLabel('Changes apply when you save.')
        self.save_feedback.setWordWrap(True)
        self.save_feedback.setObjectName('Caption')
        footer.addWidget(self.save_feedback, 1)
        self.save_button = QPushButton('Sa&ve settings')
        self.save_button.setObjectName('Primary')
        self.save_button.clicked.connect(self._save_settings)
        footer.addWidget(self.save_button)
        main_layout.addLayout(footer)

    def refresh_settings(self):
        """Loads the latest config from disk and populates all UI controls."""
        warnings = []
        self.current_config = self.config_manager.load_config(on_target_error=warnings.append)
        self.target_warning.setText('\n'.join(warnings))
        self.target_warning.setVisible(bool(warnings))

        self.folder_path_edit.setText(self.current_config.get('target_folder', ''))
        self.folder_path_edit.setToolTip(self.current_config.get('target_folder', ''))
        self.folder_path_edit.setCursorPosition(0)

        self.cooldown_spin.setValue(int(self.current_config.get('cooldown_period_seconds', 5)))
        self.start_in_tray_checkbox.setChecked(self.current_config['start_in_tray'])
        self.update_check_checkbox.setChecked(self.current_config['check_updates_on_launch'])
        self.auto_watch_checkbox.setChecked(not self.current_config['start_paused'])

        theme_value = self.current_config.get('theme', 'system')
        idx = self.theme_combo.findData(theme_value)
        self.theme_combo.setCurrentIndex(idx if idx >= 0 else 0)

        strategy = self.current_config.get('folder_handling_strategy', 'smart_scan')
        if strategy == 'move_to_others':
            self.move_to_others_radio.setChecked(True)
        elif strategy == 'ignore':
            self.ignore_folders_radio.setChecked(True)
        else:
            self.smart_scan_radio.setChecked(True)

        self.ignore_list_widget.clear()
        for item in self.current_config.get('ignore_list', []):
            self.ignore_list_widget.addItem(QListWidgetItem(item))

        self._populate_rules_tree()
        self.refresh_restored_exclusions()

        blocked = startup_manager.is_blocked_by_windows()
        self.startup_blocked_warning.setVisible(blocked)
        self.startup_checkbox.blockSignals(True)
        self.startup_checkbox.setChecked(startup_manager.is_enabled())
        self.startup_checkbox.blockSignals(False)

    def refresh_restored_exclusions(self):
        self.restored_list_widget.clear()
        if self.database is None:
            self.remove_restored_button.setEnabled(False)
            return
        try:
            rows = self.database.list_restored_paths()
        except Exception:
            rows = []
        for row in rows:
            item = QListWidgetItem(row['path'])
            item.setToolTip(f"Operation #{row['operation_id']}: {row['path']}")
            self.restored_list_widget.addItem(item)
        self.remove_restored_button.setEnabled(bool(self.restored_list_widget.selectedItems()))

    def _remove_restored_exclusion(self):
        if self.database is None:
            return
        selected = self.restored_list_widget.selectedItems()
        if not selected:
            return
        removed = 0
        for item in selected:
            if self.database.remove_restored_path(item.text()):
                removed += 1
        self.refresh_restored_exclusions()
        if removed:
            self.save_feedback.setText(f'Removed {removed} undo exclusion(s). Affected items may be organized again.')

    def _create_general_settings_section(self) -> QFrame:
        card, layout = _card('General Settings')

        target_folder_layout = QHBoxLayout()
        self.folder_path_edit = QLineEdit()
        self.folder_path_edit.setText(self.current_config.get('target_folder', ''))
        self.folder_path_edit.setToolTip(self.current_config.get('target_folder', ''))
        self.folder_path_edit.setCursorPosition(0)
        self.folder_path_edit.setAccessibleName('Folder to organize')
        self.folder_path_edit.setPlaceholderText('Choose a folder before starting')
        browse_button = QPushButton('Browse...')
        browse_button.clicked.connect(self._browse_for_folder)
        target_folder_layout.addWidget(self.folder_path_edit)
        target_folder_layout.addWidget(browse_button)
        layout.addLayout(target_folder_layout)

        controls_row = QHBoxLayout()
        cooldown_label = QLabel('&Stability wait (seconds)')
        self.cooldown_spin = QSpinBox()
        self.cooldown_spin.setRange(1, 3600)
        self.cooldown_spin.setMaximumWidth(140)
        self.cooldown_spin.setAccessibleName('Stability wait in seconds')
        cooldown_label.setBuddy(self.cooldown_spin)
        controls_row.addWidget(cooldown_label)
        controls_row.addWidget(self.cooldown_spin)
        controls_row.addSpacing(24)

        theme_label = QLabel('&Appearance')
        self.theme_combo = QComboBox()
        self.theme_combo.setAccessibleName('Appearance theme')
        self.theme_combo.addItem('Follow Windows', 'system')
        self.theme_combo.addItem('Light', 'light')
        self.theme_combo.addItem('Dark', 'dark')
        theme_label.setBuddy(self.theme_combo)
        controls_row.addWidget(theme_label)
        controls_row.addWidget(self.theme_combo)
        controls_row.addStretch()
        layout.addLayout(controls_row)

        self.startup_checkbox = QCheckBox('Run TidyCore when I sign in to &Windows')
        self.startup_checkbox.setEnabled(not isolated_mode())
        if isolated_mode():
            self.startup_checkbox.setToolTip('Startup integration is disabled in isolated test mode.')
        layout.addWidget(self.startup_checkbox)

        self.startup_blocked_warning = QFrame()
        self.startup_blocked_warning.setObjectName('WarningBanner')
        warn_layout = QHBoxLayout(self.startup_blocked_warning)
        warn_layout.setContentsMargins(12, 8, 12, 8)
        warn_text = QLabel(
            'Windows Startup Apps has disabled TidyCore from running at sign-in. '
            'Check the box above and save settings to re-enable it.'
        )
        warn_text.setWordWrap(True)
        warn_text.setObjectName('Caption')
        warn_layout.addWidget(warn_text)
        self.startup_blocked_warning.hide()
        layout.addWidget(self.startup_blocked_warning)

        self.start_in_tray_checkbox = QCheckBox('Start in the system &tray')
        self.start_in_tray_checkbox.setToolTip(
            'Keep the window closed on launch. Open it from the tray icon or launch TidyCore again. '
            'Setup and recovery messages still open the window.'
        )
        layout.addWidget(self.start_in_tray_checkbox)

        self.auto_watch_checkbox = QCheckBox('Start watching &automatically on launch')
        self.auto_watch_checkbox.setToolTip(
            'Watch the configured folder as soon as TidyCore launches. '
            'Pause in Activity affects this session; this preference controls the next launch.'
        )
        layout.addWidget(self.auto_watch_checkbox)

        self.update_check_checkbox = QCheckBox('Check for &updates on launch')
        self.update_check_checkbox.setEnabled(not isolated_mode())
        self.update_check_checkbox.setToolTip(
            'Check GitHub for a newer release on launch. Installer updates verify SHA-256 before running.'
            if not isolated_mode() else 'Update checks are disabled in isolated test mode.'
        )
        layout.addWidget(self.update_check_checkbox)

        return card

    def _browse_for_folder(self):
        folder_name = QFileDialog.getExistingDirectory(self, 'Select Folder to Organize')
        if folder_name:
            self.folder_path_edit.setText(folder_name)

    def _create_folder_strategy_section(self) -> QFrame:
        card, layout = _card('Folder Handling Strategy')
        layout.setSpacing(6)
        self.smart_scan_radio = QRadioButton('Categorize by folder contents')
        self.smart_scan_radio.setToolTip('Scan inside unknown folders to determine the best category.')
        self.move_to_others_radio = QRadioButton("Move to 'Others' Folder")
        self.move_to_others_radio.setToolTip("Move any unknown folder directly into the 'Others' category without scanning.")
        self.ignore_folders_radio = QRadioButton('Ignore All Folders')
        self.ignore_folders_radio.setToolTip('Only organize loose files. Do not move any folders.')
        layout.addWidget(self.smart_scan_radio)
        layout.addWidget(self.move_to_others_radio)
        layout.addWidget(self.ignore_folders_radio)
        return card

    def _create_rules_editor_section(self) -> QFrame:
        card, layout = _card('File type rules')

        self.rules_tree = QTreeWidget()
        self.rules_tree.setHeaderLabels(['Category / Extension'])
        self.rules_tree.setAlternatingRowColors(True)
        self.rules_tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.rules_tree.customContextMenuRequested.connect(self._open_rules_context_menu)

        add_category_btn = QPushButton('Add category…')
        add_category_btn.clicked.connect(self._add_top_level_category)
        self.import_rules_button = QPushButton('Import…')
        self.import_rules_button.clicked.connect(self._import_rules_dialog)
        self.export_rules_button = QPushButton('Export…')
        self.export_rules_button.clicked.connect(self._export_rules_dialog)

        button_layout = QHBoxLayout()
        button_layout.addWidget(self.import_rules_button)
        button_layout.addWidget(self.export_rules_button)
        button_layout.addStretch()
        button_layout.addWidget(add_category_btn)

        layout.addWidget(self.rules_tree)
        editor_actions = QHBoxLayout()
        add_ext = QPushButton('Add extension…')
        self.rule_add_extension = add_ext
        add_sub = QPushButton('Add subcategory…')
        self.rule_add_subcategory = add_sub
        remove = QPushButton('Remove')
        self.rule_remove = remove
        add_ext.clicked.connect(lambda: self._add_to_selected(False))
        add_sub.clicked.connect(lambda: self._add_to_selected(True))
        remove.clicked.connect(self._remove_selected_rule)
        for button in (add_ext, add_sub, remove):
            editor_actions.addWidget(button)
        layout.addLayout(editor_actions)
        self.rules_tree.itemSelectionChanged.connect(self._update_rule_actions)
        self._update_rule_actions()
        layout.addLayout(button_layout)

        return card

    def _update_rule_actions(self):
        item = self.rules_tree.currentItem()
        category = bool(item and not item.text(0).startswith('.'))
        self.rule_add_extension.setEnabled(category)
        self.rule_add_subcategory.setEnabled(category and item.parent() is None)
        self.rule_remove.setEnabled(item is not None)

    def _add_to_selected(self, subcategory):
        item = self.rules_tree.currentItem()
        if item and not item.text(0).startswith('.') and (not subcategory or item.parent() is None):
            self._add_item(item, is_subcategory=subcategory, is_extension=not subcategory)

    def _remove_selected_rule(self):
        item = self.rules_tree.currentItem()
        if item:
            self._remove_item(item)

    def _open_rules_context_menu(self, position):
        menu = QMenu()
        selected_item = self.rules_tree.currentItem()

        if not selected_item:
            add_top_action = QAction('Add category…', self)
            add_top_action.triggered.connect(self._add_top_level_category)
            menu.addAction(add_top_action)
        else:
            is_extension = selected_item.text(0).startswith('.')
            if not is_extension:
                add_sub_cat_action = QAction('Add Sub-Category...', self)
                add_sub_cat_action.triggered.connect(lambda: self._add_item(selected_item, is_subcategory=True))
                add_ext_action = QAction('Add Extension...', self)
                add_ext_action.triggered.connect(lambda: self._add_item(selected_item, is_extension=True))
                add_sub_cat_action.setEnabled(selected_item.parent() is None)
                menu.addAction(add_sub_cat_action)
                menu.addAction(add_ext_action)

            menu.addSeparator()
            remove_action = QAction('Remove Selected', self)
            remove_action.triggered.connect(lambda: self._remove_item(selected_item))
            menu.addAction(remove_action)

        menu.exec(self.rules_tree.viewport().mapToGlobal(position))

    def _add_top_level_category(self):
        text, ok = QInputDialog.getText(self, 'Add Main Category', 'Enter name for the new category:')
        if ok and text:
            item = QTreeWidgetItem(self.rules_tree, [text])
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsEditable)

    def _add_item(self, parent_item: QTreeWidgetItem, is_subcategory=False, is_extension=False):
        title = 'Add Item'
        prompt = 'Enter name:'
        if is_subcategory:
            title, prompt = 'Add Sub-Category', 'Enter name for the sub-category:'
        elif is_extension:
            title, prompt = 'Add Extension', "Enter extension (e.g., '.txt'):"

        text, ok = QInputDialog.getText(self, title, prompt)
        if ok and text:
            if is_extension and not text.startswith('.'):
                text = '.' + text
            item = QTreeWidgetItem(parent_item, [text])
            if not is_extension:
                item.setFlags(item.flags() | Qt.ItemFlag.ItemIsEditable)

    def _remove_item(self, item_to_remove: QTreeWidgetItem):
        parent = item_to_remove.parent()
        if parent:
            parent.removeChild(item_to_remove)
        else:
            index = self.rules_tree.indexOfTopLevelItem(item_to_remove)
            self.rules_tree.takeTopLevelItem(index)

    def _populate_rules_tree(self):
        self.rules_tree.clear()
        rules = self.current_config.get('rules', {})
        for category, sub_rules in rules.items():
            category_item = QTreeWidgetItem(self.rules_tree, [category])
            category_item.setFlags(category_item.flags() | Qt.ItemFlag.ItemIsEditable)
            if isinstance(sub_rules, dict):
                for sub_key, extensions in sub_rules.items():
                    if sub_key == '__extensions__':
                        for ext in extensions:
                            QTreeWidgetItem(category_item, [ext])
                    else:
                        sub_item = QTreeWidgetItem(category_item, [sub_key])
                        sub_item.setFlags(sub_item.flags() | Qt.ItemFlag.ItemIsEditable)
                        for ext in extensions:
                            QTreeWidgetItem(sub_item, [ext])
            elif isinstance(sub_rules, list):
                for ext in sub_rules:
                    QTreeWidgetItem(category_item, [ext])
        self.rules_tree.expandAll()

    def _create_ignore_list_section(self) -> QFrame:
        card, outer = _card('Ignored Files & Folders')
        layout = QGridLayout()
        self.ignore_list_widget = QListWidget()
        self.new_ignore_item_edit = QLineEdit()
        self.new_ignore_item_edit.setPlaceholderText("Enter item to ignore (e.g., 'myfile.txt' or '.tmp')")
        add_button = QPushButton('Add')
        remove_button = QPushButton('Remove Selected')
        add_button.clicked.connect(self._add_ignore_item)
        remove_button.clicked.connect(self._remove_ignore_item)
        layout.addWidget(self.ignore_list_widget, 0, 0, 1, 2)
        layout.addWidget(self.new_ignore_item_edit, 1, 0)
        layout.addWidget(add_button, 1, 1)
        layout.addWidget(remove_button, 2, 1)
        layout.setColumnStretch(0, 1)
        outer.addLayout(layout)
        return card

    def _create_restored_exclusions_section(self) -> QFrame:
        card, layout = _card('Restored (undo) exclusions')
        hint = QLabel('Paths restored with Undo stay excluded so they are not immediately organized again.')
        hint.setWordWrap(True)
        hint.setObjectName('Caption')
        layout.addWidget(hint)
        self.restored_list_widget = QListWidget()
        self.restored_list_widget.setAccessibleName('Restored path exclusions')
        layout.addWidget(self.restored_list_widget, 1)
        actions = QHBoxLayout()
        actions.addStretch()
        self.remove_restored_button = QPushButton('Remove exclusion')
        self.remove_restored_button.setEnabled(False)
        self.remove_restored_button.clicked.connect(self._remove_restored_exclusion)
        self.restored_list_widget.itemSelectionChanged.connect(
            lambda: self.remove_restored_button.setEnabled(bool(self.restored_list_widget.selectedItems()))
        )
        actions.addWidget(self.remove_restored_button)
        layout.addLayout(actions)
        return card

    def _add_ignore_item(self):
        item_text = self.new_ignore_item_edit.text().strip()
        if item_text and not self.ignore_list_widget.findItems(item_text, Qt.MatchFlag.MatchExactly):
            self.ignore_list_widget.addItem(QListWidgetItem(item_text))
            self.new_ignore_item_edit.clear()

    def _remove_ignore_item(self):
        for item in self.ignore_list_widget.selectedItems():
            self.ignore_list_widget.takeItem(self.ignore_list_widget.row(item))

    def _collect_rules_from_tree(self) -> dict:
        new_rules = {}
        for i in range(self.rules_tree.topLevelItemCount()):
            category_item = self.rules_tree.topLevelItem(i)
            category_name = category_item.text(0)
            if category_name.casefold() in {x.casefold() for x in new_rules}:
                raise ValueError('Category names must be unique.')

            has_sub_categories = False
            flat_extensions = []
            nested_rules = {}
            for j in range(category_item.childCount()):
                child_item = category_item.child(j)
                if not child_item.text(0).startswith('.'):
                    has_sub_categories = True
                    sub_name = child_item.text(0)
                    if sub_name.casefold() in {x.casefold() for x in nested_rules}:
                        raise ValueError('Subcategory names must be unique.')
                    extensions = [child_item.child(k).text(0) for k in range(child_item.childCount())]
                    nested_rules[sub_name] = extensions
                else:
                    flat_extensions.append(child_item.text(0))

            if has_sub_categories:
                if flat_extensions:
                    nested_rules['__extensions__'] = flat_extensions
                new_rules[category_name] = nested_rules
            else:
                new_rules[category_name] = flat_extensions
        return new_rules

    def export_rules_to_file(self, path: str | Path) -> None:
        rules = self._collect_rules_from_tree()
        ignore_list = [
            self.ignore_list_widget.item(i).text() for i in range(self.ignore_list_widget.count())
        ]
        candidate = dict(self.current_config, rules=rules, ignore_list=ignore_list)
        validated = validate_config(candidate)
        payload = {'rules': validated['rules'], 'ignore_list': validated['ignore_list']}
        Path(path).write_text(json.dumps(payload, indent=2), encoding='utf-8')

    def import_rules_from_file(self, path: str | Path) -> None:
        data = json.loads(Path(path).read_text(encoding='utf-8-sig'))
        if not isinstance(data, dict) or 'rules' not in data:
            raise ValueError('Rules file must be a JSON object containing a "rules" entry.')
        candidate = dict(self.current_config, rules=data['rules'])
        if 'ignore_list' in data:
            candidate['ignore_list'] = data['ignore_list']
        validated = validate_config(candidate)
        self.current_config['rules'] = validated['rules']
        if 'ignore_list' in data:
            self.current_config['ignore_list'] = validated['ignore_list']
            self.ignore_list_widget.clear()
            for item in self.current_config['ignore_list']:
                self.ignore_list_widget.addItem(QListWidgetItem(item))
        self._populate_rules_tree()
        self.save_feedback.setText('Rules imported. Review them and click Save settings to apply.')

    def _export_rules_dialog(self):
        file_path, _ = QFileDialog.getSaveFileName(
            self, 'Export TidyCore rules', 'tidycore-rules.json', 'JSON files (*.json)'
        )
        if not file_path:
            return
        try:
            self.export_rules_to_file(file_path)
            self.save_feedback.setText(f'Exported rules to {Path(file_path).name}.')
        except Exception as exc:
            self.save_feedback.setText(f'Could not export rules: {exc}')

    def _import_rules_dialog(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self, 'Import TidyCore rules', '', 'JSON files (*.json)'
        )
        if not file_path:
            return
        try:
            self.import_rules_from_file(file_path)
        except Exception as exc:
            self.save_feedback.setText(f'Could not import rules: {exc}')

    def _save_settings(self):
        """Gathers all data from UI, saves to config, and signals the change."""
        self.current_config['target_folder'] = self.folder_path_edit.text()
        self.current_config['cooldown_period_seconds'] = self.cooldown_spin.value()
        self.current_config['start_paused'] = not self.auto_watch_checkbox.isChecked()
        self.current_config['start_in_tray'] = self.start_in_tray_checkbox.isChecked()
        self.current_config['check_updates_on_launch'] = self.update_check_checkbox.isChecked()
        self.current_config['theme'] = self.theme_combo.currentData() or 'system'

        strategy = 'smart_scan'
        if self.move_to_others_radio.isChecked():
            strategy = 'move_to_others'
        elif self.ignore_folders_radio.isChecked():
            strategy = 'ignore'
        self.current_config['folder_handling_strategy'] = strategy

        try:
            new_rules = self._collect_rules_from_tree()
        except ValueError as exc:
            self.save_feedback.setText(str(exc))
            return

        self.current_config['rules'] = new_rules
        self.current_config['ignore_list'] = [
            self.ignore_list_widget.item(i).text() for i in range(self.ignore_list_widget.count())
        ]

        try:
            if isolated_mode() and self.current_config['target_folder']:
                Path(self.current_config['target_folder']).resolve().relative_to(data_root())
            self.config_manager.save_config(self.current_config)
            startup_error = None
            try:
                if not isolated_mode():
                    if self.startup_checkbox.isChecked():
                        startup_manager.enable()
                    elif startup_manager.has_run_entry():
                        startup_manager.disable()
            except OSError as exc:
                startup_error = str(exc)
            self.save_feedback.setText(
                f'Settings saved, but startup could not be changed: {startup_error}' if startup_error else
                'Settings saved. Startup preferences apply on the next launch. A changed folder stays paused for this session.'
            )
            signals.config_changed.emit()
        except Exception as e:
            self.save_feedback.setText(f'Settings could not be fully applied: {e}')
