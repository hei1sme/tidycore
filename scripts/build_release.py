"""Build a local Windows onedir bundle, portable ZIP, and optional Inno Setup installer."""
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from tidycore import __version__


def find_iscc() -> Path | None:
    on_path = shutil.which('iscc')
    if on_path:
        return Path(on_path)
    candidates = [
        Path(r'C:\Program Files (x86)\Inno Setup 6\ISCC.exe'),
        Path(r'C:\Program Files\Inno Setup 6\ISCC.exe'),
    ]
    local_app_data = os.environ.get('LOCALAPPDATA')
    if local_app_data:
        candidates.append(Path(local_app_data) / 'Programs' / 'Inno Setup 6' / 'ISCC.exe')
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def sha256_file(path: Path) -> str:
    with path.open('rb') as handle:
        return hashlib.file_digest(handle, 'sha256').hexdigest()


def main():
    if sys.platform != 'win32' or sys.prefix == sys.base_prefix:
        raise SystemExit('Build on native Windows using the project .venv interpreter.')
    run = datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    work = ROOT / 'build' / run
    dist = ROOT / 'dist' / run
    release = ROOT / 'release' / f'TidyCore-v{__version__}-Windows-{run}'
    for path in (work, dist, release):
        path.resolve().relative_to(ROOT)
        path.mkdir(parents=True, exist_ok=False)

    # Render the repo-native vector icon at Windows icon resolutions.
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer
    from PIL import Image

    image = QImage(256, 256, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    renderer = QSvgRenderer(str(ROOT / 'assets' / 'tidycore.svg'))
    renderer.render(painter)
    painter.end()
    png = work / 'tidycore.png'
    image.save(str(png))
    icon = work / 'tidycore.ico'
    with Image.open(png) as source:
        source.save(icon, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])

    version_file = work / 'windows-version.txt'
    version_tuple = tuple(int(part) for part in __version__.split('.')) + (0,)
    strings = {
        'CompanyName': 'TidyCore',
        'FileDescription': 'TidyCore file organizer',
        'FileVersion': __version__,
        'InternalName': 'TidyCore',
        'OriginalFilename': 'TidyCore.exe',
        'ProductName': 'TidyCore',
        'ProductVersion': __version__,
        'LegalCopyright': 'TidyCore contributors. MIT License.',
    }
    entries = ','.join(f'StringStruct({key!r},{value!r})' for key, value in strings.items())
    version_file.write_text(
        f"VSVersionInfo(ffi=FixedFileInfo(filevers={version_tuple!r},prodvers={version_tuple!r},"
        f"mask=0x3f,flags=0,OS=0x40004,fileType=1,subtype=0,date=(0,0)),"
        f"kids=[StringFileInfo([StringTable('040904B0',[{entries}])]),"
        f"VarFileInfo([VarStruct('Translation',[1033,1200])])])",
        encoding='utf-8',
    )

    command = [
        sys.executable, '-m', 'PyInstaller', '--noconfirm', '--onedir', '--windowed',
        '--name=TidyCore', '--noupx', f'--icon={icon}',
        f'--version-file={version_file}',
        f'--workpath={work / "pyinstaller"}', f'--specpath={work}', f'--distpath={dist}',
        f'--add-data={ROOT / "config" / "config.json"};config',
        f'--add-data={ROOT / "assets" / "tidycore.svg"};assets',
        str(ROOT / 'main.py'),
    ]
    log = work / 'build.log'
    print(f'Building with {sys.executable}\nLog: {log}', flush=True)
    with log.open('w', encoding='utf-8') as handle:
        result = subprocess.run(command, cwd=ROOT, stdout=handle, stderr=subprocess.STDOUT)
    if result.returncode:
        print(log.read_text(encoding='utf-8')[-12000:])
        return result.returncode

    bundle_src = dist / 'TidyCore'
    bundle_dst = release / 'TidyCore'
    shutil.copytree(bundle_src, bundle_dst)
    executable = bundle_dst / 'TidyCore.exe'

    portable_dir = work / 'portable'
    shutil.copytree(bundle_src, portable_dir / 'TidyCore')
    for name in ('README.md', 'LICENSE', 'DESIGN.md'):
        shutil.copy2(ROOT / name, release / name)
        shutil.copy2(ROOT / name, portable_dir / name)
    shutil.copytree(ROOT / 'docs', release / 'docs', ignore=shutil.ignore_patterns('evidence'))
    shutil.copytree(ROOT / 'docs', portable_dir / 'docs', ignore=shutil.ignore_patterns('evidence'))
    if (ROOT / 'assets' / 'screenshots').exists():
        shutil.copytree(ROOT / 'assets' / 'screenshots', release / 'assets' / 'screenshots')
        shutil.copytree(ROOT / 'assets' / 'screenshots', portable_dir / 'assets' / 'screenshots')

    digest = sha256_file(executable)
    checksum_lines = [f'{digest}  TidyCore/TidyCore.exe']

    installer_path = None
    installer_digest = None
    iscc = find_iscc()
    iss_script = ROOT / 'installer' / 'TidyCore.iss'
    if iscc and iss_script.is_file():
        print(f'Compiling installer with {iscc}', flush=True)
        inno_cmd = [
            str(iscc),
            f'/DMyAppVersion={__version__}',
            f'/DSourceDir={bundle_src}',
            f'/DOutputDir={release}',
            f'/DSetupIconFile={icon}',
            str(iss_script),
        ]
        inno_log = work / 'inno.log'
        with inno_log.open('w', encoding='utf-8') as handle:
            inno_result = subprocess.run(inno_cmd, cwd=ROOT, stdout=handle, stderr=subprocess.STDOUT)
        if inno_result.returncode:
            print(inno_log.read_text(encoding='utf-8')[-8000:])
            return inno_result.returncode
        candidate = release / f'TidyCore-Setup-v{__version__}.exe'
        if candidate.is_file():
            installer_path = candidate
            installer_digest = sha256_file(candidate)
            checksum_lines.append(f'{installer_digest}  {candidate.name}')
    else:
        print('Inno Setup (ISCC.exe) not found; skipping installer .exe generation.', flush=True)

    inputs = [
        ROOT / 'main.py',
        *sorted((ROOT / 'src').rglob('*.py')),
        ROOT / 'config/config.json',
        ROOT / 'assets/tidycore.svg',
        ROOT / 'requirements.txt',
        iss_script,
    ]
    source_hashes = {
        path.relative_to(ROOT).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in inputs if path.is_file()
    }
    manifest = {
        'version': __version__,
        'built_at': datetime.now().astimezone().isoformat(),
        'python': platform.python_version(),
        'platform': platform.system(),
        'mode': 'onedir',
        'sha256': digest,
        'executable': 'TidyCore/TidyCore.exe',
        'installer': installer_path.name if installer_path else None,
        'installer_sha256': installer_digest,
        'build_command': '.venv\\Scripts\\python.exe scripts/build_release.py',
        'source_sha256': source_hashes,
    }
    (release / 'BUILD.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    (release / 'SHA256SUMS.txt').write_text('\n'.join(checksum_lines) + '\n', encoding='utf-8')
    shutil.copy2(release / 'BUILD.json', portable_dir / 'BUILD.json')
    shutil.copy2(release / 'SHA256SUMS.txt', portable_dir / 'SHA256SUMS.txt')

    archive = shutil.make_archive(str(release), 'zip', portable_dir)
    print(f'Executable: {executable}\nArchive: {archive}\nSHA256: {digest}')
    if installer_path:
        print(f'Installer: {installer_path}\nInstaller SHA256: {installer_digest}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
