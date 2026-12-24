# VOID Tools

[![CI](https://github.com/zenixx5678/void-tools/actions/workflows/ci.yml/badge.svg)](https://github.com/zenixx5678/void-tools/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/zenixx5678/void-tools?include_prereleases&sort=semver)](https://github.com/zenixx5678/void-tools/releases/latest)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Platform: Windows](https://img.shields.io/badge/platform-Windows%2010%20%7C%2011-0078D6.svg)](#requirements)

**VOID Tools** is a PC control center in a single window: safe cleanup, live system metrics and rule-based file
sorting. It merges the ideas of two projects — *Silent PC Optimizer* ("care") and *Smart Downloads Sorter* ("flow") —
into one native Windows application.

![Dashboard](screenshots/dashboard.png)

## Features

| Section | What it does |
| --- | --- |
| **Overview** | Live metrics: CPU, RAM, system disk, uptime, all drives, top processes by memory, a 0–100 system health score and recent operations. |
| **Cleanup** (Optimization) | Safe cleanup: temporary files older than a configurable age, thumbnail cache, recycle bin, DNS cache flush. Scan and preview the size first, then confirm. |
| **Sorting** | Sorts files in a folder (Downloads by default) into categories defined by rules. You first see a plan (what goes where), then confirm, then files are moved. Any sort can be undone. |
| **Rules** | Rule editor: category, destination folder, extensions, keywords, regular expressions, minimum/maximum file size. |
| **Automation** | Scheduled auto-sorting, launch at Windows sign-in, minimize to tray. |
| **Journal** | Unified history of sorts, cleanups and undos with a type filter. The last sort can be undone from here as well. |
| **Settings** | Default folder, date subfolders, real file type detection by magic bytes, temp file age threshold, confirmations, data location. |

The app is built around a simple contract: every mutating action goes **plan → preview → confirmation → apply → journal → undo**
(where possible). There are no "registry cleaners", service tweakers or other risky operations. Nothing is sent over the network.

### Cleanup safety

- In `%TEMP%`, only files **older** than the configured number of hours are deleted (24 h by default); fresh files are never touched.
- Thumbnail cache cleanup removes only `thumbcache_*.db`; `iconcache_*` is left alone.
- The recycle bin is **not checked by default** and is emptied only on explicit request.

### File sorting

- Incomplete and service files are ignored: `*.crdownload`, `*.part`, `*.tmp`, `Thumbs.db`, `desktop.ini`, `~$*` and others.
- Existing files are never overwritten on name conflicts: the moved file gets a `_1`, `_2`, … suffix.
- PDFs that match no other rule fall into the "PDF by default" rule.
- `sort_by_date` adds a subfolder such as `2026-12`.
- `content_detection` detects the real type by magic bytes (for example, a renamed PNG); Office containers (docx/xlsx/pptx) are not overridden.
- Undo moves files back to their original location; if the place is already taken by another file, nothing is overwritten.

![Sorting](screenshots/flow.png)

## Download

Grab the latest `VOID Tools.exe` from the [Releases page](https://github.com/zenixx5678/void-tools/releases/latest).
It is a single portable executable (about 38 MB) — no installation required. The brand icon is generated from `icon.png`.

> The user interface is currently in Russian. An English localization is planned.

### Command-line arguments

| Argument | Purpose |
| --- | --- |
| `--portable` | store data in the `data` folder next to the exe (a `portable.flag` file next to the exe does the same) |
| `--data-dir PATH` | use a custom folder for `settings.json`, `rules.json`, `journal.json` |
| `--minimized` | start minimized to the system tray (used by autostart) |
| `--version` | print the version and exit |

By default data lives in `%APPDATA%\VOID Tools`.

## Screenshots

> Screenshots show the Russian UI.

| | |
| --- | --- |
| ![Cleanup](screenshots/care.png) | ![Rules](screenshots/rules.png) |
| ![Automation](screenshots/automation.png) | ![Journal](screenshots/journal.png) |
| ![Settings](screenshots/settings.png) | |

## Requirements

- Windows 10 or Windows 11, x64
- Python 3.10+ (tested on 3.13) — only to run from source or build

## Run from source

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run_void.py
```

## Tests

```powershell
.\.venv\Scripts\python.exe -m pip install pytest
.\.venv\Scripts\python.exe -m pytest tests -q
```

- Unit tests: configuration, journal, rules, sorter (plan/apply/undo, name conflicts, PDF rules, date folders, magic-byte detection), cleaner and formatters.
- GUI integration tests (`tests/test_gui_integration.py`): real Qt event loop, navigation, full sort + undo cycle, cleanup, auto-sorting, settings propagation, rule dialog validation.

## Build

```powershell
powershell -ExecutionPolicy Bypass -File scripts\build.ps1
```

The script installs build dependencies, regenerates the resources (`assets/icon.png`, `assets/void.ico`, `assets/check.png`,
`assets/chevron.png` from `icon.png`) and builds `dist\VOID Tools.exe` with PyInstaller (onefile, windowed, no UPX).
Pushing a `v*` tag also triggers the [release workflow](.github/workflows/release.yml), which builds the exe on a clean
Windows runner and uploads it to the GitHub Release.

## Project structure

```
icon.png                    source icon (1254×1254)
run_void.py                 entry point for running from source and for the PyInstaller build
scripts/make_assets.py      generates icon.png, void.ico, check.png, chevron.png
scripts/build.ps1           builds the exe
scripts/screenshot.py       dev helper: takes screenshots of every page
src/voidtools/
  config.py                 settings (settings.json, atomic writes, recovery from corrupt files)
  journal.py                operation journal (journal.json)
  rules.py                  sorting rules (rules.json), 20 default rules
  sorter.py                 plan building, applying and undoing sorts
  cleaner.py                cleanup categories, scanning, cleaning
  system_info.py            metrics, drives, processes, autostart, Explorer integration
  paths.py                  data and resource locations
  app.py, __main__.py       application startup
  ui/
    theme.py                palette and global QSS
    widgets.py              Card, Pill, Glyph, TitleBar, Worker, ConfirmDialog, Page
    main_window.py          main window: sidebar, tray, toasts, auto-sorting
    pages/                  dashboard, care, flow, rules, automation, journal, settings
tests/                      pytest: unit and GUI integration tests
.github/workflows/          CI and release pipelines
```

## Limitations of version 1.0.0

- The interface is Russian-only (English localization is deferred).
- Not implemented: duplicate finder, encryption, disabling services, blocking Windows Update, browser history cleanup, cloud features and AI suggestions.

## License

[MIT](LICENSE) © 2026 zenixx5678
