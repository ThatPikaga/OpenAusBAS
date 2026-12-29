<p align="center">
  <img src="open_ausbas/assets/icon_256.png" width="112" alt="OpenAusBAS app icon: gold kangaroo head with Southern Cross stars on a deep blue-teal rounded square">
</p>

<h1 align="center">OpenAusBAS</h1>

<p align="center">
  <em>The desktop companion to the <a href="https://github.com/ThatPikaga/OpenAusBAS.mobile">mobile OpenAusBAS app</a>: read, edit and calculate an Australian Business Activity Statement from your own <code>.qbs</code> file.<br>
  Offline-first, no telemetry, optional Google Drive backup. Linux, macOS and Windows.</em>
</p>

<p align="center">
  <a href="https://github.com/ThatPikaga/OpenAusBAS.mobile"><img alt="Mobile companion app" src="https://img.shields.io/badge/mobile-OpenAusBAS-0A5A46?style=flat-square&logo=flutter&logoColor=white"></a>
  <img alt="Linux, macOS and Windows" src="https://img.shields.io/badge/platform-Linux%20%7C%20macOS%20%7C%20Windows-2f7d64?style=flat-square">
  <img alt="Python 3.9 or newer" src="https://img.shields.io/badge/python-3.9%2B-3776AB?style=flat-square&logo=python&logoColor=white">
  <img alt="Qt 6 with PySide6" src="https://img.shields.io/badge/Qt%206-PySide6-41CD52?style=flat-square&logo=qt&logoColor=white">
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
- [Settings, layouts and sound](#settings-layouts-and-sound)
- [Google Drive sync](#google-drive-sync)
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
only thing that can read it back. OpenAusBAS reads and edits that file
directly and applies the ATO's published BAS rules to it. No subscription or
vendor account, and the optional Google Drive backup uses the app's own Google
OAuth client via Sign in with Google and stays off until you connect it.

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

**On your phone instead?** Get the
[OpenAusBAS mobile app / PWA](https://github.com/ThatPikaga/OpenAusBAS.mobile) — it opens
the same `.qbs` files and can sync with this desktop app through optional
Google Drive backup.

### Omarchy / Arch

```bash
curl -fsSL https://raw.githubusercontent.com/ThatPikaga/OpenAusBAS/master/packaging/install-omarchy.sh | sh -s -- --release
```

This puts the app in `~/.local/opt/openausbas`, links
`~/.local/bin/OpenAusBAS` and adds an app-launcher entry. Existing
`~/.local/opt/openausbas-desktop` installs are migrated to the new launcher.

### Other Linux (x86_64 or arm64)

```bash
# Use OpenAusBAS-Linux-arm64.tar.gz on arm64.
mkdir -p ~/.local/opt/openausbas
curl -fL https://github.com/ThatPikaga/OpenAusBAS/releases/latest/download/OpenAusBAS-Linux-x86_64.tar.gz | tar -xz -C ~/.local/opt/openausbas
chmod +x ~/.local/opt/openausbas/OpenAusBAS
~/.local/opt/openausbas/OpenAusBAS
```

Add a launcher entry with
`~/.local/opt/openausbas/install-desktop.sh` if you want one.

### macOS

Download the disk image (recommended) or the zip from the
[Releases](../../releases) page:

- `OpenAusBAS-macOS-arm64.dmg` (Apple Silicon) or `OpenAusBAS-macOS-x86_64.dmg` (Intel):
  open it and drag `OpenAusBAS.app` into Applications.
- `OpenAusBAS-macOS-arm64.zip` / `OpenAusBAS-macOS-x86_64.zip`: unzip and drag
  `OpenAusBAS.app` into Applications.

The app is ad-hoc signed, not notarized: right-click `OpenAusBAS.app` and choose
**Open** the first time. You can also build it from a checkout with
`./packaging/build-macos.sh`; it produces both the `.zip` and `.dmg` for your Mac's
architecture.

### Windows

In PowerShell:

```powershell
# Use OpenAusBAS-Windows-arm64.exe on Windows on Arm.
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
./packaging/build-macos.sh       # macOS .dmg + .zip, arm64 on Apple Silicon, x86_64 on Intel
./packaging/install-omarchy.sh   # Omarchy: build, install to ~/.local/opt/openausbas, add launcher
packaging\build-windows.bat      # Windows: double-click for the .exe
```

On first launch it asks where to keep your data (default `~/Documents/OpenAusBAS`,
kept compatible with earlier OpenAusBAS installs), creates a fresh `.qbs` if
there isn't one, and asks for your first worksheet. The **Import .qbs** button
copies an existing file into `data/`. The gear button in the bottom bar opens
layout, sound and Google Drive settings.

## What it does

- **Light and dark themes, seven layouts, UI styles and Qt widget styles** —
  the half-moon / half-sun button in the bottom-right corner switches
  light/dark. Settings offers Classic (default), Emerald (green & gold),
  Compact, Ocean (blue & teal), Sunset (amber & terracotta), Violet (purple &
  slate with gold) and High Contrast, plus independent Rounded, Flat, Sharp and
  Outlined UI styles and a selectable Qt widget style (System default, Fusion,
  Windows, etc.), all remembered per user.
- **Duplicate confirmation** — adding or editing an income, expense, wage or
  category that matches an existing entry shows the existing date, name and
  amount and asks whether to add the duplicate anyway (including inline and
  repeating entries).
- **Subtle sound effects** — optional click, success and delete sounds, toggled
  in Settings.
- **Optional Google Drive sync** — back up and sync your `.qbs` between the
  desktop and mobile OpenAusBAS apps with a single-click **Sign in with
  Google**; no Client ID or Client secret fields.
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
- **Built-in updater** — checks the project's GitHub releases on launch (and
  silently ignores offline/rate-limit errors). When a newer build exists it
  offers the release notes and can download and install the right asset for
  Linux, Windows or macOS, with a release-page fallback if the install folder
  is read-only or the app is running from source. No telemetry.
- **Local by default** — no analytics, no telemetry and no ATO API (there isn't
  a public one for lodging). The only network calls are the ATO rate-table check,
  the GitHub release update check and Google Drive sync, and Drive stays off
  until you connect it.

## Settings, layouts and sound

The gear button next to the light/dark switch opens **Settings**:

- **Appearance** — choose a theme/layout: **Classic** (the original look,
  default), **Emerald** (modern green & gold, softer surfaces, larger radii and
  padding), **Compact** (denser paddings, smaller text, tighter radii),
  **Ocean** (cool blue/teal), **Sunset** (warm amber/terracotta), **Violet**
  (purple/slate with a gold accent) or **High Contrast** (accessible
  black/white/yellow, sharp corners and stronger borders). Then pick an
  independent **UI style** — **Rounded** (default), **Flat**, **Sharp** or
  **Outlined** — and optionally a **Qt widget style** (System default or any
  style Qt provides, such as Fusion or Windows). Themes and UI styles preview
  immediately and stay independent of light/dark; the Qt widget style applies
  when you click OK.
- **Sound** — turn the subtle tap/success/delete effects on or off. Sound is
  silent and safe when no audio device is available.

Settings are remembered between launches. Existing theme choices from earlier
OpenAusBAS versions are copied from the old settings automatically.

## Google Drive sync

Google Drive backup is optional and uses the same hidden
`openausbas-sync.qbs` file in Drive's private `appDataFolder` as the mobile
OpenAusBAS app, so the two can share one workbook. The desktop app talks
directly from your device to Google Drive using its own Google OAuth client;
there is no OpenAusBAS server. Desktop OAuth is a public installed-app client,
so its client secret is not confidential and stays local; the sign-in token is
stored locally with user-only (0600) permissions.

1. Open **Settings → Cloud Backup** and click **Sign in with Google**.
2. Your browser opens Google sign-in and the account chooser. Pick an account
   and approve Drive app data access; the app finishes signing in.
3. Use **Sync now** for a full check, **Disconnect** to remove the local token,
   and keep **Sync automatically** enabled if you want the app to check Drive
   at launch (before opening the `.qbs`) and upload a consistent SQLite
   snapshot after you add, edit, delete or import data.

Each side keeps its data if both changed: the app saves timestamped conflict
copies such as `openausbas-conflict-*.qbs` in `backups/` before replacing a
file. The client secret is never logged. If the cloud dependencies or network
are unavailable the rest of the app keeps working offline.

### Publisher setup (one-time, for release builders)

Release builds ship the app's OAuth client credentials; end users only click
**Sign in with Google**. To configure a build:

1. Create a Google Cloud project, enable the **Google Drive API**, and set up
   an OAuth consent screen requesting the `drive.appdata`, `userinfo.email`
   and `openid` scopes.
2. Create a **Desktop app** OAuth client.
3. Either edit `open_ausbas/assets/google_oauth.json` with the client ID and
   secret, or add GitHub repository secrets `GOOGLE_OAUTH_CLIENT_ID` and
   `GOOGLE_OAUTH_CLIENT_SECRET` so the release workflow injects them before
   packaging. Local runs and local builds can also set
   `OPENAUSBAS_GOOGLE_CLIENT_ID` and `OPENAUSBAS_GOOGLE_CLIENT_SECRET`
   (`packaging/build.py` injects them into the bundled assets).

If no credentials are present the app shows a clear "not configured in this
build" message instead of asking users for a Client ID. Existing
`~/Documents/OpenAusBAS` data, choices and Google tokens are preserved.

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
  <tr>
    <td width="50%"><img src="docs/screenshots/dialog-settings.png" alt="Settings dialog with theme, UI style and Qt widget style choices"><br><sub><b>Settings</b> — 7 themes, UI styles and Qt widget style</sub></td>
    <td width="50%"><img src="docs/screenshots/dialog-cloud.png" alt="Settings Cloud Backup tab with optional Google Drive controls"><br><sub><b>Cloud backup</b> — optional Google Drive sync with Sign in with Google</sub></td>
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
  backups/    timestamped copies and Google Drive conflict copies
  exports/    PDF / CSV / HTML output
```

The data folder name `OpenAusBAS` is intentionally unchanged so existing
desktop installs and their `config.json` folder choice keep working after the
rename. The OS config folder also keeps the original name (`~/.config/OpenAusBAS/`
on Linux, `%APPDATA%\OpenAusBAS\` on Windows, `~/Library/Application Support/OpenAusBAS/`
on macOS) and holds `config.json`, `google_token.json` and `sync_state.json`.

Override the root with `OPEN_AUS_BAS_HOME`. Nothing is written inside the app
bundle. `data/`, `backups/`, `exports/` and `*.qbs` are gitignored — never
commit real records.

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
| macOS | `./packaging/build-macos.sh` | `OpenAusBAS-macOS-<arch>.dmg` and `OpenAusBAS-macOS-<arch>.zip` |
| Windows | `packaging\build-windows.bat` | `OpenAusBAS-Windows-<arch>.exe` |

The first run downloads PySide6 and PyInstaller (about 200 MB) and needs network
access; later runs reuse the virtualenv. Under the hood they all call the same
builder:

```bash
python3 -m venv ~/.local/share/openausbas-build/venv
~/.local/share/openausbas-build/venv/bin/pip install -r requirements.txt -r requirements-build.txt
~/.local/share/openausbas-build/venv/bin/python packaging/build.py
```

PyInstaller cannot cross-compile, so each artifact must be built on the OS it runs
on. [`.github/workflows/build.yml`](.github/workflows/build.yml) builds Linux,
Windows, macOS Intel and macOS Apple Silicon (x86_64 and arm64) on a `v*` tag or
on demand, and attaches every artifact plus `OpenAusBAS-demo.qbs` to the release.

## Repo layout

```
open_ausbas/
  bas.py        BAS calculation and ATO fields
  db.py         .qbs (SQLite) reader/writer, schema-compatible worksheets
  reports.py    report tables, CSV and HTML
  pdf.py        dependency-free PDF 1.4 writer
  calculator.py pure BAS calculator (no Qt)
  gui_qt.py     the window, tabs and dialogs (PySide6)
  ui_calculator.py  the Calculator tab
  ui_settings.py    Settings dialog (theme/layout, UI style, Qt style, sound, Google Drive)
  sound.py      subtle QSoundEffect sounds with headless fallback
  cloud_sync.py Google Drive appdata sync engine/client
  updates.py    GitHub release check, asset selection and self-installer (no Qt)
  ui_update.py  non-blocking update prompt, download/install QThreads and startup hook
  abn.py        ABN modulus-89 checksum
  rules.py      rules.json loading and update checks
  paths.py      where data, backups, exports and config live
  theme.py      light/dark themes, 7 layouts, UI styles and metrics
  icons.py      runtime-drawn icons and the QSS chevrons
  assets/       dark blue & gold app icon (PNG / ICO), UI sound WAVs, google_oauth.json
packaging/      PyInstaller builder (OpenAusBAS exe/.app/.dmg/tarball), per-OS build scripts, Omarchy installer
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
- **Upgrading from OpenAusBAS-Desktop or OpenAusBAS 0.4.x?** Your
  `~/Documents/OpenAusBAS` data, `config.json` home choice, theme setting and
  Google token path are preserved; the app now displays and installs as OpenAusBAS.
  Old `~/.local/opt/openausbas-desktop` installs and the `OpenAusBAS-Desktop`
  command keep working.
- **"Sign in with Google is not configured in this build."** This build has no
  bundled OAuth client credentials. Release builders should follow
  [Publisher setup](#publisher-setup-one-time-for-release-builders); end users
  never need to enter a Client ID or secret.

## Not included

- **Lodging / ATO submission** — there is no public ATO API for BAS lodgement; you
  copy the figures into myGov or send them to your accountant.
- **Automatic rule updates** — the ATO publishes rates as web pages, PDFs and
  spreadsheets, not an API. OpenAusBAS checks the project `rules.json` on launch,
  but you should still verify rates against the ATO each July.
- **ABN registration lookup** — the app checks the ABN checksum, not whether the
  business is registered; use the ABN Lookup web service for that.
- **Hosted sync service, passcode, attachments** — Google Drive sync is
  optional and uses the app's own public installed-app OAuth client; there is
  no vendor-run server.

## Legal

An independent project, not affiliated with or endorsed by any other software
vendor. It reads and edits `.qbs` data files you own, and copies no third-party
code, images or trademarks. Not legal or financial advice.

Licensed under the [MIT License](LICENSE).
