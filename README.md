<p align="center">
  <img src="open_ausbas/assets/icon_256.png" width="112" alt="OpenAusBAS app icon: gold kangaroo head with Southern Cross stars on a deep blue-teal rounded square">
</p>

<h1 align="center">OpenAusBAS</h1>

<p align="center">
  <em>An independent desktop companion for Australian BAS, GST and PAYG records. Read, edit and calculate an Australian Business Activity Statement from your own <code>.qbs</code> file — offline-first, no telemetry, optional Google Drive backup, Linux, macOS and Windows.</em>
</p>

<p align="center">
  <a href="https://github.com/ThatPikaga/OpenAusBAS/releases/latest"><img alt="Latest release" src="https://img.shields.io/github/v/release/ThatPikaga/OpenAusBAS?style=flat-square&label=latest%20release"></a>
  <a href="https://github.com/ThatPikaga/OpenAusBAS/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/ThatPikaga/OpenAusBAS/actions/workflows/ci.yml/badge.svg"></a>
  <img alt="MIT license" src="https://img.shields.io/badge/license-MIT-blue?style=flat-square">
  <img alt="Python 3.9 or newer" src="https://img.shields.io/badge/python-3.9%2B-3776AB?style=flat-square&logo=python&logoColor=white">
  <img alt="Qt 6 with PySide6" src="https://img.shields.io/badge/Qt%206-PySide6-41CD52?style=flat-square&logo=qt&logoColor=white">
  <img alt="Your data stays on your disk" src="https://img.shields.io/badge/data-stays%20on%20your%20disk-4a4a4a?style=flat-square">
</p>

## Downloads

