"""Check release metadata and optionally download SHA-256-verified installers."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile
from urllib.parse import urlparse

from PySide6.QtCore import QObject, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest

from . import __version__
from .utils import isolated_mode

RELEASES_URL = 'https://github.com/hei1sme/tidycore/releases'
LATEST_RELEASE_API = 'https://api.github.com/repos/hei1sme/tidycore/releases/latest'
ALLOWED_DOWNLOAD_HOSTS = {
    'github.com',
    'objects.githubusercontent.com',
    'release-assets.githubusercontent.com',
}
MAX_RESPONSE_BYTES = 256 * 1024
MAX_INSTALLER_BYTES = 200 * 1024 * 1024
MAX_REDIRECTS = 5
CHECK_TIMEOUT_MS = 10_000
DOWNLOAD_TIMEOUT_MS = 120_000
VERSION_TAG = re.compile(r'v((?:0|[1-9][0-9]{0,8})\.(?:0|[1-9][0-9]{0,8})\.(?:0|[1-9][0-9]{0,8}))')
SHA256_LINE = re.compile(r'^([0-9a-fA-F]{64})\s+\*?(.+?)\s*$')


def _is_allowed_download_url(url: str) -> bool:
    if not isinstance(url, str) or not url:
        return False
    parsed = urlparse(url)
    host = (parsed.hostname or '').lower()
    if host not in ALLOWED_DOWNLOAD_HOSTS:
        return False
    if parsed.scheme == 'https':
        return True
    return parsed.scheme == 'http' and host == '127.0.0.1'


def parse_release(body: bytes, current_version: str) -> dict | None:
    release = json.loads(body)
    if (not isinstance(release, dict) or release.get('draft') is not False
            or release.get('prerelease') is not False):
        raise ValueError('Expected a stable release.')
    tag = release.get('tag_name')
    match = VERSION_TAG.fullmatch(tag) if isinstance(tag, str) else None
    if not match:
        raise ValueError('Invalid release version.')
    version = match[1]
    if tuple(map(int, version.split('.'))) <= tuple(map(int, current_version.split('.'))):
        return None
    installer_name = f'TidyCore-Setup-v{version}.exe'
    installer_url = ''
    checksums_url = ''
    assets = release.get('assets')
    if isinstance(assets, list):
        for asset in assets:
            if not isinstance(asset, dict):
                continue
            name = asset.get('name')
            url = asset.get('browser_download_url') or ''
            if name == installer_name and _is_allowed_download_url(url):
                installer_url = url
            elif name == 'SHA256SUMS.txt' and _is_allowed_download_url(url):
                checksums_url = url
    return {
        'version': version,
        'installer_name': installer_name,
        'installer_url': installer_url,
        'checksums_url': checksums_url,
    }


def latest_version(body: bytes, current_version: str) -> str | None:
    info = parse_release(body, current_version)
    return info['version'] if info else None


def parse_sha256sums(body: bytes, filename: str) -> str:
    text = body.decode('utf-8', errors='strict')
    for line in text.splitlines():
        match = SHA256_LINE.match(line)
        if match and Path(match.group(2)).name == filename:
            return match.group(1).lower()
    raise ValueError(f'Checksum for {filename} not found in SHA256SUMS.txt.')


class ReleaseChecker(QObject):
    completed = Signal(str, str)  # New version and error message, both empty when current.

    def __init__(self, parent=None):
        super().__init__(parent)
        self._network = QNetworkAccessManager(self)
        self._deadline = QTimer(self)
        self._deadline.setSingleShot(True)
        self._deadline.timeout.connect(self._timeout)
        self._reply = None
        self.latest_release = None

    def check(self) -> bool:
        if isolated_mode() or self._reply is not None:
            return False

        self.latest_release = None
        request = QNetworkRequest(QUrl(LATEST_RELEASE_API))
        request.setAttribute(QNetworkRequest.Attribute.RedirectPolicyAttribute,
                             QNetworkRequest.RedirectPolicy.ManualRedirectPolicy)
        request.setRawHeader(b'Accept', b'application/vnd.github+json')
        request.setRawHeader(b'User-Agent', f'TidyCore/{__version__}'.encode('ascii'))
        self._body = bytearray()
        self._failure = ''
        self._reply = self._network.get(request)
        self._reply.setReadBufferSize(MAX_RESPONSE_BYTES + 1)
        self._reply.readyRead.connect(self._read)
        self._reply.finished.connect(self._finish)
        self._deadline.start(CHECK_TIMEOUT_MS)
        return True

    def _timeout(self):
        self._failure = 'The update check timed out. Try again later.'
        self._reply.abort()

    def _read(self):
        self._body.extend(bytes(self._reply.read(MAX_RESPONSE_BYTES + 1 - len(self._body))))
        if len(self._body) > MAX_RESPONSE_BYTES:
            self._failure = 'GitHub returned too much release data.'
            if not self._reply.isFinished():
                self._reply.abort()

    def _finish(self):
        self._deadline.stop()
        reply = self._reply
        version = ''
        error = self._failure
        if not error:
            status = reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute)
            if status != 200 or reply.error() != QNetworkReply.NetworkError.NoError:
                error = 'Could not check GitHub for updates. Try again later.'
            else:
                if reply.bytesAvailable():
                    self._read()
                error = self._failure
                if not error:
                    try:
                        info = parse_release(self._body, __version__)
                        self.latest_release = info
                        version = info['version'] if info else ''
                    except (ValueError, RecursionError):
                        error = 'GitHub returned invalid release data.'
        self._reply = None
        reply.deleteLater()
        self.completed.emit(version, error)


class ReleaseDownloader(QObject):
    progress = Signal(int, int)       # received, total (-1 if unknown)
    completed = Signal(str, str)      # installer_path, error

    def __init__(self, parent=None):
        super().__init__(parent)
        self._network = QNetworkAccessManager(self)
        self._deadline = QTimer(self)
        self._deadline.setSingleShot(True)
        self._deadline.timeout.connect(self._timeout)
        self._reply = None
        self._stage = ''
        self._release = None
        self._expected_hash = ''
        self._body = bytearray()
        self._temp_dir = None
        self._target_path = None
        self._file_handle = None
        self._hasher = None
        self._bytes_written = 0
        self._redirects = 0
        self._failure = ''

    def start(self, release_info: dict) -> bool:
        if isolated_mode() or self._reply is not None:
            return False
        if not isinstance(release_info, dict):
            return False
        checksums_url = release_info.get('checksums_url', '')
        installer_url = release_info.get('installer_url', '')
        installer_name = release_info.get('installer_name', '')
        if not (_is_allowed_download_url(checksums_url)
                and _is_allowed_download_url(installer_url)
                and installer_name.endswith('.exe')):
            self.completed.emit('', 'Release assets are missing or come from an untrusted host.')
            return False
        self._release = release_info
        self._expected_hash = ''
        self._stage = 'checksums'
        self._body = bytearray()
        self._failure = ''
        self._redirects = 0
        self._begin_request(checksums_url, MAX_RESPONSE_BYTES + 1, CHECK_TIMEOUT_MS)
        return True

    def _begin_request(self, url: str, read_limit: int, timeout_ms: int):
        request = QNetworkRequest(QUrl(url))
        request.setAttribute(QNetworkRequest.Attribute.RedirectPolicyAttribute,
                             QNetworkRequest.RedirectPolicy.ManualRedirectPolicy)
        request.setRawHeader(b'User-Agent', f'TidyCore/{__version__}'.encode('ascii'))
        self._reply = self._network.get(request)
        if read_limit:
            self._reply.setReadBufferSize(read_limit)
        self._reply.readyRead.connect(self._read)
        self._reply.finished.connect(self._finish)
        if self._stage == 'installer':
            self._reply.downloadProgress.connect(self._on_progress)
        self._deadline.start(timeout_ms)

    def _on_progress(self, received: int, total: int):
        self.progress.emit(int(received), int(total))

    def _timeout(self):
        self._failure = 'The update download timed out. Try again later.'
        if self._reply is not None:
            self._reply.abort()

    def _read(self):
        if self._reply is None:
            return
        if self._stage == 'checksums':
            chunk = bytes(self._reply.read(MAX_RESPONSE_BYTES + 1 - len(self._body)))
            self._body.extend(chunk)
            if len(self._body) > MAX_RESPONSE_BYTES:
                self._failure = 'Checksum file exceeded maximum allowed size.'
                if not self._reply.isFinished():
                    self._reply.abort()
        elif self._stage == 'installer' and self._file_handle is not None:
            while self._reply.bytesAvailable():
                chunk = bytes(self._reply.read(65536))
                if not chunk:
                    break
                self._bytes_written += len(chunk)
                if self._bytes_written > MAX_INSTALLER_BYTES:
                    self._failure = 'Installer exceeded maximum allowed size.'
                    if not self._reply.isFinished():
                        self._reply.abort()
                    return
                self._file_handle.write(chunk)
                self._hasher.update(chunk)

    def _cleanup_file(self, remove: bool = False):
        if self._file_handle is not None:
            try:
                self._file_handle.close()
            except OSError:
                pass
            self._file_handle = None
        if remove and self._target_path is not None:
            try:
                if self._target_path.exists():
                    self._target_path.unlink()
            except OSError:
                pass

    def _finish(self):
        self._deadline.stop()
        reply = self._reply
        self._reply = None
        status = reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute)
        location = reply.header(QNetworkRequest.KnownHeaders.LocationHeader)

        if not self._failure and status in (301, 302, 303, 307, 308) and location:
            redirect_url = location.toString() if isinstance(location, QUrl) else str(location)
            reply.deleteLater()
            if self._redirects >= MAX_REDIRECTS or not _is_allowed_download_url(redirect_url):
                self._cleanup_file(remove=True)
                self.completed.emit('', 'Update redirect pointed to a disallowed host or looped.')
                return
            self._redirects += 1
            if self._stage == 'checksums':
                self._body = bytearray()
                self._begin_request(redirect_url, MAX_RESPONSE_BYTES + 1, CHECK_TIMEOUT_MS)
            else:
                if self._file_handle is not None:
                    self._file_handle.seek(0)
                    self._file_handle.truncate(0)
                self._hasher = hashlib.sha256()
                self._bytes_written = 0
                self._begin_request(redirect_url, 0, DOWNLOAD_TIMEOUT_MS)
            return

        if not self._failure and reply.bytesAvailable():
            self._read()

        error = self._failure
        if not error and (status != 200 or reply.error() != QNetworkReply.NetworkError.NoError):
            error = 'Could not download update from GitHub. Try again later.'
        reply.deleteLater()

        if error:
            self._cleanup_file(remove=True)
            self.completed.emit('', error)
            return

        if self._stage == 'checksums':
            try:
                self._expected_hash = parse_sha256sums(bytes(self._body), self._release['installer_name'])
            except (UnicodeDecodeError, ValueError) as exc:
                self.completed.emit('', str(exc))
                return
            self._stage = 'installer'
            self._redirects = 0
            self._temp_dir = Path(tempfile.mkdtemp(prefix='tidycore-update-'))
            self._target_path = self._temp_dir / self._release['installer_name']
            self._file_handle = self._target_path.open('wb')
            self._hasher = hashlib.sha256()
            self._bytes_written = 0
            self._begin_request(self._release['installer_url'], 0, DOWNLOAD_TIMEOUT_MS)
            return

        actual_hash = self._hasher.hexdigest().lower() if self._hasher else ''
        if actual_hash != self._expected_hash:
            self._cleanup_file(remove=True)
            self.completed.emit('', 'Downloaded installer failed SHA-256 verification.')
            return

        self._cleanup_file(remove=False)
        self.completed.emit(str(self._target_path), '')


def launch_installer(installer_path: str | Path) -> None:
    if isolated_mode():
        raise RuntimeError('Launching installers is disabled in isolated test mode.')
    path = Path(installer_path)
    if not path.is_file() or path.suffix.lower() != '.exe':
        raise ValueError('Invalid installer path.')
    subprocess.Popen(
        [str(path), '/SILENT', '/CLOSEAPPLICATIONS', '/RESTARTAPPLICATIONS'],
        close_fds=True,
    )


class UpdateManager:
    """Compatibility entry point for legacy callers."""

    def check_for_updates(self, silent=False):
        if not silent:
            return QDesktopServices.openUrl(QUrl(RELEASES_URL))
        return False

    def download_and_install_update(self, *args, **kwargs):
        raise RuntimeError('Self-installation is disabled. Download updates manually from the official releases page.')


update_manager = UpdateManager()


def get_update_manager():
    return update_manager
