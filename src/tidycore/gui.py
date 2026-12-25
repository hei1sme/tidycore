"""Fluent-inspired native workspace backed by the persisted operation journal."""
from datetime import date, datetime
from pathlib import Path
import subprocess
import sys

from PySide6.QtCore import QSize, Qt, QTimer, QUrl, Slot
from PySide6.QtGui import QAction, QDesktopServices, QIcon, QKeySequence
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QComboBox, QDialog, QFrame, QHBoxLayout,
    QHeaderView, QLabel, QLineEdit, QMainWindow, QMenu, QMessageBox,
    QPlainTextEdit, QProgressBar, QPushButton, QStackedWidget, QSystemTrayIcon,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from . import __version__
from .config_manager import load_config
from .settings_page import SettingsPage
from .signals import signals
from .theme import (
    ElidedLabel, NavigationButton, StateDelegate, apply_theme,
    apply_window_titlebar_theme, build_stylesheet, fluent_icon, resolve_theme,
    tokens_for,
)
from .updater import RELEASES_URL, ReleaseChecker, ReleaseDownloader, launch_installer
from .utils import data_root, get_absolute_path, isolated_mode


def label(text, role=None):
    widget = QLabel(text)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    if role:
        widget.setObjectName(role)
    return widget


def surface(name='Surface'):
    widget = QFrame()
    widget.setObjectName(name)
    return widget


