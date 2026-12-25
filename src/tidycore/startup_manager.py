"""Opt-in Windows login startup; never enabled implicitly or in test mode."""
import subprocess
import sys
from pathlib import Path

from .utils import isolated_mode, resource_root

if sys.platform == 'win32':
    import winreg


def get_application_path(*, startup=False):
    args = [sys.executable]
    if not getattr(sys, 'frozen', False):
        args.append(str(resource_root() / 'main.py'))
    if startup:
        args.append('--startup')
    return subprocess.list2cmdline(args)


APPROVED_KEY_PATH = r'Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run'
STARTUP_APPROVED_ENABLED = bytes([0x02] + [0x00] * 11)


class StartupManager:
    def __init__(self, app_name='TidyCore', app_path=None):
        self.app_name = app_name
        self.app_path = app_path or get_application_path(startup=True)
        self.legacy_app_path = app_path or get_application_path()
        self.run_key_path = r'Software\Microsoft\Windows\CurrentVersion\Run'
        self.approved_key_path = APPROVED_KEY_PATH

    def has_run_entry(self) -> bool:
        if sys.platform != 'win32' or isolated_mode():
            return False
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, self.run_key_path, 0, winreg.KEY_READ) as key:
                value, _ = winreg.QueryValueEx(key, self.app_name)
                return value in {self.app_path, self.legacy_app_path}
        except FileNotFoundError:
            return False

    def is_approved(self) -> bool:
        if sys.platform != 'win32' or isolated_mode():
            return False
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, self.approved_key_path, 0, winreg.KEY_READ) as key:
                value, _ = winreg.QueryValueEx(key, self.app_name)
                if isinstance(value, (bytes, bytearray)) and len(value) >= 1:
                    return (value[0] & 1) == 0
                return True
        except FileNotFoundError:
            return True

    def is_blocked_by_windows(self) -> bool:
        return self.has_run_entry() and not self.is_approved()

    def is_enabled(self) -> bool:
        return self.has_run_entry() and self.is_approved()

    def _require_allowed(self):
        if isolated_mode() or sys.platform != 'win32':
            raise RuntimeError('Windows startup changes are disabled in this session.')

    def enable(self):
        self._require_allowed()
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, self.run_key_path, 0, winreg.KEY_WRITE) as key:
            winreg.SetValueEx(key, self.app_name, 0, winreg.REG_SZ, self.app_path)
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, self.approved_key_path, 0, winreg.KEY_WRITE) as key:
            winreg.SetValueEx(key, self.app_name, 0, winreg.REG_BINARY, STARTUP_APPROVED_ENABLED)

    def disable(self):
        self._require_allowed()
        for key_path in (self.run_key_path, self.approved_key_path):
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_WRITE) as key:
                    winreg.DeleteValue(key, self.app_name)
            except FileNotFoundError:
                pass


startup_manager = StartupManager()
