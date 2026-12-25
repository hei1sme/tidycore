"""Fluent-inspired Qt primitives using the installed Windows icon font."""
import ctypes
import sys

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QIcon, QPainter, QPalette, QPixmap
from PySide6.QtWidgets import QLabel, QPushButton, QSizePolicy, QStyle, QStyledItemDelegate, QStyleOptionViewItem

GLYPHS = {
    'activity': '\ue9d9',
    'settings': '\ue713',
    'about': '\ue946',
    'exit': '\ue8bb',
    'folder': '\ue8b7',
    'play': '\ue768',
    'pause': '\ue769',
    'search': '\ue721',
    'undo': '\ue7a7',
    'refresh': '\ue72c',
    'document': '\ue8a5',
    'image': '\ueb9f',
    'chevron': '\ue70d',
    'check': '\ue73e',
    'history': '\ue81c',
    'external': '\ue8a7',
    'open': '\ue8da',
    'copy': '\ue8c8',
    'download': '\ue896',
    'warning': '\ue7ba',
}

LIGHT_TOKENS = {
    'primary': '#005FB8',
    'primary_hover': '#0055A6',
    'primary_border_bottom': '#004A91',
    'primary_ink': '#FFFFFF',
    'canvas': '#F9F9F9',
    'navigation': '#F3F3F3',
    'surface': '#FFFFFF',
    'detail': '#FAFAFA',
    'border': '#E5E5E5',
    'detail_border': '#EAEAEA',
    'control_border': '#D1D1D1',
    'control_border_bottom': '#B8B8B8',
    'input_border_bottom': '#8A8A8A',
    'row_divider': '#F3F3F3',
    'gridline': '#F1F1F1',
    'hover': '#F6F6F6',
    'pressed': '#F0F0F0',
    'nav_hover': '#EAEAEA',
    'nav_checked': '#E5E5E5',
    'quiet_hover': '#EAEFF4',
    'disabled_bg': '#F0F0F0',
    'disabled_ink': '#8A8A8A',
    'ink': '#1B1B1B',
    'muted': '#616161',
    'selection': '#E5F1FB',
    'input_selection': '#CFE6FA',
    'scrollbar_handle': '#C4C4C4',
    'scrollbar_hover': '#999999',
    'pill_neutral_bg': '#EDEDED',
    'pill_neutral_fg': '#616161',
    'banner_bg': '#E5F1FB',
    'banner_border': '#B6D6F2',
    'banner_fg': '#004578',
    'warn_bg': '#FFF4CE',
    'warn_border': '#E8D28A',
    'warn_fg': '#775B00',
    'badges': {
        'Completed': ('#E8F3EC', '#0F6B3B'),
        'Undone': ('#F1F1F1', '#616161'),
        'Pending': ('#E5F1FB', '#005FB8'),
        'Undo pending': ('#E5F1FB', '#005FB8'),
        'Failed': ('#FDE7E9', '#A4262C'),
        'Review': ('#FFF4CE', '#775B00'),
    },
    'active_pill_bg': '#E8F3EC',
    'active_pill_fg': '#0F6B3B',
    'error_pill_bg': '#FDE7E9',
    'error_pill_fg': '#A4262C',
    'doc_icon': '#005FB8',
    'image_icon': '#0F6B3B',
}

DARK_TOKENS = {
    'primary': '#4CC2FF',
    'primary_hover': '#47B1E8',
    'primary_border_bottom': '#2E8FC2',
    'primary_ink': '#0B1620',
    'canvas': '#202020',
    'navigation': '#1C1C1C',
    'surface': '#2B2B2B',
    'detail': '#252525',
    'border': '#3A3A3A',
    'detail_border': '#363636',
    'control_border': '#484848',
    'control_border_bottom': '#565656',
    'input_border_bottom': '#767676',
    'row_divider': '#333333',
    'gridline': '#333333',
    'hover': '#353535',
    'pressed': '#2F2F2F',
    'nav_hover': '#2C2C2C',
    'nav_checked': '#343434',
    'quiet_hover': '#2E3B47',
    'disabled_bg': '#2A2A2A',
    'disabled_ink': '#7A7A7A',
    'ink': '#F3F3F3',
    'muted': '#B8B8B8',
    'selection': '#1F3B57',
    'input_selection': '#264F78',
    'scrollbar_handle': '#5A5A5A',
    'scrollbar_hover': '#787878',
    'pill_neutral_bg': '#383838',
    'pill_neutral_fg': '#C8C8C8',
    'banner_bg': '#1F3347',
    'banner_border': '#2D4F70',
    'banner_fg': '#CCE8FF',
    'warn_bg': '#3B3014',
    'warn_border': '#66521B',
    'warn_fg': '#FCE100',
    'badges': {
        'Completed': ('#1F3A26', '#6CCB5F'),
        'Undone': ('#383838', '#C8C8C8'),
        'Pending': ('#1F3347', '#60CDFF'),
        'Undo pending': ('#1F3347', '#60CDFF'),
        'Failed': ('#442726', '#FF99A4'),
        'Review': ('#3B3014', '#FCE100'),
    },
    'active_pill_bg': '#1F3A26',
    'active_pill_fg': '#6CCB5F',
    'error_pill_bg': '#442726',
    'error_pill_fg': '#FF99A4',
    'doc_icon': '#60CDFF',
    'image_icon': '#6CCB5F',
}

