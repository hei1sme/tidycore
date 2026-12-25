# Local artifact workflow

1. Run the isolated regression suite from the Windows `.venv`.
2. Build with `scripts/build_release.py`.
3. Launch the generated EXE with `--data-dir <absolute-fixture-dir> --test-mode`.
4. Exercise moves, hashes, settings, restart, undo, tray and clean exit. Inspect
   the actual executable UI at ordinary and reduced sizes and non-default DPI.
5. Record artifact path/hash, environment, results and unresolved limits in
   [VALIDATION.md](VALIDATION.md).

## Update checks and installation

The checker reads metadata from the repository's [latest published stable release](https://docs.github.com/en/rest/releases/releases#get-the-latest-release).
About can check on demand. The startup check requires an explicit preference
and both checks are disabled in isolated test mode. When a newer stable release
publishes both `TidyCore-Setup-v<version>.exe` and `SHA256SUMS.txt` on allowlisted
GitHub hosts, installed builds can download and verify the SHA-256 checksum
before launching Setup. Manual download remains available at any time.

Executables and installers remain unsigned. Before treating automatic updates
as publisher-authenticated, establish a maintainer-controlled signing key and
release signing process, and ship a trusted public key or pinned publisher
identity in the client. A checksum served alongside an unsigned executable can
verify integrity against the release metadata, though a compromised release
could replace both.

Publication, Git tags, remote pushes, signing purchases and GitHub releases are
separate explicit actions. Windows regression checks run on main pushes and pull requests; workflow_dispatch additionally builds a portable artifact and installer. Release publication remains an explicit action.
