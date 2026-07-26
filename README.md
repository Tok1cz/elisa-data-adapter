# elisa-data-adapter
Reads IDEXX and Biochek ELISA PDF reports and writes their data into an MS Access database via ODBC.

This is the public development repo. It contains source and tests only — no customer
data, deployment staging, or historical build snapshots.

## Requirements
- Windows only (uses the Microsoft Access ODBC driver).
- Bitness of the Access Database Engine must match the built exe (64-bit, see below).
- The target database path is hardcoded: `C:\synch\Server DB.accdb` (`DB_PATH` in `cli.py`).
- The database must contain the `LaborbefundT` table (`TABLE_NAME` in `models.py`) with the
  columns expected by the report layout being inserted (see `COLUMNS_BIG`/`COLUMNS_SMALL`/`COLUMNS_MULTI`).

## Supported report kinds
The report layout is auto-detected per page (`detection.py`); no user input is required.
- `biochek` / `biochek_multi_flock` — BioChek reports, single or multi-flock
- `idexx_small_font`, `idexx_big_font`, `idexx_titer_groups` — IDEXX report variants

A page that matches none of these raises `UnknownReportKind`.

## Layout
- `src/elisa_data_adapter/` — the package (`cli`, `service`, `parsers`, `repository`, ...)
- `src/py_elisa_reader.py` — launcher entry point, frozen into the exe (kept under this
  name/`.spec`/exe on purpose — the Access VBA front end hardcodes
  `pdf_elisa_reader_v1\py_elisa_reader.exe`)
- `src/py_elisa_reader.spec` — PyInstaller spec
- `tests/` — pytest suite
  - `tests/fixtures/` — currently empty; test PDFs are being reworked as
    privacy-safe/synthetic fixtures (tracked separately). Tests that need a PDF skip
    automatically when the fixture is absent, so `pytest` still runs clean.
- `installer/elisa-data-adapter.iss` — Inno Setup script that packages the build into a
  `setup.exe` (see below)
- `scripts/` — standalone dev tools (e.g. `inspect_access.py`, an Access-DB ODBC inspector)

