# Windows validation

## v2.4.0 installer, themes, startup fix, and UX additions

- Native Windows, Python 3.12, project `.venv`. The full regression suite passed
  **89 tests**. `pip check` and `git diff --check` passed.
- New automated coverage includes `StartupApproved\Run` disabled detection,
  re-enabling and dual-key cleanup (fake registry only); `system`/`light`/`dark`
  theme validation and live switching; `colorSchemeChanged` auto-sync;
  restored-path exclusion listing/removal in SQLite and Settings UI;
  drag-and-drop directory selection; read-only `preview_pending_moves()`;
  tray `Open watched folder` enablement; JSON rules export/import roundtrip and
  invalid-file rejection; `parse_release()`, `parse_sha256sums()`, allowlisted
  host enforcement, and `ReleaseDownloader` SHA-256 verification/rejection
  against a loopback mock server.
- Built with PyInstaller `--onedir` and Inno Setup 6.7.3 (`SetupIconFile` wired
  to the rendered `tidycore.ico`):
  - `TidyCore/TidyCore.exe` SHA-256:
    `63bc1924119087eddb747208afb217eb0a45b94bf9f55e6d671ca42f9d6ae552`
  - `TidyCore-Setup-v2.4.0.exe` SHA-256:
    `b89ce1b36dd1cb7d456ce24cfbd629844b8163d56da73fa29a0b848e2b01b69b`
- Isolated smoke test of the packaged `v2.4.0` `TidyCore.exe` (`--data-dir` +
  `--test-mode`, `theme: "system"`) moved a disposable fixture file with exact
  bytes preserved and SQLite `PRAGMA integrity_check` returned `ok`.
- Actual Windows sign-out/sign-in boot verification and live GitHub Release
  download/install remain for manual post-release confirmation.

## v2.3.1 update-check validation

- The final v2.3.1 executable passed the native Windows smoke check at
  125% Qt scaling. About displayed both release controls and showed the check
  disabled in test mode, even with the opt-in saved. Settings showed the
  test-mode restrictions. The disposable file was organized and undone with
  identical bytes. Close hid the window, relaunch reopened the same instance,
  and Exit released the state lock. The saved settings and undone journal row
  remained intact. About controls were also reachable after reducing the
  window size with background accessibility automation.
- Final portable EXE SHA-256:
  `4ceb122c94f4be5d2d1c04fac2541732ee4b06058666a2fdbbc5fc6894a38850`.
- Native Windows, Python 3.12.10 using the pinned project environment. The full
  regression suite passed 78 tests. `pip check` and `git diff --check` passed.
- A loopback GitHub release mock exercised stable version comparison, invalid
  metadata, ignored asset links, redirects, response size limits, timeouts and
  the test-mode network block. Source and packaged-mode compatibility calls
  reject installation. The app has no executable replacement path.
- A pre-release feature EXE launched offscreen with `--data-dir` and `--test-mode`,
  organized a disposable file with exact bytes, and preserved saved settings.
  Its build manifest matches the feature source. EXE SHA-256:
  `49cfdb7c3ca4051bb9ffac25ec44ea36bb6d30267e0e5861f05ecc2ca9aae489`.
- A local harness manually replaced a disposable copy of v2.3.0 with a
  validation-only v2.3.1 built from the same feature source with a version bump.
  A partial copy and an altered copy failed the harness's integrity check.
  A deliberate Windows file lock blocked replacement and v2.3.0 restarted
  with its state intact. After manual replacement, v2.3.1 preserved settings
  byte for byte and retained the earlier journal records. All three fixture
  files retained exact bytes and SQLite integrity returned `ok`.
- Production update traffic and real Windows startup integration stayed off.
  The pre-release transition runs were offscreen. Live GitHub traffic from the
  app and automatic rollback after failed installation remain unverified.
  Self-installation requires trusted release signing and tested recovery.

Startup tests cover tray/window visibility, first-run and recovery overrides,
unavailable-tray fallback, saved preferences, automatic watcher startup with byte
preservation, legacy paused settings, boolean validation, fragmented sign-in ping
messages, and command quoting. Registry tests replace every registry call with
an in-memory fake; no Windows startup entry is changed. The native Qt tests run
offscreen and do not take over the user's desktop.

