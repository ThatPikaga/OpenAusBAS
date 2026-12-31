# Changelog

## 0.12.1

### Fixed

- The app reported version 0.11.0 even when newer, so the in-app updater kept
  offering the same update. The version string now matches the release.
- The release fails if the app's version string and `pyproject.toml` disagree.

## 0.12.0

Mobile companion: 0.9.1 (build 11), see `mobile/CHANGELOG.md`.

### Fixed (desktop data safety)

- Sync is bound to the ledger, provider, account and remote file it last synced.
  A different ledger, account or server gets the conflict prompt instead of an
  overwrite of the cloud copy. The remote copy is backed up before any overwrite.
- Import never overwrites an existing ledger and validates the source first.
  A failed open reopens the previous ledger.
- Backups get unique names; bulk delete makes one backup and one transaction.
- Downloads must be valid `.qbs` files before they replace the ledger.
- Pending SQLite journals are recovered before a ledger is read or replaced.
- Multi-step database writes run in transactions.
- Edits made during an upload are detected.
- The category editor resets when you switch worksheets.

### Fixed (reports and BAS)

- The G1 "includes GST" answer is Yes in the Monthly dialog and both PDFs.
- Profit and Loss and Expense Categories count only the business-use share of
  each expense.
- Monthly reports read day-first dates such as `16/08/2024`.
- HTML exports get the `.html` extension.
- The Wages dropdown lists employees you have added.

### Changed

- Release tags may carry a prerelease suffix (for example `v0.12.0-rc1`).
- The F-Droid flavour APKs are no longer attached to the GitHub release;
  F-Droid builds its own from source.

## 0.11.0

### Added

- **Unified monorepo:** the Flutter mobile companion app now lives in `mobile/`
  in the same repository, with a shared README, CI and release pipeline.
- **Multi-platform release pipeline:** tag-driven GitHub Actions matrix builds
  Windows MSI + portable ZIP, macOS DMG, Linux AppImage/deb/rpm/Flatpak/tar.gz,
  FreeBSD pkg/tar.gz, static web ZIP and Android APKs, generates `SHA256SUMS.txt`,
  optionally signs packages and publishes everything in one release.
- **Package-aware in-app updater:** verifies `SHA256SUMS.txt` before installing
  and can self-update from AppImage, `.deb`/`.rpm`, Flatpak, DMG, MSI/portable,
  FreeBSD `.pkg` and legacy packages.
- **More colour themes:** Rose, Forest, Nord and Amber, each with light and dark
  palettes and matching icon sets.
- **Icon contrast fixes:** Classic icons stand out against the selected nav
  button; High Contrast uses black on yellow icons consistently.
- **README and docs rework:** desktop and mobile sections, asset download
  tables, screenshots, verification steps and release pipeline documentation.

### Fixed

- Consolidated shared helpers across the theme, UI, tables, PDF and records
  modules and reduced duplicated code.

## 0.10.0

### Added

- **Repeating entries with clearer dropdowns:** the Income, Expense and Wages
  New panels now use **Repeats** (Never, Daily, Weekly, Monthly), **Repeats
  Every** interval dropdowns (1-7 Days, Week-6 Weeks, Month-6 Months) and a
  **Repeats Until** calendar picker. When Repeats is Never, the interval and
  end-date fields are blank and disabled.
- **Wage withholding types and W4 no-ABN withholding:** wages now record
  **PAYG Tax Withheld**, **Withheld No ABN** and **Withheld Other**.
  Withheld No ABN amounts flow into **W4** (withheld from payments with no ABN
  quoted), PAYG Tax Withheld flows into **W2**, Withheld Other flows into
  **W3**, and **W5** is W2 + W3 + W4.
- **My BAS Form profiles:** a per-worksheet **My BAS Form** picker on the BAS
  tab (Show All Options, Simpler BAS, Form A, C, D, F, U, V, W and X). Fields
  a chosen form does not use are hidden on screen and in exports, while totals
  still count them, and the choice is saved in the `.qbs` file.