class TidyCoreGUI(QMainWindow):
    def __init__(self, engine, app: QApplication):
        super().__init__()
        self.engine, self.app, self.db = engine, app, engine.db
        self._theme_mode = resolve_theme(engine.config.get('theme', 'system'))
        apply_theme(app, self._theme_mode)
        self._stats_date = date.today()
        self.operations, self.displayed_operations = [], []
        self.setWindowTitle(f'TidyCore {__version__}')
        self.setWindowIcon(QIcon(get_absolute_path('assets/tidycore.svg')))
        self.resize(1160, 800)
        self.setMinimumSize(860, 600)
        self.setAcceptDrops(True)
        self.setStyleSheet(build_stylesheet(self._theme_mode))

        root = QWidget()
        root.setObjectName('Workspace')
        self.setCentralWidget(root)
        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        navigation = QWidget()
        navigation.setObjectName('Navigation')
        navigation.setFixedWidth(220)
        nav = QVBoxLayout(navigation)
        nav.setContentsMargins(14, 28, 14, 18)
        nav.setSpacing(6)
        brand = QHBoxLayout()
        mark = label('')
        mark.setPixmap(self.windowIcon().pixmap(36, 36))
        brand.addWidget(mark)
        brand_text = QVBoxLayout()
        brand_text.setSpacing(2)
        brand_text.addWidget(label('TidyCore', 'Brand'))
        brand_text.addWidget(label('File organization, simplified', 'Caption'))
        brand.addLayout(brand_text)
        brand.addStretch()
        nav.addLayout(brand)
        nav.addSpacing(28)
        nav.addWidget(label('WORKSPACE', 'Caption'))
        nav.addSpacing(4)
        self.stacked_widget = QStackedWidget()
        self.dashboard_button = NavigationButton('&Activity')
        self.settings_button = NavigationButton('&Settings')
        self.about_button = NavigationButton('A&bout')
        for index, button in enumerate((self.dashboard_button, self.settings_button, self.about_button)):
            button.setObjectName('NavItem')
            button.setCheckable(True)
            button.setIconSize(QSize(20, 20))
            button.clicked.connect(lambda checked=False, i=index: self.select_page(i))
            nav.addWidget(button)
        nav.addStretch()
        self.nav_status = label('●  Paused', 'Caption')
        self.nav_status.setContentsMargins(14, 0, 0, 0)
        nav.addWidget(self.nav_status)
        nav.addSpacing(8)
        self.exit_button = QPushButton('E&xit TidyCore')
        self.exit_button.setObjectName('NavItem')
        self.exit_button.clicked.connect(self._exit_application)
        nav.addWidget(self.exit_button)
        version = label(f'Version {__version__}', 'Caption')
        version.setContentsMargins(14, 4, 0, 0)
        nav.addWidget(version)
        layout.addWidget(navigation)
        layout.addWidget(self.stacked_widget, 1)

        self.stacked_widget.addWidget(self._activity_page())
        self.settings_page = SettingsPage(database=self.db)
        self.stacked_widget.addWidget(self.settings_page)
        self.update_checker = ReleaseChecker(self)
        self.update_checker.completed.connect(self._show_update_result)
        self.update_downloader = ReleaseDownloader(self)
        self.update_downloader.progress.connect(self._update_download_progress)
        self.update_downloader.completed.connect(self._update_download_finished)
        self.stacked_widget.addWidget(self._about_page())

        self._apply_theme_mode(self._theme_mode)
        self.select_page(0)
        self._create_tray_icon()

        signals.log_message.connect(self.add_log_message, Qt.ConnectionType.QueuedConnection)
        signals.status_changed.connect(self.update_status, Qt.ConnectionType.QueuedConnection)
        signals.activity_changed.connect(self.schedule_refresh, Qt.ConnectionType.QueuedConnection)
        signals.config_changed.connect(self.handle_config_change)
        signals.command_completed.connect(self.command_completed, Qt.ConnectionType.QueuedConnection)
        if hasattr(self.app, 'styleHints') and hasattr(self.app.styleHints(), 'colorSchemeChanged'):
            self.app.styleHints().colorSchemeChanged.connect(self._on_system_color_scheme_changed)

        self.refresh_timer = QTimer(self)
        self.refresh_timer.setSingleShot(True)
        self.refresh_timer.setInterval(150)
        self.refresh_timer.timeout.connect(self.refresh_history)
        self.status_timer = QTimer(self)
        self.status_timer.setInterval(1000)
        self.status_timer.timeout.connect(self.refresh_status)
        self.status_timer.start()

        self.refresh_history()
        self.refresh_status()
        self.statusBar().showMessage('Close to keep watching in the tray. Exit to stop TidyCore.')
        for title, shortcut, callback in (
            ('Undo selected move', 'Ctrl+Z', self.undo_selected),
            ('Pause or resume', 'Ctrl+P', self.toggle_pause_resume),
            ('Search history', 'Ctrl+F', self.focus_search),
        ):
            action = QAction(title, self)
            action.setShortcut(QKeySequence(shortcut))
            action.triggered.connect(callback)
            self.addAction(action)

    def _apply_theme_mode(self, mode: str):
        self._theme_mode = mode
        t = tokens_for(mode)
        apply_theme(self.app, mode)
        self.setStyleSheet(build_stylesheet(mode))
        apply_window_titlebar_theme(self, mode == 'dark')
        if hasattr(self, 'state_delegate'):
            self.state_delegate.set_mode(mode)
        for button in (self.dashboard_button, self.settings_button, self.about_button):
            button.set_accent_color(t['primary'])
        self.exit_button.setIcon(fluent_icon('exit', t['muted']))
        if hasattr(self, 'folder_icon_label'):
            self.folder_icon_label.setPixmap(fluent_icon('folder', t['primary']).pixmap(28, 28))
        if hasattr(self, 'open_folder_button'):
            self.open_folder_button.setIcon(fluent_icon('open', t['primary']))
        if hasattr(self, 'reload_button'):
            self.reload_button.setIcon(fluent_icon('refresh', t['muted']))
        if hasattr(self, 'undo_button'):
            self.undo_button.setIcon(fluent_icon('undo', t['muted']))
        if hasattr(self, 'reveal_button'):
            self.reveal_button.setIcon(fluent_icon('open', t['muted']))
        if hasattr(self, 'copy_path_button'):
            self.copy_path_button.setIcon(fluent_icon('copy', t['muted']))
        if hasattr(self, 'log_toggle'):
            self.log_toggle.setIcon(fluent_icon('chevron', t['muted']))
        if hasattr(self, 'releases_button'):
            self.releases_button.setIcon(fluent_icon('external', t['muted']))
        if hasattr(self, 'install_update_button'):
            self.install_update_button.setIcon(fluent_icon('download', t['primary_ink']))
        if hasattr(self, 'search_action'):
            self.search_action.setIcon(fluent_icon('search', t['muted']))
        self.select_page(self.stacked_widget.currentIndex())

    def select_page(self, index):
        self.stacked_widget.setCurrentIndex(index)
        t = tokens_for(self._theme_mode)
        for i, (button, icon) in enumerate((
            (self.dashboard_button, 'activity'),
            (self.settings_button, 'settings'),
            (self.about_button, 'about'),
        )):
            button.setChecked(i == index)
            button.setIcon(fluent_icon(icon, t['primary'] if i == index else t['muted']))

    def _activity_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(28, 26, 28, 16)
        layout.setSpacing(16)

        heading = QHBoxLayout()
        title = QVBoxLayout()
        title.setSpacing(4)
        title.addWidget(label('Activity', 'Title'))
        title.addWidget(label('A little order. A lot less clutter.', 'Muted'))
        heading.addLayout(title)
        heading.addStretch()
        self.status_label = label('Starting', 'StatusPill')
        self.pause_resume_button = QPushButton('Start watching')
        self.pause_resume_button.setObjectName('Primary')
        self.pause_resume_button.setToolTip('Start or pause organization (Ctrl+P)')
        self.pause_resume_button.clicked.connect(self.toggle_pause_resume)
        heading.addWidget(self.status_label, alignment=Qt.AlignmentFlag.AlignVCenter)
        heading.addSpacing(6)
        heading.addWidget(self.pause_resume_button, alignment=Qt.AlignmentFlag.AlignVCenter)
        layout.addLayout(heading)

        self.update_banner = surface('Banner')
        banner_layout = QHBoxLayout(self.update_banner)
        banner_layout.setContentsMargins(14, 10, 12, 10)
        self.update_banner_label = label('', 'Caption')
        banner_layout.addWidget(self.update_banner_label, 1)
        view_update = QPushButton('View update')
        view_update.setObjectName('Quiet')
        view_update.clicked.connect(lambda: self.select_page(2))
        banner_layout.addWidget(view_update)
        self.update_banner.hide()
        layout.addWidget(self.update_banner)

        watch = surface()
        watch_layout = QHBoxLayout(watch)
        watch_layout.setContentsMargins(18, 14, 14, 14)
        watch_layout.setSpacing(12)
        self.folder_icon_label = label('')
        watch_layout.addWidget(self.folder_icon_label)
        path_layout = QVBoxLayout()
        path_layout.setSpacing(3)
        path_layout.addWidget(label('Watched folder', 'Caption'))
        self.path_label = ElidedLabel('No folder selected')
        self.path_label.setAccessibleName('Watched folder path')
        path_layout.addWidget(self.path_label)
        watch_layout.addLayout(path_layout, 1)
        self.preview_button = QPushButton('Preview')
        self.preview_button.setObjectName('Quiet')
        self.preview_button.setToolTip('Preview which items in the watched folder would move without changing any files')
        self.preview_button.clicked.connect(self.preview_moves)
        watch_layout.addWidget(self.preview_button)
        self.open_folder_button = QPushButton('Open')
        self.open_folder_button.setObjectName('Quiet')
        self.open_folder_button.setToolTip('Open watched folder in File Explorer')
        self.open_folder_button.clicked.connect(self.open_watched_folder)
        watch_layout.addWidget(self.open_folder_button)
        change = QPushButton('Change folder')
        change.setObjectName('Quiet')
        change.clicked.connect(lambda: self.select_page(1))
        watch_layout.addWidget(change)
        layout.addWidget(watch)

        metrics = QHBoxLayout()
        metrics.setContentsMargins(2, 0, 2, 0)
        metrics.setSpacing(36)
        self.today_value, self.total_value, self.category_value = (label('0', 'Metric') for _ in range(3))
        for value, caption in (
            (self.today_value, 'Organized today'),
            (self.total_value, 'Net moves recorded'),
            (self.category_value, 'Categories today'),
        ):
            column = QVBoxLayout()
            column.setSpacing(1)
            column.addWidget(value)
            column.addWidget(label(caption, 'Caption'))
            metrics.addLayout(column)
        metrics.addStretch()
        self.stats_label = label('History is saved on this device', 'Caption')
        metrics.addWidget(self.stats_label, alignment=Qt.AlignmentFlag.AlignBottom)
        self.metrics_container = QWidget()
        self.metrics_container.setLayout(metrics)
        layout.addWidget(self.metrics_container)

        history = surface()
        history_layout = QVBoxLayout(history)
        history_layout.setContentsMargins(16, 16, 16, 12)
        history_layout.setSpacing(10)
        history_heading = QHBoxLayout()
        history_heading.addWidget(label('Organization history', 'Heading'))
        history_heading.addStretch()
        self.history_count = label('Latest 200 operations', 'Caption')
        history_heading.addWidget(self.history_count)
        history_layout.addLayout(history_heading)

        toolbar = QHBoxLayout()
        self.history_search = QLineEdit()
        self.history_search.setPlaceholderText('Search files, categories or paths')
        self.history_search.setAccessibleName('Search organization history')
        self.history_search.setClearButtonEnabled(True)
        self.search_action = self.history_search.addAction(
            fluent_icon('search'), QLineEdit.ActionPosition.LeadingPosition
        )
        self.history_search.textChanged.connect(self.render_history)
        self.history_filter = QComboBox()
        self.history_filter.setAccessibleName('Filter history by state')
        self.history_filter.addItems(['All activity', 'Organized', 'Undone', 'Needs attention'])
        self.history_filter.currentIndexChanged.connect(self.render_history)
        self.reload_button = QPushButton()
        self.reload_button.setToolTip('Refresh history')
        self.reload_button.setAccessibleName('Refresh history')
        self.reload_button.clicked.connect(self.refresh_history)
        toolbar.addWidget(self.history_search, 1)
        toolbar.addWidget(self.history_filter)
        toolbar.addWidget(self.reload_button)
        history_layout.addLayout(toolbar)

        self.empty_label = label('Choose a folder in Settings to get started.', 'Muted')
        self.empty_label.setWordWrap(True)
        self.empty_label.setContentsMargins(12, 16, 12, 16)
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        history_layout.addWidget(self.empty_label, 1)

        self.history_table = QTableWidget(0, 4)
        self.history_table.setAccessibleName('Persisted organization history')
        self.history_table.setHorizontalHeaderLabels(['Name', 'Category', 'When', 'State'])
        self.history_table.horizontalHeader().setDefaultAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        )
        self.history_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.history_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.history_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.history_table.setShowGrid(False)
        self.history_table.setMinimumHeight(128)
        self.history_table.setIconSize(QSize(20, 20))
        self.state_delegate = StateDelegate(self.history_table, mode=self._theme_mode)
        self.history_table.setItemDelegateForColumn(3, self.state_delegate)
        self.history_table.verticalHeader().hide()
        self.history_table.verticalHeader().setDefaultSectionSize(44)
        self.history_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for col, width in ((1, 150), (2, 135), (3, 115)):
            self.history_table.horizontalHeader().setSectionResizeMode(col, QHeaderView.ResizeMode.Interactive)
            self.history_table.setColumnWidth(col, width)
        self.history_table.itemSelectionChanged.connect(self.show_selection)
        history_layout.addWidget(self.history_table, 1)

        self.detail_surface = surface('DetailSurface')
        detail = QHBoxLayout(self.detail_surface)
        detail.setContentsMargins(12, 10, 12, 10)
        detail.setSpacing(8)
        detail_paths = QVBoxLayout()
        detail_paths.setSpacing(3)
        self.details_label = ElidedLabel('')
        self.details_label.setObjectName('Caption')
        self.destination_label = ElidedLabel('')
        self.destination_label.setObjectName('Caption')
        detail_paths.addWidget(self.details_label)
        detail_paths.addWidget(self.destination_label)
        detail.addLayout(detail_paths, 1)
        self.reveal_button = QPushButton('Reveal')
        self.reveal_button.setToolTip('Reveal item in File Explorer')
        self.reveal_button.clicked.connect(self.reveal_selected)
        detail.addWidget(self.reveal_button, alignment=Qt.AlignmentFlag.AlignVCenter)
        self.copy_path_button = QPushButton('Copy path')
        self.copy_path_button.setToolTip('Copy destination path to clipboard')
        self.copy_path_button.clicked.connect(self.copy_selected_path)
        detail.addWidget(self.copy_path_button, alignment=Qt.AlignmentFlag.AlignVCenter)
        self.undo_button = QPushButton('&Undo move')
        self.undo_button.setToolTip('Restore unchanged contents without overwriting (Ctrl+Z)')
        self.undo_button.clicked.connect(self.undo_selected)
        detail.addWidget(self.undo_button, alignment=Qt.AlignmentFlag.AlignVCenter)
        history_layout.addWidget(self.detail_surface)
        layout.addWidget(history, 1)

        log_header = QHBoxLayout()
        self.log_toggle = QPushButton('Activity log')
        self.log_toggle.setObjectName('LogToggle')
        self.log_toggle.setCheckable(True)
        self.log_toggle.toggled.connect(self.toggle_log)
        log_header.addWidget(self.log_toggle)
        self.last_message = ElidedLabel('No events in this session')
        self.last_message.setObjectName('Caption')
        log_header.addWidget(self.last_message, 1)
        layout.addLayout(log_header)
        self.activity_feed = QPlainTextEdit()
        self.activity_feed.setAccessibleName('Session activity log')
        self.activity_feed.setReadOnly(True)
        self.activity_feed.setMaximumBlockCount(500)
        self.activity_feed.setMaximumHeight(130)
        self.activity_feed.setPlaceholderText('Moves, settings and errors appear here.')
        self.activity_feed.hide()
        layout.addWidget(self.activity_feed)
        return page

    def _about_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(28, 26, 28, 24)
        layout.setSpacing(20)
        layout.addWidget(label('About', 'Title'))
        brand = QHBoxLayout()
        mark = label('')
        mark.setPixmap(self.windowIcon().pixmap(64, 64))
        brand.addWidget(mark)
        text = QVBoxLayout()
        text.addWidget(label('TidyCore', 'Title'))
        text.addWidget(label(f'Version {__version__} · Windows desktop', 'Muted'))
        brand.addLayout(text)
        brand.addStretch()
        layout.addLayout(brand)
        description = label(
            'A place for every file.\n\n'
            'TidyCore keeps the folders you choose organized with clear rules,\n'
            'persistent history and moves you can safely undo.',
            'Muted',
        )
        description.setWordWrap(True)
        layout.addWidget(description)
        info = surface()
        info_layout = QVBoxLayout(info)
        info_layout.setContentsMargins(20, 16, 20, 16)
        info_layout.setSpacing(14)
        for title, body in [
            ('Made by', 'Le Nguyen Gia Hung (hei)'),
            ('Your data stays on this device', str(data_root())),
        ]:
            info_layout.addWidget(label(title, 'Caption'))
            row = label(body)
            row.setWordWrap(True)
            row.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            info_layout.addWidget(row)
        layout.addWidget(info)
        self.release_status = label(
            'Update checks are disabled in test mode.' if isolated_mode()
            else 'Installer updates verify SHA-256 checksums before running.',
            'Muted',
        )
        self.release_status.setWordWrap(True)
        layout.addWidget(self.release_status)
        self.update_progress = QProgressBar()
        self.update_progress.setRange(0, 100)
        self.update_progress.hide()
        layout.addWidget(self.update_progress)
        buttons = QHBoxLayout()
        self.check_updates_button = QPushButton('Check for updates')
        self.check_updates_button.setEnabled(not isolated_mode())
        self.check_updates_button.clicked.connect(self._check_for_updates)
        buttons.addWidget(self.check_updates_button)
        self.install_update_button = QPushButton('Download & install')
        self.install_update_button.setObjectName('Primary')
        self.install_update_button.clicked.connect(self._download_and_install_update)
        self.install_update_button.hide()
        buttons.addWidget(self.install_update_button)
        self.releases_button = QPushButton('View releases on GitHub')
        self.releases_button.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(RELEASES_URL)))
        buttons.addWidget(self.releases_button)
        buttons.addStretch()
        layout.addLayout(buttons)
        layout.addStretch()
        return page

    def dragEnterEvent(self, event):
        urls = event.mimeData().urls() if event.mimeData().hasUrls() else []
        if len(urls) == 1 and urls[0].isLocalFile() and Path(urls[0].toLocalFile()).is_dir():
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event):
        urls = event.mimeData().urls() if event.mimeData().hasUrls() else []
        if len(urls) == 1 and urls[0].isLocalFile():
            folder = Path(urls[0].toLocalFile())
            if folder.is_dir():
                self.select_page(1)
                self.settings_page.folder_path_edit.setText(str(folder))
                self.settings_page.save_feedback.setText(
                    'Folder selected from drag-and-drop. Review settings and save to apply.'
                )
                event.acceptProposedAction()
                return
        event.ignore()

    def open_watched_folder(self):
        if self.engine.target_folder and self.engine.target_folder.is_dir():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.engine.target_folder)))

    def preview_moves(self):
        planned = self.engine.preview_pending_moves()
        dialog = QDialog(self)
        dialog.setWindowTitle('Preview moves — no files will be changed')
        dialog.resize(680, 420)
        dialog.setStyleSheet(build_stylesheet(self._theme_mode))
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(20, 18, 20, 16)
        layout.setSpacing(12)
        summary = (
            f'{len(planned)} item(s) would move based on your current rules (read-only preview).'
            if planned else 'No items currently waiting to move.'
        )
        layout.addWidget(label(summary, 'Muted'))
        table = QTableWidget(len(planned), 3)
        table.setHorizontalHeaderLabels(['Item', 'Category', 'Planned destination'])
        table.horizontalHeader().setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.setShowGrid(False)
        table.verticalHeader().hide()
        table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
        table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Interactive)
        table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        table.setColumnWidth(0, 200)
        table.setColumnWidth(1, 160)
        for row_idx, entry in enumerate(planned):
            for col_idx, value in enumerate((entry['filename'], entry['category'], entry['destination_relative'])):
                item = QTableWidgetItem(value)
                item.setToolTip(entry['source_path'] if col_idx == 0 else value)
                table.setItem(row_idx, col_idx, item)
        layout.addWidget(table, 1)
        buttons = QHBoxLayout()
        buttons.addStretch()
        close_btn = QPushButton('Close')
        close_btn.setObjectName('Primary')
        close_btn.clicked.connect(dialog.accept)
        buttons.addWidget(close_btn)
        layout.addLayout(buttons)
        dialog.exec()

    def _on_system_color_scheme_changed(self, scheme=None):
        if self.engine.config.get('theme', 'system') != 'system':
            return
        if scheme == Qt.ColorScheme.Dark:
            target = 'dark'
        elif scheme == Qt.ColorScheme.Light:
            target = 'light'
        else:
            target = resolve_theme('system')
        if target != self._theme_mode:
            self._apply_theme_mode(target)
            self.refresh_history()
            self.refresh_status()

    def reveal_selected(self):
        row = self.selected_operation()
        if not row:
            return
        destination = Path(row['destination_path'])
        source = Path(row['source_path'])
        target = destination if destination.exists() else source
        if sys.platform == 'win32' and target.exists():
            subprocess.Popen(['explorer', '/select,', str(target)])
        elif target.parent.exists():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(target.parent)))

    def copy_selected_path(self):
        row = self.selected_operation()
        if not row:
            return
        path = row['destination_path'] if Path(row['destination_path']).exists() else row['source_path']
        QApplication.clipboard().setText(path)
        self.statusBar().showMessage('Path copied to clipboard.', 4000)

    def _check_for_updates(self):
        if self.update_checker.check():
            self.check_updates_button.setEnabled(False)
            self.install_update_button.hide()
            self.release_status.setText('Checking GitHub for updates...')

    def _show_update_result(self, version, error):
        self.check_updates_button.setEnabled(not isolated_mode())
        if version:
            release = self.update_checker.latest_release
            can_install = bool(
                release
                and release.get('installer_url')
                and release.get('checksums_url')
                and getattr(sys, 'frozen', False)
                and not isolated_mode()
            )
            self.install_update_button.setVisible(can_install)
            message = (
                f'TidyCore {version} is available. Download & install or view releases on GitHub.'
                if can_install else
                f'TidyCore {version} is available. View releases on GitHub to download it.'
            )
            self.update_banner_label.setText(f'TidyCore {version} is available.')
            self.update_banner.show()
            self.statusBar().showMessage(message, 15_000)
            if not self.isVisible() and self.tray_icon.isVisible():
                self.tray_icon.showMessage('TidyCore update available', message)
        else:
            self.install_update_button.hide()
            self.update_banner.hide()
            message = error or 'TidyCore is up to date.'
        self.release_status.setText(message)

    def _download_and_install_update(self):
        release = self.update_checker.latest_release
        if not release:
            return
        if self.update_downloader.start(release):
            self.check_updates_button.setEnabled(False)
            self.install_update_button.setEnabled(False)
            self.update_progress.setValue(0)
            self.update_progress.setRange(0, 0)
            self.update_progress.show()
            self.release_status.setText(f"Downloading TidyCore {release['version']}...")

    def _update_download_progress(self, received: int, total: int):
        if total > 0:
            self.update_progress.setRange(0, 100)
            self.update_progress.setValue(int(received * 100 / total))
        else:
            self.update_progress.setRange(0, 0)

    def _update_download_finished(self, installer_path: str, error: str):
        self.update_progress.hide()
        self.check_updates_button.setEnabled(not isolated_mode())
        self.install_update_button.setEnabled(True)
        if error or not installer_path:
            self.release_status.setText(error or 'Update download failed.')
            return
        self.release_status.setText('Installer verified. Launching setup...')
        try:
            launch_installer(installer_path)
            self._exit_application()
        except Exception as exc:
            QMessageBox.warning(self, 'Could not launch installer', str(exc))
            self.release_status.setText(f'Could not launch installer: {exc}')

    def focus_search(self):
        self.select_page(0)
        self.history_search.setFocus()
        self.history_search.selectAll()

    def toggle_log(self, expanded):
        self.activity_feed.setVisible(expanded)
        self.log_toggle.setText('Hide activity log' if expanded else 'Activity log')

    @Slot()
    def schedule_refresh(self):
        if not self.refresh_timer.isActive():
            self.refresh_timer.start()

    @Slot()
    def refresh_history(self):
        self._stats_date = date.today()
        try:
            self.operations, today, total, categories = self.db.dashboard_snapshot(200)
            self.today_value.setText(str(today))
            self.total_value.setText(str(total))
            self.category_value.setText(str(len(categories)))
            self.stats_label.setText('History saved on this device')
            tooltip = (
                'Completed journal operations minus undo; not a live disk inventory.\nToday: '
                + (', '.join(f'{key}: {value}' for key, value in categories.items()) or 'no moves')
            )
            for widget in (self.today_value, self.total_value, self.category_value, self.stats_label):
                widget.setToolTip(tooltip)
            self.render_history()
        except Exception as exc:
            self.stats_label.setText('History unavailable')
            self.add_log_message(f'[ERROR] Could not read history: {exc}')

    def render_history(self, *_):
        if not hasattr(self, 'history_table'):
            return
        t = tokens_for(self._theme_mode)
        selected = self.selected_operation()
        selected_id = selected['id'] if selected else None
        query = self.history_search.text().strip().casefold()
        state = self.history_filter.currentIndex()
        self.displayed_operations = [
            row for row in self.operations
            if (not query or query in ' '.join(
                str(row.get(key) or '')
                for key in ('filename', 'category', 'subcategory', 'source_path', 'destination_path')
            ).casefold())
            and (state == 0
                 or state == 1 and row['status'] == 'completed'
                 or state == 2 and row['status'] == 'undone'
                 or state == 3 and row['status'] in {'review', 'failed', 'pending', 'undo_pending'})
        ]
        self.history_table.blockSignals(True)
        self.history_table.clearSelection()
        self.history_table.setCurrentCell(-1, -1)
        self.history_table.setRowCount(len(self.displayed_operations))
        for index, row in enumerate(self.displayed_operations):
            when = row['timestamp'].replace('T', ' ')[:16]
            if row['operation_date'] == date.today().isoformat():
                when = 'Today, ' + row['timestamp'].replace('T', ' ')[11:16]
            values = (
                row['filename'],
                row['category'] + (f" / {row['subcategory']}" if row['subcategory'] else ''),
                when,
                row['status'].replace('_', ' ').capitalize(),
            )
            for col, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setToolTip(row['error'] or (row['timestamp'] if col == 2 else value))
                if col == 0:
                    image = Path(row['filename']).suffix.lower() in {'.png', '.jpg', '.jpeg', '.webp', '.gif'}
                    item.setIcon(fluent_icon('image' if image else 'document', t['image_icon'] if image else t['doc_icon']))
                self.history_table.setItem(index, col, item)
            if row['id'] == selected_id:
                self.history_table.selectRow(index)
        self.history_table.blockSignals(False)
        count = len(self.displayed_operations)
        self.history_count.setText(
            f'{count} of {len(self.operations)} records' if query or state else f'{len(self.operations)} recent records'
        )
        self.empty_label.setVisible(not count)
        self.history_table.setVisible(bool(count))
        if not count:
            self.empty_label.setText(
                'No matching activity. Try another search or filter.' if self.operations else
                'Nothing organized yet. Choose a folder, review your rules, and start watching.'
            )
        self.show_selection()

    def selected_operation(self):
        index = self.history_table.currentRow()
        return self.displayed_operations[index] if 0 <= index < len(self.displayed_operations) else None

    def show_selection(self):
        row = self.selected_operation()
        self.undo_button.setEnabled(bool(row and row['status'] == 'completed' and row['fingerprint']))
        self.detail_surface.setVisible(bool(row))
        if row:
            self.details_label.setText(f"From  {row['source_path']}")
            self.destination_label.setText(f"To      {row['destination_path']}")
            self.detail_surface.setToolTip(row['error'] or 'Full paths are available by hovering each line.')

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, 'metrics_container'):
            self.metrics_container.setVisible(self.height() >= 730)
        if hasattr(self, 'activity_feed'):
            self.activity_feed.setMaximumHeight(90 if self.height() < 730 else 130)

    def undo_selected(self):
        row = self.selected_operation()
        if row and self.undo_button.isEnabled():
            self.undo_button.setEnabled(False)
            self.engine.request_undo(row['id'])

    @Slot(bool, str)
    def command_completed(self, ok, message):
        self.statusBar().showMessage(message, 12000)
        self.refresh_history()
        if hasattr(self, 'settings_page'):
            self.settings_page.refresh_restored_exclusions()

    @Slot(str)
    def add_log_message(self, message):
        self.activity_feed.appendPlainText(f'{datetime.now():%H:%M:%S}  {message}')
        self.last_message.setText(message)
        if '[ERROR]' in message:
            self.log_toggle.setChecked(True)

    @Slot(bool)
    def update_status(self, running):
        self.refresh_status()

    def refresh_status(self):
        if self._stats_date != date.today():
            self.schedule_refresh()
        if (hasattr(self, 'tray_icon') and not self.tray_icon.isVisible()
                and not getattr(self, '_force_exit', False)
                and QSystemTrayIcon.isSystemTrayAvailable()):
            self.tray_icon.show()
        health = self.engine.get_health_status()
        running = health['is_running']
        text = (
            'Restart required' if health['error'] else
            'Not configured' if not self.engine.target_folder else
            'Starting' if running and not health['observer_alive'] else
            'Watching' if running else 'Paused'
        )
        t = tokens_for(self._theme_mode)
        self.status_label.setText('●  ' + text)
        self.status_label.setProperty('tone', 'error' if health['error'] else 'active' if running else 'neutral')
        self.status_label.style().unpolish(self.status_label)
        self.status_label.style().polish(self.status_label)
        self.nav_status.setText('●  ' + text)
        self.path_label.setText(str(self.engine.target_folder) if self.engine.target_folder else 'Choose a folder to get started')
        has_valid_folder = bool(self.engine.target_folder and self.engine.target_folder.is_dir())
        self.open_folder_button.setEnabled(has_valid_folder)
        if hasattr(self, 'preview_button'):
            self.preview_button.setEnabled(has_valid_folder)
        self.pause_resume_button.setText('Pause watching' if running else 'Start watching')
        self.pause_resume_button.setIcon(fluent_icon(
            'pause' if running else 'play',
            t['primary_ink'] if self.engine.target_folder and not health['error'] else t['disabled_ink'],
        ))
        self.pause_resume_button.setEnabled(bool(self.engine.target_folder) and not health['error'])
        if hasattr(self, 'tray_pause_action'):
            self.tray_pause_action.setText('Pause watching' if running else 'Start watching')
            self.tray_pause_action.setEnabled(self.pause_resume_button.isEnabled())
            if hasattr(self, 'tray_open_folder_action'):
                self.tray_open_folder_action.setEnabled(has_valid_folder)
            self.tray_icon.setToolTip(f'TidyCore — {text}')

    def toggle_pause_resume(self):
        self.engine.pause() if self.engine.is_running else self.engine.resume()
        self.refresh_status()

    @Slot()
    def handle_config_change(self):
        try:
            config = load_config()
            self.engine.reload_config(config)
            new_mode = resolve_theme(config.get('theme', 'system'))
            if new_mode != self._theme_mode:
                self._apply_theme_mode(new_mode)
                self.refresh_history()
                self.refresh_status()
        except Exception as exc:
            self.add_log_message(f'[ERROR] Settings could not be applied: {exc}')

    def _create_tray_icon(self):
        self.tray_icon = QSystemTrayIcon(self.windowIcon(), self)
        self.tray_menu = QMenu(self)
        show = self.tray_menu.addAction('Show TidyCore')
        show.triggered.connect(self.show_window)
        self.tray_open_folder_action = self.tray_menu.addAction('Open watched folder')
        self.tray_open_folder_action.triggered.connect(self.open_watched_folder)
        self.tray_pause_action = self.tray_menu.addAction('Start watching')
        self.tray_pause_action.triggered.connect(self.toggle_pause_resume)
        self.tray_menu.addSeparator()
        self.tray_menu.addAction('Exit TidyCore').triggered.connect(self._exit_application)
        self.tray_icon.setContextMenu(self.tray_menu)
        self.tray_icon.activated.connect(self._tray_activated)
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray_icon.show()

    def _tray_activated(self, reason):
        if reason in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick):
            self.show_window()

    def show_window(self):
        self.showNormal()
        self.activateWindow()
        self.raise_()

    def apply_launch_preferences(self, config, *, needs_attention=False):
        quiet = (config['start_in_tray'] and config['target_folder']
                 and not needs_attention and self.tray_icon.isVisible()
                 and QSystemTrayIcon.isSystemTrayAvailable())
        if quiet:
            self.hide()
        else:
            self.show()
        if config.get('check_updates_on_launch', False):
            self._check_for_updates()

    def closeEvent(self, event):
        if self.tray_icon.isVisible() and not getattr(self, '_force_exit', False):
            event.ignore()
            self.hide()
        else:
            event.accept()
            self._exit_application()

    def _exit_application(self):
        self._force_exit = True
        self.engine.stop()
        self.tray_icon.hide()
        self.app.quit()