**Get the latest build from [GitHub Releases](https://github.com/ThatPikaga/OpenAusBAS/releases/latest). No Python is needed for the desktop builds.** Every download link below always points at the newest published release.

### Desktop builds

| Platform | Architecture | Download |
|---|---|---|
| **Windows** | x86_64 | [`OpenAusBAS-Windows-x86_64.exe`](https://github.com/ThatPikaga/OpenAusBAS/releases/latest/download/OpenAusBAS-Windows-x86_64.exe) |
| **Windows** | arm64 (Windows on Arm) | [`OpenAusBAS-Windows-arm64.exe`](https://github.com/ThatPikaga/OpenAusBAS/releases/latest/download/OpenAusBAS-Windows-arm64.exe) |
| **Linux** | x86_64 | [`OpenAusBAS-Linux-x86_64.tar.gz`](https://github.com/ThatPikaga/OpenAusBAS/releases/latest/download/OpenAusBAS-Linux-x86_64.tar.gz) |
| **Linux** | arm64 | [`OpenAusBAS-Linux-arm64.tar.gz`](https://github.com/ThatPikaga/OpenAusBAS/releases/latest/download/OpenAusBAS-Linux-arm64.tar.gz) |
| **macOS** | arm64 (Apple Silicon) | [`OpenAusBAS-macOS-arm64.dmg`](https://github.com/ThatPikaga/OpenAusBAS/releases/latest/download/OpenAusBAS-macOS-arm64.dmg) · [`OpenAusBAS-macOS-arm64.zip`](https://github.com/ThatPikaga/OpenAusBAS/releases/latest/download/OpenAusBAS-macOS-arm64.zip) |
| **macOS** | x86_64 (Intel) | [`OpenAusBAS-macOS-x86_64.dmg`](https://github.com/ThatPikaga/OpenAusBAS/releases/latest/download/OpenAusBAS-macOS-x86_64.dmg) · [`OpenAusBAS-macOS-x86_64.zip`](https://github.com/ThatPikaga/OpenAusBAS/releases/latest/download/OpenAusBAS-macOS-x86_64.zip) |

The macOS `.dmg` is the easiest manual install (drag `OpenAusBAS.app` to Applications). The `.zip` contains the same app bundle and is also what the in-app updater uses on macOS. Release pages also attach `OpenAusBAS-demo.qbs` — an invented demo workbook for trying the app.

### Mobile companion

- **Hosted mobile web app (PWA):** <https://thatpikaga.github.io/OpenAusBAS.mobile/>
- **Mobile releases:** [OpenAusBAS.mobile releases](https://github.com/ThatPikaga/OpenAusBAS.mobile/releases/latest)
- **Mobile source and docs:** [ThatPikaga/OpenAusBAS.mobile](https://github.com/ThatPikaga/OpenAusBAS.mobile)

The mobile app opens the same `.qbs` files and can sync with the desktop app through optional Google Drive backup using the same hidden Drive file. It is a separate project with its own release schedule.

### From source

Requires Python 3.9 or newer. Install PySide6, the Google auth libraries and certifi (see [`requirements.txt`](requirements.txt)):

```bash
git clone https://github.com/ThatPikaga/OpenAusBAS.git
cd OpenAusBAS
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
./OpenAusBAS                       # macOS / Linux launcher
# or: .venv/bin/python -m open_ausbas.gui_qt
```

On Windows use `py -3 -m venv .venv`, `.venv\Scripts\python -m pip install -r requirements.txt`, then `.venv\Scripts\python -m open_ausbas.gui_qt`. Running from source keeps its data root inside the checkout unless you choose another folder or set `OPEN_AUS_BAS_HOME`.

### Install instructions by platform

#### Omarchy / Arch one-liner

```bash
curl -fsSL https://raw.githubusercontent.com/ThatPikaga/OpenAusBAS/master/packaging/install-omarchy.sh | sh -s -- --release
```

This downloads the Linux tar.gz for your architecture, installs it to `~/.local/opt/openausbas`, links `~/.local/bin/OpenAusBAS`, and writes an app-launcher entry. Re-running it is safe; older `~/.local/opt/openausbas-desktop` installs are migrated to the new launcher.

#### Other Linux (x86_64 or arm64)

Replace `x86_64` with `arm64` in both the URL and comment if you are on arm64:

```bash
mkdir -p ~/.local/opt/openausbas
curl -fL https://github.com/ThatPikaga/OpenAusBAS/releases/latest/download/OpenAusBAS-Linux-x86_64.tar.gz | tar -xz -C ~/.local/opt/openausbas
chmod +x ~/.local/opt/openausbas/OpenAusBAS
~/.local/opt/openausbas/OpenAusBAS
```

The tarball also includes `install-desktop.sh`, which adds a desktop-menu entry. No system Python is required for the packaged build.

#### Windows (PowerShell)

Download and run the x86_64 build (use `OpenAusBAS-Windows-arm64.exe` on Windows on Arm):

```powershell
$out = "$env:USERPROFILE\Downloads\OpenAusBAS.exe"
Invoke-WebRequest "https://github.com/ThatPikaga/OpenAusBAS/releases/latest/download/OpenAusBAS-Windows-x86_64.exe" -OutFile $out
Start-Process $out
```

The executable is unsigned, so SmartScreen may warn: choose **More info**, then **Run anyway**.

#### macOS (Apple Silicon arm64 or Intel x86_64)

Download the `.dmg` (recommended) or `.zip` for your Mac from [Downloads](#downloads), open the disk image, and drag `OpenAusBAS.app` into Applications. The app is ad-hoc signed, **not notarized**: right-click `OpenAusBAS.app` and choose **Open** the first time, or clear the quarantine flag:

```bash
xattr -dr com.apple.quarantine /Applications/OpenAusBAS.app
```

Building from a checkout with `./packaging/build-macos.sh` produces both the `.zip` and `.dmg` for that Mac's architecture.

## Contents

- [Downloads](#downloads)
- [What OpenAusBAS is](#what-openausbas-is)
- [Features at a glance](#features-at-a-glance)
- [Screenshots](#screenshots)
- [In-depth tutorial and help](#in-depth-tutorial-and-help)
- [Using the desktop app](#using-the-desktop-app)
  - [Worksheets and the single navigation row](#worksheets-and-the-single-navigation-row)
  - [Categories](#categories)
  - [Income entries](#income-entries)
  - [Expenses](#expenses)
  - [Wages](#wages)
  - [Repeating entries and duplicate checks](#repeating-entries-and-duplicate-checks)
  - [BAS tab](#bas-tab)
  - [Data Health tab](#data-health-tab)
  - [Calculator tab](#calculator-tab)
  - [Reports and exports](#reports-and-exports)
  - [Files, backups and data locations](#files-backups-and-data-locations)
  - [Google Drive sync](#google-drive-sync)
  - [Settings and appearance](#settings-and-appearance)
  - [Updates and the ATO rate table](#updates-and-the-ato-rate-table)
- [Command line](#command-line)
- [Build, test and release](#build-test-and-release)
- [Repo layout](#repo-layout)
- [Troubleshooting](#troubleshooting)
- [FAQ](#faq)
- [Legal and copyright](#legal-and-copyright)

## What OpenAusBAS is

OpenAusBAS is a desktop reader, editor and BAS calculator for `.qbs` data files. A `.qbs` file is a **plain SQLite 3 database** — your records are already open, portable and yours, but often the software that created the file is the only thing that can read it back. OpenAusBAS reads and edits that file directly and applies the ATO's published BAS arithmetic to your rows. It does not need a subscription, vendor account or internet connection for day-to-day work. The optional Google Drive backup uses the app's own Google OAuth client and stays completely off until you connect it.

> [!WARNING]
> **Not tax advice, and it does not lodge anything.** The figures come from your entries and the rate table in [`rules.json`](rules.json). Check every number against the ATO or your accountant before you submit — a stale rate table, a wrong GST treatment or an out-of-year date means an amended BAS and possibly penalties. There is no public ATO API for BAS lodgement, so OpenAusBAS never submits a BAS on your behalf.

```mermaid
flowchart LR
    qbs[".qbs file<br/>(SQLite 3)"] --> app["OpenAusBAS desktop"]
    rules["rules.json<br/>(bundled ATO rate table)"] --> app
    app --> bas["BAS figures<br/>G1 · 1A · 1B · W1–W5 · 8A · 9"]
    app --> out["PDF · CSV · HTML"]
    bas --> lodge["you lodge at myGov<br/>or with your accountant"]
```

## Features at a glance

- **Complete desktop workflow** — a single top navigation row (**Worksheets** first, then Categories, Income, Expenses, Wages, BAS, Calculator, Data Health and Reports), a full-page Worksheet Manager, categories, income, expenses, wages, repeating entries, duplicate confirmation, Data Health checks, reports, detailed exports and a scratch BAS calculator, all on one `.qbs` file.
- **First-run guided walkthrough and built-in help** — a 22-step, chapter-based tutorial with rich scrollable text, keyboard controls and real-widget spotlights on the navigation row, Worksheet Manager and every data page. It shows once on first launch, remembers `tutorial_seen`, and can be replayed from **Settings → Tutorial**.
- **Light and dark themes, seven layouts, UI styles and Qt styles** — Classic (default), Emerald, Compact, Ocean, Sunset, Violet and High Contrast, plus independent Rounded, Flat, Sharp and Outlined UI styles and a selectable Qt widget style (System default, Fusion, Windows, etc.). Switched from the half-moon/sun button or Settings, and remembered per user.
- **Duplicate confirmation** — adding or editing an income, expense, wage or category that matches an existing entry shows the existing date, name and amount and asks whether to keep the duplicate anyway, including inline and repeating entries.
- **Subtle sound effects** — optional click, success and delete sounds, toggled in Settings and silent on headless/audio-less machines.
- **Classic BAS/GST/PAYG Calculator panel** — a scratch GST, PAYG and owe/owed calculator with WET, LCT, FBT, fuel tax credit and PAYG instalment fields, live workings, copy summary and PDF export.
- **Full-page Worksheet Manager** — one worksheet per business per financial year, managed only from the opening **Worksheets** page at the far top-left of the single navigation row. The header shows **WORKSHEET MANAGER** with a **Show All** / **Hide Completed** segmented toggle and **Import .qbs**; the sidebar switches between **New**, **Duplicate** and **Edit** modes (New business, Tax year, A.B.N. with live checksum, GST %, Cancel/Save; duplicate source, New Tax Year and **Copy Income and Expense Categories**; edit business details). The right table lists **Created**, **Business Name**, **Tax Year**, **ABN** and **GST** with icon actions: **Open** (blue folder, activates the worksheet and switches to the BAS tab), **Done** (green check to mark completed or reopen), **Edit** (orange pencil) and **Delete** (red bin, with row counts, confirmation, a timestamped backup and clearing the active view when needed). Double-clicking a row opens it, **Hide Completed** filters the list, and the status bar always names the active worksheet. New worksheets clone table columns so the file stays compatible with other BAS software.
- **Categories** — income, expense and employee lists with GST, business-use %, capital and super defaults. Renaming a category updates every matching transaction in that worksheet; deleting a category leaves transactions intact.
- **Entry** — income and expense panels with live GST arithmetic, split columns for GST, GST-free and export income, business-use percentages, repeating dates, notes, period filter and search; wages have their own Add dialog with PAYG withholding and superannuation. There is no **Edit** button: double-click a row to edit it, and **Delete** removes the highlighted row on all three tabs.
- **Reports** — summary reports for income, expenses, wages, superannuation or profit & loss (monthly, quarterly or annual; GST inclusive, GST exclusive or GST only; unused categories and employees hidden), plus detailed **Income Transactions**, **Expenses Transactions** and **Wages Transactions** views with totals. Every report exports to PDF, CSV or HTML, and **Full export** writes all three detailed transaction types combined as PDF or CSV.
- **Exports that match what you see** — the Income, Expenses and Wages tabs export the exact visible rows (respecting the Period filter, search text and displayed order) as detailed transaction PDF/CSV files with business name/ABN headers, full columns, a totals row and page footers with page numbers.
- **BAS** — quarterly or annual: G1, G2, G3, G10, G11, 1A, 1B, W1–W5, 5A and 5B, 6A and 6B, 7, 1C–1F, 7C and 7D, 8A, 8B, 9, plus a super estimate at the financial year's rate in `rules.json`.
- **Data Health** — lists unplaceable/out-of-year rows, negative amounts, 0% business use, missing categories/employees and annual-vs-quarters differences.
- **Data safety** — the Python API is read-only by default; the GUI opens a file for editing and writes a timestamped SQLite snapshot to `backups/` before the first change and before destructive edits.
- **Optional Google Drive sync** — back up and sync your `.qbs` between desktop and mobile with a single-click **Sign in with Google**; no OpenAusBAS server and no Client ID/secret fields for end users.
- **Built-in updater** — checks GitHub releases quietly on launch, shows release notes, and installs the right asset for Linux, Windows or macOS with a release-page fallback. No telemetry.
- **Portable HTTPS trust** — packaged builds use the bundled certifi CA store, so Google sign-in/sync, update checks and rate-table updates verify TLS on Linux, Windows and macOS.
- **Local by default** — no analytics, no telemetry and no ATO API. The only network calls are the optional Google Drive sync, the GitHub release update check and the `rules.json` update check.

## Screenshots

All screenshots use invented demo data for **Kangaroo Coast Coffee Roasters** and a checksum-valid sample ABN. They are generated at 1400×820 by `tools/make_screenshots.py` and are listed in `docs/screenshots/`.

### Main screens

<table>
  <tr>
    <td width="50%"><img src="docs/screenshots/bas.png" alt="BAS tab with quarterly figures"><br><sub><b>BAS</b> — quarterly or annual, with the payment or refund</sub></td>
    <td width="50%"><img src="docs/screenshots/reports.png" alt="Detailed Income Transactions report with totals and Full export button"><br><sub><b>Reports</b> — detailed transaction views and Full export</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/screenshots/worksheets.png" alt="Redesigned full-page Worksheet Manager with Show All/Hide Completed toggle, Import .qbs, New/Duplicate/Edit sidebar and worksheet table with action icons"><br><sub><b>Worksheet Manager</b> — full-page New/Duplicate/Edit sidebar, row actions, Hide Completed and Import .qbs</sub></td>
    <td width="50%"><img src="docs/screenshots/categories.png" alt="Categories tab with income, expense and employee lists"><br><sub><b>Categories</b> — GST flag, business use %, super %</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/screenshots/income.png" alt="Income tab with split GST columns"><br><sub><b>Income</b> — split columns, live GST, double-click edit</sub></td>
    <td width="50%"><img src="docs/screenshots/expenses.png" alt="Expenses tab with business use percentage"><br><sub><b>Expenses</b> — business use %, capital vs non-capital</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/screenshots/wages.png" alt="Wages tab with PAYG withheld and superannuation"><br><sub><b>Wages</b> — pay, PAYG withheld, super</sub></td>
    <td width="50%"><img src="docs/screenshots/calculator.png" alt="Calculator tab with GST, PAYG, amounts owed and payment or refund"><br><sub><b>Calculator</b> — scratch BAS/GST/PAYG panel with live workings</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/screenshots/tutorial.png" alt="In-app tutorial step highlighting the new single navigation row with chapter label, progress and rich help text"><br><sub><b>Tutorial</b> — the in-app guided walkthrough over the new navigation and Worksheets page</sub></td>
    <td width="50%"></td>
  </tr>
</table>

### Dialogs

<table>
  <tr>
    <td width="50%"><img src="docs/screenshots/dialog-first-run.png" alt="Welcome dialog asking where to keep BAS data"><br><sub><b>First run</b> — choose where your data lives</sub></td>
    <td width="50%"><img src="docs/screenshots/dialog-new-worksheet.png" alt="New worksheet details with business name, ABN, tax year and GST rate"><br><sub><b>New worksheet</b> — business name, ABN, tax year and GST rate</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/screenshots/dialog-income.png" alt="Edit income transaction dialog"><br><sub><b>Income entry</b> — GST worked out as you type</sub></td>
    <td width="50%"><img src="docs/screenshots/dialog-expense.png" alt="Edit expense transaction dialog with business use"><br><sub><b>Expense entry</b> — business use and GST split</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/screenshots/dialog-wage.png" alt="Edit wage transaction dialog with PAYG and superannuation"><br><sub><b>Wage entry</b> — PAYG withheld and super</sub></td>
    <td width="50%"><img src="docs/screenshots/dialog-category.png" alt="Add category dialog"><br><sub><b>Add category</b> — defaults for GST and business use</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/screenshots/dialog-settings.png" alt="Settings dialog with theme, UI style and Qt widget style choices"><br><sub><b>Settings</b> — themes, UI styles and Qt widget style</sub></td>
    <td width="50%"><img src="docs/screenshots/dialog-cloud.png" alt="Settings Cloud Backup tab with optional Google Drive controls"><br><sub><b>Cloud backup</b> — optional Google Drive sync with Sign in with Google</sub></td>
  </tr>
</table>

### Exports

<table>
  <tr>
    <td width="50%"><img src="docs/screenshots/export-pdf.png" alt="Exported BAS PDF page"><br><sub><b>PDF</b> — a dependency-free PDF 1.4 writer</sub></td>
    <td width="50%"><img src="docs/screenshots/export-html.png" alt="Exported BAS HTML page"><br><sub><b>HTML</b> — one self-contained file</sub></td>
  </tr>
</table>

## In-depth tutorial and help

The desktop app includes a built-in guided walkthrough that is designed to double as a compact user guide. It is not a slideshow of marketing copy: each step targets the real control on the main window, switches to the relevant tab, and explains what the fields mean and how they flow into the BAS.

- **22 steps across 8 chapters** plus a wrap-up checklist: getting started and data folders, the single top navigation row with **Worksheets** at the far top-left and the active worksheet in the status bar, the full-page **Worksheet Manager** (header with **Show All**/**Hide Completed** and **Import .qbs**, sidebar **New**/**Duplicate**/**Edit** modes, table columns and **Open**/**Done**/**Edit**/**Delete** actions, double-click open and backup-on-delete), categories, income/expenses/wages with double-click editing and row Delete, repeating entries and duplicate checks, BAS fields and extras, Data Health, Calculator, summary reports, detailed transaction reports and **Full export**, visible-filter PDF/CSV exports, files and backups, Google Drive sync with its conflict chooser, Settings, and updates.
- **Rich, scrollable help card** — each step uses headings, bullet lists, bold terms and paragraphs inside a height-limited scroll area, so longer explanations fit on small windows without pushing the buttons off-screen.
- **Clear navigation** — **Back**, **Next**, **Skip** and a final **Done** button, plus Left/Right/Enter and Esc keyboard controls. A chapter label, "Step X of Y" counter and progress bar show where you are.
- **Accessible and offscreen-safe** — buttons have tooltips and accessible names, the card and body expose accessibility labels for screen readers, and the overlay works under `QT_QPA_PLATFORM=offscreen` for tests and CI.
- **Shown once, replayable any time** — the tour auto-shows after the first worksheet is created and stores `tutorial_seen` once dismissed. Replay it from **Settings → Tutorial** whenever you want a refresher.

The tutorial has a screenshot in [Screenshots](#screenshots): [`docs/screenshots/tutorial.png`](docs/screenshots/tutorial.png). The rest of this README mirrors the same topics in text so you can read it offline or search it.

## Using the desktop app

### First launch and data folders

On first launch OpenAusBAS checks for an existing `.qbs` file. If there is none, a welcome dialog lets you:

- **Choose data folder...** — pick where the app keeps `data/`, `backups/` and `exports/`; the choice is saved in the OS config folder's `config.json`.
- **Use default folder** — use `~/Documents/OpenAusBAS` for packaged installs (or the checkout folder when running from source).
- **Open existing .qbs** — copy an existing `.qbs` into `data/` and open it.
- **Quit** — exit without creating anything.

If no data file exists yet, OpenAusBAS creates `data/OpenAusBAS.qbs` and asks for your first worksheet. The root can always be overridden with the `OPEN_AUS_BAS_HOME` environment variable. Nothing is ever written inside the app bundle.

### Worksheets and the single navigation row

The desktop window has one top navigation row: **Worksheets** (the opening page and far-left button), then **Categories**, **Income**, **Expenses**, **Wages**, **BAS**, **Calculator**, **Data Health** and **Reports**, with the OpenAusBAS watermark at the top-right. Clicking any button switches every page to that worksheet's business and financial year. The active worksheet's label, ABN and open/complete state are shown in the **status bar**.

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

### Income entries

The **Income** tab puts a **New** entry panel beside the transactions table.

- **Date**, **Category** (from income categories), **Type**, **Total** (GST-inclusive), read-only **GST** and **Net GST**, **Notes**, and repeating controls.
- **Type** choices: **Income with GST** extracts GST from the total at the worksheet GST rate; **GST-Free Income** and **Export Income** record no GST. The table shows separate columns for income with GST, GST-free income, export income, income total, net GST, GST and notes.
- There is **no Edit button**: double-click a row to open the edit dialog. The Period selector (All year, Q1 Jul-Sep, Q2 Oct-Dec, Q3 Jan-Mar, Q4 Apr-Jun) and search box filter the visible table. Select a row and click **Delete** to remove the highlighted row after confirmation.
- **Export PDF** and **Export CSV** write the exact rows currently visible — respecting the Period filter, search text and displayed order — as a detailed transaction report with a business/ABN header, full columns, a totals row and page footer with page numbers.

### Expenses

The **Expenses** tab mirrors the Income tab with extra GST and business-use controls.

- **Type** choices: **Non-Capital Expense** (G11 after business use), **Capital Expense** (G10) and **GST-Free Expense** (excluded from G11 and 1B). The edit dialog accepts custom expense type text as well.
- **Includes GST** in the New panel: leave ticked when the total already contains GST; untick to add GST at the worksheet rate. The preview shows GST, net amount and business cost.
- **Business Use %** sets the claimable share. Business cost is total × use%, and the GST credit used for 1B is also scaled by the same percentage. Selecting a category with a default business-use % updates this field.
- The table shows Non-Capital, Capital, % Use, Business Cost, Net GST, GST Paid and Notes.
- Notes and repeating entries work the same way as income. Double-click a row to edit it (**no Edit button**); **Delete** asks before removing the highlighted row. **Export PDF** and **Export CSV** export the exact visible rows with the same period/search/order filters and detailed layout.

### Wages

The **Wages** tab has **Add** and **Delete** buttons (there is **no Edit button**), a Period selector and search. **Add** opens a blank wage dialog, double-clicking a row opens the edit dialog, and **Delete** removes the highlighted row after confirmation:

- **Employee** — pick an existing employee from wage history or type a new name; **Date**.
- **Wage** — gross pay for that entry.
- **Withheld type** — **PAYG Tax Withheld** counts toward W2; **Other Amounts Withheld** counts toward W3; custom text is accepted.
- **Tax withheld** — the dollar amount withheld for that pay (the app does not calculate PAYG withholding tables; you enter the withheld amount).
- **Superannuation** — the actual amount recorded for that entry. The BAS tab also appends a super estimate at the financial year's statutory rate from `rules.json` (total gross wages × rate), and the Superannuation report sums the amounts recorded here.
- **Notes** — optional text carried into exports.

### Repeating entries and duplicate checks

- Income and expense New panels have **Repeats** (Never, Daily, Weekly, Monthly), **Repeats Every** (1 = every period) and **Repeats Until**. Adding creates each dated row up to a maximum of 500 occurrences.
- A **Possible duplicate** prompt appears when you add or edit an income, expense or wage matching an existing row with the same date, same category/employee (case-insensitive, trimmed) and amount within one cent, or a category with the same normalised name and type. The prompt shows the existing date, name and amount and defaults to No.
- Repeating batches check every generated date; skipped duplicates are counted in the status bar. Receipt duplicate detection is unchanged.

### BAS tab

The **BAS** tab calculates fields from the current worksheet's income, expenses, wages and stored extras rows.

- **Period** selector: **Annual** or **Q1 Jul-Sep**, **Q2 Oct-Dec**, **Q3 Jan-Mar**, **Q4 Apr-Jun**. Annual is deliberately the sum of the four quarterly calculations, so annual always reconciles with the quarters.
- Only non-zero fields are listed, except **8A**, **8B** and **9**, which always appear. A super estimate line is added when there are wages and a rate for that financial year.
- Fields as displayed:
  - **G1 Total sales** — all income totals (taxable, GST-free and export).
  - **G2 Export sales** — income typed as Export Income.
  - **G3 Other GST-free sales** — income typed as GST-Free Income (not export).
  - **G10 Capital purchases** — business-use share of Capital Expense rows.
  - **G11 Non-capital purchases** — business-use share of non-capital expenses; GST-free expenses are excluded.
  - **1A GST on sales** — GST collected on taxable sales (GST-free and export sales carry none). With stored GST option 3, 1A is the G23/G21 instalment amount instead.
  - **1B GST on purchases** — GST on purchases scaled by business-use percentage; zero for GST-free expenses and under option 3.
  - **W1 Total salary and wages** — sum of wage amounts.
  - **W2 Amounts withheld from W1** — sum of withheld amounts whose type contains `PAYG`.
  - **W3 Other amounts withheld** — withheld amounts from all other withheld types.
  - **W4 Withheld, no ABN quoted** — included when a W4 extras row exists in the file.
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
- **Extras** are rows already stored in the worksheet's `extras` table in the `.qbs` file (including GST option 3 and PAYG/FBT/WET/LCT/fuel values). The desktop app reads and preserves them and includes them in the BAS calculation, but does not provide a separate extras editor. The Calculator tab is the place to try extra fields ad hoc.
- **ATO rate banner:** a `Check for ATO rate updates on launch` checkbox and **Check now** button fetch the project's `rules.json`; an amber banner warns when the bundled table's `checked_on` date is older than 365 days. This is not a live ATO API.
- **Exports:** **Export BAS PDF** writes a formatted BAS statement with ABN, rules date and reconciliation; **Export BAS HTML** writes a self-contained printable page.
- **Disclaimer:** OpenAusBAS calculates and exports figures only. It **does not lodge with the ATO**. Verify every figure against the ATO or your accountant before submitting.

### Data Health tab

**Data Health** shows a reconciliation banner and a table of issues for the current worksheet:

- **annual = sum of quarters ✓** or the number of differences, with each difference listed by field.
- Missing, unparseable or out-of-financial-year dates; negative amounts; expenses with 0% business use; income/expense rows with no category; wage rows with no employee.
- **Refresh** re-runs the checks after you edit data elsewhere. If nothing is wrong the table says so.

### Calculator tab

The **Calculator** tab is a scratch panel using the same BAS/GST/PAYG arithmetic as the BAS calculation, without changing your `.qbs` file.

- **GST card:** Option 1 (calculate GST and report quarterly) or Option 3 (instalment amount). Enter G1, G2, G3, G10, G11, answer **Does G1 include GST?** Yes/No, and under Option 3 enter G21/G23 instalment amounts. GST on purchases is treated as GST-inclusive, matching how expenses are stored.
- **PAYG card:** W1, W2, W4 and W3; W5 is calculated live.
- **Summary cards:** amounts you owe (1A, 1C, 1E, W5, 5A, 6A, 7, 7C → **8A**) and amounts the ATO owes you (1B, 1D, 1F, 5B, 6B, 7D → **8B**), then **9 Payment or refund** with a plain-language payable/refund note, live workings and an error if G1 is less than G2 + G3.
- **Load from worksheet** fills the fields from the current worksheet and the BAS tab's selected period (quarter or annual); **Clear** resets; **Copy summary** copies the plain-text working to the clipboard; **Export PDF** saves a scratch calculation PDF.

### Reports and exports

The **Reports** tab builds tables from the current worksheet, with summary reports and row-by-row transaction views:

- **Summary kinds:** Income, Expenses, Wages, Superannuation and Profit and Loss. Categories or employees with no activity in the selected period are hidden from the table so only used rows appear. Profit & Loss is always GST-exclusive and has a separate period picker: Full year, Jul-Sep, Oct-Dec, Jan-Mar, Apr-Jun.
- **Summary periods:** Monthly (Jul–Jun with an Annual column), Quarterly or Annual.
- **Summary modes:** Inc. GST / Ex. GST / GST for income and expenses; Inc. Tax / Ex. Tax / Tax Withheld Only for wages; mode buttons are disabled for Superannuation, which sums recorded super amounts. Bold rows mark totals; P&L shows Income, Total Income, Expenses, Total Expenses and Net Profit / Loss.
- **Detailed transaction views:** **Income Transactions**, **Expenses Transactions** and **Wages Transactions** show every matching row with a Full year or quarter picker (Jul-Sep, Oct-Dec, Jan-Mar, Apr-Jun). Income shows Income with GST, GST Free Income, Export Income, Income Total, Income Net, GST Received and Notes; expenses show Non-Capital, Capital, % Use, Business Cost, Net GST and GST Paid; wages show Wage, Withheld Type, Withheld and Superannuation. A bold **Totals** row is appended.
- **Report Export:** the **Export** button offers PDF, CSV or HTML for the report on screen. Detailed reports use styled tables with business name and ABN headers, full columns, aligned totals, footers and page numbers in PDF.
- **Full export:** the **Full export** button exports all three detailed transaction types (income, expenses and wages) combined into one PDF or CSV for the selected quarter or full year, with a heading and totals for each section.
- **Data-tab exports:** the Income, Expenses and Wages tabs also have **Export PDF** and **Export CSV** buttons. These export the exact rows currently visible on that tab — respecting the Period filter, search text and displayed row order — in the same detailed transaction layout with business name/ABN header, full columns, totals row and page footer with page numbers.
- **Other exports:** the Calculator exports a scratch PDF, and the BAS tab exports PDF/HTML statements.
- Save dialogs start in `exports/`; you can pick any destination. Exported CSV is ordinary comma-separated text, HTML is self-contained/printable, and the PDF writer is dependency-free.

### Files, backups and data locations

```text
~/Documents/OpenAusBAS/        (or checkout folder when running from source)
  data/                        working copy of the .qbs OpenAusBAS opens
  backups/                     timestamped snapshots and Drive conflict copies
  exports/                     PDF / CSV / HTML output (default save folder)
```

The OS config folder is:

- Linux: `~/.config/OpenAusBAS/`
- Windows: `%APPDATA%\OpenAusBAS\`
- macOS: `~/Library/Application Support/OpenAusBAS/`

It holds `config.json` (saved data-folder choice), `google_token.json` (user-only permissions when signed in) and `sync_state.json` (last synced remote timestamp/local hash). User preferences such as theme, layout, UI style, Qt style, sound, cloud auto-sync, cloud email and `tutorial_seen` live in the OS settings store (`QSettings`).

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

### Google Drive sync

Google Drive backup is optional, off until you sign in, and uses the same hidden `openausbas-sync.qbs` file in Drive's private `appDataFolder` as the mobile OpenAusBAS app, so desktop and mobile can share one workbook. The desktop app talks directly to Google Drive from your device using its own Google OAuth desktop client; **there is no OpenAusBAS server**. Desktop OAuth is a public installed-app client, so its client secret is not confidential and stays local. The sign-in token is stored locally with user-only (`0600`) permissions.

**End-user setup:**

1. Open **Settings → Cloud Backup** and click **Sign in with Google**.
2. Your browser opens Google sign-in and the account chooser. Pick an account and approve Drive app-data access; the app finishes the loopback PKCE sign-in and shows the connected email.
3. Use **Sync now** for a full two-way check at any time, keep **Sync automatically** enabled to check Drive at launch before opening the `.qbs` and upload a consistent SQLite snapshot after data changes, and **Disconnect** to remove the local token (your local data stays on the computer).

**Sharing with mobile:** install the mobile app or open the hosted PWA, sign in to the same Google account, and enable its Google Drive sync. Both apps read/write the same hidden `openausbas-sync.qbs` from the Drive app data folder. Changes from one side arrive on the next launch or manual sync on the other.

**Conflicts and safety:** when both this device and Google Drive have changed since the last sync (including a first connect with data on both sides), the app asks which copy to keep instead of choosing by modified time. The dialog shows both copies' modified times and sizes with **Use this device (upload)**, **Use Google Drive (download)** and **Not now** (the safe default). The copy that is not kept is always saved first as a timestamped backup in `backups/` (`openausbas-remote-conflict-*.qbs` when keeping this device, `openausbas-conflict-*.qbs` when keeping Google Drive). **Not now** leaves local data, Drive data and sync state untouched; choosing Google Drive validates the downloaded `.qbs` database and reloads the open workbook after replacing the local file. The prompt appears at startup sync, **Sync now**, and automatic upload after edits when the remote copy also changed. The client secret is never logged. If cloud dependencies or the network are unavailable, the rest of the app keeps working offline.

**Publisher setup (one-time, for release builders):**

1. Create a Google Cloud project, enable the **Google Drive API**, and configure an OAuth consent screen requesting `drive.appdata`, `userinfo.email` and `openid`.
2. Create a **Desktop app** OAuth client.
3. Either edit `open_ausbas/assets/google_oauth.json` with the client ID and secret, or add GitHub repository secrets `GOOGLE_OAUTH_CLIENT_ID` and `GOOGLE_OAUTH_CLIENT_SECRET` so the release workflow injects them before packaging. Local builds and runs can also set `OPENAUSBAS_GOOGLE_CLIENT_ID` / `OPENAUSBAS_GOOGLE_CLIENT_SECRET` (or the `GOOGLE_OAUTH_*` pair).

If no credentials are present the app shows a clear "Sign in with Google is not configured in this build" message instead of asking end users for a Client ID. Existing `~/Documents/OpenAusBAS` data, saved folder choices and tokens are preserved across upgrades.

### Settings and appearance

The gear button next to the light/dark switch opens **Settings**:

- **Appearance** — **Theme / layout**: Classic (default), Emerald (modern green & gold), Compact (denser, smaller text), Ocean (cool blue/teal), Sunset (warm amber/terracotta), Violet (purple/slate with gold) or High Contrast (black/white/yellow with stronger borders). **UI style**: Rounded (default), Flat, Sharp or Outlined — independent of the layout and light/dark. **Qt widget style**: System default or any style Qt exposes via `QStyleFactory` (such as Fusion or Windows). Layout and UI style preview immediately; Qt widget style applies on OK; Cancel restores the previous look.
- **Sound** — toggle subtle tap/success/delete sound effects. Sound is silent and safe when no audio device is available.
- **Cloud Backup** — Google Drive status, **Sync automatically**, **Sign in with Google**, **Sync now** and **Disconnect**.
- **Tutorial** — footer button that closes Settings and replays the full guided walkthrough/help tour, even after `tutorial_seen` is stored.

The bottom-right half-moon/half-sun button toggles light and dark mode and remembers it between launches. Older OpenAusBAS-Desktop settings are migrated automatically on first run.

### Updates and the ATO rate table

**Application updates:**

- A few seconds after launch (and only after the tutorial is closed) OpenAusBAS silently checks the project's GitHub Releases API, compares versions and ignores offline/rate-limit errors.
- If a newer release exists, a prompt shows the new version, release notes and **Update now** / **Later**.
- **Update now** downloads the matching asset for the current OS/architecture and installs it in place: Linux `.tar.gz` files replace the install folder files atomically and relaunch; Windows uses a PowerShell helper that waits for the running `.exe` to exit, swaps it and relaunches; macOS `.zip` replaces the `.app` bundle. Running from source, a read-only install folder, no matching asset or a failed download falls back to **Open release page**.
- Manual installs use the per-OS downloads in [Downloads](#downloads). There is no telemetry.

**ATO rate data (`rules.json`):**

- The app ships a bundled [`rules.json`](rules.json) at the repo root, packaged as a read-only resource. It contains `checked_on`, `gst_rate`, per-financial-year `super_rate` values and a `sources` object recording the ATO web pages used (GST, superannuation guarantee, BAS). [`ATO-VERIFICATION.md`](ATO-VERIFICATION.md) records what was verified and what is out of scope.
- The **BAS** tab's launch checkbox / **Check now** performs an optional update check that fetches the repository's `rules.json` from GitHub `master` (`raw.githubusercontent.com/ThatPikaga/OpenAusBAS/master/rules.json`), only accepting it when it is valid and has a newer `checked_on` date. The downloaded copy is saved as `<data root>/rules.json`; `rules.py` prefers the newest valid table between the user override and the bundled copy.
- This is **not a live ATO API** and does not scrape ATO pages. The ATO publishes rates as web pages, PDFs and spreadsheets, so re-check the source URLs in `rules.json` and update it each July. An amber banner appears on the BAS tab when `checked_on` is older than 365 days.
- Packaged HTTPS requests use the bundled certifi CA store so rate-table updates, GitHub update checks and Google Drive sync verify TLS consistently.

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
- `export` writes income/expense/wage CSV, BAS HTML/PDF and table PDFs into `--out` (default `exports/`).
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

### Building release artifacts

Each script creates a build virtualenv **outside** the checkout, installs dependencies, runs PyInstaller via `packaging/build.py`, and copies the result to `~/Downloads`:

| System | Run this | Lands in `~/Downloads` |
|---|---|---|
| Arch / Linux | `./packaging/build-linux.sh` | `OpenAusBAS-Linux-<arch>.tar.gz` |
| Omarchy / Arch, as an app | `./packaging/install-omarchy.sh` | tarball installed to `~/.local/opt/openausbas` with launcher; `./packaging/install-omarchy.sh --release` uses the latest GitHub release |
| macOS | `./packaging/build-macos.sh` | `OpenAusBAS-macOS-<arch>.dmg` and `.zip` |
| Windows | `packaging\build-windows.bat` | `OpenAusBAS-Windows-<arch>.exe` |

The first build downloads PySide6, google-auth-oauthlib, certifi and PyInstaller (about 200 MB) and needs network access; later runs reuse the virtualenv (`~/.local/share/openausbas-build/venv` on Linux/macOS, `%LOCALAPPDATA%\OpenAusBAS-build\venv` on Windows). Direct invocation:

```bash
python3 -m venv ~/.local/share/openausbas-build/venv
~/.local/share/openausbas-build/venv/bin/pip install -r requirements.txt -r requirements-build.txt
~/.local/share/openausbas-build/venv/bin/python packaging/build.py
```

PyInstaller cannot cross-compile, so build each target on its own OS/architecture. `packaging/build.py` collects certifi's CA data, the google auth submodules, `rules.json` and app assets, and injects OAuth credentials from environment variables when present.

### CI, OAuth secrets and releases

- **CI** ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)) runs on pushes to `master`, pull requests and manual dispatch: ruff, unit tests on Python 3.9 (Ubuntu 22.04), 3.11 and 3.13 on latest Ubuntu, demo workbook verification and README link checking.
- **Release build** ([`.github/workflows/build.yml`](.github/workflows/build.yml)) runs on `v*` tags or manual dispatch across Windows x86_64/arm64, Linux x86_64/arm64 and macOS x86_64/arm64 runners. Before packaging it writes `open_ausbas/assets/google_oauth.json` from repository secrets `GOOGLE_OAUTH_CLIENT_ID` and `GOOGLE_OAUTH_CLIENT_SECRET` (if the client ID is present), builds each artifact, and uploads it.
- **Publishing** runs on `v*` tags after all builds succeed: it builds `OpenAusBAS-demo.qbs`, downloads every artifact, and creates the GitHub Release with the per-OS files, the demo workbook and install notes. Local builds can inject the same credentials with `OPENAUSBAS_GOOGLE_CLIENT_ID`/`OPENAUSBAS_GOOGLE_CLIENT_SECRET` or `GOOGLE_OAUTH_CLIENT_ID`/`GOOGLE_OAUTH_CLIENT_SECRET`.
- **Screenshots** are reproducible with `python3 tools/make_demo.py` and `python3 tools/make_screenshots.py` using the build virtualenv (needs Chromium and `pdftoppm` for the HTML/PDF export captures; it skips them if unavailable). All README screenshots are 1400×820.

## Repo layout

```text
open_ausbas/
  bas.py            BAS calculation, ATO fields and data warnings
  db.py             .qbs (SQLite) reader/writer, schema-compatible worksheets
  reports.py        summary/detail report tables, CSV and HTML
  pdf.py            dependency-free PDF 1.4 writer (tables, details, sections)
  calculator.py     pure BAS calculator (no Qt)
  gui_qt.py         main window, tabs, dialogs, first launch and startup hooks
  ui_tutorial.py    in-app guided walkthrough/help overlay (22 rich steps targeting the nav row and Worksheet Manager)
  ui_worksheets.py  full-page Worksheet Manager (single nav page: New/Duplicate/Edit sidebar, Show All/Hide Completed, Import .qbs, Open/Done/Edit/Delete row actions)
  ui_calculator.py  Calculator tab
  ui_health.py      Data Health tab
  ui_settings.py    Settings dialog (themes, UI style, Qt style, sound, cloud, tutorial)
  ui_update.py      non-blocking update prompt, download/install threads
  updates.py        GitHub release check, asset selection, self-installer (no Qt)
  cloud_sync.py     Google Drive appdata OAuth client and sync engine
  certs.py          certifi-backed TLS context for packaged HTTPS
  sound.py          subtle QSoundEffect sounds with headless fallback
  theme.py          light/dark themes, 7 layouts, UI styles and metrics
  icons.py          runtime-drawn icons and QSS chevrons
  abn.py            ABN modulus-89 checksum
  rules.py          rules.json loading and optional update checks
  paths.py          data/backups/exports/config locations
  cli.py            command-line interface
  file_dialog.py    light-styled file/folder pickers
  assets/           app icon (PNG/ICO), UI sound WAVs, google_oauth.json
OpenAusBAS.app/     macOS Info.plist/bundle metadata
packaging/          PyInstaller builder, per-OS build scripts, Omarchy installer
tools/              demo data, screenshot generator, README link checker, icon helpers
tests/              unit tests, UI tests and demo verification
docs/screenshots/   README screenshots (1400x820)
rules.json          ATO rates by financial year with checked_on and source URLs
ATO-VERIFICATION.md rule verification notes against ATO publications
.github/workflows/  CI and release build/publish workflows
```

The demo workbook uses ABN 51 824 753 556, the ATO's checksum-valid sample, because the old fictional number failed the modulus-89 check.

## Troubleshooting

- **macOS says the app is damaged or the developer cannot be verified.** It is ad-hoc signed, not notarized: right-click `OpenAusBAS.app` → **Open**, or run `xattr -dr com.apple.quarantine /Applications/OpenAusBAS.app`.
- **Windows SmartScreen blocks the `.exe`.** The executable is unsigned: choose **More info** → **Run anyway**.
- **Linux shows no window or a Qt platform plugin error.** Try the X11 backend: `QT_QPA_PLATFORM=xcb ./OpenAusBAS`. Qt 6 may need `libxcb-cursor` on some distributions.
- **Where did it put my file?** `~/Documents/OpenAusBAS/data/` for packaged installs, never next to the app bundle. Point `OPEN_AUS_BAS_HOME` elsewhere to keep records on another disk.
- **"No worksheet open" after deleting a worksheet.** That is expected when the last worksheet is removed: all views clear and worksheet actions become safe no-ops. Create a new worksheet in the **New** sidebar mode on the **Worksheets** page, or use **Import .qbs** in its header.
- **"Sign in with Google is not configured in this build."** This build has no bundled OAuth credentials. Release builders should follow [Publisher setup](#google-drive-sync); end users never enter a Client ID or secret.
- **Google Drive sync fails or TLS/certificate errors appear.** Use a current release (0.7.1+ bundles the certifi CA store), check your network/proxy and try **Sync now**. If both desktop and mobile changed, the app asks which copy to keep before replacing anything and saves the copy not kept in `backups/` as `openausbas-conflict-*.qbs` or `openausbas-remote-conflict-*.qbs`.
- **An update could not install in place.** Running from source, a read-only folder, or a missing asset falls back to the release page; download the per-OS asset manually from [Downloads](#downloads).
- **A non-SQLite file renamed to `.qbs` is rejected.** The app validates the file and shows a warning instead of a traceback; import a genuine `.qbs` SQLite database.
- **ABN shows an invalid checksum.** The field uses the modulus-89 checksum, so a typo or wrong digit is flagged. A valid checksum still does not prove the ABN is registered — use ABN Lookup for that.
- **BAS figures look out of date.** Check the `checked_on` date in `rules.json` and the amber BAS banner; use **Check now** or update the file and verify against the ATO links in its `sources`.
- **Upgrading from OpenAusBAS-Desktop or older OpenAusBAS builds.** Your `~/Documents/OpenAusBAS` data, saved folder choice, theme/layout preferences and Google token path are preserved. Older `~/.local/opt/openausbas-desktop` installs and the `OpenAusBAS-Desktop` command continue to work.
- **No sound?** Sound effects are optional and silently skip when no audio device or Qt multimedia backend is available; check Settings → Sound.

## FAQ

**Is it free and open source?** Yes, MIT licensed. The source, build scripts and tests are in this repository.

**Does OpenAusBAS lodge my BAS with the ATO?** No. There is no public ATO API for BAS lodgement, and the app is not connected to myGov. It calculates and exports figures that you copy into myGov or send to your accountant.

**Is it tax advice?** No. It applies the arithmetic in `rules.json` to the rows you enter. You and your accountant remain responsible for classification, dates, GST treatment and the final lodged figures.

**Where is the worksheet manager?** It is the opening **Worksheets** page, the far-left button in the single top navigation row. The full-page **WORKSHEET MANAGER** has **Show All** / **Hide Completed** and **Import .qbs** in its header, a **New** / **Duplicate** / **Edit** sidebar, and a table with **Open**, **Done**, **Edit** and **Delete** icon actions. Open a row (or double-click) to switch to it and the BAS tab; done toggles completed/reopen; edit changes business details; delete confirms, backs up and clears the active view when needed. All worksheet management happens on this page, and the active worksheet is shown in the status bar.

**Can I keep several businesses or financial years in one `.qbs`?** Yes. Each worksheet is one business for one financial year ending 30 June; the navigation row switches all tabs to the active worksheet. Use **New** on the Worksheets page to start fresh, or **Duplicate** and tick **Copy Income and Expense Categories** to reuse lists for a new tax year.

**Can it open files from other BAS software?** Yes, if the `.qbs` is a SQLite database with that schema. Use **Import .qbs** in the Worksheets page header; OpenAusBAS copies it into `data/`, opens it, backs it up before the first change and preserves its table/column structure when adding worksheets.

**What is a `.qbs` file?** A plain SQLite 3 database with a `bas` worksheet table, per-worksheet income/expense/wage/extras/categories tables and a `preferences` table. You can inspect it with any SQLite tool.

**Does it work offline?** Yes. The only network calls are the optional Google Drive sync you explicitly connect, the GitHub release check on launch and the optional `rules.json` update check. All can fail harmlessly and the app keeps working offline.

**Is there a server that stores my data?** No. Google Drive sync talks directly from your device to Google Drive using its own OAuth desktop client, and stores one hidden `openausbas-sync.qbs` in Drive's private app data folder — the same file the mobile OpenAusBAS app uses. There is no OpenAusBAS sync service.

**What happens if desktop and mobile both change the file before syncing?** The desktop app asks which copy to keep (**Use this device** or **Use Google Drive**, with **Not now** as the safe default) and shows both modified times and sizes. The copy not kept is saved as a timestamped backup in `backups/` before anything is uploaded or replaced, so you never silently lose the other side's copy.

**Can I use it without Google Drive?** Yes. Local data, backups and exports work with no Google account; Cloud Backup stays off until you click Sign in with Google.

**What do the PDF/CSV exports include?** Detailed transaction exports from the data tabs and Reports include the business name and ABN header, full columns, a Totals row and (for PDF) a footer with page numbers. Reports **Full export** combines income, expenses and wages into one PDF or CSV. Exports from the Income, Expenses and Wages tabs respect the visible Period filter, search text and row order.

**Does it calculate PAYG withholding or super?** PAYG withholding is entered manually per wage (no withholding tax tables). Superannuation is entered manually per wage; the BAS tab also shows an estimate using the statutory rate in `rules.json`, and the Superannuation report sums recorded super amounts. The Calculator has PAYG instalment and credit fields for what-if work.

**Does it support monthly BAS or GST option 2?** The desktop app handles quarterly and annual views, plus stored GST option 3 instalment amounts. Full monthly BAS and annual GST option 2 returns are out of scope. See [`ATO-VERIFICATION.md`](ATO-VERIFICATION.md).

**Where do the ATO rates come from?** The bundled `rules.json` records the ATO source URLs in its `sources` field for GST, superannuation guarantee and BAS rules, plus a `checked_on` date. Optional updates pull the same file from the project's GitHub `master` branch — not from a live ATO API. Re-verify each July.

**Are the downloads signed?** Windows executables are unsigned; macOS builds are ad-hoc signed, not notarized. Use the first-run bypass steps in the install sections and verify the download came from the official GitHub release page. The in-app updater verifies downloaded archive sizes while downloading.

**How do I update?** Let the built-in updater prompt you on launch and choose **Update now**, or download the latest asset from [Downloads](#downloads) and install over the old copy. Your data lives outside the app and is preserved.

**Does it collect telemetry?** No analytics, no tracking and no telemetry of any kind.

**Can I script or run it headless?** Yes. The BAS engine, data layer, CSV/HTML/PDF writers and CLI need only the Python standard library; see [Command line](#command-line).

## Legal and copyright

An independent project, not affiliated with, sponsored by or endorsed by the ATO or any other software vendor. It reads and edits `.qbs` data files you own and copies no third-party code, images, logos or trademarks. Product names mentioned belong to their respective owners.

OpenAusBAS is provided under the [MIT License](LICENSE). Copyright (c) 2026 ThatPikaga. Third-party dependencies (including PySide6/Qt, google-auth-oauthlib, certifi and PyInstaller for builds) are distributed under their own licenses.

Nothing in this repository or the app is legal, financial or tax advice. **Always verify every figure against the ATO or your accountant before lodging a BAS.**