- **QuickBAS-style GST option cards:** Option 1 figures (G1-G11), Option 2
  annual-report explanation, and Option 3 GST instalment fields **G21**,
  **G22**, **G23** and **G24** with a reason-code dropdown, help dialog, Save
  button and automatic G23 calculation when left at zero. Option 3 is read-only
  on the Annual view.
- **Redesigned Monthly dialog:** a QuickBAS-style month-tab dialog running
  July to June with **GST Summary** and **PAYG Withholding** cards for the
  selected month, an IMPORTANT note, and **Export PDF** for the monthly report.
- **New QuickBAS-style BAS PDF:** rewritten BAS PDF layout with the business
  header, GST, PAYG and wages columns, amounts owing/owed and payment or
  refund sections. Fields follow **My BAS Form**, the GST option and the
  quarter. A branded OpenAusBAS footer shows the version, print time and
  GitHub address; the monthly PDF uses the same branding.
- **ATO rate update progress and status:** checking the ATO rate table now
  streams progress in a progress bar with a **Checking ATO rates...** status,
  then shows a green **Up to Date** tick on success (with checked date) or an
  error on failure.
- **Distinct syringe icon for Data Health:** the Data Health tab now has a
  syringe/medical icon in the navigation row.
- **Desktop/mobile parity:** these BAS form profiles, GST option cards,
  withholding types, repeating-entry controls and monthly summaries match the
  companion mobile app's BAS workflow and `.qbs` data.
- **One-line source installers:** `packaging/install-linux.sh`,
  `packaging/install-macos.sh` and `packaging/install-windows.ps1` install the
  latest OpenAusBAS source with Python/PySide6, create/update a virtual
  environment and add a launcher/shortcut. `packaging/install-omarchy.sh
  --release` now delegates to the Linux source installer while keeping its
  local build workflow. Added `packaging/RELEASE_BODY.md` for releases.

### Changed

- **Lighter release workflow:** pushing a `v*` tag now runs only a lightweight
  release job that builds the demo `.qbs` and publishes the release notes plus
  install scripts, without starting the OS-specific PyInstaller build matrix.
  OS builds remain available by manual `workflow_dispatch`.
- **README downloads and installation:** rewritten around the per-OS one-line
  source installers with plain-language beginner steps, environment override
  documentation and a developer build-from-source guide. No OS-specific
  binaries are advertised for this release.
- **Tutorial and screenshots** updated for the BAS form picker, GST option
  cards, W4 withholding, repeats dropdowns, monthly dialog, QuickBAS-style PDF
  and the green ATO rate status.
- Version bumped to 0.10.0.

## 0.9.0

### Added

- **BAS sheet replaces the Calculator tab:** the BAS tab is now a paper-style
  sheet with a period bar (Annual, Q1-Q4, Monthly), a sidebar, GST and PAYG
  cards, owe and owed summaries, a payment-or-refund strip, **Edit** buttons
  for the extras (5A opens the PAYG instalment settings), **Copy summary**,
  **Export BAS PDF**, **Export BAS HTML**, **Export CSV** and a Monthly summary
  dialog with its own PDF.
- **Income, Expenses and Wages share one records layout:** a top strip with
  All/Q1-Q4, a category or employee dropdown, search with highlighting and a
  **Filter** toggle, a New/Edit entry panel, a sortable table (click a header to
  sort, click again to reverse) and a **TOTAL** / **FILTERED** footer.
- **Batch edit and multi-select:** select several income or expense rows with
  Shift or Ctrl and change only the fields you fill in (blank fields stay
  unchanged). **Delete This Entry** removes the selected row, or **Delete N
  Entries** removes several after confirmation.
- **TSV output:** **Export TSV** on the records tabs, **TSV** in the Reports
  Export menu, and `.tsv` files from the `export` command.

### Changed

- **Records exports match the visible rows:** **Export PDF**, **Export CSV**
  and **Export TSV** on the Income, Expenses and Wages tabs write exactly the
  rows on screen, respecting the period, category or employee filter, search
  text and displayed order.