_icons = {}


def tokens_for(mode: str = 'light') -> dict:
    return DARK_TOKENS if mode == 'dark' else LIGHT_TOKENS


def detect_windows_dark_mode() -> bool:
    if sys.platform != 'win32':
        return False
    try:
        import winreg
        key_path = r'Software\Microsoft\Windows\CurrentVersion\Themes\Personalize'
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_READ) as key:
            value, _ = winreg.QueryValueEx(key, 'AppsUseLightTheme')
            return value == 0
    except OSError:
        return False


def resolve_theme(preference: str) -> str:
    if preference == 'dark':
        return 'dark'
    if preference == 'light':
        return 'light'
    return 'dark' if detect_windows_dark_mode() else 'light'


def apply_window_titlebar_theme(window, dark: bool) -> None:
    if sys.platform != 'win32':
        return
    try:
        hwnd = int(window.winId())
        value = ctypes.c_int(1 if dark else 0)
        dwmapi = ctypes.windll.dwmapi
        for attribute in (20, 19):  # DWMWA_USE_IMMERSIVE_DARK_MODE (Win11 / Win10 1809+)
            result = dwmapi.DwmSetWindowAttribute(
                ctypes.c_void_p(hwnd),
                ctypes.c_uint(attribute),
                ctypes.byref(value),
                ctypes.sizeof(value),
            )
            if result == 0:
                break
    except Exception:
        pass


def fluent_icon(name, color='#616161'):
    key = (name, color)
    if key not in _icons:
        pixmap = QPixmap(48, 48)
        pixmap.setDevicePixelRatio(2)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        family = 'Segoe Fluent Icons' if 'Segoe Fluent Icons' in QFontDatabase.families() else 'Segoe MDL2 Assets'
        font = QFont(family)
        font.setPixelSize(20)
        painter.setFont(font)
        painter.setPen(QColor(color))
        painter.drawText(QRectF(0, 0, 24, 24), Qt.AlignmentFlag.AlignCenter, GLYPHS[name])
        painter.end()
        _icons[key] = QIcon(pixmap)
    return _icons[key]


class NavigationButton(QPushButton):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self._accent_color = '#005FB8'

    def set_accent_color(self, color: str):
        self._accent_color = color
        self.update()

    def paintEvent(self, event):
        super().paintEvent(event)
        if self.isChecked():
            painter = QPainter(self)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(self._accent_color))
            painter.drawRoundedRect(QRectF(0, (self.height() - 18) / 2, 3, 18), 1.5, 1.5)


class ElidedLabel(QLabel):
    def __init__(self, text='', parent=None):
        super().__init__(parent)
        self.full_text = text
        self.setMinimumWidth(0)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setText(text)

    def setText(self, text):
        self.full_text = text
        self.setToolTip(text)
        super().setText(self.fontMetrics().elidedText(text, Qt.TextElideMode.ElideMiddle, max(self.width(), 40)))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.setText(self.full_text)


class StateDelegate(QStyledItemDelegate):
    def __init__(self, parent=None, mode: str = 'light'):
        super().__init__(parent)
        self._mode = mode

    def set_mode(self, mode: str):
        self._mode = mode

    def paint(self, painter, option, index):
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        text = opt.text
        opt.text = ''
        style = opt.widget.style()
        style.drawControl(QStyle.ControlElement.CE_ItemViewItem, opt, painter, opt.widget)
        t = tokens_for(self._mode)
        background, foreground = t['badges'].get(text, (t['pill_neutral_bg'], t['pill_neutral_fg']))
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        font = QFont(opt.font)
        font.setPixelSize(12)
        painter.setFont(font)
        width = min(option.rect.width() - 12, painter.fontMetrics().horizontalAdvance(text) + 22)
        rect = QRectF(option.rect.x() + 6, option.rect.center().y() - 12, width, 24)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(background))
        painter.drawRoundedRect(rect, 12, 12)
        painter.setPen(QColor(foreground))
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, text)
        painter.restore()