v2.3.0: 57 regression tests passed. An isolated offscreen entry-point check also
verified hidden automatic watching with exact file bytes, Windows sign-in relaunch
without activation, manual relaunch activation, unchanged settings and clean exit.
Tray availability is simulated in that headless check; real desktop tray rendering
and actual Windows sign-in are not exercised. pip check and git diff --check passed.

The v2.3.0 packaged EXE passed offscreen checks for automatic watching (including
second-process sign-in/manual relaunch), intentionally paused startup, unconfigured
first launch, and application-folder overlap recovery. File bytes and saved settings
were preserved, databases passed integrity checks and paused/recovery runs made no
moves. Only test-owned processes were terminated after checks. The visibility tests
also rejected an intentionally inverted launch condition; source bytes were restored
exactly afterward. EXE SHA-256:
`269daf61c185fb34c7ad0b48d6e172ad15cf9ce03b1938f00aa4a722c39b9041`.

The startup patch adds three regression cases for saved targets overlapping the
downloaded executable, resources and state directory. Each constructs the Qt
window offscreen, verifies Settings remains accessible while watching is disabled,
checks persisted history and byte-for-byte settings preservation, and confirms
unsafe saves and unrelated invalid settings remain rejected. Interactive desktop
inspection is deferred at the user's request; the v2.2.0 inspection below remains
the visual baseline.

Validation uses Python 3.12.10, PySide6 6.9.1, watchdog 6.0.0, SQLite and a
project-local native Windows `.venv`. PyInstaller 6.14.1 / hooks 2025.5 and
setuptools 80.9.0 form the pinned build toolchain.

## Regression coverage

Run `& .\.venv\Scripts\python.exe -m pytest -q` and `-m pip check`.
The suite covers real watcher events, debounce and download renames, pause/resume,
retargeting, shutdown, exclusive Windows locks, collision races, real junctions,
byte preservation, persisted undo and exclusions, concurrent SQLite writes,
migration backups, query indexes, corrupt/newer databases and interrupted journal
recovery. Qt tests cover persisted metrics, rule validation, search/state filters,
undo identity after filtering, error-log expansion, startup isolation and local
single-instance activation.

## Native inspection

Source and packaged flows use synthetic files in explicit isolated data directories.
No personal Downloads, synced or school folders are used. No real startup entries
or automatic updates are enabled. Screenshots in `assets/screenshots` show actual
Qt windows and synthetic activity, not fabricated metrics.

The release check includes startup, real moves and collisions, exact contents,
settings roundtrip, search/filters, undo, restart persistence, close-to-tray,
background moves, reopening the same instance, explicit exit, minimum sizing and
125% process-local Qt scaling. Asset identities and source hashes are recorded in
the release `BUILD.json`; executable SHA-256 is in `SHA256SUMS.txt`.

## Limits

The EXE is unsigned. Tests on one Windows environment do not certify other machines
or operating systems. Actual Windows login/startup writes are not tested; quoting
and isolation guards are. Updates are manual. Physical power cuts, network shares,
cloud sync, alternate data streams, hostile concurrent path changes and large-folder
performance are not validated. Crash tests inject failures at journal boundaries.
Undo exclusions persist without a reset UI, and legacy rows without fingerprints
require manual restoration. Counts summarize journal state rather than disk inventory.

## Release outcome

- **37 automated tests passed** in the final native Windows run (21.57 seconds).
  `pip check` and `git diff --check` passed.
- Source and EXE were visually inspected. Real fixture checks covered collision
  preservation, download rename, search/filtered undo, settings, live retarget,
  tray/background organization, instance reopening, restart and clean exit.
- Final fixture state: **12 files with exact bytes verified**, **11 journal rows**,
  **9 completed / 2 undone**, SQLite integrity check `ok`. Restored exclusions
  survived restart. No production autostart or automatic updates were enabled.
- Inspected the final EXE at normal and 125% process scaling. At the 860×600 Qt
  client minimum, compact mode hides the secondary metrics strip and keeps
  selected records, path tooltips and Undo visible. Added a regression test for
  the compact-selection clipping found during inspection.
- Windows executable metadata reports ProductVersion **2.2.0** and description
  **TidyCore file organizer**.
- EXE SHA-256: `2446ec8b2e15ed7d7decf22b697f3246a919cbf9514385a60f6f73b1003b3a56`.

An earlier packaged candidate exercised the full organization sequence; the final
candidate then verified restart/persistence and the compact-layout fix. The only
application differences were responsive presentation and elided path details.
Published screenshot examples are synthetic local activity from the final EXE.