- **Reports Export menu** offers PDF, CSV, TSV and HTML for the report on
  screen.
- **PDF footers** read `Page N of M` and the PDF spacing is fixed.
- **Updated the in-app guided tutorial** to 23 steps: the BAS sheet, the new
  records layout and filters, batch edit and Delete This Entry, visible-rows
  exports, and the Reports Export menu.
- Refreshed all README screenshots for the BAS sheet, the records tabs and the
  monthly summary. Stale screenshots are removed by `tools/make_screenshots.py`.

### Removed

- **Calculator tab removed:** the BAS sheet works from your records and stored
  extras, so there is no separate scratch panel any more. The Calculator
  screenshot and README section are gone.
- **Full export removed from Reports:** use the Export menu for the report on
  screen, or the records tab exports for the visible rows.

## 0.8.0

### Added

- **Redesigned single top navigation row:** one clean row replaces the old
  worksheet toolbar and tab strip. **Worksheets** is the opening page and sits
  at the far top-left, followed by **Categories**, **Income**, **Expenses**,
  **Wages**, **BAS**, **Calculator**, **Data Health** and **Reports**, with the
  OpenAusBAS watermark at the top-right. The active worksheet is shown in the
  status bar, and all worksheet management now lives only on the Worksheets
  page.
- **Full-page Worksheet Manager:** the **Worksheets** page is a polished
  manager with a **WORKSHEET MANAGER** header, a **Show All** / **Hide
  Completed** segmented toggle and **Import .qbs**. Its left sidebar switches
  between **New** (New Business, Tax Year, A.B.N. with live checksum, GST %,
  Cancel/Save), **Duplicate** (source worksheet, New Tax Year, **Copy Income
  and Expense Categories**, Cancel/Save) and **Edit** (business details). The
  right table shows **Created**, **Business Name**, **Tax Year**, **ABN** and
  **GST** with icon actions: **Open** (blue folder, activates the worksheet
  and switches to the BAS tab), **Done** (green check to mark completed or
  reopen), **Edit** (orange pencil) and **Delete** (red bin, with row counts,
  confirmation, a timestamped backup and clearing the active view when
  needed). Double-clicking a row opens it, **Hide Completed** filters the
  list, and creating or duplicating a worksheet works even with zero
  worksheets.
- **Detailed transaction report views:** the Reports tab now includes
  **Income Transactions**, **Expenses Transactions** and **Wages Transactions**
  with a full-year or quarter picker, full transaction columns and a bold
  Totals row.
- **Full export:** the Reports tab's **Full export** button exports all three
  detailed transaction types combined into one PDF or CSV for the selected
  period, with section headings and totals.
- **Detailed styled PDF/CSV/HTML exports:** Reports exports use styled detailed
  tables with business name/ABN headers, aligned columns, totals, footers and
  page numbers where applicable; data-tab Export PDF/CSV now exports the exact
  rows currently visible (respecting the Period filter, search text and
  displayed row order) in the detailed transaction layout.

### Fixed

- **Row Delete now removes the highlighted row** on the Income, Expenses and
  Wages tabs (late-binding fix), and the redundant **Edit** buttons were
  removed from those toolbars in favour of double-clicking a row to edit.
- **Deleting the last worksheet clears every view immediately** and shows the
  no-worksheet banner/state with worksheet actions disabled as safe no-ops.
- **New worksheet works from zero worksheets**, and worksheet state bugs around
  create/duplicate/edit/activate/delete were fixed.
- **Reports hide unused categories and employees** that have no activity in the
  selected period.

### Changed

- Updated the in-app guided tutorial to 22 steps covering the single top
  navigation row (Worksheets top-left), the redesigned full-page Worksheet
  Manager (New/Duplicate/Edit sidebar, Show All/Hide Completed, Import .qbs
  and Open/Done/Edit/Delete row actions), double-click editing and row Delete,
  detailed transaction reports and Full export, visible-filter tab exports,
  the Google Drive conflict chooser and updates.