def apply_theme(app, mode: str = 'light'):
    t = tokens_for(mode)
    palette = QPalette()
    for role, color in {
        'Window': t['canvas'],
        'WindowText': t['ink'],
        'Base': t['surface'],
        'AlternateBase': t['surface'],
        'Text': t['ink'],
        'Button': t['surface'],
        'ButtonText': t['ink'],
        'ToolTipBase': t['surface'],
        'ToolTipText': t['ink'],
        'Highlight': t['primary'],
        'HighlightedText': t['primary_ink'],
        'Link': t['primary'],
        'Light': t['surface'],
        'Midlight': t['navigation'],
        'Dark': t['disabled_ink'],
        'Mid': t['border'],
        'Shadow': t['muted'],
        'BrightText': t['error_pill_fg'],
    }.items():
        palette.setColor(getattr(QPalette.ColorRole, role), QColor(color))
    for role in (QPalette.ColorRole.Text, QPalette.ColorRole.WindowText, QPalette.ColorRole.ButtonText):
        palette.setColor(QPalette.ColorGroup.Disabled, role, QColor(t['disabled_ink']))
    app.setPalette(palette)


def build_stylesheet(mode: str = 'light') -> str:
    t = tokens_for(mode)
    return f'''
QWidget {{ font-family: "Segoe UI"; font-size: 14px; color: {t['ink']}; }}
QMainWindow, #Workspace {{ background: {t['canvas']}; }}
#Navigation {{ background: {t['navigation']}; border-right: 1px solid {t['border']}; }}
QLabel#Title {{ font-family: "Segoe UI Variable", "Segoe UI"; font-size: 28px; font-weight: 600; }}
QLabel#Heading {{ font-size: 18px; font-weight: 600; }}
QLabel#SectionTitle {{ font-size: 15px; font-weight: 600; }}
QLabel#Brand {{ font-size: 18px; font-weight: 600; }}
QLabel#Muted {{ color: {t['muted']}; }}
QLabel#Caption {{ color: {t['muted']}; font-size: 12px; }}
QLabel#Metric {{ font-size: 28px; font-weight: 600; }}
QLabel#StatusPill {{ background: {t['pill_neutral_bg']}; color: {t['pill_neutral_fg']}; border-radius: 12px; padding: 5px 12px; font-size: 12px; }}
QLabel#StatusPill[tone="active"] {{ background: {t['active_pill_bg']}; color: {t['active_pill_fg']}; }}
QLabel#StatusPill[tone="error"] {{ background: {t['error_pill_bg']}; color: {t['error_pill_fg']}; }}
QFrame#Surface, QFrame#Card {{ background: {t['surface']}; border: 1px solid {t['border']}; border-radius: 8px; }}
QFrame#DetailSurface {{ background: {t['detail']}; border: 1px solid {t['detail_border']}; border-radius: 6px; }}
QFrame#Banner {{ background: {t['banner_bg']}; border: 1px solid {t['banner_border']}; border-radius: 6px; }}
QFrame#Banner QLabel {{ color: {t['banner_fg']}; }}
QFrame#WarningBanner {{ background: {t['warn_bg']}; border: 1px solid {t['warn_border']}; border-radius: 6px; }}
QFrame#WarningBanner QLabel {{ color: {t['warn_fg']}; }}
QFrame#Rule {{ background: {t['border']}; max-height: 1px; border: none; }}
QPushButton {{ background: {t['surface']}; border: 1px solid {t['control_border']}; border-bottom-color: {t['control_border_bottom']}; border-radius: 4px; padding: 7px 14px; min-height: 20px; }}
QPushButton:hover {{ background: {t['hover']}; }}
QPushButton:pressed {{ background: {t['pressed']}; color: {t['muted']}; border-bottom-color: {t['control_border']}; }}
QPushButton:focus, QLineEdit:focus, QTreeWidget:focus, QTableWidget:focus, QSpinBox:focus, QComboBox:focus {{ border: 2px solid {t['primary']}; }}
QPushButton#Primary {{ background: {t['primary']}; color: {t['primary_ink']}; border-color: {t['primary']}; border-bottom-color: {t['primary_border_bottom']}; font-weight: 600; }}
QPushButton#Primary:hover {{ background: {t['primary_hover']}; }}
QPushButton:disabled, QPushButton#Primary:disabled {{ color: {t['disabled_ink']}; background: {t['disabled_bg']}; border-color: {t['border']}; }}
QPushButton#NavItem {{ background: transparent; border: none; text-align: left; padding: 10px 14px; border-radius: 6px; }}
QPushButton#NavItem:hover {{ background: {t['nav_hover']}; }}
QPushButton#NavItem:checked {{ background: {t['nav_checked']}; font-weight: 600; }}
QPushButton#NavItem:focus {{ border: 2px solid {t['primary']}; }}
QPushButton#Quiet {{ background: transparent; border-color: transparent; color: {t['primary']}; }}
QPushButton#Quiet:hover {{ background: {t['quiet_hover']}; }}
QPushButton#Quiet:disabled {{ color: {t['disabled_ink']}; background: transparent; border-color: transparent; }}
QPushButton#LogToggle {{ background: transparent; border: none; text-align: left; color: {t['muted']}; padding: 6px 0; }}
QLineEdit, QSpinBox, QComboBox {{ background: {t['surface']}; border: 1px solid {t['control_border']}; border-bottom-color: {t['input_border_bottom']}; border-radius: 4px; padding: 7px 10px; selection-background-color: {t['input_selection']}; selection-color: {t['ink']}; }}
QComboBox::drop-down {{ border: none; padding-right: 6px; }}
QComboBox QAbstractItemView {{ background: {t['surface']}; color: {t['ink']}; border: 1px solid {t['control_border']}; selection-background-color: {t['selection']}; selection-color: {t['ink']}; }}
QSpinBox {{ min-width: 80px; }}
QTreeWidget, QListWidget {{ background: {t['surface']}; alternate-background-color: {t['detail']}; border: 1px solid {t['border']}; border-radius: 6px; padding: 4px; selection-background-color: {t['selection']}; selection-color: {t['ink']}; }}
QTableWidget {{ background: {t['surface']}; border: none; gridline-color: {t['gridline']}; selection-background-color: {t['selection']}; selection-color: {t['ink']}; outline: none; }}
QTableWidget::item {{ padding: 6px 10px; border-bottom: 1px solid {t['row_divider']}; }}
QTableWidget::item:hover {{ background: {t['hover']}; }}
QTableWidget::item:selected {{ background: {t['selection']}; color: {t['ink']}; }}
QHeaderView::section {{ background: {t['surface']}; color: {t['muted']}; padding: 10px; border: none; border-bottom: 1px solid {t['border']}; font-size: 12px; text-align: left; }}
QPlainTextEdit {{ background: {t['surface']}; border: 1px solid {t['border']}; border-radius: 6px; padding: 8px; font-size: 12px; }}
QGroupBox {{ background: {t['surface']}; border: 1px solid {t['border']}; border-radius: 8px; margin-top: 24px; padding: 20px 16px 16px; font-weight: 600; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 16px; padding: 0 4px; }}
QScrollArea {{ border: none; background: transparent; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QRadioButton, QCheckBox {{ spacing: 10px; padding: 6px 0; }}
QTabWidget::pane {{ border: none; }}
QTabBar::tab {{ background: transparent; padding: 10px 18px; border-bottom: 2px solid transparent; color: {t['muted']}; }}
QTabBar::tab:selected {{ color: {t['primary']}; border-bottom-color: {t['primary']}; font-weight: 600; }}
QTabBar::tab:hover {{ background: {t['nav_hover']}; }}
QProgressBar {{ background: {t['border']}; border: none; border-radius: 3px; max-height: 6px; text-align: center; }}
QProgressBar::chunk {{ background: {t['primary']}; border-radius: 3px; }}
QToolTip, QMenu {{ background: {t['surface']}; color: {t['ink']}; border: 1px solid {t['control_border']}; }}
QMenu::item {{ padding: 8px 24px; }}
QMenu::item:selected {{ background: {t['selection']}; }}
QStatusBar {{ color: {t['muted']}; font-size: 12px; border-top: 1px solid {t['border']}; background: {t['canvas']}; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 4px 2px; }}
QScrollBar::handle:vertical {{ background: {t['scrollbar_handle']}; border-radius: 3px; min-height: 28px; }}
QScrollBar::handle:vertical:hover {{ background: {t['scrollbar_hover']}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0px; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
'''


STYLESHEET = build_stylesheet('light')