## Setup
Dependencies are managed with [uv](https://docs.astral.sh/uv/) via `pyproject.toml`/`uv.lock` (Python 3.8, pinned in `.python-version`).
```powershell
uv sync
```
This creates/updates `.venv` with the runtime deps (`pymupdf`, `pyodbc`) plus dev deps (`pytest`, `pyinstaller`).

## Running without building the exe
```powershell
uv run src\py_elisa_reader.py --dry-run "<pdf path>"
```
`--dry-run` swaps in an in-memory `RecordingRepository`, so no database is touched. Without it, the
tool connects to the hardcoded Access DB path above. Or run `uv run pytest` for the full test suite.

Exit codes: `0` success, `1` a known error occurred (e.g. unparseable PDF — message printed to
stdout), `2` bad usage (no PDF path given).

## Building the exe (64-bit)
```powershell
cd src
uv run pyinstaller py_elisa_reader.spec --noconfirm
```
Output: `src\dist\py_elisa_reader\py_elisa_reader.exe` (+ `_internal\`). Verified as AMD64 (PE header `machine=0x8664`).

## Building the installer
`installer\elisa-data-adapter.iss` wraps the build above into a single `setup.exe`. Needs
[Inno Setup 6](https://jrsoftware.org/isdl.php) (`choco install innosetup`), and the PyInstaller
build must already exist in `src\dist\`:
```powershell
& "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe" /DMyAppVersion=0.3.0 installer\elisa-data-adapter.iss
```
Output: `installer\elisa-data-adapter-setup-v0.3.0.exe`. Omitting `/DMyAppVersion` produces a
`0.0.0-dev` build, which is fine for testing the installer itself.

Notes on the script:
- `AppId` is a fixed GUID. It is how Windows tells an upgrade apart from a second parallel
  install — never regenerate it.
- The install directory is hardcoded to `C:\Synch\pdf_elisa_reader_v1` and the directory page is
  hidden, because the Access VBA front end hardcodes that path.
- `[InstallDelete]` wipes `_internal\` before copying, so files dropped between versions don't
  linger as orphans.
- Setup requires admin (`C:\Synch` inherits the drive root's ACL, where standard users are
  read-only). The installed exe still runs as the normal user afterwards.
- Setup warns if the 64-bit Access ODBC driver is missing, but lets you continue.

## Creating a release
Tags must follow `vMAJOR.MINOR.PATCH` (optionally `-prerelease`, e.g. `v1.2.3-rc.1`) and
match the `version` in `pyproject.toml`. This is enforced in two places:
- Locally, by the `pre-push` hook in `.githooks/` (once enabled, see below) — rejects a
  `git push` of a malformed tag before it leaves your machine.
- In CI: `tag-check.yml` fails any pushed tag that doesn't match the format, and
  `release.yml` additionally rejects tags that don't match `pyproject.toml`'s `version`
  or that don't point to a commit on `main`.

Enable the local hook once per clone:
```powershell
git config core.hooksPath .githooks
```

To cut a release:
1. Update `version` in `pyproject.toml`, commit the change, and push the commit.
2. Create and push a matching tag. For example, version `0.1.1` requires tag `v0.1.1`:
  ```powershell
  git tag v0.1.1
  git push origin v0.1.1
  ```

Pushing the tag triggers the GitHub Actions release workflow, which runs the tests, builds the
Windows executable, packages it with Inno Setup, and attaches two assets to the GitHub Release:
- `elisa-data-adapter-setup-v0.1.1.exe` — the installer, and what you hand to the lab.
- `py_elisa_reader-v0.1.1-win64.zip` — the raw build output, for troubleshooting or hand-placing
  a build without running setup.

Historical note: builds used to require a 32-bit Python (a separate `py32` conda env) because Access/pyodbc was 32-bit at the time — no longer the case.

## Deployment (Access front end)
1. Install the 64-bit Microsoft Access Database Engine (`AccessDatabaseEngine_X64.exe`) if not
   already present. One-time, per machine.
2. Download `elisa-data-adapter-setup-vX.Y.Z.exe` from the
   [latest release](https://github.com/Tok1cz/elisa-data-adapter/releases/latest) and run it.
   Confirm the UAC prompt; there is nothing to choose. It installs to
   `C:\Synch\pdf_elisa_reader_v1` and replaces any previous version in place.

   Being unsigned, the download will draw a SmartScreen "unknown publisher" warning —
   *More info → Run anyway*.
3. Updating is the same step: run the newer installer. No need to uninstall first.
4. Rolling back is also the same step: run an older release's installer.
5. The installed version is listed under Windows *Apps & features* as "ELISA Data Adapter",
   which is also where it can be uninstalled.
6. The Access button runs the exe with the selected PDF's path (VBA, `Application.FileDialog` → `WScript.Shell.Run`):
   ```vb
   wsh.Run "cmd.exe /S /K C:\Synch\pdf_elisa_reader_v1\py_elisa_reader.exe " & path, windowStyle, waitOnReturn
   ```

## Contributing
- Changes go through a PR (no direct pushes to `main`).
- AI coding assistants are welcome — use capable/current models (e.g. at least GPT-5, Claude Sonnet 4.5+).
- Never commit private data — PDFs, customer/lab data, credentials, etc. This repo is headed public, so keep it clean.

## Report entry conventions (for lab staff)
- Fields are separated by `;`.
- Belegnummer goes after `Lab.-Nr.`; Kennzeichnung is `Stall <space> Nr`.
- For "large" PDFs, `Firma:` must hold the Belegnummer, e.g. `443/23`.
- `Krankheit` must be filled in completely.
- Required positions: Datum, Stallnummer, Probenanzahl, Krankheit.
- Problems: send the PDF plus a screenshot of the error to the maintainer.

## Contributing
Open a pull request with your change and ping the maintainer for review before merging.