- Refreshed all README screenshots (including a redesigned `worksheets.png`)
  and rewrote the README for the single navigation row, full-page Worksheet
  Manager, detailed exports and Reports transaction views.
- Version bumped to 0.8.0.

## 0.7.2

### Added

- **Google Drive conflict chooser:** when both this device and Google Drive
  have changed since the last sync (or on first connect with data on both
  sides), the desktop app now asks which copy to keep instead of silently
  choosing by modified time. The dialog shows each copy's modified time and
  size (human-readable) with **Use this device (upload)** and **Use Google
  Drive (download)** buttons, plus a safe default **Not now** option. The copy
  that is not kept is saved as a timestamped backup in `backups/` before
  anything is uploaded or replaced; choosing **Not now** leaves local data,
  Drive data and the sync state untouched, and choosing Google Drive reloads
  the open workbook after validating the downloaded database. This prompt is
  wired into startup sync, **Sync now**, and automatic upload-after-edits.

### Changed

- Version bumped to 0.7.2.


## 0.7.1

### Fixed

- Packaged builds now use the bundled **certifi** CA store for HTTPS requests,
  so Google Drive sign-in/sync, GitHub update checks and `rules.json` updates
  verify TLS correctly even when the packaged Python cannot find the system CA
  bundle.

### Added

- **In-depth desktop tutorial and help:** the first-run tour is now a 20-step,
  chapter-based guided walkthrough with rich formatted text, a scrollable help
  card, progress/chapter labels, keyboard controls (Back/Next/Skip/Done, arrow
  keys and Esc), accessibility labels and spotlights on real widgets. It covers
  first launch and data folders, worksheets, categories, income/expenses/wages,
  repeating entries and duplicate checks, every BAS field and extras, Data
  Health, Calculator, Reports and exports, backups, Google Drive sync, Settings
  and updates. It still auto-shows once, stores `tutorial_seen`, and can be
  replayed from **Settings → Tutorial**. The README now includes a tutorial
  screenshot.

### Changed

- Overhauled **README.md**: downloads are listed at the top for every platform
  and mobile PWA, with per-OS install instructions, an in-depth feature/help
  guide, data and update details, FAQ and troubleshooting. Added the Calculator
  and tutorial screenshots to the screenshot gallery.
- Removed the remaining legacy product-comparison wording from the Calculator
  description and docs; the Calculator is described as a classic BAS/GST/PAYG
  calculator panel.
- Version bumped to 0.7.1.

## 0.7.0

### Added

- **First-launch tutorial** for the desktop app: a themed coach-mark tour
  highlights the workbook, entry, BAS, calculator, reports and settings areas
  with Next/Back/Skip, remembers it has been seen, and can be replayed from
  **Settings → Tutorial**.
- **Automatic update checking and in-app updates**: on launch the app checks
  GitHub releases quietly, compares versions, and shows a prompt with release
  notes when a newer build exists. **Update now** downloads the right asset for
  the current OS/architecture and installs/relaunches it (Linux tar.gz, Windows
  exe helper swap, macOS app bundle); source runs or read-only installs fall
  back to opening the release page.
- **macOS release artifacts**: `OpenAusBAS-macOS-<arch>.dmg` (drag to
  Applications) and `OpenAusBAS-macOS-<arch>.zip` (containing
  `OpenAusBAS.app`), alongside Windows `.exe` and Linux `.tar.gz` builds,
  including arm64 runners where available.
- Release builds now bundle the Google authentication libraries that cloud sync
  imports lazily, and local builds can inject OAuth credentials from
  `OPENAUSBAS_GOOGLE_CLIENT_ID` / `OPENAUSBAS_GOOGLE_CLIENT_SECRET`. Sign-in
  requests `openid` + `userinfo.email` so the connected account email is shown,
  forces the Google account chooser, and times out abandoned sign-ins.

### Changed

- Renamed user-visible branding back to **OpenAusBAS** (window title,
  watermark, settings, welcome/help text, PDF metadata, CLI description).
  Existing `~/Documents/OpenAusBAS` data, config folder and Google token/sync
  state are preserved, and older QSettings values migrate automatically.
