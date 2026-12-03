# elisa-data-adapter
Reads IDEXX and Biochek ELISA PDF reports and writes their data into an MS Access database via ODBC.

<p align="center">
  <img src="docs/ui-screenshot.png" alt="ELISA Data Adapter window after a dry run of a BioChek multi-flock report" width="100%">
</p>

This is the public development repo. It contains source and tests only: no customer
data, deployment staging, or historical build snapshots.

## Context
This tool is used in production at a lab, where it has been running for several years. Before it existed, ELISA results
from the PDF reports were typed into the lab's Access database by hand. Now staff pick the PDF in
Access and the tool reads the results and inserts them.

This repo is the 2026 cleanup of that tool. It adds a test suite, a small user interface,
automated releases, and an auto-updating installer.

## Requirements
- Windows only (uses the Microsoft Access ODBC driver).
- Bitness of the Access Database Engine must match the built exe (64-bit, see below).
- The target database path is hardcoded: `C:\synch\Server DB.accdb` (`DB_PATH` in `cli.py`).
- The database must contain the `LaborbefundT` table (`TABLE_NAME` in `models.py`) with the
  columns expected by the report layout being inserted (see `COLUMNS_BIG`/`COLUMNS_SMALL`/`COLUMNS_MULTI`).

## Supported report kinds
The report layout is auto-detected per page (`detection.py`); no user input is required.
- `biochek` / `biochek_multi_flock`: BioChek reports, single or multi-flock
- `idexx_small_font`, `idexx_big_font`, `idexx_titer_groups`: IDEXX report variants

A page that matches none of these raises `UnknownReportKind`.

