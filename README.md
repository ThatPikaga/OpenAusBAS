<p align="center">
  <img src="open_ausbas/assets/icon_256.png" width="112" alt="OpenAusBAS app icon: a kangaroo carrying a briefcase">
</p>

<h1 align="center">OpenAusBAS</h1>

<p align="center">
  <em>Read, edit and calculate an Australian Business Activity Statement from your own <code>.qbs</code> file.<br>
  Offline. No account, no telemetry. Linux, macOS and Windows.</em>
</p>

<p align="center">
  <img alt="Linux, macOS and Windows" src="https://img.shields.io/badge/platform-Linux%20%7C%20macOS%20%7C%20Windows-2f7d64?style=flat-square">
  <img alt="Python 3.9 or newer" src="https://img.shields.io/badge/python-3.9%2B-3776AB?style=flat-square&logo=python&logoColor=white">
  <img alt="Qt 6 with PyQt6" src="https://img.shields.io/badge/Qt%206-PyQt6-41CD52?style=flat-square&logo=qt&logoColor=white">
  <a href="https://github.com/ThatPikaga/OpenAusBAS/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/ThatPikaga/OpenAusBAS/actions/workflows/ci.yml/badge.svg"></a>
  <img alt="MIT license" src="https://img.shields.io/badge/license-MIT-blue?style=flat-square">
  <img alt="Your data stays on your disk" src="https://img.shields.io/badge/data-stays%20on%20your%20disk-4a4a4a?style=flat-square">
</p>

<p align="center">
  <img src="docs/screenshots/bas.png" width="100%" alt="The BAS tab: a Q2 statement with G1 total sales, G2 export sales, G10 capital purchases, G11 non-capital purchases, 1A and 1B GST, W1 to W5 PAYG withholding, 5A instalment, 8A and 8B, and the payment or refund">
</p>

<p align="center"><sub>Quarterly BAS, calculated from the transactions in the file. Demo data — Kangaroo Coast Coffee Roasters is invented.</sub></p>

## Contents

