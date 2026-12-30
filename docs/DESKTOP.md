# OpenAusBAS Desktop

<p align="center">
  <img src="../open_ausbas/assets/icon_256.png" width="96" alt="OpenAusBAS app icon: gold kangaroo head with Southern Cross stars on a deep blue-teal rounded square">
</p>

An independent desktop companion for Australian BAS, GST and PAYG records. OpenAusBAS Desktop
reads, edits and calculates an Australian Business Activity Statement from your own `.qbs` file
— offline-first, no telemetry, optional Google Drive backup, for Windows, macOS, Linux and
FreeBSD.

**Main repository:** [OpenAusBAS README](../README.md) · **Mobile app:**
[mobile/README.md](../mobile/README.md) · **Downloads:**
[main Downloads section](../README.md#downloads)

## Downloads

Get the latest packaged build for Windows, macOS, Linux or FreeBSD from the
[latest release](https://github.com/ThatPikaga/OpenAusBAS/releases/latest). File names, the full
OS/architecture matrix, package install commands, `SHA256SUMS.txt` checks and signing notes are in
the [main Downloads section](../README.md#downloads). The [latest release](https://github.com/ThatPikaga/OpenAusBAS/releases/latest)
also attaches `OpenAusBAS-demo.qbs` — an invented demo workbook for trying the app.

The one-line source installers below remain a fallback for any supported desktop and for source
installs. They fetch the latest OpenAusBAS source from GitHub, create a private Python virtual
environment, install the dependencies and add a launcher or shortcut. They do not need
administrator/root rights. The scripts are short and readable before you run them:
[`packaging/install-linux.sh`](../packaging/install-linux.sh),
[`packaging/install-macos.sh`](../packaging/install-macos.sh) and
[`packaging/install-windows.ps1`](../packaging/install-windows.ps1).

### One-line installers

**Linux** (Omarchy/Arch, Debian/Ubuntu, Fedora and other desktops):

```bash
curl -fsSL https://raw.githubusercontent.com/ThatPikaga/OpenAusBAS/master/packaging/install-linux.sh | sh
```

Installs the source and virtual environment to `~/.local/opt/openausbas` (or `$XDG_DATA_HOME/openausbas`), creates the launcher `~/.local/bin/OpenAusBAS` and adds `~/.local/share/applications/openausbas.desktop`. Needs `python3` with its venv module; no root password is needed.

**macOS** (Apple Silicon and Intel):

```bash
curl -fsSL https://raw.githubusercontent.com/ThatPikaga/OpenAusBAS/master/packaging/install-macos.sh | sh
```

Installs the source and virtual environment to `~/.local/opt/openausbas`, creates the launcher `~/.local/bin/OpenAusBAS` and a minimal `~/Applications/OpenAusBAS.app`. Needs `python3`; if it is missing, install Apple's Command Line Tools with `xcode-select --install`.

**Windows** (PowerShell):

```powershell
irm https://raw.githubusercontent.com/ThatPikaga/OpenAusBAS/master/packaging/install-windows.ps1 | iex
```

Installs the source and virtual environment to `%LOCALAPPDATA%\Programs\OpenAusBAS`, creates `OpenAusBAS.cmd` (using `pythonw.exe` when available) and a Start Menu shortcut. Needs Python 3.9 or newer; if Python is missing the script shows a `winget` command and the python.org download link.

Each installer is safe to re-run to update or repair the installation. The first run downloads PySide6 and the other dependencies (about 200 MB), so it needs an internet connection; later runs reuse the virtual environment. By default the scripts install the latest `master` source. To install a specific release tag or a local source archive/folder:

```bash
# Linux or macOS: pin a tag (the leading "v" is optional)
curl -fsSL https://raw.githubusercontent.com/ThatPikaga/OpenAusBAS/master/packaging/install-linux.sh | OPENBAS_VERSION=v0.11.0 sh
# Or install from a local source .tar.gz/.tgz/.zip or folder
curl -fsSL https://raw.githubusercontent.com/ThatPikaga/OpenAusBAS/master/packaging/install-linux.sh | OPENBAS_SOURCE="$PWD/OpenAusBAS.tar.gz" sh
```

```powershell
# Windows PowerShell
$env:OPENBAS_VERSION = "v0.10.0"       # optional tag override
$env:OPENBAS_SOURCE = "C:\path\OpenAusBAS-master.zip"  # optional local zip or folder
irm https://raw.githubusercontent.com/ThatPikaga/OpenAusBAS/master/packaging/install-windows.ps1 | iex
```

Other optional overrides: `OPENBAS_INSTALL_DIR` chooses the install folder on all platforms, `OPENBAS_BIN_DIR` chooses the launcher folder on Linux/macOS, and `OPENBAS_PYTHON` chooses the system Python used to make the virtual environment.

### Install instructions by platform (source fallback)

**Not technical? Start here.** If a packaged build from the [main Downloads section](../README.md#downloads)
is not available for your computer, pick your platform below and follow the numbered steps. You
only need to copy and paste one line.

#### Windows (most PCs)

1. Install Python 3 if you do not already have it: open PowerShell and run `winget install -e --id Python.Python.3.12`, or download Python from [python.org](https://www.python.org/downloads/windows/) and tick **Add python.exe to PATH**.
2. Open the Start menu, type **PowerShell**, and open **Windows PowerShell**.
3. Copy and paste this line, then press Enter:
   ```powershell
   irm https://raw.githubusercontent.com/ThatPikaga/OpenAusBAS/master/packaging/install-windows.ps1 | iex
   ```
4. Wait for it to finish (the first run downloads PySide6). Then open **OpenAusBAS** from the Start menu, or run `%LOCALAPPDATA%\Programs\OpenAusBAS\OpenAusBAS.cmd`.
5. On first launch, choose a data folder or click **Open existing .qbs**. To try the app first, download `OpenAusBAS-demo.qbs` from the [latest release](https://github.com/ThatPikaga/OpenAusBAS/releases/latest) and open it.

#### Mac

1. Open **Terminal** (Applications → Utilities) and type `python3 --version`, then press Return. If Python is missing, type `xcode-select --install` and finish the installer (or install Python 3 from [python.org](https://www.python.org/downloads/macos/)). This works on both Apple Silicon and Intel Macs.
2. Copy and paste this line into Terminal, then press Return:
   ```bash
   curl -fsSL https://raw.githubusercontent.com/ThatPikaga/OpenAusBAS/master/packaging/install-macos.sh | sh
   ```
3. Wait for it to finish. No admin password is needed.
4. Open **OpenAusBAS** from your home **Applications** folder (`~/Applications/OpenAusBAS.app`), or type `OpenAusBAS` in Terminal.
5. On first launch, choose a data folder or click **Open existing .qbs**. `OpenAusBAS-demo.qbs` from the [latest release](https://github.com/ThatPikaga/OpenAusBAS/releases/latest) is a safe invented workbook to try.

#### Linux (Ubuntu, Mint, Fedora, Omarchy/Arch and most others)

1. Make sure Python 3 and its venv module are installed: Omarchy/Arch `sudo pacman -S python`; Ubuntu/Debian `sudo apt install python3 python3-venv`; Fedora `sudo dnf install python3`.
2. Open a terminal and paste this line, then press Enter:
   ```bash
   curl -fsSL https://raw.githubusercontent.com/ThatPikaga/OpenAusBAS/master/packaging/install-linux.sh | sh
   ```
3. Wait for it to finish, then open **OpenAusBAS** from your app launcher/menu, or run `OpenAusBAS` (or `~/.local/bin/OpenAusBAS`).
4. On first launch, choose a data folder or click **Open existing .qbs**. To try the demo first, download `OpenAusBAS-demo.qbs` from the [latest release](https://github.com/ThatPikaga/OpenAusBAS/releases/latest).

The install itself does not need root; `sudo` is only for installing Python/venv if your system does not have them. On Omarchy/Arch, `curl -fsSL https://raw.githubusercontent.com/ThatPikaga/OpenAusBAS/master/packaging/install-omarchy.sh | sh -s -- --release` does the same source install.

### Release packages and legacy builds

Current releases publish packaged builds for Windows, macOS, Linux and FreeBSD alongside the
source installers and `OpenAusBAS-demo.qbs`; see the [main Downloads section](../README.md#downloads)
for the exact filenames and install notes. Earlier releases may still have older `.exe`, `.dmg`,
`.zip` or `.tar.gz` assets on their release pages — those are legacy builds and may be unsigned or
ad-hoc signed. Use a current package, or the source one-liners above, instead.

### Mobile companion

The mobile app now lives in the same repository under [`mobile/`](../mobile/README.md). It opens
the same `.qbs` files and can sync with the desktop app through optional Google Drive backup
using the same hidden Drive file.

- **Hosted mobile web app (PWA):** <https://thatpikaga.github.io/OpenAusBAS/>
- **Mobile releases and downloads:** [OpenAusBAS releases](https://github.com/ThatPikaga/OpenAusBAS/releases/latest)
- **Mobile source and docs:** [`mobile/README.md`](../mobile/README.md)

### From source (developers)

Requires Python 3.9 or newer. Clone the repository and install PySide6, the Google auth libraries and certifi (see [`requirements.txt`](../requirements.txt)):

```bash
git clone https://github.com/ThatPikaga/OpenAusBAS.git
cd OpenAusBAS
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
./OpenAusBAS                       # macOS / Linux launcher
# or: .venv/bin/python -m open_ausbas.gui_qt
```

On Windows use `py -3 -m venv .venv`, `.venv\Scripts\python -m pip install -r requirements.txt`, then `.venv\Scripts\python -m open_ausbas.gui_qt`. Running from a checkout keeps its data root inside the checkout unless you choose another folder or set `OPEN_AUS_BAS_HOME`; the one-line installers keep data in `~/Documents/OpenAusBAS` (or the folder you choose).

## Contents

- [Downloads](#downloads)
- [What OpenAusBAS is](#what-openausbas-is)
- [Features at a glance](#features-at-a-glance)
- [Screenshots](#screenshots)
- [In-depth tutorial and help](#in-depth-tutorial-and-help)
- [Using the desktop app](#using-the-desktop-app)
  - [Worksheets and the single navigation row](#worksheets-and-the-single-navigation-row)
  - [Categories](#categories)
  - [Records tabs: layout, filters and totals](#records-tabs-layout-filters-and-totals)
  - [Income entries](#income-entries)
  - [Expenses](#expenses)
  - [Wages](#wages)
  - [Repeating entries and duplicate checks](#repeating-entries-and-duplicate-checks)
  - [BAS tab](#bas-tab)
  - [Data Health tab](#data-health-tab)
  - [Reports and exports](#reports-and-exports)
  - [Files, backups and data locations](#files-backups-and-data-locations)
  - [Cloud sync](#cloud-sync-google-drive-dropbox-and-nextcloud)
  - [Settings and appearance](#settings-and-appearance)
  - [Updates and the ATO rate table](#updates-and-the-ato-rate-table)
- [Command line](#command-line)
- [Build, test and release](#build-test-and-release)
- [Repo layout](#repo-layout)
- [Troubleshooting](#troubleshooting)
- [FAQ](#faq)
- [Legal and copyright](#legal-and-copyright)

## What OpenAusBAS is

OpenAusBAS is a desktop reader, editor and BAS calculator for `.qbs` data files. A `.qbs` file is a **plain SQLite 3 database** — your records are already open, portable and yours, but often the software that created the file is the only thing that can read it back. OpenAusBAS reads and edits that file directly and applies the ATO's published BAS arithmetic to your rows. It does not need a subscription, vendor account or internet connection for day-to-day work. The optional Google Drive, Dropbox or Nextcloud backup stays completely off until you connect it.

> [!WARNING]
> **Not tax advice, and it does not lodge anything.** The figures come from your entries and the rate table in [`rules.json`](../rules.json). Check every number against the ATO or your accountant before you submit — a stale rate table, a wrong GST treatment or an out-of-year date means an amended BAS and possibly penalties. There is no public ATO API for BAS lodgement, so OpenAusBAS never submits a BAS on your behalf.

```mermaid
flowchart LR
    qbs[".qbs file<br/>(SQLite 3)"] --> app["OpenAusBAS desktop"]
    rules["rules.json<br/>(bundled ATO rate table)"] --> app
    app --> bas["BAS figures<br/>G1 · 1A · 1B · W1–W5 · 8A · 9"]
    app --> out["PDF · CSV · TSV · HTML"]
    bas --> lodge["you lodge at myGov<br/>or with your accountant"]
```

## Features at a glance

- **Complete desktop workflow** — a single top navigation row (**Worksheets** first, then Categories, Income, Expenses, Wages, BAS, Data Health and Reports), a full-page Worksheet Manager, categories, income, expenses, wages, repeating entries, duplicate confirmation, Data Health checks, a paper-style BAS sheet, reports and exports, all on one `.qbs` file.
- **First-run interactive walkthrough and built-in help** — a non-blocking, 34-step chapter-based tutorial with a click-through spotlight scrim, an interactive help card, hands-on steps that wait for your own click on the real control, an animated fake pointer and click ripple, and rich scrollable text. The underlying app stays fully clickable while it is open. It shows once on first launch, remembers `tutorial_seen`, and can be replayed from **Settings → Tutorial**.
- **Light and dark themes, colour schemes, layouts and UI styles** — colour themes (Classic, Emerald, Ocean, Sunset, Violet, Rose, Forest, Nord, Amber and High Contrast) each with full light and dark variants, independent layouts (Classic, Compact and Spacious) and UI styles (Rounded, Flat, Sharp and Outlined). Any colour theme combines with any layout, UI style and light/dark mode. Switched from the half-moon/sun button or Settings, and remembered per user. Qt styling follows the system default.
- **Duplicate confirmation** — adding or editing an income, expense, wage or category that matches an existing entry shows the existing date, name and amount and asks whether to keep the duplicate anyway, including inline and repeating entries.
- **Subtle sound effects** — optional click, success and delete sounds, toggled in Settings → Appearance and silent on headless/audio-less machines.
- **BAS sheet** — a paper-style layout with a period bar (Annual, Q1–Q4, Monthly), a per-worksheet **My BAS Form** picker (Show All Options, Simpler BAS, Form A/C/D/F/U/V/W/X) that hides unused fields on screen and in exports while still counting them, QuickBAS-style GST option cards (Option 1 figures, Option 2 annual-report explanation, Option 3 G21–G24 instalment amounts with auto-worked G23, help and Save), GST and PAYG cards, owe and owed summaries, **Edit** buttons for the extras (including PAYG instalment settings), a payment-or-refund strip, copy summary, a month-tab Monthly dialog with its own PDF, PDF/HTML/CSV export and an ATO rate check with progress bar and green ✓ Up to Date status.
- **Full-page Worksheet Manager** — one worksheet per business per financial year, managed only from the opening **Worksheets** page at the far top-left of the single navigation row. The header shows **WORKSHEET MANAGER** with a **Show All** / **Hide Completed** segmented toggle and **Import .qbs**; the sidebar switches between **New**, **Duplicate** and **Edit** modes (New business, Tax year, A.B.N. with live checksum, GST %, Cancel/Save; duplicate source, New Tax Year and **Copy Income and Expense Categories**; edit business details). The right table lists **Created**, **Business Name**, **Tax Year**, **ABN** and **GST** with icon actions: **Open** (blue folder, activates the worksheet and switches to the BAS tab), **Done** (green check to mark completed or reopen), **Edit** (orange pencil) and **Delete** (red bin, with row counts, confirmation, a timestamped backup and clearing the active view when needed). Double-clicking a row opens it, **Hide Completed** filters the list, and the status bar always names the active worksheet. New worksheets clone table columns so the file stays compatible with other BAS software.
- **Categories** — income, expense and employee lists with GST, business-use %, capital and super defaults. Renaming a category updates every matching transaction in that worksheet; deleting a category leaves transactions intact.
- **Records tabs** — Income, Expenses and Wages share one layout: All/Q1–Q4, a category or employee dropdown, search with highlighting and a Filter toggle, a TOTAL/FILTERED footer, sortable headers, a New/Edit entry panel with **Clear**/**Add** or **Cancel**/**Update**, **Delete This Entry**, batch edit (blank fields stay unchanged) and Shift/Ctrl multi-select. The **Notes** column at the far right is sized to the longest note in the table (at least the remaining window width), so long notes are shown in full and the table scrolls sideways rather than cutting them off.
- **Reports** — summary reports for income, expenses, wages, superannuation or profit & loss (monthly, quarterly or annual; GST inclusive, GST exclusive or GST only; unused categories and employees hidden), plus detailed **Income Transactions**, **Expenses Transactions** and **Wages Transactions** views with totals. Every report exports from one **Export** menu as PDF, CSV, TSV or HTML.
- **Exports that match what you see** — the Income, Expenses and Wages tabs export the exact visible rows (respecting the period, category or employee filter, search text and displayed order) as detailed transaction PDF, CSV or TSV files with business name/ABN headers, full columns, a totals row and page footers reading `Page N of M`.
- **BAS** — quarterly or annual: G1, G2, G3, G10, G11, 1A, 1B, W1–W5, 5A and 5B, 6A and 6B, 7, 1C–1F, 7C and 7D, 8A, 8B, 9, GST Option 2 explanation and GST Option 3 G21–G24 instalments, plus a super estimate at the financial year's rate in `rules.json`; the My BAS Form picker filters optional fields, the Monthly view runs July–June, and the BAS PDF follows the selected form with OpenAusBAS footer branding.
- **Data Health** — the syringe-icon tab lists unplaceable/out-of-year rows, negative amounts, 0% business use, missing categories/employees and annual-vs-quarters differences.
- **Data safety** — the Python API is read-only by default; the GUI opens a file for editing and writes a timestamped SQLite snapshot to `backups/` before the first change and before destructive edits.
- **Optional cloud sync** — back up and sync your `.qbs` between desktop and mobile through Google Drive, Dropbox or Nextcloud; no OpenAusBAS server and no Client ID/secret fields for end users.
- **Built-in updater** — checks GitHub releases quietly on launch and shows release notes. **Update now** detects the operating system and architecture, downloads the matching release package, verifies its SHA-256 against the release's `SHA256SUMS.txt` before installing, then restarts and keeps your data. If the system cannot be detected a small picker asks once and remembers the answer in `user-device.json`; source installs and failures offer **Open release page**. No telemetry.
- **Portable HTTPS trust** — OpenAusBAS uses the certifi CA store, so Google sign-in/sync, update checks and rate-table updates verify TLS on Linux, Windows and macOS.
- **Local by default** — no analytics, no telemetry and no ATO API. The only network calls are the optional cloud sync you connect, the GitHub release update check and the `rules.json` update check.

## Screenshots

All screenshots use invented demo data for **Kangaroo Coast Coffee Roasters** and a checksum-valid sample ABN. They are generated at 1400×820 by `tools/make_screenshots.py` and are listed in `docs/screenshots/`.

### Main screens

<table>
  <tr>
    <td width="50%"><img src="screenshots/bas-sheet.png" alt="BAS sheet with My BAS Form picker, QuickBAS GST option dropdown, PAYG card with W4, owe and owed summaries, payment or refund strip and green Up to Date rate status"><br><sub><b>BAS sheet</b> — My BAS Form picker, GST option, PAYG/W4 card, owe/owed summaries, payment or refund and ✓ Up to Date rate status</sub></td>
    <td width="50%"><img src="screenshots/reports.png" alt="Detailed Income Transactions report with totals and the Export menu"><br><sub><b>Reports</b> — summary and detailed transaction views with the Export menu</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="screenshots/worksheets.png" alt="Redesigned full-page Worksheet Manager with Show All/Hide Completed toggle, Import .qbs, New/Duplicate/Edit sidebar and worksheet table with action icons"><br><sub><b>Worksheet Manager</b> — full-page New/Duplicate/Edit sidebar, row actions, Hide Completed and Import .qbs</sub></td>
    <td width="50%"><img src="screenshots/categories.png" alt="Categories tab with income, expense and employee lists"><br><sub><b>Categories</b> — GST flag, business use %, super %</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="screenshots/records-income.png" alt="Income tab with period filter, category dropdown, search, export buttons, records table, New entry panel with Weekly Repeats Every 2 Weeks and Repeats Until calendar, and TOTAL footer"><br><sub><b>Income</b> — period and category filters, new repeat frequency/interval dropdowns, search, New/Edit panel and TOTAL footer</sub></td>
    <td width="50%"><img src="screenshots/records-expenses.png" alt="Expenses tab with business use percentage and repeat controls blank while Repeats is Never"><br><sub><b>Expenses</b> — business use %, capital vs non-capital, repeats blank while Never</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="screenshots/records-wages.png" alt="Wages tab with employee filter, Withheld Type dropdown showing Withheld No ABN, repeat interval dropdowns, PAYG and superannuation columns and TOTAL footer"><br><sub><b>Wages</b> — employee filter, Withheld Type including No ABN/Other, repeat dropdowns, super and TOTAL footer</sub></td>
    <td width="50%"><img src="screenshots/tutorial.png" alt="In-app interactive tutorial step highlighting a control with a non-blocking spotlight, chapter label, progress and rich help text"><br><sub><b>Tutorial</b> — the non-blocking interactive walkthrough with spotlight, card, fake pointer and hands-on steps</sub></td>
  </tr>
</table>

### Dialogs

<table>
  <tr>
    <td width="50%"><img src="screenshots/dialog-first-run.png" alt="Welcome dialog asking where to keep BAS data"><br><sub><b>First run</b> — choose where your data lives</sub></td>
    <td width="50%"><img src="screenshots/dialog-new-worksheet.png" alt="New worksheet details with business name, ABN, tax year and GST rate"><br><sub><b>New worksheet</b> — business name, ABN, tax year and GST rate</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="screenshots/bas-monthly.png" alt="Monthly dialog with July to June month tabs, IMPORTANT note, GST Summary and PAYG Withholding cards and Export PDF"><br><sub><b>Monthly dialog</b> — July–June month tabs, GST Summary and PAYG Withholding cards, and Export PDF</sub></td>
    <td width="50%"><img src="screenshots/dialog-category.png" alt="Add category dialog"><br><sub><b>Add category</b> — defaults for GST and business use</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="screenshots/dialog-settings.png" alt="Settings dialog with theme, layout, UI style and sound choices"><br><sub><b>Settings</b> — theme, layout, UI style and sound</sub></td>
    <td width="50%"><img src="screenshots/dialog-cloud.png" alt="Settings Cloud Backup tab with optional Google Drive controls"><br><sub><b>Cloud backup</b> — optional Google Drive sync with Sign in with Google</sub></td>
  </tr>
</table>

### Exports

<table>
  <tr>
    <td width="50%"><img src="screenshots/export-pdf.png" alt="Exported BAS PDF page with QuickBAS-style sections and OpenAusBAS footer showing version, print time and GitHub URL"><br><sub><b>PDF</b> — QuickBAS-style BAS layout with field filtering and OpenAusBAS branded footer</sub></td>
    <td width="50%"><img src="screenshots/export-html.png" alt="Exported BAS HTML page"><br><sub><b>HTML</b> — one self-contained file</sub></td>
  </tr>
</table>

## In-depth tutorial and help

The desktop app includes a built-in interactive guided walkthrough that doubles as a compact user guide. It is not a slideshow of marketing copy: each step targets the real control on the main window, switches to the relevant tab, explains what the fields mean and how they flow into the BAS, and on hands-on steps waits for you to click the highlighted control yourself. It is a practice run over the current worksheet and never edits, deletes or confirms worksheet records for you.

- **Non-blocking overlay and card** — the dimmed spotlight scrim is mouse-transparent and paints the cutout, glow, animated fake pointer and click ripple; the themed help card is a separate interactive sibling that only consumes clicks inside its own bounds and is positioned above, below or beside the spotlight target without covering it. You can keep using every navigation button, field and dialog in the app while the tour is open.
- **34 steps across 9 chapters**, the last being a wrap-up checklist: getting started and data folders, the single top navigation row with **Worksheets** at the far top-left and the active worksheet in the status bar, the full-page **Worksheet Manager** (header with **Show All**/**Hide Completed** and **Import .qbs**, sidebar **New**/**Duplicate**/**Edit** modes, table columns and **Open**/**Done**/**Edit**/**Delete** actions, double-click open and backup-on-delete), hands-on worksheet row selection, categories with New/Edit fields and Save/Delete guidance, income, expenses and wages with the New/Edit panel and entry fields, records filters, search, sort, footer totals and batch edit, visible-rows export buttons, repeating entries and duplicate checks, the BAS sheet with period buttons, My BAS Form picker and GST option cards, extras and the monthly month-tab dialog, Data Health, summary reports with period and mode controls, detailed transaction reports with the Export menu, visible-rows PDF/CSV/TSV exports, files and backups, cloud sync with its conflict chooser, Settings with Theme/Layout/UI style/About/Tutorial, and updates.
- **Hands-on and watch steps** — hands-on steps highlight a real target, demonstrate a pointer move and click ripple, then wait for your own mouse click (or keyboard activation) on the target; Next is disabled until you click it, a wrong click only shows a gentle hint pulse and still reaches the widget you clicked, and Back/Skip/Esc stay available. Watch/demo steps animate the pointer and click ripple and let you continue with Next. Destructive and modal actions (Delete, Add/Save, export save dialogs, Settings gear, Monthly, Edit amount dialogs) are demonstrated rather than forced.
- **Rich, scrollable help card** — each step uses headings, bullet lists, bold terms and paragraphs inside a height-limited scroll area, so longer explanations fit on small windows without pushing the buttons off-screen.
- **Clear navigation and keyboard use** — **Back**, **Next**, **Skip** and a final **Done** button, plus Left/Right and Esc keyboard controls (the event filter leaves typing, arrows and normal keys inside text fields, spin boxes, combos and tables alone). A chapter label, "Step X of Y" counter and progress bar show where you are.
- **Accessible and offscreen-safe** — buttons have tooltips and accessible names, the card and body expose accessibility labels for screen readers, and the scrim, card, interactions and fake-pointer/ripple animations work under `QT_QPA_PLATFORM=offscreen` for tests and CI.
- **Shown once, replayable any time** — the tour auto-shows after the first worksheet is created and stores `tutorial_seen` once dismissed. Replay it from **Settings → Tutorial** whenever you want a refresher.

The tutorial has a screenshot in [Screenshots](#screenshots): [`screenshots/tutorial.png`](screenshots/tutorial.png). The rest of this guide mirrors the same topics in text so you can read it offline or search it.

## Using the desktop app

### First launch and data folders

On first launch OpenAusBAS checks for an existing `.qbs` file. If there is none, a welcome dialog lets you:

- **Choose data folder...** — pick where the app keeps `data/`, `backups/` and `exports/`; the choice is saved in the OS config folder's `config.json`.
- **Use default folder** — use `~/Documents/OpenAusBAS` for the one-line source installs and packaged builds (or the checkout folder when running from a checkout).
- **Open existing .qbs** — copy an existing `.qbs` into `data/` and open it.
- **Quit** — exit without creating anything.

If no data file exists yet, OpenAusBAS creates `data/OpenAusBAS.qbs` and asks for your first worksheet. The root can always be overridden with the `OPEN_AUS_BAS_HOME` environment variable. Nothing is ever written inside the app bundle.

### Worksheets and the single navigation row

The desktop window has one top navigation row: **Worksheets** (the opening page and far-left button), then **Categories**, **Income**, **Expenses**, **Wages**, **BAS**, **Data Health** and **Reports**, with the OpenAusBAS watermark at the top-right. Clicking any button switches every page to that worksheet's business and financial year. The active worksheet's label, ABN and open/complete state are shown in the **status bar**.

All worksheet management happens on the full-page **Worksheets** page (**WORKSHEET MANAGER**):

- **Header:** the **WORKSHEET MANAGER** title, a **Show All** / **Hide Completed** segmented toggle, and an **Import .qbs** action. **Hide Completed** filters completed worksheets out of the table; **Show All** brings them back.
- **Left sidebar:** segmented **New**, **Duplicate** and **Edit** modes.
  - **New:** **New Business**, **Tax Year** (financial year ending 30 June, e.g. FY ending 2025 = 2024-25), **A.B.N.** (with a live green tick/red cross from the modulus-89 checksum — format only, not registration), **GST %** (default 10%), **Cancel** and **Save**. This works even when the file has zero worksheets. New worksheets clone table columns from an existing worksheet so other BAS software can still open the file.
  - **Duplicate:** choose a **Source worksheet**, **New Tax Year**, and whether to tick **Copy Income and Expense Categories** (income, expense and employee lists are copied; transactions are not), then **Cancel** or **Save**.
  - **Edit:** change the business name, ABN, tax year and GST rate in place without renaming tables or losing transactions, then **Cancel** or **Save**.
- **Right table:** columns **Created**, **Business Name**, **Tax Year**, **ABN** and **GST**, followed by four icon action columns per row:
  - **Open** (blue folder) activates the worksheet and switches to the **BAS** tab. Double-clicking any row also opens it. A newly created or duplicated worksheet becomes the active worksheet automatically.
  - **Done** (green check) toggles **Mark Completed** / **Reopen** for that worksheet.
  - **Edit** (orange pencil) selects the row and opens it in the sidebar's **Edit** mode.
  - **Delete** (red bin) shows how many income, expense, wage and category rows will be removed, asks for confirmation, and saves a timestamped backup in `backups/` before dropping the worksheet's tables. Deleting the active worksheet switches to a remaining one, or clears every view and shows the no-worksheet banner if none remain.
- **Import .qbs** lets you choose another file, copies it into `data/`, opens it and switches the window title to the new file. Your original file is untouched unless you import from the same path.

A worksheet's label is shown as `YYYY-YY  Business Name`; the status bar shows business, financial year, ABN and open/complete state.

### Categories

The **Categories** tab has a left-hand editor and three colour-coded tables: **INCOME**, **EXPENSE** and **EMPLOYEES**.

- Choose **Category Type** — Income, Expense or Employee — to show the fields that apply.
- **Category Name** / **Employee Name** is the display and matching name.
- **Includes GST** records whether an income or expense category normally carries GST. It is a reference default on the category.
- **Business Use %** (expense categories) prefills the Business Use value in the expense entry panel when that category is selected — handy for mixed-use phones, vehicles and home offices.
- **Capital Expense** (expense categories) marks a category that normally buys a capital asset; the actual expense entry type still decides whether it lands in G10 or G11.
- **Super %** (employee categories) stores a reference superannuation percentage for the employee. Actual super is entered on each wage, and the BAS tab shows its own estimate at the statutory rate in `rules.json`.
- Click a row to edit it; **Update** renames the category and updates every matching transaction row in that worksheet (income, expense or employee), reporting how many rows were renamed. **Delete Category** removes only the category after confirmation; existing transactions keep their old category text until edited.
- Adding or saving a category with the same type and normalised name as an existing one triggers a **Possible duplicate** confirmation showing the type. Edit mode excludes the row being edited.

### Records tabs: layout, filters and totals

**Income**, **Expenses** and **Wages** share one layout: a top strip, a records table with a footer, and an entry panel on the left.

- **Top strip:** **All**, **Q1**, **Q2**, **Q3** and **Q4** (All is the whole financial year; quarters run Jul-Sep, Oct-Dec, Jan-Mar and Apr-Jun). Next to them is a category dropdown (**All Categories**, or **All Employees** on Wages). On the right are **Search**, the **Filter** toggle and **Export PDF**, **Export CSV** and **Export TSV**.
- **Search** highlights every matching cell. Turn on **Filter** to hide the rows that do not match instead. **Esc** clears the search box.
- **Sort:** click a column header to sort ascending; click it again to sort descending.
- **Footer:** a **TOTAL** row adds up the money columns for the rows shown, beside an item count. While Filter is on and the search box has text, the row reads **FILTERED**.
- **Entry panel:** with nothing selected it is in **New** mode, with **Clear** and **Add** (the button reads **Add 3 Entries** when repeats will create several). Select one row and the panel switches to **Edit** mode, with **Cancel** and **Update**. **Delete This Entry** removes the highlighted row after confirmation.
- **Several rows:** select them with Shift-click or Ctrl-click. On Income and Expenses the panel becomes a batch edit: fill in only the fields you want to change, because **blank fields stay unchanged**. The delete button then reads **Delete N Entries**. Wages can be deleted in bulk but not batch-edited.
- **Double-click** a row to jump to its **Total** box in the panel.
- **Exports** follow the visible rows: the period, the category or employee dropdown, the search text and the displayed order all apply (see [Reports and exports](#reports-and-exports)).

### Income entries

The **Income** tab uses the records layout above.

- **Date**, **Category** (from income categories), **Type**, **Total** (GST-inclusive), the read-only **GST** box, **Notes** and the repeating controls. A preview line shows the net GST as you type.
- **Type** choices: **Income with GST** extracts GST from the total at the worksheet GST rate; **GST-Free Income** and **Export Income** record no GST.
- The table shows separate columns for income with GST, GST-free income, export income, income total, net GST, GST and notes.

### Expenses

The **Expenses** tab uses the same layout, with extra GST and business-use controls.

- **Type** choices: **Non-Capital Expense** (G11 after business use), **Capital Expense** (G10) and **GST-Free Expense** (excluded from G11 and 1B).
- **Includes GST** in the panel: leave it ticked when the total already contains GST; untick it to add GST at the worksheet rate. The preview shows GST, net amount and business cost.
- **Business Use %** sets the claimable share. Business cost is total × use%, and the GST credit used for 1B is scaled by the same percentage. Selecting a category with a default business-use % fills this field.
- The table shows Non-Capital, Capital, % Use, Business Cost, Net GST, GST Paid and Notes.

### Wages

The **Wages** tab uses the same layout, with **Employee** in place of **Category** and no business-use control. Each wage has:

- **Employee** — pick an existing employee or type a new name; **Date**.
- **Total Wages** — gross pay for that entry.
- **Withheld Type** — **PAYG Tax Withheld** counts toward W2; **Withheld No ABN** counts toward W4; **Withheld Other** counts toward W3 (legacy **Other Amounts Withheld** rows still count toward W3).
- **Amount Withheld** — the dollar amount withheld for that pay. The app does not calculate PAYG withholding tables; you enter the amount.
- **Superannuation** — the actual amount recorded for that entry. The BAS tab also appends a super estimate at the statutory rate from `rules.json` (total gross wages × rate), and the Superannuation report sums the amounts recorded here.
- **Notes** — optional text carried into exports.

### Repeating entries and duplicate checks

- Income, expense and wage New panels have **Repeats** (Never, Daily, Weekly, Monthly), **Repeats Every** (interval choices from 1 Day to 7 Days, Week to 6 Weeks or Month to 6 Months) and **Repeats Until** (a calendar picker). When Repeats is Never, Repeats Every and Repeats Until are blank and disabled. Adding creates each dated row up to a maximum of 500 occurrences.
- A **Possible duplicate** prompt appears when you add or edit an income, expense or wage matching an existing row with the same date, same category/employee (case-insensitive, trimmed) and amount within one cent, or a category with the same normalised name and type. The prompt shows the existing date, name and amount and defaults to No.
- Repeating batches check every generated date; skipped duplicates are counted in the status bar. Receipt duplicate detection is unchanged.

### BAS tab

The **BAS** tab is a BAS sheet laid out like the paper form. Every figure is calculated from the current worksheet's income, expense and wage rows and its stored extras. Transaction figures (G, W, 1A and 1B) are never typed in.

- **Period bar:** **Annual**, **Q1 Jul-Sep**, **Q2 Oct-Dec**, **Q3 Jan-Mar**, **Q4 Apr-Jun** and **Monthly**. Annual is deliberately the sum of the four quarterly calculations, so it always reconciles with the quarters. The **Edit** buttons work only for a quarter, not for Annual. **Monthly** opens the month-by-month dialog described below.
- **Sidebar:** the period, tax year, business name and ABN, the **My BAS Form** picker and quick tips. The picker offers **Show All Options**, **Simpler BAS** and **Form A/C/D/F/U/V/W/X**. Fields a form does not use are hidden on screen and left out of the PDF; totals still count them, and a muted note lists any hidden amounts that are not zero. The choice is saved per worksheet in the `.qbs`.
- **GST card:** the QuickBAS-style GST reporting option for the selected quarter, then the fields that option uses. **Option 1: Calculate GST and report quarterly** shows G1, G2, G3, G10 and G11. **Option 2: Calculate GST quarterly, report annually** replaces those lines with the annual-report explanation. **Option 3: Pay GST instalment amount quarterly** shows **G21** GST instalment, **G22** estimated GST for the year, **G23** varied amount and **G24** reason code, with a **?** help dialog and **Save**. Option 3 is read-only on Annual.
- **PAYG Tax Withheld card:** W1, W2, W4, W3 and W5 (W5 = W2 + W3 + W4).
- **Owe and owed summaries:** the amounts you owe the ATO (8A) and the amounts the ATO owes you (8B), each with its own **Edit** buttons for the extras.
- **Payment or refund strip:** asks *Is 8A more than 8B?* and shows **9**: positive is payable to the ATO, negative is a refund to you.
- **Actions:** **Export BAS PDF**, **Export BAS HTML**, **Copy summary** (every field as plain text on the clipboard) and **Export CSV**, all for the period on screen.
- **Monthly:** opens a QuickBAS-style dialog with **July to June month tabs** (year labels shown at either end), an **IMPORTANT** note that monthly reporting is separate from quarterly BAS, and two cards for the selected month: **GST Summary** (G1, Does G1 include GST?, G2, G3, G10, G11, 1A, 1B) and **PAYG Withholding** (W1, W2, W4, W3, W5). **Export PDF** saves the selected month as a `MONTHLY BAS REPORT`; **Done** closes it. It is read-only and for information only, not a monthly BAS lodgement.

The fields, as calculated:

- **G1 Total sales** — all income totals (taxable, GST-free and export).
  - **G2 Export sales** — income typed as Export Income.
  - **G3 Other GST-free sales** — income typed as GST-Free Income (not export).
  - **G10 Capital purchases** — business-use share of Capital Expense rows.
  - **G11 Non-capital purchases** — business-use share of non-capital expenses; GST-free expenses are excluded.
  - **1A GST on sales** — GST collected on taxable sales (GST-free and export sales carry none). With stored GST option 3, 1A is the G23/G21 instalment amount instead.
  - **1B GST on purchases** — GST on purchases scaled by business-use percentage; zero for GST-free expenses and under option 3.
  - **W1 Total salary and wages** — sum of wage amounts.
  - **W2 Amounts withheld from W1** — sum of withheld amounts whose type contains `PAYG`.
  - **W3 Other amounts withheld** — withheld amounts typed Withheld Other or legacy Other Amounts Withheld.
  - **W4 Withheld, no ABN quoted** — withheld amounts typed Withheld No ABN, plus any W4 extras row in the file.
  - **W5 Total withheld** — W2 + W3 + W4.
  - **5A PAYG income tax instalment** — taken from a stored 5A extras value, or derived from stored T1/T2/T3, T7, T8, T9 or T11 extras values.
  - **5B Credit from PAYG variation**.
  - **6A FBT instalment** and **6B Credit from FBT variation**.
  - **7 Deferred company instalment**.
  - **1C Wine equalisation tax**, **1D WET refundable**, **1E Luxury car tax**, **1F LCT refundable**.
  - **7C Fuel tax credit over-claim** (you owe), **7D Fuel tax credit** (the ATO owes you).
  - **8A Amounts you owe the ATO** — 1A + W5 + 5A + 6A + 7 + 1C + 1E + 7C.
  - **8B Amounts the ATO owes you** — 1B + 5B + 6B + 1D + 1F + 7D.
  - **9 Payment or refund** — 8A − 8B; positive means payable, negative means refundable.
- **Extras and Edit buttons:** amounts that are not calculated from rows are saved per quarter in the worksheet's `extras` table in the `.qbs` file. Press **Edit** to save W4, 1C, 1E, 6A, 7, 7C, 1D, 1F, 5B, 6B or 7D for the selected quarter. Setting 0 clears an amount. The Option 3 instalment fields G21, G22, G23 and G24 are edited inline in the GST card and saved with **Save**; G23 is worked out from G22 (25/50/75/100% less earlier instalments) when left at 0, an explicit G23 wins, then G22, then G21. **Edit** on **5A** opens the PAYG instalment settings: **T7** (the instalment the ATO supplied), or **T8** (estimated tax for the year) and **T9** (the varied amount), plus the **T4** reason code. 5A uses T9 if set, then T8, then T7.
- **GST options:** Option 2 is saved for the quarter and replaces the G1–G11 lines on screen and in the PDF with the annual GST report explanation (the totals still calculate normally). Option 3 replaces 1A with the GST instalment (labelled **GST Instalment**) and leaves 1B blank; G24 stores the reason code and G21–G23 store the instalment amounts.
- **ATO rate row:** a `Check for ATO rate updates on launch` checkbox and **Check now** button fetch the project's `rules.json`. While checking, a progress bar and **Checking ATO rates…** status appear; success shows a green **✓ Up to Date** status (with the checked date in its tooltip) and failure shows an error instead of a tick. An amber banner warns when the bundled table's `checked_on` date is older than 365 days. This is not a live ATO API.
- **Exports:** **Export BAS PDF** writes a QuickBAS-style BAS statement with the business name, ABN, tax year and period header; GST, PAYG instalments, wages and withholding, amounts owing/owed and payment/refund sections; fields follow **My BAS Form**, the GST option and the quarter; and an OpenAusBAS branded footer shows the version, print time and GitHub address. **Export BAS HTML** writes a self-contained printable page; **Export CSV** lists each field's code, label and amount.
- **Disclaimer:** OpenAusBAS calculates and exports figures only. It **does not lodge with the ATO**. Verify every figure against the ATO or your accountant before submitting.

### Data Health tab

**Data Health** (the syringe/medical icon in the navigation row) shows a reconciliation banner and a table of issues for the current worksheet:

- **annual = sum of quarters ✓** or the number of differences, with each difference listed by field.
- Missing, unparseable or out-of-financial-year dates; negative amounts; expenses with 0% business use; income/expense rows with no category; wage rows with no employee.
- **Refresh** re-runs the checks after you edit data elsewhere. If nothing is wrong the table says so.

### Reports and exports

The **Reports** tab builds tables from the current worksheet, with summary reports and row-by-row transaction views:

- **Choose a report:** **Income**, **Expenses**, **Wages**, **Superannuation** and **Profit and Loss** are summaries. **Income Transactions**, **Expenses Transactions** and **Wages Transactions** list every row. Categories or employees with no activity in the selected period are hidden, so only used rows appear. Profit & Loss is always GST-exclusive and has its own period picker: Full year, Jul-Sep, Oct-Dec, Jan-Mar, Apr-Jun.
- **Summary periods:** Monthly (Jul–Jun with an Annual column), Quarterly or Annual.
- **Summary modes:** Inc. GST / Ex. GST / GST for income and expenses. For wages the modes are Inc. Tax / Ex. Tax / Tax, where Tax is the amount withheld. The mode buttons are disabled for Superannuation, which sums recorded super amounts. Bold rows mark totals; P&L shows Income, Total Income, Expenses, Total Expenses and Net Profit / Loss.
- **Transaction views:** each one has a Full year or quarter picker (Jul-Sep, Oct-Dec, Jan-Mar, Apr-Jun). Income shows Income with GST, GST Free Income, Export Income, Income Total, Income Net, GST Received and Notes; expenses show Non-Capital, Capital, % Use, Business Cost, Net GST and GST Paid; wages show Wage, Withheld Type, Withheld and Superannuation. A bold **Totals** row is appended.
- **Export menu:** the **Export** button offers **PDF**, **CSV**, **TSV** or **HTML** for the report on screen. Detailed reports use styled tables with business name and ABN headers, aligned totals, and page footers that read `Page N of M` in PDF.
- **Records-tab exports:** **Export PDF**, **Export CSV** and **Export TSV** on the Income, Expenses and Wages tabs save exactly the rows on screen. The period filter, the category or employee dropdown, the search text and the displayed order all apply, so the file matches the table. PDFs use the detailed transaction layout with business name and ABN header, full columns, a totals row and a page footer. TSV is tab-separated text for spreadsheets.
- **BAS exports** are on the [BAS tab](#bas-tab): PDF, HTML, CSV and the monthly PDF.
- Save dialogs start in `exports/`; you can pick any destination. CSV and TSV are plain text, HTML is self-contained and printable, and the PDF writer is dependency-free.

### Files, backups and data locations

```text
~/Documents/OpenAusBAS/        (or checkout folder when running from a checkout)
  data/                        working copy of the .qbs OpenAusBAS opens
  backups/                     timestamped snapshots and Drive conflict copies
  exports/                     PDF / CSV / TSV / HTML output (default save folder)
```

The OS config folder is:

- Linux: `~/.config/OpenAusBAS/`
- Windows: `%APPDATA%\OpenAusBAS\`
- macOS: `~/Library/Application Support/OpenAusBAS/`

It holds `config.json` (saved data-folder choice), `google_token.json` (user-only permissions when signed in) and `sync_state.json` (last synced remote timestamp/local hash). User preferences such as the colour theme, layout, UI style, light/dark mode, sound, cloud auto-sync, cloud email and `tutorial_seen` live in the OS settings store (`QSettings`). Older combined `layout` values (Emerald, Ocean, Sunset, Violet, High Contrast, Compact) are migrated automatically to the matching colour theme and layout, and the retired `qt_style` preference is ignored and removed.

- The first write to an existing `.qbs` makes a timestamped SQLite snapshot in `backups/` using SQLite's online backup API; destructive edits such as deleting a worksheet also snapshot first.
- Imported `.qbs` files are copied into `data/`; existing records never get moved into the app bundle.
- `OPEN_AUS_BAS_HOME` overrides the data root. `data/`, `backups/`, `exports/` and `*.qbs` are gitignored — never commit real records.
- The `.qbs` is ordinary SQLite, so you can inspect it yourself:

```text
$ sqlite3 ~/Documents/OpenAusBAS/data/OpenAusBAS.qbs ".tables"
bas
kangaroocoastcoffeeroasters2025_categories
kangaroocoastcoffeeroasters2025_expenses
kangaroocoastcoffeeroasters2025_extras
kangaroocoastcoffeeroasters2025_income
kangaroocoastcoffeeroasters2025_wages
preferences
```

### Cloud sync (Google Drive, Dropbox and Nextcloud)

Cloud backup is optional, off until you connect a provider, and uses the same hidden `openausbas-sync.qbs` as the mobile OpenAusBAS app, so desktop and phone can share one workbook. **There is no OpenAusBAS server.** Choose the provider in **Settings → Cloud Backup**:

- **Google Drive** — the hidden file lives in Drive's private `appDataFolder`; the desktop uses its own Google OAuth desktop client (public installed-app client; secret stays local).
- **Dropbox** — PKCE OAuth (app key only), file at `/OpenAusBAS/openausbas-sync.qbs`. Approve in the browser and paste the code Dropbox shows; access and refresh tokens stay in the `0600` config file.
- **Nextcloud** — WebDAV using your server URL, username and a Nextcloud app password; file at `OpenAusBAS/openausbas-sync.qbs` in your own Nextcloud. Credentials stay in a `0600` local file.

The sign-in credentials are stored locally with user-only (`0600`) permissions.

**End-user setup:**

1. Open **Settings → Cloud Backup** and pick Google Drive, Dropbox or Nextcloud.
2. For Google Drive click **Sign in with Google** and approve in the browser. For Dropbox click **Connect Dropbox**, approve in the browser and paste the code Dropbox shows. For Nextcloud enter the server URL, username and an app password, then click **Connect Nextcloud**.
3. Use **Sync now** for a full two-way check at any time, keep **Sync automatically** enabled to check the provider at launch before opening the `.qbs` and upload a consistent SQLite snapshot after data changes, and **Disconnect** to remove the local credential (your local data stays on the computer).

**Sharing with mobile:** install the mobile app or open the hosted PWA, choose the same provider and account, and connect sync. Both apps read/write the same hidden `openausbas-sync.qbs` in your own storage. Changes from one side arrive on the next launch or manual sync on the other.

**Conflicts and safety:** when both this device and the cloud copy have changed since the last sync (including a first connect with data on both sides), the app asks which copy to keep instead of choosing by modified time. The dialog shows both copies' modified times and sizes with **Use this device (upload)**, **Use <provider> (download)** and **Not now** (the safe default). The copy that is not kept is always saved first as a timestamped backup in `backups/`. **Not now** leaves local data, remote data and sync state untouched; choosing the cloud copy validates the downloaded `.qbs` database and reloads the open workbook after replacing the local file. The prompt appears at startup sync, **Sync now**, and automatic upload after edits when the remote copy also changed. The client secret is never logged. If cloud dependencies or the network are unavailable, the rest of the app keeps working offline.

**Publisher setup (one-time, for release builders):**

1. Create a Google Cloud project, enable the **Google Drive API**, and configure an OAuth consent screen requesting `drive.appdata`, `userinfo.email` and `openid`.
2. Create a **Desktop app** OAuth client.
3. Either edit `open_ausbas/assets/google_oauth.json` with the client ID and secret, or add GitHub repository secrets `GOOGLE_OAUTH_CLIENT_ID` and `GOOGLE_OAUTH_CLIENT_SECRET` so the release workflow injects them before packaging. Local builds and runs can also set `OPENAUSBAS_GOOGLE_CLIENT_ID` / `OPENAUSBAS_GOOGLE_CLIENT_SECRET` (or the `GOOGLE_OAUTH_*` pair).
4. For Dropbox, create a public PKCE app in the Dropbox App Console with App Folder access and `files.content.read` / `files.content.write` / `account_info.read` permissions; put its app key in `open_ausbas/assets/dropbox_oauth.json` or the repository secret `DROPBOX_APP_KEY` (local env `OPENAUSBAS_DROPBOX_APP_KEY` or `DROPBOX_APP_KEY`). No client secret is needed. Nextcloud needs no publisher credentials.

If no credentials are present the app shows a clear "Sign in with Google is not configured in this build" message instead of asking end users for a Client ID. Existing `~/Documents/OpenAusBAS` data, saved folder choices and tokens are preserved across upgrades.

### Settings and appearance

The gear button next to the light/dark switch opens **Settings**:

- **Appearance** — **Theme** (colour scheme): Classic (default), Emerald (green & gold), Ocean (blue & teal), Sunset (warm amber & terracotta), Violet (purple & slate with gold), Rose (blush & berry), Forest (pine & moss), Nord (frost & graphite), Amber (honey & sand) or High Contrast (black, white & yellow). **Layout** (spacing and metrics): Classic (default), Compact (denser, smaller text) or Spacious (roomier padding and larger text). **UI style**: Rounded (default), Flat, Sharp or Outlined. Theme, layout and UI style are independent of each other and of the light/dark mode, preview immediately, and Cancel restores the previous look. The **Sound effects** checkbox toggles subtle tap/success/delete sounds; sound is silent and safe when no audio device is available.
- **Cloud Backup** — provider picker (Google Drive, Dropbox, Nextcloud), connection status, provider fields/connect button, **Sync automatically**, **Sync now** and **Disconnect**.
- **About** — version (`OpenAusBAS <version>`), open-source MIT licence with a clickable GitHub link, clickable ATO BAS guidance, the not-tax-advice / does-not-lodge legal note and the reminder that your data stays on this device and works offline.
- **Tutorial** — footer button that closes Settings and replays the full guided walkthrough/help tour, even after `tutorial_seen` is stored.

Qt styling follows the system default. The bottom-right half-moon/half-sun button toggles light and dark mode and remembers it between launches. Older OpenAusBAS-Desktop settings are migrated automatically on first run, including older combined layout choices.

### Updates and the ATO rate table

**Application updates:**

- A few seconds after launch (and only after the tutorial is closed) OpenAusBAS silently checks the project's GitHub Releases API, compares versions and ignores offline/rate-limit errors.
- If a newer release exists, a prompt shows the new version, release notes and **Update now** / **Later**.
- **Update now** works out which operating system and architecture the device runs, downloads the matching package from the release (Windows `.msi` or portable `.zip`, macOS `.dmg`/application bundle, Linux `.AppImage`/`.deb`/`.rpm`/`.flatpak`/`.tar.gz`, FreeBSD `.pkg`/`.tar.gz` as published), verifies its SHA-256 against the release's `SHA256SUMS.txt`, and installs it in place while keeping your data, backups and exports. If no matching package exists (for example a source install or an older release) or verification/install fails, the prompt falls back to **Open release page**.
- If the operating system cannot be detected from the platform, a popup asks the user to pick the platform. The choice is saved to `user-device.json` in the OpenAusBAS config folder (macOS `~/Library/Application Support/OpenAusBAS/`, Windows `%APPDATA%\OpenAusBAS\`, Linux `~/.config/OpenAusBAS/`) and reused for later updates.
- You can also update a source install by re-running the same installer from [Downloads](#downloads). There is no telemetry.

**ATO rate data (`rules.json`):**

- The app ships a bundled [`rules.json`](../rules.json) at the repo root, packaged as a read-only resource. It contains `checked_on`, `gst_rate`, per-financial-year `super_rate` values and a `sources` object recording the ATO web pages used (GST, superannuation guarantee, BAS). [`ATO-VERIFICATION.md`](../ATO-VERIFICATION.md) records what was verified and what is out of scope.
- The **BAS** tab's launch checkbox / **Check now** performs an optional update check that fetches the repository's `rules.json` from GitHub `master` (`raw.githubusercontent.com/ThatPikaga/OpenAusBAS/master/rules.json`), only accepting it when it is valid and has a newer `checked_on` date. The rate row shows a progress bar while checking, then a green **✓ Up to Date** status when up to date (or an error if the download fails). The downloaded copy is saved as `<data root>/rules.json`; `rules.py` prefers the newest valid table between the user override and the bundled copy.
- This is **not a live ATO API** and does not scrape ATO pages. The ATO publishes rates as web pages, PDFs and spreadsheets, so re-check the source URLs in `rules.json` and update it each July. An amber banner appears on the BAS tab when `checked_on` is older than 365 days.
- HTTPS requests use the certifi CA store so rate-table updates, GitHub update checks and cloud sync verify TLS consistently.

## Command line

The BAS engine, CSV/HTML/PDF writers and data layer need only the Python standard library — no Qt. That makes it easy to script or check a file on a server. After installing the package (`pip install .`) you can use `openausbas`, or run `python3 -m open_ausbas.cli` directly from a checkout.

```bash
python3 -m open_ausbas.cli list   data/OpenAusBAS.qbs
python3 -m open_ausbas.cli bas    data/OpenAusBAS.qbs --year 2025 --quarter 2
python3 -m open_ausbas.cli export data/OpenAusBAS.qbs --year 2025 --out ./exports
python3 -m open_ausbas.cli new    data/OpenAusBAS.qbs --business "My Biz" --year 2026 --abn "51 824 753 556"
python3 -m open_ausbas.cli delete data/OpenAusBAS.qbs --year 2025 --yes
```

- `list` shows each worksheet with financial year, business, ABN checksum status, GST rate and open/complete state.
- `bas` prints the quarterly or annual fields; add `--html FILE` and/or `--pdf FILE` to write exports, `--business` if several share a year, and leave out `--quarter` for annual.
- `export` writes income, expense and wage CSV and TSV files, BAS HTML and PDF, and a detailed PDF per transaction type into `--out` (default `exports/`).
- `new` creates a worksheet (and clones schema/categories unless `--no-categories`); `delete` refuses without `--yes`.

```text
$ python3 -m open_ausbas.cli bas data/OpenAusBAS.qbs --year 2025 --quarter 2
Kangaroo Coast Coffee Roasters  2024-25  Q2 Oct-Dec
ABN: 51 824 753 556
--------------------------------------------------------
Total sales (G1)                            83,583.59
Export sales (G2)                           22,400.00
Capital purchases (G10)                      2,850.00
Non-capital purchases (G11)                 31,041.64
GST on sales (1A)                            5,562.15
GST on purchases (1B)                        3,081.07
Total salary and wages (W1)                 39,521.73
Amounts withheld from W1 (W2)                6,774.00
...
```

## Build, test and release

### Local checks

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt ruff
.venv/bin/python -m unittest discover -s tests -q
.venv/bin/python -m ruff check .
# Optional, if you want to regenerate demo data and verify the README links/images:
.venv/bin/python tools/make_demo.py build/demo/OpenAusBAS.qbs
.venv/bin/python tests/verify.py build/demo/OpenAusBAS.qbs
.venv/bin/python tools/check_readme.py --offline
```

On Linux CI, tests run with `QT_QPA_PLATFORM=offscreen`. Run `python3 tools/check_readme.py` (without `--offline`) when online to also validate external badge/release links.

### Build from source (developers)

The one-line installers in [Downloads](#downloads) and the packaged builds in the [main Downloads section](../README.md#downloads) are the normal ways to install OpenAusBAS. To work on the code itself, clone the repository, set up the checkout virtual environment shown in [Local checks](#local-checks), and run the app with `./OpenAusBAS` or `.venv/bin/python -m open_ausbas.gui_qt`.

### Optional local PyInstaller builds

The release workflow builds the published desktop packages with the same PyInstaller entry point. The scripts below are optional local builds for testing or advanced use; each creates a build virtualenv **outside** the checkout, installs dependencies, runs PyInstaller via `packaging/build.py`, and copies the result to `~/Downloads`:

| System | Run this | Result |
|---|---|---|
| Arch / Linux | `./packaging/build-linux.sh` | `OpenAusBAS-Linux-<arch>.tar.gz` in `~/Downloads` |
| Omarchy / Arch, source app | `./packaging/install-omarchy.sh --release` (same as `install-linux.sh`) | source + venv in `~/.local/opt/openausbas` (or `$XDG_DATA_HOME/openausbas`) with launcher |
| Omarchy / Arch, local binary | `./packaging/install-omarchy.sh` | builds and installs the local tarball into `~/.local/opt/openausbas` |
| macOS | `./packaging/build-macos.sh` | `OpenAusBAS-macOS-<arch>.dmg` and `.zip` in `~/Downloads` |
| Windows | `packaging\build-windows.bat` | `OpenAusBAS-Windows-<arch>.exe` in `~/Downloads` |

The first build downloads PySide6, google-auth-oauthlib, certifi and PyInstaller (about 200 MB) and needs network access; later runs reuse the virtualenv (`~/.local/share/openausbas-build/venv` on Linux/macOS, `%LOCALAPPDATA%\OpenAusBAS-build\venv` on Windows). Direct invocation:

```bash
python3 -m venv ~/.local/share/openausbas-build/venv
~/.local/share/openausbas-build/venv/bin/pip install -r requirements.txt -r requirements-build.txt
~/.local/share/openausbas-build/venv/bin/python packaging/build.py
```

PyInstaller cannot cross-compile, so build each target on its own OS/architecture. `packaging/build.py` collects certifi's CA data, the google auth submodules, `rules.json` and app assets, and injects OAuth credentials from environment variables when present.

### CI, OAuth secrets and releases

- **CI** ([`.github/workflows/ci.yml`](../.github/workflows/ci.yml)) runs on pushes to `master`, pull requests and manual dispatch: ruff, unit tests on Python 3.9 (Ubuntu 22.04), 3.11 and 3.13 on latest Ubuntu, demo workbook verification and README link checking.
- **Release** ([`.github/workflows/`](../.github/workflows/)) builds the packaged desktop matrix (Windows x64/arm64 `.msi` and portable `.zip`, macOS aarch64/x86_64 `.dmg`, Linux x86_64/aarch64 `.AppImage`/`.deb`/`.rpm`/`.flatpak`/`.tar.gz`, FreeBSD x86_64/aarch64 `.pkg`/`.tar.gz`), the mobile Android APKs and static web bundle on `v*` tags, then publishes the assets with `SHA256SUMS.txt`, `OpenAusBAS-demo.qbs`, the source installers and [`packaging/RELEASE_BODY.md`](../packaging/RELEASE_BODY.md). Windows Authenticode and macOS signing/notarization are applied when the signing secrets are configured; otherwise builds are ad-hoc signed or unsigned. The desktop updater checks downloaded updates against `SHA256SUMS.txt`.
- **Local builds** can inject OAuth credentials with `OPENAUSBAS_GOOGLE_CLIENT_ID`/`OPENAUSBAS_GOOGLE_CLIENT_SECRET` or `GOOGLE_OAUTH_CLIENT_ID`/`GOOGLE_OAUTH_CLIENT_SECRET`; release workflow runs read the repository secrets `GOOGLE_OAUTH_CLIENT_ID` and `GOOGLE_OAUTH_CLIENT_SECRET` before packaging.
- **Screenshots** are reproducible with `python3 tools/make_demo.py` and `python3 tools/make_screenshots.py` using the build virtualenv (needs Chromium and `pdftoppm` for the HTML/PDF export captures; it skips them if unavailable). All README screenshots are 1400×820.

## Repo layout

Desktop layout at the repository root (the Flutter mobile app lives in [`../mobile/`](../mobile/README.md)):

```text
open_ausbas/
  bas.py            BAS calculation, ATO fields and data warnings
  db.py             .qbs (SQLite) reader/writer, schema-compatible worksheets
  reports.py        summary/detail report tables, CSV and HTML
  pdf.py            dependency-free PDF 1.4 writer (tables, details, sections)
  calculator.py     pure BAS arithmetic helper kept with its tests (no Qt)
  gui_qt.py         main window, tabs, dialogs, first launch and startup hooks
  ui_bas_sheet.py   BAS tab: period bar, My BAS Form picker, GST option cards (G1–G11 / Option 2 / G21–G24), PAYG/owe/owed cards, payment strip, Edit extras, monthly month-tab dialog, exports
  ui_records.py     Income, Expenses and Wages tabs: top strip, records table, footer totals, New/Edit panel
  ui_tutorial.py    non-blocking interactive guided walkthrough (34 steps: click-through scrim, card, hands-on targets, fake pointer/click ripple, real-widget spotlights)
  ui_worksheets.py  full-page Worksheet Manager (single nav page: New/Duplicate/Edit sidebar, Show All/Hide Completed, Import .qbs, Open/Done/Edit/Delete row actions)
  ui_health.py      Data Health tab
  ui_settings.py    Settings dialog (theme, layout, UI style, sound, cloud, About, tutorial)
  ui_update.py      non-blocking update prompt, download/install threads
  updates.py        GitHub release check, asset selection, self-installer (no Qt)
  cloud_sync.py     Google Drive appdata OAuth client and sync engine
  certs.py          certifi-backed TLS context for HTTPS
  sound.py          subtle QSoundEffect sounds with headless fallback
  theme.py          light/dark modes, colour themes, 3 layouts, UI styles, metrics and icon palettes
  icons.py          runtime-drawn icons and QSS chevrons
  abn.py            ABN modulus-89 checksum
  rules.py          rules.json loading and optional update checks
  paths.py          data/backups/exports/config locations
  cli.py            command-line interface
  file_dialog.py    light-styled file/folder pickers
  assets/           app icon (PNG/ICO), UI sound WAVs, google_oauth.json
OpenAusBAS.app/     macOS Info.plist/bundle metadata
packaging/          source installers (Linux/macOS/Windows/Omarchy), RELEASE_BODY.md, PyInstaller builder and per-OS build scripts
tools/              demo data, screenshot generator, README link checker, icon helpers
tests/              unit tests, UI tests and demo verification
docs/screenshots/   README screenshots (1400x820)
rules.json          ATO rates by financial year with checked_on and source URLs
ATO-VERIFICATION.md rule verification notes against ATO publications
.github/workflows/  CI and release/optional-build workflows
```

The demo workbook uses ABN 51 824 753 556, the ATO's checksum-valid sample, because the old fictional number failed the modulus-89 check.

## Troubleshooting

- **macOS says Python or Command Line Tools are missing.** Run `xcode-select --install`, finish the installer, then re-run the macOS one-liner. You can also install Python 3.9+ from [python.org](https://www.python.org/downloads/macos/). Older locally built `.app` bundles may still need right-click → **Open**.
- **Windows PowerShell cannot find Python.** Install Python 3.9+ from [python.org](https://www.python.org/downloads/windows/) (tick **Add python.exe to PATH**) or run `winget install -e --id Python.Python.3.12`, close and reopen PowerShell, then re-run the Windows one-liner. Legacy `.exe` builds from older releases may still show a SmartScreen warning.
- **Linux shows no window or a Qt platform plugin error.** Run `~/.local/bin/OpenAusBAS` and try the X11 backend: `QT_QPA_PLATFORM=xcb ~/.local/bin/OpenAusBAS`. Qt 6 may need `libxcb-cursor` on some distributions.
- **Where did it put my file?** `~/Documents/OpenAusBAS/data/` for the one-line source installs and packaged builds (or the checkout folder when running from a checkout). Point `OPEN_AUS_BAS_HOME` elsewhere to keep records on another disk.
- **"No worksheet open" after deleting a worksheet.** That is expected when the last worksheet is removed: all views clear and worksheet actions become safe no-ops. Create a new worksheet in the **New** sidebar mode on the **Worksheets** page, or use **Import .qbs** in its header.
- **"Sign in with Google is not configured in this build."** This build has no bundled OAuth credentials. Release builders should follow [Publisher setup](#cloud-sync-google-drive-dropbox-and-nextcloud); end users never enter a Client ID or secret.
- **Cloud sync fails or TLS/certificate errors appear.** Use a current release (0.7.1+ bundles the certifi CA store), check your network/proxy and try **Sync now**. If both desktop and mobile changed, the app asks which copy to keep before replacing anything and saves the copy not kept in `backups/` as `openausbas-conflict-*.qbs` or `openausbas-remote-conflict-*.qbs`.
- **An update could not install in place.** The in-app updater needs a matching packaged asset and a valid checksum in `SHA256SUMS.txt`; source installs or releases without a matching package fall back to the release page. Update a source install by re-running its one-line installer from [Downloads](#downloads).
- **A non-SQLite file renamed to `.qbs` is rejected.** The app validates the file and shows a warning instead of a traceback; import a genuine `.qbs` SQLite database.
- **ABN shows an invalid checksum.** The field uses the modulus-89 checksum, so a typo or wrong digit is flagged. A valid checksum still does not prove the ABN is registered — use ABN Lookup for that.
- **BAS figures look out of date.** Check the `checked_on` date in `rules.json` and the amber BAS banner; use **Check now** or update the file and verify against the ATO links in its `sources`.
- **Upgrading from OpenAusBAS-Desktop or older OpenAusBAS builds.** Your `~/Documents/OpenAusBAS` data, saved folder choice, colour theme/layout/UI style preferences and Google token path are preserved: older combined layout values (Emerald, Ocean, Sunset, Violet, High Contrast, Compact) are migrated to the matching colour theme and layout, and the old Qt style preference is retired. Older `~/.local/opt/openausbas-desktop` installs and the `OpenAusBAS-Desktop` command continue to work.
- **No sound?** Sound effects are optional and silently skip when no audio device or Qt multimedia backend is available; check Settings → Appearance.

## FAQ

**Is it free and open source?** Yes, MIT licensed. The source, build scripts and tests are in this repository.

**Does OpenAusBAS lodge my BAS with the ATO?** No. There is no public ATO API for BAS lodgement, and the app is not connected to myGov. It calculates and exports figures that you copy into myGov or send to your accountant.

**Is it tax advice?** No. It applies the arithmetic in `rules.json` to the rows you enter. You and your accountant remain responsible for classification, dates, GST treatment and the final lodged figures.

**Where is the worksheet manager?** It is the opening **Worksheets** page, the far-left button in the single top navigation row. The full-page **WORKSHEET MANAGER** has **Show All** / **Hide Completed** and **Import .qbs** in its header, a **New** / **Duplicate** / **Edit** sidebar, and a table with **Open**, **Done**, **Edit** and **Delete** icon actions. Open a row (or double-click) to switch to it and the BAS tab; done toggles completed/reopen; edit changes business details; delete confirms, backs up and clears the active view when needed. All worksheet management happens on this page, and the active worksheet is shown in the status bar.

**Can I keep several businesses or financial years in one `.qbs`?** Yes. Each worksheet is one business for one financial year ending 30 June; the navigation row switches all tabs to the active worksheet. Use **New** on the Worksheets page to start fresh, or **Duplicate** and tick **Copy Income and Expense Categories** to reuse lists for a new tax year.

**Can it open files from other BAS software?** Yes, if the `.qbs` is a SQLite database with that schema. Use **Import .qbs** in the Worksheets page header; OpenAusBAS copies it into `data/`, opens it, backs it up before the first change and preserves its table/column structure when adding worksheets.

**What is a `.qbs` file?** A plain SQLite 3 database with a `bas` worksheet table, per-worksheet income/expense/wage/extras/categories tables and a `preferences` table. You can inspect it with any SQLite tool.

**Does it work offline?** Yes. The only network calls are the optional cloud sync you explicitly connect, the GitHub release check on launch and the optional `rules.json` update check. All can fail harmlessly and the app keeps working offline.

**Is there a server that stores my data?** No. Cloud sync talks directly from your device to Google Drive, Dropbox or Nextcloud using your own account credentials, and stores one hidden `openausbas-sync.qbs` in your own storage — the same file the mobile OpenAusBAS app uses. There is no OpenAusBAS sync service.

**What happens if desktop and mobile both change the file before syncing?** The desktop app asks which copy to keep (**Use this device** or **Use Google Drive**, with **Not now** as the safe default) and shows both modified times and sizes. The copy not kept is saved as a timestamped backup in `backups/` before anything is uploaded or replaced, so you never silently lose the other side's copy.

**Can I use it without cloud sync?** Yes. Local data, backups and exports work with no account; Cloud Backup stays off until you connect Google Drive, Dropbox or Nextcloud.

**What do the PDF/CSV/TSV exports include?** Detailed transaction exports from the records tabs and Reports include the business name and ABN header, full columns, a Totals row and (for PDF) a footer reading `Page N of M`. Exports from the Income, Expenses and Wages tabs respect the visible period, category or employee filter, search text and row order. The BAS PDF follows the QuickBAS-style layout, shows only the fields for the selected **My BAS Form**, GST option and quarter, and carries an OpenAusBAS branded footer with the version, print time and GitHub address; the monthly PDF uses the same branding.

**Does it calculate PAYG withholding or super?** PAYG withholding is entered manually per wage (no withholding tax tables). Superannuation is entered manually per wage; the BAS tab also shows an estimate using the statutory rate in `rules.json`, and the Superannuation report sums recorded super amounts. The BAS sheet's Edit buttons also cover PAYG instalment settings (T4, T7, T8, T9) and the 5B, 6B and 7D credits, saved per quarter.

**Does it support monthly BAS or GST option 2?** The desktop app handles quarterly and annual views, shows the GST Option 2 annual-report explanation on the sheet and in exports, and stores GST Option 3 instalment amounts (G21–G24 with auto-worked G23). **Monthly** opens a July–June month-tab view with GST Summary and PAYG Withholding cards and its own PDF; the dialog's IMPORTANT note explains that these figures are for information only and are not part of the quarterly BAS. Full monthly BAS lodgement and annual GST Option 2 returns are out of scope. See [`ATO-VERIFICATION.md`](../ATO-VERIFICATION.md).

**Where do the ATO rates come from?** The bundled `rules.json` records the ATO source URLs in its `sources` field for GST, superannuation guarantee and BAS rules, plus a `checked_on` date. Optional updates pull the same file from the project's GitHub `master` branch — not from a live ATO API. Re-verify each July.

**Are the downloads signed?** Windows packages are Authenticode-signed and macOS packages are signed/notarized when the release signing secrets are configured; otherwise they are ad-hoc signed or unsigned and the OS may warn. Linux and FreeBSD packages are not code-signed. Every release publishes `SHA256SUMS.txt`, and the in-app updater verifies a downloaded update's SHA-256 against it before installing. Older legacy `.exe`/`.dmg` builds on earlier release pages were unsigned or ad-hoc signed — prefer a current package and verify its checksum.

**How do I update?** Packaged builds use the built-in updater when a matching release asset exists: it downloads the package, verifies it against `SHA256SUMS.txt`, installs it and restarts, preserving your data. For the one-line source installs, re-run the same one-liner from [Downloads](#downloads) (optionally setting `OPENBAS_VERSION` to a new tag). Your data in `~/Documents/OpenAusBAS` (or your chosen folder) is preserved.

**Does it collect telemetry?** No analytics, no tracking and no telemetry of any kind.

**Can I script or run it headless?** Yes. The BAS engine, data layer, CSV/HTML/PDF writers and CLI need only the Python standard library; see [Command line](#command-line).

## Legal and copyright

An independent project, not affiliated with, sponsored by or endorsed by the ATO or any other software vendor. It reads and edits `.qbs` data files you own and copies no third-party code, images, logos or trademarks. Product names mentioned belong to their respective owners.

OpenAusBAS is provided under the [MIT License](../LICENSE). Copyright (c) 2026 ThatPikaga. Third-party dependencies (including PySide6/Qt, google-auth-oauthlib, certifi and PyInstaller for builds) are distributed under their own licenses.

Nothing in this repository or the app is legal, financial or tax advice. **Always verify every figure against the ATO or your accountant before lodging a BAS.**