## User interface
Launched with a PDF path, the exe opens a small CustomTkinter window (dark theme) instead of a
console: a progress bar while the PDF is processed, then a table of every report and its status
(Inserted / Skipped / Failed) using the real `LaborbefundT` column names, plus a headline count.
A **Licenses** button opens the third-party license texts. On error (unreadable PDF, or the
Access DB can't be reached) it shows the message and stays open.

Every run is logged to `%LOCALAPPDATA%\ELISA Data Adapter\logs\elisa-data-adapter.log`
(rotating). The exe installs to Program Files and runs as a normal user, so it can't log next to
itself. Pass `--console` to get the old text output instead of the window (headless/field
debugging): `elisa-data-adapter.exe --console <pdf>`.

## Deployment (Access front end)
1. Install the 64-bit Microsoft Access Database Engine (`AccessDatabaseEngine_X64.exe`) if not
   already present. One-time, per machine.
2. Download `elisa-data-adapter-online-setup.exe` from the
   [latest release](https://github.com/Tok1cz/elisa-data-adapter/releases/latest) and run it.
   Confirm the UAC prompt. It checks GitHub, shows a version dropdown (the latest release is
   preselected), and after you click through, downloads and installs that version to
   `C:\Program Files\ELISA Data Adapter`, replacing any previous version in place. If you are already
   on the selected version it says so and does nothing.

   Being unsigned, the download will draw a SmartScreen "unknown publisher" warning:
   *More info → Run anyway*. Because it was downloaded from the internet, Windows also tags it
   with a "mark of the web" that can block it; clear that once before the first run:
   ```powershell
   Unblock-File "C:\Users\konst\Downloads\elisa-data-adapter-online-setup.exe"
   ```
3. **Updating is the same step, and the same file:** keep `elisa-data-adapter-online-setup.exe`
   and run it again whenever you want the latest. Its name never changes between releases. No
   need to uninstall first.
4. **Rolling back** is also the same step: run it and pick an older version from the dropdown.
5. The installed version is listed under Windows *Apps & features* as "ELISA Data Adapter",
   which is also where it can be uninstalled. (The online installer itself is not listed; it
   installs nothing of its own.)

   *Offline fallback:* if a machine has no internet access, download the self-contained
   `elisa-data-adapter-setup-vX.Y.Z.exe` for the exact version instead and run that directly.
6. The Access button runs the exe with the selected PDF's path (VBA, `Application.FileDialog` → `WScript.Shell.Run`).
   The exe is now a **windowed GUI app**, so it no longer needs the old `cmd.exe /S /K` wrapper
   (which would leave an empty terminal open next to the window). Run the exe directly. Because the
   install path contains a space, **both** the exe and the PDF path must be quoted; `Chr(34)` for
   the quote characters keeps it readable:
   ```vb
   Dim q As String: q = Chr(34)   ' a double-quote character
   ' Run the GUI exe directly: "exe" "pdf". windowStyle 1 = normal; don't wait on return.
   wsh.Run q & "C:\Program Files\ELISA Data Adapter\elisa-data-adapter.exe" & q & _
     " " & q & path & q, 1, False
   ```

   > **UI migration:** older installs launched the exe via `cmd.exe /S /K …` to keep the console
   > output visible. Now that the exe shows its own window, update this VBA line on every client to
   > run the exe directly (as above); otherwise an empty `cmd` window lingers beside the UI. Runs
   > are also logged to `%LOCALAPPDATA%\ELISA Data Adapter\logs\`.

   > **One-time migration (v1.0.0):** the install path and exe name changed
   > (`C:\Synch\pdf_elisa_reader_v1\py_elisa_reader.exe` →
   > `C:\Program Files\ELISA Data Adapter\elisa-data-adapter.exe`). Update this VBA line on every
   > client once. The installer relocates the app and deletes the old `C:\Synch\pdf_elisa_reader_v1`
   > directory automatically; the database at `C:\synch\Server DB.accdb` is unaffected.

## Report entry conventions (for lab staff)
- Fields are separated by `;`.
- Belegnummer goes after `Lab.-Nr.`; Kennzeichnung is `Stall <space> Nr`.
- For "large" PDFs, `Firma:` must hold the Belegnummer, e.g. `443/23`.
- `Krankheit` must be filled in completely.
- Required positions: Datum, Stallnummer, Probenanzahl, Krankheit.
- Problems: send the PDF plus a screenshot of the error to the maintainer.

## Development
How to set up, build, package and release the tool.

### Layout
- `src/elisa_data_adapter/`: the package (`cli`, `service`, `parsers`, `repository`, `logs`, ...)
- `src/elisa_data_adapter/ui/`: the CustomTkinter UI, made up of `app` (window + threading), `report_table`
  (pure, tested table builder), `licenses` (license viewer), `resources` (bundled-file lookup)
- `src/third_party_licenses/`: license texts shown by the Licenses window, bundled into the exe
- `src/launcher.py`: launcher entry point, frozen into `elisa-data-adapter.exe`
- `src/elisa-data-adapter.spec`: PyInstaller spec; its `name=` sets the exe and onedir name
  (`elisa-data-adapter`)
- `tests/`: pytest suite
  - `tests/fixtures/`: synthetic, privacy-safe sample PDFs (all data is fake, e.g.
    `Musterlabor`/`SAMPLE`). Any real-customer PDF corpus lives under
    `tests/fixtures/private/`, which is git-ignored and never committed. Tests that need a
    PDF skip automatically when the fixture is absent, so `pytest` still runs clean.
- `installer/elisa-data-adapter.iss`: Inno Setup script that packages the build into a
  self-contained offline `setup.exe` (see below)
- `installer/elisa-data-adapter-online-setup.iss`: Inno Setup script for the *online*
  installer/updater: a payload-free exe that checks GitHub for releases, lets you pick a
  version (defaults to latest), and downloads + runs the offline installer above
- `scripts/`: standalone dev tools (e.g. `inspect_access.py`, an Access-DB ODBC inspector)

### Setup
Dependencies are managed with [uv](https://docs.astral.sh/uv/) via `pyproject.toml`/`uv.lock` (Python 3.13, pinned in `.python-version`).
```powershell
uv sync
```
This creates/updates `.venv` with the runtime deps (`pymupdf`, `pyodbc`) plus dev deps (`pytest`, `pyinstaller`).

### Running without building the exe
```powershell
uv run src\launcher.py --dry-run "<pdf path>"          # opens the UI
uv run src\launcher.py --console --dry-run "<pdf path>" # old text output
```
`--dry-run` swaps in an in-memory `RecordingRepository`, so no database is touched. Without it, the
tool connects to the hardcoded Access DB path above. `--console` skips the window and prints the
report to stdout (the tests use this path). Or run `uv run pytest` for the full test suite.

Exit codes: `0` success, `1` a known error occurred (e.g. unparseable PDF, message printed to
stdout), `2` bad usage (no PDF path given).

### Building the exe (64-bit)
```powershell
cd src
uv run pyinstaller elisa-data-adapter.spec --noconfirm
```
Output: `src\dist\elisa-data-adapter\elisa-data-adapter.exe` (+ `_internal\`). Verified as AMD64 (PE header `machine=0x8664`).

### Building the installer
`installer\elisa-data-adapter.iss` wraps the build above into a single `setup.exe`. Needs
[Inno Setup 6](https://jrsoftware.org/isdl.php) (`choco install innosetup`), and the PyInstaller
build must already exist in `src\dist\`:
```powershell
& "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe" /DMyAppVersion=0.3.0 installer\elisa-data-adapter.iss
```
Output: `installer\elisa-data-adapter-setup-v0.3.0.exe`. Omitting `/DMyAppVersion` produces a
`0.0.0-dev` build, which is fine for testing the installer itself.

#### Online installer / updater
`installer\elisa-data-adapter-online-setup.iss` builds a small, version-independent
`elisa-data-adapter-online-setup.exe`. It embeds no payload; at runtime it queries the public
GitHub Releases API, lets you pick a version (defaulting to the latest stable release), and
downloads + runs the offline `setup.exe` for that version. It needs no `/DMyAppVersion`:
```powershell
& "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe" installer\elisa-data-adapter-online-setup.iss
```
Requires Inno Setup **6.1+** (uses the built-in download support). The GitHub API call uses the
`WinHttp` COM object, so no third-party plugins are needed. Handy switches (both optional, and
combinable with `/VERYSILENT` for an unattended update):
- `/VERSION=0.3.0`: install this exact version instead of the latest (for rollback).
- `/FORCE=1`: reinstall even if the target version is already installed.

The release workflow builds and attaches this exe to every GitHub Release, so
[`releases/latest`](https://github.com/Tok1cz/elisa-data-adapter/releases/latest) always carries a
current copy.

Notes on the offline script:
- `AppId` is a fixed GUID. It is how Windows tells an upgrade apart from a second parallel
  install. Never regenerate it.
- The install directory is `C:\Program Files\ELISA Data Adapter` (`{commonpf64}`, the real 64-bit
  Program Files) and the directory page is hidden, because the Access VBA front end hardcodes that
  path. `UsePreviousAppDir=no` makes pre-1.0 installs (which lived at `C:\Synch\pdf_elisa_reader_v1`)
  relocate here on upgrade, and an `[InstallDelete]` entry removes that stale old directory.
- `[InstallDelete]` also wipes `_internal\` before copying, so files dropped between versions don't
  linger as orphans.
- Setup requires admin (Program Files is writable only by administrators). The installed exe still
  runs as the normal user afterwards.
- `ArchitecturesAllowed=x64compatible` restricts setup to 64-bit Windows (required by both
  `{commonpf64}` and the 64-bit Access ODBC driver).
- Setup warns if the 64-bit Access ODBC driver is missing, but lets you continue.

### Creating a release
Releases are automated with [release-please](https://github.com/googleapis/release-please), driven
by [Conventional Commit](https://www.conventionalcommits.org/) messages. You never bump the version
or write a tag by hand for a normal release.

**The normal flow:**
1. Land your changes on `main` using Conventional Commit messages:
   - `fix: ...` → patch bump (`0.3.0` → `0.3.1`)
   - `feat: ...` → minor bump (`0.3.0` → `0.4.0`)
   - `feat!: ...` or a `BREAKING CHANGE:` footer → major bump (`0.3.0` → `1.0.0`)
   - `chore:`, `docs:`, `ci:`, `test:`, `refactor:` → no release on their own
2. `release-please.yml` opens (and keeps updating) a **Release PR** that bumps `version` in
   `pyproject.toml` and updates `CHANGELOG.md` from those commits. Nothing is released yet.
3. When you're ready, **merge the Release PR**. release-please then creates the `vX.Y.Z` tag and
   GitHub Release, and the build job packages the installer and attaches the assets (below).

The `commit-msg` hook in `.githooks/` loosely validates the message format locally (recognised
types: `feat fix docs style refactor perf test build ci chore revert`, with an optional `(scope)`
and `!` for breaking changes). It only checks the subject prefix. Wording, length and
capitalisation of the description are up to you. Enable it once per clone (same command as below):
`git config core.hooksPath .githooks`.

The version number is computed from commits, so it always matches the tag. The guardrails against
mismatched tags still apply to the manual fallback below.

**Manual fallback (rarely needed):** you can still cut a release by hand: update `version` in
`pyproject.toml`, commit, then push a matching tag (e.g. `git tag v0.4.0 && git push origin v0.4.0`).
A hand-pushed tag triggers `release.yml`, which runs the same build. Tags must follow
`vMAJOR.MINOR.PATCH` (optionally `-prerelease`, e.g. `v1.2.3-rc.1`) and match `pyproject.toml`'s
`version`. This is enforced in two places:
- Locally, by the `pre-push` hook in `.githooks/` (once enabled), which rejects a `git push` of a
  malformed tag before it leaves your machine. Enable once per clone:
  ```powershell
  git config core.hooksPath .githooks
  ```
- In CI: `tag-check.yml` fails any pushed tag that doesn't match the format, and the build rejects
  tags that don't match `pyproject.toml`'s `version` or don't point to a commit on `main`.

Either route runs the same reusable build (`build-release.yml`): it runs the tests, builds the
Windows executable, packages it with Inno Setup, and attaches three assets to the GitHub Release:
- `elisa-data-adapter-online-setup.exe`: the online installer/updater, and what you hand to the
  lab. Version-independent, so its name never changes.
- `elisa-data-adapter-setup-v0.1.1.exe`: the self-contained offline installer for this specific
  version (also the payload the online installer downloads).
- `elisa-data-adapter-v0.1.1-win64.zip`: the raw build output, for troubleshooting or hand-placing
  a build without running setup.

Historical note: builds used to require a 32-bit Python (a separate `py32` conda env) because Access/pyodbc was 32-bit at the time. That is no longer the case.

## Contributing
- Changes go through a PR (no direct pushes to `main`).
- AI coding assistants are welcome. Use capable/current models (e.g. at least GPT-5, Claude Sonnet 4.5+).
- Never commit private data (PDFs, customer/lab data, credentials, etc.). This repo is headed public, so keep it clean.

## License
Released under the [GNU Affero General Public License v3.0 or later](LICENSE).
© 2026 Konstantin Todte.

This project depends on [PyMuPDF](https://pymupdf.readthedocs.io/), which is
licensed under AGPL-3.0. Because the distributed application is a combined work
with PyMuPDF, the project as a whole is licensed under the AGPL-3.0.