- Release artifacts and installs now use the `OpenAusBAS` name
  (`OpenAusBAS-Windows-<arch>.exe`, `OpenAusBAS-Linux-<arch>.tar.gz`,
  `OpenAusBAS-macOS-<arch>.zip` / `.dmg`), with `~/.local/opt/openausbas` on
  Linux and compatibility links for existing `OpenAusBAS-Desktop` installs.
- Version bumped to 0.7.0.

## 0.6.0

### Added

- **Possible-duplicate confirmation** for income, expenses, wages and
  categories across add, edit and inline/repeating entry. When a matching
  entry already exists (same date, category/employee and amount, or same
  category name and type), the app shows the existing entry's date, name and
  amount and asks whether to add the duplicate anyway. Receipt duplicate
  detection is unchanged.
- More themes/layouts: **Ocean** (cool blue/teal), **Sunset** (warm
  amber/terracotta), **Violet** (purple/slate with gold) and **High Contrast**
  (accessible black/white/yellow with stronger borders), alongside Classic,
  Emerald and Compact. All have light and dark variants.
- Independent **UI styles** — Rounded (default), Flat, Sharp and Outlined —
  layered over the active theme/layout.
- Selectable **Qt widget style** in Appearance settings (System default plus
  any styles exposed by Qt's `QStyleFactory`, such as Fusion or Windows).
- Single-click **Sign in with Google** in **Settings → Cloud Backup**: opens
  Google sign-in and the account chooser in the system browser using the
  app's own OAuth desktop client (loopback PKCE flow), then finishes in the
  app. End users no longer see or enter a Client ID or Client secret.

### Changed

- Removed the user-entered Client ID/Client secret fields from the Cloud
  Backup tab; tokens from earlier releases remain valid.
- Added bundled app OAuth configuration (`assets/google_oauth.json`) with
  environment-variable overrides and legacy QSettings fallback. Release builds
  inject credentials from repository secrets; unconfigured builds show a
  clear developer-facing message instead of asking end users for a client ID.
- Appearance settings now show all seven themes/layouts, UI style and Qt
  widget style, with a larger dialog so every control and hint stays visible.
- Version bumped to 0.6.0.

## 0.5.0

### Added

- Optional Google Drive backup/sync using your own Google OAuth desktop
  client ID/secret (shared `openausbas-sync.qbs` appdata file with mobile
  OpenAusBAS). Automatic pull before opening the file at launch, automatic
  upload of a consistent SQLite snapshot after data changes, manual Sync now,
  Disconnect, and timestamped conflict copies in `backups/`.
- Settings dialog (gear button in the bottom bar) with Appearance, Sound and
  Cloud Backup tabs.
- Three UI layouts independent of light/dark: Classic (default), Emerald
  (modern green & gold with larger radii/padding) and Compact (denser, smaller
  text), persisted between launches.
- Subtle tap/success/delete sound effects using PySide6 QtMultimedia, with a
  Sound effects toggle and a silent fallback on headless/audio-less systems.

### Changed

- Renamed the desktop app to **OpenAusBAS-Desktop** across window titles,
  first-run prompts, packaging artifacts, launchers and docs; version bumped to
  0.5.0. Existing `~/Documents/OpenAusBAS` data, config.json home choice,
  theme/layout settings and token paths are preserved.
- Migrated the desktop GUI and tooling to PySide6 and refreshed the app icon
  to the dark blue & gold kangaroo-head/Southern Cross design shared with
  mobile OpenAusBAS.
- Packaging now produces `OpenAusBAS-Desktop-*` artifacts, installs to
  `~/.local/opt/openausbas-desktop` and uses an `OpenAusBAS-Desktop` desktop
  entry/executable.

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
- Redesigned BAS Calculator as a classic BAS/GST/PAYG calculator panel: GST and
  PAYG panels, amounts-you-owe / amounts-the-ATO-owes summaries,
  payment-or-refund total, and the full WET/LCT/FBT/fuel-credit/PAYG instalment
  field set.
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