- [Why this exists](#why-this-exists)
- [Quick start](#quick-start)
- [What it does](#what-it-does)
- [Screenshots](#screenshots)
- [What comes out of it](#what-comes-out-of-it)
- [Using it for yourself](#using-it-for-yourself)
- [Command line](#command-line)
- [Where your files live](#where-your-files-live)
- [Is it correct?](#is-it-correct)
- [Build it yourself](#build-it-yourself)
- [Repo layout](#repo-layout)
- [Troubleshooting](#troubleshooting)
- [Not included](#not-included)
- [Legal](#legal)

## Why this exists

Your BAS software writes a `.qbs` file. It is a **plain SQLite 3 database** — your
records are already open, portable and yours, but the tool that made it is the
only thing that can read it back. OpenAusBAS reads and edits that file directly
and applies the ATO's published BAS rules to it. No upload, no sync, no
subscription, nothing to log into.

> [!WARNING]
> **This is not tax advice and it does not lodge anything.** The figures come
> from your data and from the rate table in [`rules.json`](rules.json). Check
> every number against the ATO or your accountant before you submit — a stale
> rate table or a wrong GST treatment means an amended BAS and penalties.

```mermaid
flowchart LR
    qbs[".qbs file<br/>(SQLite 3)"] --> app["OpenAusBAS"]
    rules["rules.json<br/>(ATO rates)"] --> app
    app --> bas["BAS figures<br/>G1 · 1A · 1B · W1–W5 · 8A · 9"]
    app --> out["PDF · CSV · HTML"]
    bas --> lodge["you lodge at myGov<br/>or with your accountant"]
```

## Quick start

**Install the latest GitHub release. No Python needed.** These commands always
fetch the newest published build, and every asset is also listed on
[Releases](../../releases).

### Omarchy / Arch

```bash
curl -fsSL https://raw.githubusercontent.com/ThatPikaga/OpenAusBAS/master/packaging/install-omarchy.sh | sh -s -- --release
```

This puts the app in `~/.local/opt/openausbas`, links `~/.local/bin/OpenAusBAS`
and adds an app-launcher entry.

### Other Linux (x86_64)

```bash
mkdir -p ~/.local/opt/openausbas
curl -fL https://github.com/ThatPikaga/OpenAusBAS/releases/latest/download/OpenAusBAS-Linux-x86_64.tar.gz | tar -xz -C ~/.local/opt/openausbas
chmod +x ~/.local/opt/openausbas/OpenAusBAS
~/.local/opt/openausbas/OpenAusBAS
```

Add a launcher entry with `~/.local/opt/openausbas/install-desktop.sh` if you
want one.

### macOS

Apple Silicon:

```bash
tmp=$(mktemp -d)
curl -fL https://github.com/ThatPikaga/OpenAusBAS/releases/latest/download/OpenAusBAS-macOS-arm64.zip -o "$tmp/OpenAusBAS.zip"
unzip -oq "$tmp/OpenAusBAS.zip" -d "$HOME/Applications"
xattr -dr com.apple.quarantine "$HOME/Applications/OpenAusBAS.app"
open "$HOME/Applications/OpenAusBAS.app"
```

Intel Macs: use `OpenAusBAS-macOS-x86_64.zip` in the same command. The app is
ad-hoc signed, not notarized, so clearing the quarantine flag once is required.

### Windows

In PowerShell:

```powershell
$out = "$env:USERPROFILE\Downloads\OpenAusBAS.exe"
Invoke-WebRequest "https://github.com/ThatPikaga/OpenAusBAS/releases/latest/download/OpenAusBAS-Windows-x86_64.exe" -OutFile $out
Start-Process $out
```

SmartScreen may warn because the executable is unsigned: choose **More info**,
then **Run anyway**.

**From a checkout, one script per OS** — it builds and drops the artifact in
`~/Downloads`:

```text
./packaging/build-linux.sh       # Linux tarball
./packaging/build-macos.sh       # macOS app zip, arm64 on Apple Silicon, x86_64 on Intel
./packaging/install-omarchy.sh   # Omarchy: build, install to ~/.local/opt/openausbas, add launcher
packaging\build-windows.bat      # Windows: double-click for the .exe
```

On first launch it asks where to keep your data (default `~/Documents/OpenAusBAS`),
creates a fresh `.qbs` if there isn't one, and asks for your first worksheet. The
**Import .qbs** button copies an existing file into `data/`.

## What it does

- **Light and dark themes** — the half-moon / half-sun button in the bottom-right
  corner switches the whole window, and the choice is remembered.
- **BAS Calculator** — the QuickBAS-style GST, PAYG and owe/owed panels, including
  WET, LCT, FBT, fuel tax credits and PAYG instalments.
- **Worksheets** — one per business per financial year. New worksheets clone the
  table columns and categories from an existing one, so the file stays
  compatible with other BAS software.
- **Categories** — income, expense and employee lists you can edit. Renaming a
  category renames it on every transaction in that worksheet.
- **Entry** — income, expenses and wages panels with live GST arithmetic, split
  columns for GST, GST-free and export income, business-use percentages, repeats
  and search.
- **Reports** — income, expenses, wages, superannuation or profit & loss; monthly,
  quarterly or annual; inc. GST, ex. GST or GST only. Every report exports.
- **BAS** — quarterly or annual: G1, G2, G3, G10, G11, 1A, 1B, W1–W5, 5A and 5B,
  6A and 6B, 7, 1C–1F, 7C and 7D, 8A, 8B, 9, plus a super estimate at the rate in
  `rules.json`.
- **Data safety** — the API is read-only by default; the GUI opens a file for
  editing and writes a timestamped copy to `backups/` before the first change.
- **Nothing leaves the machine** — no network code, no analytics, no ATO API
  (there isn't a public one for lodging).

## Screenshots

### The six screens

<table>
  <tr>
    <td width="50%"><img src="docs/screenshots/bas.png" alt="BAS tab with quarterly figures"><br><sub><b>BAS</b> — quarterly or annual, with the payment or refund</sub></td>
    <td width="50%"><img src="docs/screenshots/reports.png" alt="Profit and Loss report by quarter"><br><sub><b>Reports</b> — profit &amp; loss by quarter, ex. GST</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/screenshots/income.png" alt="Income tab with split GST columns"><br><sub><b>Income</b> — split columns, live GST, notes</sub></td>
    <td width="50%"><img src="docs/screenshots/expenses.png" alt="Expenses tab with business use percentage"><br><sub><b>Expenses</b> — business use %, capital vs non-capital</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/screenshots/wages.png" alt="Wages tab with PAYG withheld and superannuation"><br><sub><b>Wages</b> — pay, PAYG withheld, super</sub></td>
    <td width="50%"><img src="docs/screenshots/categories.png" alt="Categories tab with income, expense and employee lists"><br><sub><b>Categories</b> — GST flag, business use %, super %</sub></td>
  </tr>
</table>

### The dialogs

<table>
  <tr>
    <td width="50%"><img src="docs/screenshots/dialog-first-run.png" alt="Welcome dialog asking where to keep BAS data"><br><sub><b>First run</b> — choose where your data lives</sub></td>
    <td width="50%"><img src="docs/screenshots/dialog-new-worksheet.png" alt="New worksheet dialog with business name, ABN, tax year and GST rate"><br><sub><b>New worksheet</b> — one per business per year</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/screenshots/dialog-income.png" alt="Edit income transaction dialog"><br><sub><b>Income entry</b> — GST worked out as you type</sub></td>
    <td width="50%"><img src="docs/screenshots/dialog-expense.png" alt="Edit expense transaction dialog with business use"><br><sub><b>Expense entry</b> — business use and GST split</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/screenshots/dialog-wage.png" alt="Edit wage transaction dialog with PAYG and superannuation"><br><sub><b>Wage entry</b> — PAYG withheld and super</sub></td>
    <td width="50%"><img src="docs/screenshots/dialog-category.png" alt="Add category dialog"><br><sub><b>Add category</b> — defaults for GST and business use</sub></td>
  </tr>
</table>

## What comes out of it

<table>
  <tr>
    <td width="50%"><img src="docs/screenshots/export-pdf.png" alt="Exported BAS PDF page"><br><sub><b>PDF</b> — a dependency-free PDF 1.4 writer</sub></td>
    <td width="50%"><img src="docs/screenshots/export-html.png" alt="Exported BAS HTML page"><br><sub><b>HTML</b> — one self-contained file</sub></td>
  </tr>
</table>

**CSV** opens in any spreadsheet. Exported income rows look like this:

```csv
Date,Category,Income With GST,GST-Free Income,Export Income,Income Total,Income Net GST,GST Received,Notes
2024-07-05,Wholesale Beans,6755.87,0.0,0.0,6755.87,6141.7,614.17,Wholesale order
2024-07-08,Cafe Bar Sales,1905.06,0.0,0.0,1905.06,1731.87,173.19,Counter takings
2024-07-12,Online Orders,1584.55,0.0,0.0,1584.55,1440.5,144.05,Web store payout
2024-11-14,Export Beans,0.0,0.0,22400.0,22400.0,22400.0,0.0,Pallet to Auckland roastery
```

## Using it for yourself

You do not need a company, staff or an accounting package. If you are a sole
trader, a side gig or a rental property that is registered for GST, one worksheet
and a handful of categories is enough — the app adds up your BAS and hands you
something an accountant will accept.

| You are | Worksheets | Typical categories | What you hand over |
|---|---|---|---|
| Sole trader consultant | one per financial year | Client invoices; Software; Phone 60%; Home office 20% | the quarterly BAS PDF |
| Rideshare or delivery driver | one per financial year | Platform payouts; Fuel 85%; Servicing 85%; Phone 40% | the BAS PDF and the income CSV |
| Airbnb or short-stay host | one per property per year | Nightly stays; Cleaning; Platform fees | the P&L report and the BAS PDF |
| Freelancer paid in foreign currency | one per financial year | Export income; Software; Bank fees | the BAS PDF and the income CSV |

A personal walkthrough:

1. **New worksheet** — your own name is fine as the business name, plus your ABN,
   the financial year and your GST rate (10% unless you know otherwise).
2. **Categories** — delete the demo ones and add what you actually use. Set
   *Business Use %* on anything mixed, like a phone or a car.
3. **Income and expenses** — enter them as they happen, or in a batch before
   lodging. No wages unless you employ someone; those fields stay empty.
4. **BAS** — pick the quarter, check the figures, then **Export BAS PDF** (or copy
   the numbers into myGov yourself).
5. **Hand it over** — send the PDF, or the three CSVs if your accountant wants
   line items. Your `.qbs` stays yours, and `backups/` has a copy of it from
   before the first edit.

If you are not registered for GST you do not lodge a BAS, and this app will not
help you. PAYG instalments (5A) and withholding (W1–W5) only apply if the ATO has
told you they do — the app records what you tell it, it does not decide for you.

## Command line

The BAS engine, CSV and PDF writer need only the Python standard library — no Qt.
That makes it easy to script or check a file on a server:

```bash
python3 -m open_ausbas.cli list   data/OpenAusBAS.qbs
python3 -m open_ausbas.cli bas    data/OpenAusBAS.qbs --year 2025 --quarter 2
python3 -m open_ausbas.cli export data/OpenAusBAS.qbs --year 2025 --out ./exports
python3 -m open_ausbas.cli new    data/OpenAusBAS.qbs --business "My Biz" --year 2026 --abn "51 824 753 556"
```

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

## Where your files live

```
~/Documents/OpenAusBAS/
  data/       working copy of the .qbs OpenAusBAS opens
  backups/    timestamped copies, written before the first change
  exports/    PDF / CSV / HTML output
```

Override the root with `OPEN_AUS_BAS_HOME`. Nothing is written anywhere else, and
nothing is written inside the app bundle. `data/`, `backups/`, `exports/` and
`*.qbs` are gitignored — never commit real records.

The file itself is ordinary SQLite, so you can always check it yourself:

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

## Is it correct?

- [`rules.json`](rules.json) is a small, readable table of ATO rates by financial
  year — GST rate, PAYG instalment and super percentages, with the source links
  next to them. Update it each July; it is deliberately data, not hidden in code.
- [`ATO-VERIFICATION.md`](ATO-VERIFICATION.md) records each implemented rule
  against the ATO publication it came from.
- Two checks you can run yourself:

  ```bash
  python3 -m unittest discover -s tests -v         # unit tests for the rules and data layer
  python3 tests/verify.py data/OpenAusBAS.qbs      # arithmetic vs the stored rows
  ```

## Build it yourself

Each script creates a build virtualenv **outside** the checkout, installs the
dependencies, builds, and copies the result to `~/Downloads`:

| System | Run this | Lands in `~/Downloads` |
|---|---|---|
| Arch / Linux | `./packaging/build-linux.sh` | `OpenAusBAS-Linux-<arch>.tar.gz` |
| Omarchy / Arch, as an app | `./packaging/install-omarchy.sh` | the tarball, and installs to `~/.local/opt/openausbas` with a launcher entry |
| macOS | `./packaging/build-macos.sh` | `OpenAusBAS-macOS-<arch>.zip` |
| Windows | `packaging\build-windows.bat` | `OpenAusBAS-Windows-x86_64.exe` |

The first run downloads PyQt6 and PyInstaller (about 200 MB) and needs network
access; later runs reuse the virtualenv. Under the hood they all call the same
builder:

```bash
python3 -m venv ~/.local/share/openausbas-build/venv
~/.local/share/openausbas-build/venv/bin/pip install -r requirements.txt -r requirements-build.txt
~/.local/share/openausbas-build/venv/bin/python packaging/build.py
```

PyInstaller cannot cross-compile, so each artifact must be built on the OS it runs
on. [`.github/workflows/build.yml`](.github/workflows/build.yml) builds Linux,
Windows, macOS Intel and macOS Apple Silicon on a `v*` tag or on demand.

## Repo layout

```
open_ausbas/
  bas.py        BAS calculation and ATO fields
  db.py         .qbs (SQLite) reader/writer, schema-compatible worksheets
  reports.py    report tables, CSV and HTML
  pdf.py        dependency-free PDF 1.4 writer
  calculator.py pure BAS calculator (no Qt)
  gui_qt.py     the window, tabs and dialogs (PyQt6)
  ui_calculator.py  the Calculator tab
  abn.py        ABN modulus-89 checksum
  rules.py      rules.json loading and update checks
  paths.py      where data, backups and exports live
  icons.py      runtime-drawn icons and the QSS chevrons
  assets/       app icon (PNG / ICO)
packaging/      PyInstaller builder, per-OS build scripts, Omarchy installer
tools/          demo data, screenshot generator, README link checker, icon helpers
tests/          unit tests and verification against stored data
docs/           README screenshots, all 1400x820
rules.json      ATO rates by financial year, with a checked_on date
```

The demo workbook uses ABN 51 824 753 556, the ATO's checksum-valid sample,
because the old fictional number failed the modulus-89 check.

The screenshots and their demo data are reproducible:

```bash
python3 tools/make_demo.py                       # invented demo workbook
~/.local/share/openausbas-build/venv/bin/python tools/make_screenshots.py
~/.local/share/openausbas-build/venv/bin/python tools/check_readme.py
```

## Troubleshooting

- **macOS says the app is damaged or the developer cannot be verified.** It is
  ad-hoc signed, not notarized: right-click the app → **Open**, or clear the
  quarantine flag with `xattr -dr com.apple.quarantine /Applications/OpenAusBAS.app`.
- **Windows SmartScreen blocks the .exe.** The app is unsigned: **More info** →
  **Run anyway**.
- **Linux shows no window or a Qt platform plugin error.** Force the X11 backend:
  `QT_QPA_PLATFORM=xcb ./OpenAusBAS`. Qt 6 needs `libxcb-cursor` on some
  distributions.
- **Where did it put my file?** `~/Documents/OpenAusBAS/data/`, never next to the
  app. Point `OPEN_AUS_BAS_HOME` elsewhere if you keep records on another disk.

## Not included

- **Lodging / ATO submission** — there is no public ATO API for BAS lodgement; you
  copy the figures into myGov or send them to your accountant.
- **Automatic rule updates** — the ATO publishes rates as web pages, PDFs and
  spreadsheets, not an API. OpenAusBAS checks the project `rules.json` on launch,
  but you should still verify rates against the ATO each July.
- **ABN registration lookup** — the app checks the ABN checksum, not whether the
  business is registered; use the ABN Lookup web service for that.
- **Backup/restore UI, passcode, attachments** — not yet.

## Legal

An independent project, not affiliated with or endorsed by any other software
vendor. It reads and edits `.qbs` data files you own, and copies no third-party
code, images or trademarks. Not legal or financial advice.

Licensed under the [MIT License](LICENSE).
