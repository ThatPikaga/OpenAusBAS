# Changelog

## 0.4.0

### Fixed

- Button icons (Add, Edit, Delete, Cancel, Save, PDF, CSV and the toolbar
  actions) now follow the theme and turn light in dark mode.
- File and folder pickers always use the light dialog style, so filenames stay
  readable when the app is in dark mode.
- Category table header space follows the active theme instead of staying white.

### Changed

- CI keeps the Python 3.9 job but runs it on `ubuntu-22.04`, where setup-python
  can still provide 3.9; 3.11 and 3.13 stay on the latest Ubuntu runner.
- Release builds cover Linux and Windows while GitHub's macOS runners are
  unavailable; macOS remains available via `packaging/build-macos.sh`.

## 0.3.0

### Added

- Light and dark themes with a half-moon/half-sun switch in the bottom-right
  corner. The choice is remembered between launches.
- Redesigned BAS Calculator matching the QuickBAS layout: GST and PAYG panels,
  amounts-you-owe / amounts-the-ATO-owes summaries, payment-or-refund total, and
  the full WET/LCT/FBT/fuel-credit/PAYG installment field set.
- "Does G1 include GST?" Yes/No switch in the calculator.

### Changed

- The Calculator tab now uses a dedicated calculator icon.
- Calculator cards and reports follow the active theme instead of hard-coded
  light colours.

## 0.2.0

### Fixed

- Annual BAS figures now always equal the sum of the four quarters, including
  worksheets that mix GST instalment options.
- GST option 3 (instalment amount) is included in annual totals instead of
  disappearing when only some quarters use it.
- Editing a transaction now merges the existing row before recalculating GST,
  so a note-only edit no longer wipes `gst` / `nett_gst`.
- The worksheet GST rate (including legacy fractional rates) is used for
  income/expense GST instead of a hard-coded 10%.
- Opening a non-SQLite file renamed to `.qbs` raises a clear error and the GUI
  shows a warning instead of a traceback.
- Annual reports exclude rows whose dates fall outside the worksheet year.
- Money rounding uses `Decimal` with `ROUND_HALF_UP`.

### Added

- ABN modulus-89 checksum in the new-worksheet dialog and CLI list.
- BAS Calculator tab with live workings, validation and PDF/copy export.
- Data Health tab listing unplaceable rows, negative amounts, 0% business use
  and missing categories, with an annual-vs-quarters reconciliation banner.
- `rules.json` `checked_on` date, async launch-time update check, a manual
  "Check now" button and an amber stale-rates banner.
- PDF metadata, Flate compression, "Page X of Y" footers, ABN checksum line,
  rules date and BAS reconciliation.
- CI workflow (ruff, tests on Python 3.9/3.11/3.13, demo verification, README
  links) and tagged releases that attach demo data.
- Per-OS install commands that fetch the latest GitHub release, including a
  no-build `install-omarchy.sh --release` path.
- `pyproject.toml`, regression tests for the fixes, and SQLite-API backups
  before destructive edits.

### Changed

- Display labels say "Net GST" (the database column stays `nett_gst`).
- Demo workbook ABN changed to the ATO's checksum-valid sample 51 824 753 556.
- The generated macOS `.icns` is no longer committed; the build regenerates it.
