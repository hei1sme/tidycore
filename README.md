<div align="center">
  <img src="assets/tidycore.svg" width="72" alt="TidyCore">
  <h1>TidyCore</h1>
  <p>A place for every file.</p>
  <p>A native Windows file organizer with a Fluent-inspired workspace,<br>clear rules, persistent history and moves you can undo.</p>

  [Download for Windows](https://github.com/hei1sme/tidycore/releases/latest) · [Release notes](https://github.com/hei1sme/tidycore/releases/tag/v2.4.0) · [Report an issue](https://github.com/hei1sme/tidycore/issues)
</div>

![TidyCore Activity workspace](assets/screenshots/activity.png)

## Your folders, with a little more order

Choose a folder and TidyCore watches for new arrivals. Documents, images, archives
and other files move into categories you control. Everything happens locally,
with a record of what moved and where it went.

- **A Windows-first workspace.** Fluent-inspired navigation, system glyphs,
  readable state badges, **Light / Dark / Follow Windows** themes with live
  system theme sync and DWM dark titlebar, built with native Qt Widgets.
- **History you can search.** Find files by name, category or path; filter organized,
  undone and attention-needed operations; reveal items in Explorer or copy paths.
  History survives restarts.
- **Rules that fit your files.** Flat or nested categories, ignored names/extensions,
  JSON export/import, a configurable stability wait, and optional folder-content
  categorization.
- **Preview before you watch.** Use **Preview** to inspect which items would move
  and where they would go without modifying any files.
- **Moves with safeguards.** Partial downloads wait, locked files retry, collisions
  receive a numbered name, and symbolic links/junctions stay out of the organizer.
- **Undo with checks.** Restore unchanged contents to an empty original path.
  Restored paths stay excluded so the watcher does not immediately sort them again,
  and you can inspect or remove exclusions in **Settings → Ignored items**.
- **Quiet background operation.** Close to the Windows tray, open the watched folder
  or reopen from the tray icon, and explicitly Exit when you want watching to stop.

## Get started

1. Download **TidyCore-Setup-v2.4.0.exe** (installer) or the portable ZIP from
   [Releases](https://github.com/hei1sme/tidycore/releases/latest).
2. Run the installer (installs to `C:\Program Files\TidyCore` with a stable path
   for Windows sign-in startup, Start Menu shortcut, and clean uninstaller), or
   extract the portable ZIP and run `TidyCore\TidyCore.exe`.
3. Open **Settings → General**, choose a folder (or drag and drop a folder onto
   the window), review the rules and save.
4. Use **Preview** to check planned moves, then select **Start watching** in
   Activity or relaunch to use your saved startup preferences.

First launch is **paused with no folder selected**. Existing files in the selected
folder are included after the stability wait. Folders are ignored by default;
opt into content-based categorization or moving folders to Others when wanted.
Keep the EXE outside the folder you intend to organize.

If an update is downloaded into your saved watched folder, v2.2.1 opens Settings
with watching paused and the target temporarily cleared. Move the app outside
that folder, select the folder again and save. The original settings file and
history are retained until you explicitly save settings.

TidyCore ships as both a **Windows installer** (`TidyCore-Setup-v2.4.0.exe`,
installing to `C:\Program Files\TidyCore` with a Start Menu shortcut, optional
Desktop shortcut, optional sign-in startup task, and clean uninstaller) and a
**portable ZIP**. If using the portable ZIP, extract it to a stable location
outside the watched folder; to remove it, turn off Windows sign-in startup and
exit before deleting the folder. Local settings/history are retained separately.

The executable and installer are unsigned. Releases include `SHA256SUMS.txt`
for verifying file integrity. Open **About** to check for a newer stable release,
or enable **Check for updates on launch** in **Settings > General** and save.
When a newer release includes both the installer and `SHA256SUMS.txt`, installed
builds can download and **verify the SHA-256 checksum** before launching Setup.
You can always download and install updates manually from the releases page.
Isolated test mode disables update checks and downloads.

## Start quietly and watch automatically

In **Settings → General**, save these independent options:

- **Run TidyCore when I sign in to Windows** launches the app at Windows sign-in.
  This is optional and off until you enable it.
- **Start in the system tray** keeps the window closed on launch. Open it from
  the tray icon or launch the EXE again. First-time setup, recovery warnings and
  an unavailable tray still show the window.
- **Start watching automatically on launch** watches a valid configured folder
  immediately, without pressing Start watching. Session Pause does not change
  this saved preference. A changed folder stays paused for the current session.

Fresh installations default to tray startup and automatic watching after a folder
has been configured. Existing installations retain their saved start-paused
preference: enable automatic watching once and save if upgrading from v2.2.x.
Launch preferences take effect on the next launch. A Windows sign-in launch leaves
an already-running instance hidden; manually launching the EXE opens that instance.

## Make it yours

![TidyCore Settings](assets/screenshots/settings.png)

Settings is divided into **General**, **File type rules** and **Ignored items**.
The Save action stays visible while you work. Changing the watched folder starts
the new target paused, so you can review it before organization begins.

| Shortcut | Action |
|---|---|
| Ctrl+F | Search history |
| Ctrl+P | Pause or resume watching |
| Ctrl+Z | Undo the selected move |
| Alt+V | Save settings |

The Activity log expands for session messages and opens automatically on errors.
The history view displays the latest 200 persisted operations. Summary numbers
are completed journal operations minus undo, not a live inventory of files on
disk; a folder move counts as one operation. External file deletion/moves do not
rewrite the journal.

## Local data and recovery

Settings, rotating logs and `tidycore_stats.db` live in **`%LOCALAPPDATA%\TidyCore`**,
independently of the executable or working directory. A configuration save is
atomic and keeps the previous settings file as `config.json.bak`.

SQLite records a pending operation before a move and completion afterward. On
restart, interrupted operations are reconciled against paths and content hashes;
ambiguous cases are left for manual review. Schema upgrades create a consistent
backup first. Corrupt or newer databases are retained and startup stops visibly.

See [recovery guidance](docs/RECOVERY.md) before importing older state or restoring
a backup. v2.0.1 data stored beside an executable/source checkout is not imported
automatically. Review old targets and set `start_paused` to `true` before importing.
Legacy operations without fingerprints cannot safely offer automatic undo.

## Develop on Windows

Python **3.12.10**, **PySide6 6.9.1**, watchdog and SQLite. Use a project-local
Windows environment from PowerShell:

```powershell
py -3.12 -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
& .\.venv\Scripts\python.exe -m pytest -q
& .\.venv\Scripts\python.exe -m pip check
```

Use disposable inputs for development. Create an isolated data directory with a
`watch` subfolder, then launch:

```powershell
& .\.venv\Scripts\python.exe main.py --data-dir C:\TidyCore-Test --test-mode
```

Test mode confines watched folders to that data directory and disables Windows
startup integration. Select its disposable `watch` subfolder in Settings. Do not
use Downloads, synced folders or other personal data for tests.

Build the `--onedir` bundle, portable ZIP, and Inno Setup installer (when
Inno Setup 6 is installed):

```powershell
& .\.venv\Scripts\python.exe scripts/build_release.py
```

Builds use unique output directories, include Windows file-version metadata,
and produce `BUILD.json` and `SHA256SUMS.txt`. They do not kill processes or delete
previous builds. The GitHub workflow runs isolated Windows tests on main/PRs;
a manual workflow run also builds an artifact. Publishing remains a separate action.

## Scope and limits

TidyCore is validated as a **Windows desktop application**. It uses same-volume
Windows rename without a copy/delete fallback. A quiet-period check is a heuristic:
another application can still write later. Changed contents, occupied originals
and missing destinations require manual handling rather than a forced undo.

Other operating systems, network shares, cloud sync, alternate data streams,
hostile path replacement, large-directory performance and physical power-loss
durability are not validated. Automatic backups occur before schema upgrades,
not on a schedule. See the [validation record](docs/VALIDATION.md) and
[assessment](docs/ASSESSMENT.md) for evidence and boundaries.

## Project

[Design](DESIGN.md) · [Structure](docs/PROJECT_STRUCTURE.md) · [Build workflow](docs/RELEASE_WORKFLOW.md) · [Changelog](docs/CHANGELOG.md)

Created by **Le Nguyen Gia Hung (hei)**. Original project code and documentation are licensed under the [MIT License](LICENSE).

Third-party dependencies, icons, fonts, and other externally sourced materials remain subject to their respective licenses. The MIT License does not replace those terms; review applicable notices and distribution requirements when packaging releases.
