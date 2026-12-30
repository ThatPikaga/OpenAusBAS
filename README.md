<p align="center">
  <img src="open_ausbas/assets/icon_256.png" width="112" alt="OpenAusBAS app icon: gold kangaroo head with Southern Cross stars on a deep blue-teal rounded square">
</p>

<h1 align="center">OpenAusBAS</h1>

<p align="center">
  <b>Australian BAS, GST and PAYG bookkeeping for desktop, Android and the web.</b><br>
  Read, edit and calculate an Australian Business Activity Statement from your own <code>.qbs</code> file —
  offline-first, no telemetry, and optional Google Drive, Dropbox or Nextcloud sync between your computer and phone.
</p>

<p align="center">
  <a href="https://www.buymeacoffee.com/pikaga" target="_blank" rel="noopener">
    <img src="https://img.buymeacoffee.com/button-api/?text=Buy%20me%20a%20coffee&amp;emoji=&amp;slug=pikaga&amp;button_colour=FFDD00&amp;font_colour=000000&amp;font_family=Bree&amp;outline_colour=000000&amp;coffee_colour=ffffff" alt="Buy me a coffee" height="44">
  </a>
</p>

<p align="center">
  <a href="https://github.com/ThatPikaga/OpenAusBAS/releases/latest"><img alt="Latest release" src="https://img.shields.io/github/v/release/ThatPikaga/OpenAusBAS?style=flat-square&label=latest%20release"></a>
  <a href="https://github.com/ThatPikaga/OpenAusBAS/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/ThatPikaga/OpenAusBAS/actions/workflows/ci.yml/badge.svg"></a>
  <a href="LICENSE"><img alt="MIT license" src="https://img.shields.io/badge/license-MIT-blue?style=flat-square"></a>
  <img alt="Python 3.9 or newer" src="https://img.shields.io/badge/python-3.9%2B-3776AB?style=flat-square&logo=python&logoColor=white">
  <img alt="Qt 6 with PySide6" src="https://img.shields.io/badge/Qt%206-PySide6-41CD52?style=flat-square&logo=qt&logoColor=white">
  <img alt="Flutter for Android and Web" src="https://img.shields.io/badge/Flutter-Android%20%2B%20Web-02569B?style=flat-square&logo=flutter&logoColor=white">
  <img alt="Windows, macOS, Linux, FreeBSD, Android and Web" src="https://img.shields.io/badge/platforms-Windows%20%C2%B7%20macOS%20%C2%B7%20Linux%20%C2%B7%20FreeBSD%20%C2%B7%20Android%20%C2%B7%20Web-26282e?style=flat-square">
</p>

<p align="center">
  <a href="#desktop-downloads"><b>Download Desktop</b></a> ·
  <a href="#mobile-downloads"><b>Download Mobile</b></a> ·
  <a href="#features">Features</a> ·
  <a href="#screenshots">Screenshots</a> ·
  <a href="#downloads">Downloads</a> ·
  <a href="#build-from-source">Build from source</a> ·
  <a href="#release-pipeline-verification">Release &amp; verification</a> ·
  <a href="https://github.com/ThatPikaga/OpenAusBAS">GitHub</a>
</p>

> [!NOTE]
> **Two apps, one ledger format.** OpenAusBAS Desktop (Python/PySide6) and OpenAusBAS Mobile
> (Flutter for Android and the web/PWA) open the same `.qbs` SQLite workbook. Both work offline
> by default, collect no telemetry and keep your records on your device. Optional cloud sync
> (Google Drive, Dropbox or Nextcloud) shares one hidden `openausbas-sync.qbs` in your own
> storage — there is no OpenAusBAS server or account.

> [!WARNING]
> **Not tax advice, and it does not lodge anything.** OpenAusBAS calculates and exports figures
> from your entries and the bundled rate table. Check every number against the ATO or your
> accountant before submitting. See [`ATO-VERIFICATION.md`](ATO-VERIFICATION.md).

## What OpenAusBAS is

A `.qbs` file is a **plain SQLite 3 database**. OpenAusBAS reads and edits it directly, applies
the ATO's published BAS arithmetic to your income, expense and wage rows, and exports PDF, CSV,
TSV and HTML without a subscription, vendor account or internet connection for day-to-day work.

| | Desktop app | Mobile app |
|---|---|---|
| **Runs on** | Windows, macOS, Linux and FreeBSD | Android (APK) and any modern browser as an offline-first PWA |
| **Built with** | Python 3.9+ and PySide6 / Qt 6 | Flutter / Dart |
| **Best for** | Full BAS sheet, worksheet manager, detailed reports, CLI scripting and backups on your computer | Bookkeeping on your phone, receipt scanning and quick BAS/records/reports |
| **Shared** | `.qbs` SQLite files, `rules.json` ATO rate table, optional Google Drive / Dropbox / Nextcloud sync | Same |
| **Detailed docs** | [`docs/DESKTOP.md`](docs/DESKTOP.md) | [`mobile/README.md`](mobile/README.md) |

```mermaid
flowchart LR
    qbs[".qbs file<br/>(SQLite 3)"] --> desktop["OpenAusBAS Desktop"]
    qbs --> mobile["OpenAusBAS Mobile"]
    rules["rules.json<br/>(bundled ATO rate table)"] --> desktop
    rules --> mobile
    desktop <-->|"optional cloud sync"| drive["openausbas-sync.qbs<br/>in your own cloud storage"]
    mobile <-->|"optional cloud sync"| drive
    desktop --> out["BAS figures and exports<br/>PDF · CSV · TSV · HTML"]
    mobile --> out
    out --> lodge["you lodge at myGov<br/>or with your accountant"]
```

## Features

<table>
  <tr>
    <td width="50%" valign="top">
      <h3>🖥️ Desktop</h3>
      A full paper-style <b>BAS sheet</b> with My BAS Form profiles, QuickBAS-style GST options
      (including G21–G24), a July–June <b>Monthly</b> dialog, branded PDFs, a full-page
      <b>Worksheet Manager</b>, Records, Reports, Data Health, themes/layouts, backups, optional
      Drive sync, a non-blocking interactive guided tutorial, an in-app updater and a scriptable <b>CLI</b>.
    </td>
    <td width="50%" valign="top">
      <h3>📱 Mobile</h3>
      The same <b>BAS</b>, <b>Records</b> and <b>Reports</b> workflow on Android and the web,
      plus camera/photo <b>receipt scanning and on-device OCR</b>, repeating entries, wages
      withholding types, branded PDF/CSV/TSV exports, ATO rate updates, optional Drive sync and
      a guided tutorial. Installs as an Android APK or home-screen PWA.
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <h3>🔒 Local and private</h3>
      No account, no analytics and no OpenAusBAS server. The only network calls are optional
      optional cloud sync (Google Drive, Dropbox or Nextcloud), release update checks and ATO rate-table checks. Data, backups and
      exports live in folders you choose.
    </td>
    <td width="50%" valign="top">
      <h3>🔁 Shared workflow</h3>
      Both apps use the same <b>.qbs</b> schema and <b>rules.json</b> rates. Move a workbook by
      file or connect both to the same Google account to sync through one hidden Drive file.
    </td>
  </tr>
</table>

## Downloads

Download the build for your computer or phone from the
[latest release](https://github.com/ThatPikaga/OpenAusBAS/releases/latest), or browse
[all releases](https://github.com/ThatPikaga/OpenAusBAS/releases). Every release publishes a
`SHA256SUMS.txt`; `<ver>` is the version number, for example `0.11.0`.

Any release asset can also be fetched directly from
`https://github.com/ThatPikaga/OpenAusBAS/releases/latest/download/<filename>` — for example
[`SHA256SUMS.txt`](https://github.com/ThatPikaga/OpenAusBAS/releases/latest/download/SHA256SUMS.txt),
[`OpenAusBAS-demo.qbs`](https://github.com/ThatPikaga/OpenAusBAS/releases/latest/download/OpenAusBAS-demo.qbs)
(the invented demo workbook) and the
[Linux](https://github.com/ThatPikaga/OpenAusBAS/releases/latest/download/install-linux.sh) /
[macOS](https://github.com/ThatPikaga/OpenAusBAS/releases/latest/download/install-macos.sh) /
[Windows](https://github.com/ThatPikaga/OpenAusBAS/releases/latest/download/install-windows.ps1)
source installers.

### Desktop downloads

| System | Arch | Files | Install / notes |
|---|---|---|---|
| **Windows** | x64 | `OpenAusBAS-<ver>-windows-x64.msi`<br>`OpenAusBAS-<ver>-windows-x64-portable.zip` | Run the `.msi` installer, or unzip the portable build and run `OpenAusBAS.exe` |
| **Windows** | arm64 | `OpenAusBAS-<ver>-windows-arm64.msi`<br>`OpenAusBAS-<ver>-windows-arm64-portable.zip` | Windows on Arm (Snapdragon and other Arm PCs) |
| **macOS** | aarch64 | `OpenAusBAS-<ver>-macos-aarch64.dmg` | Apple silicon Macs; drag OpenAusBAS to Applications |
| **macOS** | x86_64 | `OpenAusBAS-<ver>-macos-x86_64.dmg` | Intel Macs; drag OpenAusBAS to Applications |
| **Linux** | x86_64 | `OpenAusBAS-<ver>-linux-x86_64.AppImage`<br>`OpenAusBAS-<ver>-linux-x86_64.deb`<br>`OpenAusBAS-<ver>-linux-x86_64.rpm`<br>`OpenAusBAS-<ver>-linux-x86_64.flatpak`<br>`OpenAusBAS-<ver>-linux-x86_64.tar.gz` | AppImage: `chmod +x` and run. Debian/Ubuntu: `sudo apt install ./…deb`. Fedora/openSUSE/RHEL: `sudo dnf install ./…rpm`. Flatpak: `flatpak install --user ./…flatpak`. Tarball: plain tree for scripts |
| **Linux** | aarch64 | `OpenAusBAS-<ver>-linux-aarch64.AppImage`<br>`OpenAusBAS-<ver>-linux-aarch64.deb`<br>`OpenAusBAS-<ver>-linux-aarch64.rpm`<br>`OpenAusBAS-<ver>-linux-aarch64.flatpak`<br>`OpenAusBAS-<ver>-linux-aarch64.tar.gz` | ARM64 Linux builds |
| **FreeBSD** | x86_64 | `OpenAusBAS-<ver>-freebsd-x86_64.pkg`<br>`OpenAusBAS-<ver>-freebsd-x86_64.tar.gz` | `pkg install ./…pkg`, or unpack the tarball under `/usr/local` |
| **FreeBSD** | aarch64 | `OpenAusBAS-<ver>-freebsd-aarch64.pkg`<br>`OpenAusBAS-<ver>-freebsd-aarch64.tar.gz` | ARM64 FreeBSD builds |

### Mobile downloads

| System | File / link | Install / notes |
|---|---|---|
| **Android** | `OpenAusBAS-mobile-<ver>-android-arm64.apk`<br>`OpenAusBAS-mobile-<ver>-android-armv7.apk`<br>`OpenAusBAS-mobile-<ver>-android-x86_64.apk`<br>**F-Droid flavour:** `OpenAusBAS-mobile-<ver>-fdroid-android-arm64.apk` | No Play Store listing. Download from the [latest release](https://github.com/ThatPikaga/OpenAusBAS/releases/latest) and allow installing from your browser/file manager. The `arm64` APK is for modern phones (arm64-v8a). The **F-Droid flavour** is disconnected from Google (Dropbox/Nextcloud sync + Tesseract on-device OCR; see [`docs/FDROID.md`](docs/FDROID.md)) |
| **Android** | [Hosted PWA](https://thatpikaga.github.io/OpenAusBAS/) | Open in Chrome on Android (menu → **Install app**) or Safari on iPhone/iPad (**Share → Add to Home Screen**); works offline after the first visit |
| **Web / PWA** | `OpenAusBAS-<ver>-web.zip` | Static web bundle: unzip and serve the folder over HTTPS, or host it anywhere; also available from the [latest release](https://github.com/ThatPikaga/OpenAusBAS/releases/latest) |

### One-line source installers (desktop fallback)

Prefer a package when one is available for your system. The source one-liners remain available
for any supported desktop, install without root/admin, and can be re-run to update in place:

**Linux** (Omarchy/Arch, Debian/Ubuntu, Fedora and other desktops):

```bash
curl -fsSL https://raw.githubusercontent.com/ThatPikaga/OpenAusBAS/master/packaging/install-linux.sh | sh
```

**macOS** (Apple Silicon and Intel):

```bash
curl -fsSL https://raw.githubusercontent.com/ThatPikaga/OpenAusBAS/master/packaging/install-macos.sh | sh
```

**Windows** (PowerShell):

```powershell
irm https://raw.githubusercontent.com/ThatPikaga/OpenAusBAS/master/packaging/install-windows.ps1 | iex
```

They need Python 3.9+ (with `venv` on Linux/macOS). Pin a release with `OPENBAS_VERSION=v0.11.0`,
or install a local archive/folder with `OPENBAS_SOURCE=...`; full steps and environment overrides
are in [`docs/DESKTOP.md`](docs/DESKTOP.md#one-line-installers).

### Verify your download

Download `SHA256SUMS.txt` beside the file and check it before installing:

```bash
# Linux / BSD
sha256sum -c SHA256SUMS.txt --ignore-missing
# macOS
shasum -a 256 -c SHA256SUMS.txt --ignore-missing
```

```powershell
# Windows PowerShell: compare with SHA256SUMS.txt
Get-FileHash .\OpenAusBAS-<ver>-windows-x64.msi -Algorithm SHA256
```

Windows packages are Authenticode-signed and macOS packages are signed/notarized when the release
signing secrets are configured; otherwise they are ad-hoc signed or unsigned and the OS may show a
warning, so check the SHA-256 above. Linux and FreeBSD packages are not code-signed. See
[Release pipeline & verification](#release-pipeline-verification) for details.

## Desktop app

OpenAusBAS Desktop is a native Python/PySide6 application for working with `.qbs` ledgers on a
computer. It gives you the full BAS sheet, worksheet management, detailed records and reports,
backups, optional cloud sync and an in-app updater.

**Supported platforms:** Windows x64/arm64, macOS (Apple silicon and Intel), Linux x86_64/aarch64
and FreeBSD x86_64/aarch64. See [Desktop downloads](#downloads) for packages and
[System requirements](#system-requirements) for details.

**Quick start:**

1. Download and install the package for your OS/arch from [Desktop downloads](#downloads), or use
   the [one-line source installer](#one-line-source-installers-desktop-fallback).
2. Launch OpenAusBAS. On first launch choose a data folder (or **Use default folder**), click
   **Open existing .qbs**, or create a new worksheet.
3. Try it with invented data first: download
   [`OpenAusBAS-demo.qbs`](https://github.com/ThatPikaga/OpenAusBAS/releases/latest/download/OpenAusBAS-demo.qbs)
   from the latest release and open it.
4. Read the [desktop guide](docs/DESKTOP.md) for every tab, field, export, backup location and
   troubleshooting step.

### Desktop highlights

- **BAS sheet and forms** — Annual, Q1–Q4 and Monthly periods; GST options 1, 2 and 3 (G21–G24
  with auto-worked G23 and reason codes); **My BAS Form** profiles (Show All Options, Simpler BAS,
  Forms A/C/D/F/U/V/W/X) that filter cards and PDFs while keeping hidden amounts in totals;
  owe/owed summaries, payment/refund, super estimate and extras with per-quarter Edit dialogs.
- **Branded PDFs and exports** — QuickBAS-style BAS and monthly PDFs with the selected form's
  fields and an OpenAusBAS footer (version, print time, project URL); PDF/HTML/CSV/TSV exports
  for BAS, summaries, detailed transactions and the exact visible rows in Records.
- **Records, Repeats and Wages** — Income, Expenses and Wages tabs with period/category filters,
  search, footer totals, sort, multi-select batch edit, duplicate confirmation, **Repeats**
  dropdowns (Daily/Weekly/Monthly, interval and **Repeats Until** calendar) and wage
  **Withheld Type** choices (PAYG Tax Withheld, Withheld No ABN, Withheld Other) feeding W2/W4/W3.
- **Worksheet Manager and Data Health** — one worksheet per business per financial year, with
  New/Duplicate/Edit, completion state, `.qbs` import, backup-on-delete, and a Data Health tab for
  out-of-year rows, warnings and annual-versus-quarters differences.
- **Themes and layouts** — colour themes (Classic, Emerald, Ocean, Sunset, Violet, Rose, Forest,
  Nord, Amber, High Contrast) with light/dark modes, independent layouts (Classic, Compact,
  Spacious) and UI styles (Rounded, Flat, Sharp, Outlined), plus optional subtle sound effects.
- **ATO rate updates** — bundled `rules.json` with source URLs and a `checked_on` date, plus an
  optional online check with progress bar and green **✓ Up to Date** status.
- **Data safety and backups** — the Python API is read-only by default; the GUI writes a
  timestamped SQLite snapshot to `backups/` before the first change and before destructive edits.
- **Optional cloud sync** — **Sign in with Google**, **Connect Dropbox** or **Connect Nextcloud** syncs the same hidden
  `openausbas-sync.qbs` used by mobile, with conflict backup copies and no OpenAusBAS server.
- **Updater with checksum verification** — checks GitHub releases on launch, downloads the
  matching package, verifies it against the release's `SHA256SUMS.txt` before installing, then
  restarts; source installs update by re-running the one-line installer.

### Screenshots

Screenshots use invented demo data for **Kangaroo Coast Coffee Roasters** and a checksum-valid
sample ABN, generated at 1400×820 by `tools/make_screenshots.py`. More captures (dialogs and
exports) are in [`docs/DESKTOP.md`](docs/DESKTOP.md#screenshots).

<table>
  <tr>
    <td width="50%"><img src="docs/screenshots/bas-sheet.png" alt="BAS sheet with My BAS Form picker, GST option, PAYG card, owe and owed summaries and Up to Date rate status"><br><sub><b>BAS sheet</b> — form picker, GST option, PAYG, owe/owed and rate status</sub></td>
    <td width="50%"><img src="docs/screenshots/worksheets.png" alt="Full-page Worksheet Manager with Show All/Hide Completed toggle, sidebar and worksheet table"><br><sub><b>Worksheet Manager</b> — New/Duplicate/Edit, completed filter and Import .qbs</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/screenshots/records-income.png" alt="Income tab with filters, repeating entries, table and TOTAL footer"><br><sub><b>Income</b> — filters, repeats, search, entry panel and TOTAL footer</sub></td>
    <td width="50%"><img src="docs/screenshots/records-wages.png" alt="Wages tab with employee filter, Withheld Type and superannuation columns"><br><sub><b>Wages</b> — Withheld Type, super and employee totals</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/screenshots/bas-monthly.png" alt="Monthly dialog with July to June tabs, GST Summary and PAYG Withholding cards"><br><sub><b>Monthly BAS</b> — July–June tabs, GST Summary and PAYG Withholding</sub></td>
    <td width="50%"><img src="docs/screenshots/reports.png" alt="Detailed Income Transactions report with totals and Export menu"><br><sub><b>Reports</b> — summary and detailed transaction views with Export</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/screenshots/export-pdf.png" alt="Exported BAS PDF with QuickBAS-style sections and OpenAusBAS branded footer"><br><sub><b>PDF export</b> — selected form fields and OpenAusBAS branded footer</sub></td>
    <td width="50%"><img src="docs/screenshots/dialog-settings.png" alt="Settings dialog with theme, layout, UI style and sound choices"><br><sub><b>Settings</b> — themes, layouts, UI styles and sound</sub></td>
  </tr>
</table>

### Data, backups and sync

- **Data root:** `~/Documents/OpenAusBAS` by default for packaged builds and one-line installs
  (or the checkout folder when running from source). Override it with `OPEN_AUS_BAS_HOME`.
  Inside are `data/` (working `.qbs`), `backups/` (timestamped snapshots and conflict copies) and
  `exports/` (default save folder).
- **Config and tokens:** in the OS config folder (`~/.config/OpenAusBAS/` on Linux,
  `%APPDATA%\OpenAusBAS\` on Windows, `~/Library/Application Support/OpenAusBAS/` on macOS).
  Preferences live in `QSettings`.
- **Backups:** automatic timestamped SQLite snapshots are written before the first edit and before
  destructive actions; manual backups and restore-with-safety-copy live under Settings → Data.
- **Cloud sync:** off until you connect Google Drive, Dropbox or Nextcloud in Settings → Cloud Backup.
  Desktop and mobile share one hidden `openausbas-sync.qbs` in your Drive's private app-data
  folder. If both sides changed, the app asks which copy to keep and saves the other as a
  timestamped backup first. See [`docs/DESKTOP.md`](docs/DESKTOP.md#cloud-sync-google-drive-dropbox-and-nextcloud) and
  [`mobile/docs/CLOUD_SYNC.md`](mobile/docs/CLOUD_SYNC.md).
- **Command line:** the BAS engine, data layer, CSV/HTML/PDF writers and CLI use only the Python
  standard library; see [`docs/DESKTOP.md`](docs/DESKTOP.md#command-line).

### System requirements

| | Requirement |
|---|---|
| **Windows** | Windows 10/11 x64 or arm64. The portable zip keeps settings beside the executable |
| **macOS** | Modern macOS on Apple silicon (aarch64) or Intel (x86_64); DMG drag-to-Applications install |
| **Linux** | x86_64 or aarch64 desktop with a modern glibc (glibc 2.31+). AppImage needs FUSE or can be extracted; `.deb`/`.rpm`/Flatpak use your system package manager |
| **FreeBSD** | FreeBSD 14+ x86_64/aarch64; install the native `.pkg` with `pkg` or unpack the tarball |
| **From source** | Python 3.9 or newer with `venv`, PySide6 and the packages in [`requirements.txt`](requirements.txt); about 250 MB of disk for the source virtualenv and dependencies |
| **Display / disk** | A resizable desktop window (1280×720 or larger recommended); data size is small SQLite files plus backups/exports |

Detailed installation, tutorial, CLI, build and troubleshooting notes are in
[`docs/DESKTOP.md`](docs/DESKTOP.md).

## Mobile app

OpenAusBAS Mobile is the Flutter app for Android and the web/PWA. It opens the same `.qbs`
workbooks and carries the BAS, Records, Reports and Settings workflow on a phone or in a browser,
with on-device receipt OCR and a 30-step interactive guided tutorial.

**Platforms:** Android (APK: `arm64` for modern phones, plus `armv7` for older 32-bit phones and `x86_64` for emulators) and
any modern browser as an installable offline-first PWA.

**Install:**

1. **Android:** download `OpenAusBAS-mobile-<ver>-android-<abi>.apk` from the
   [latest release](https://github.com/ThatPikaga/OpenAusBAS/releases/latest), open it and allow
   installation. There is no Play Store listing.
2. **Web/PWA:** open **<https://thatpikaga.github.io/OpenAusBAS/>** and install it from
   Chrome (Android) or Safari (iPhone/iPad), or unzip `OpenAusBAS-<ver>-web.zip` from the latest
   release onto any static HTTPS host.
3. **Build locally:** see [Build from source](#build-from-source) and the
   [mobile guide](mobile/README.md#build-and-test).

### Mobile highlights

- **BAS tab** — Annual, Q1–Q4 and Monthly periods; **My BAS Form** profiles that filter cards
  and PDFs; GST reporting options 1–3 including G21–G24 with auto-worked G23 and reason codes;
  GST/PAYG cards, owe/owed cards, payment/refund strip and July–June monthly summary with PDF.
- **Records, Repeats and Wages** — income, expenses and wages with period/category/search filters,
  sort, multi-select batch edit and footer totals; repeating entries (**Repeats**, **Repeats
  Every**, **Repeats Until**, up to 500 dates with duplicate checks); wages with withheld types
  (PAYG / No ABN / Other) feeding W2/W4/W3.
- **Receipts and OCR** — camera or photo-library capture, downscaling, on-device OCR (ML Kit on
  Android, Tesseract in the browser), merchant/ABN/date/total/GST parsing, category suggestions,
  GST mismatch warnings and a review screen before saving.
- **Reports and exports** — income, expenses, wages, super and profit & loss by month, quarter or
  year; PDF, CSV, TSV and BAS share exports with branded PDF footers and `Page N of M` footers.
- **Rates** — online ATO rate-table check on launch and on demand, with download progress, green
  **Up to Date** tick and bundled offline fallback.
- **Data and sync** — real `.qbs` files, automatic timestamped backups, import/export, data-health
  checks, and optional Google Drive / Dropbox / Nextcloud sync through the same hidden `openausbas-sync.qbs`
  file used by desktop, with conflict resolution.
- **Tutorial and appearance** — 30-step / 7-chapter interactive, non-blocking guided tour with
  animated fake-tap indicators; tap the real highlighted controls to advance, with wrong taps
  ignored and a gentle hint; replayable from Settings; System/Light/Dark theme and sound effects.

### Mobile screenshots

Captured from the web/PWA build with the invented demo data (393×851 phone viewport).

<table>
  <tr>
    <td width="33%" align="center"><img src="mobile/docs/screenshots/bas.png" alt="Mobile BAS screen leading with amount to pay, period chips and a combined Reporting option and form row" width="240"><br><sub><b>BAS</b> — amount to pay, periods, quick actions and combined option/form row</sub></td>
    <td width="33%" align="center"><img src="mobile/docs/screenshots/records.png" alt="Mobile Records screen listing income transactions" width="240"><br><sub><b>Records</b> — income, expenses and wages with filters and totals</sub></td>
    <td width="33%" align="center"><img src="mobile/docs/screenshots/reports.png" alt="Mobile Reports screen with profit and loss" width="240"><br><sub><b>Reports</b> — category/P&amp;L tables with PDF, CSV and TSV export</sub></td>
  </tr>
  <tr>
    <td width="33%" align="center"><img src="mobile/docs/screenshots/monthly.png" alt="Mobile Monthly summary sheet with July-June tabs and GST and PAYG cards" width="240"><br><sub><b>Monthly</b> — July–June tabs, GST Summary and PAYG Withholding</sub></td>
    <td width="33%" align="center"><img src="mobile/docs/screenshots/repeats.png" alt="Mobile Add expense form showing Repeats Monthly, Repeats Every and Repeats Until" width="240"><br><sub><b>Repeats</b> — frequency, interval and Repeats Until date picker</sub></td>
    <td width="33%" align="center"><img src="mobile/docs/screenshots/wages.png" alt="Mobile Add wage form showing PAYG Tax Withheld, Withheld No ABN and Withheld Other" width="240"><br><sub><b>Wages</b> — withheld types, super and repeats</sub></td>
  </tr>
  <tr>
    <td width="33%" align="center"><img src="mobile/docs/screenshots/rates.png" alt="Mobile Settings Rates card with GST and super rates and Up to Date tick" width="240"><br><sub><b>Rates</b> — checked date, rates and Up to Date tick</sub></td>
    <td width="33%" align="center"><img src="mobile/docs/screenshots/categories.png" alt="Mobile Categories sheet with search field" width="240"><br><sub><b>Categories</b> — search, edit and add categories and employees</sub></td>
    <td width="33%" align="center"><img src="mobile/docs/screenshots/settings-cloud.png" alt="Mobile Settings screen showing cloud backup controls" width="240"><br><sub><b>Cloud backup</b> — opt-in Google Drive, Dropbox or Nextcloud sync</sub></td>
  </tr>
</table>

### Build mobile locally

Requires Flutter/Dart (the Pages workflow uses Flutter 3.50.4, Dart 3.14+), the Android SDK for
APKs, and `python3`, `node` and `openssl` for the web verification and local HTTPS server. Run
from `mobile/`:

```bash
cd mobile
flutter pub get
flutter analyze
flutter test
bash tools/test-web.sh
bash tools/build-web.sh
flutter build apk --release --split-per-abi
```

Full feature docs, hosting notes, cloud setup, troubleshooting and the project map are in
[`mobile/README.md`](mobile/README.md), [`mobile/docs/WEB.md`](mobile/docs/WEB.md),
[`mobile/docs/HOSTING.md`](mobile/docs/HOSTING.md) and
[`mobile/docs/CLOUD_SYNC.md`](mobile/docs/CLOUD_SYNC.md).

## Build from source

### Desktop

Requires Python 3.9 or newer. Clone the repository and install the packages in
[`requirements.txt`](requirements.txt):

```bash
git clone https://github.com/ThatPikaga/OpenAusBAS.git
cd OpenAusBAS
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
./OpenAusBAS                       # macOS / Linux launcher
# or: .venv/bin/python -m open_ausbas.gui_qt
```

On Windows use `py -3 -m venv .venv`, `.venv\Scripts\python -m pip install -r requirements.txt`,
then `.venv\Scripts\python -m open_ausbas.gui_qt`. Running from a checkout keeps its data root
inside the checkout unless you choose another folder or set `OPEN_AUS_BAS_HOME`; packaged builds
and one-line installs use `~/Documents/OpenAusBAS` (or the folder you choose).

Run the desktop checks:

```bash
.venv/bin/python -m pip install ruff
.venv/bin/python -m unittest discover -s tests -q
.venv/bin/python -m ruff check .
.venv/bin/python tools/make_demo.py build/demo/OpenAusBAS.qbs
.venv/bin/python tests/verify.py build/demo/OpenAusBAS.qbs
python3 tools/check_readme.py --offline
```

On Linux CI, tests run with `QT_QPA_PLATFORM=offscreen`. Optional local PyInstaller build scripts
and release details are in [`docs/DESKTOP.md`](docs/DESKTOP.md#build-test-and-release) and
[`packaging/`](packaging/).

### Mobile

Requires Flutter with Dart 3.14+ (the Pages workflow uses Flutter 3.50.4) and the Android SDK for
APKs. From the repository root:

```bash
cd mobile
flutter pub get
flutter analyze
flutter test
bash tools/test-web.sh
BASE_HREF=/OpenAusBAS/ bash tools/build-web.sh
flutter build apk --release --split-per-abi
```

The build outputs land under `mobile/build/`. See [`mobile/README.md`](mobile/README.md#build-and-test)
for web serving, service-worker checks and Android details. The web PWA is deployed by the
repository's GitHub Pages workflow.

## Release pipeline & verification

Releases are built from version tags (`v*`) on the main repository. The release matrix covers:

- **Desktop:** Windows x64/arm64 (`.msi` and portable `.zip`), macOS aarch64/x86_64 (`.dmg`),
  Linux x86_64/aarch64 (`.AppImage`, `.deb`, `.rpm`, `.flatpak`, `.tar.gz`), and FreeBSD
  x86_64/aarch64 (`.pkg`, `.tar.gz`).
- **Mobile:** Android APKs named `OpenAusBAS-mobile-<ver>-android-<abi>.apk`, the hosted PWA,
  and the static web bundle `OpenAusBAS-<ver>-web.zip`.
- **Release metadata:** `OpenAusBAS-demo.qbs`, the contribution source installers, release notes
  from [`packaging/RELEASE_BODY.md`](packaging/RELEASE_BODY.md), and a `SHA256SUMS.txt` covering
  the published assets.

**Signing status.** Windows Authenticode signing and macOS Developer ID signing/notarization are
applied when the release signing secrets are configured; otherwise those builds are ad-hoc signed
or unsigned and the OS may warn before opening. Linux and FreeBSD packages are not code-signed.
Android release APKs use the configured release keystore when available; local builds use the
standard debug/Fallback signing. Always compare the SHA-256 against `SHA256SUMS.txt`.

**Auto-updater and checksum verification.** The desktop app checks GitHub releases quietly on
launch. When a newer version is offered, **Update now** downloads the matching package for the
device's OS and architecture, verifies its SHA-256 against the release's `SHA256SUMS.txt` before
installing, then restarts into the new version while keeping your data, backups and exports.
Checks fail harmlessly offline and offer **Open release page** as a fallback. Source installs
update by re-running the same one-line installer (optionally with `OPENBAS_VERSION`).

**How to verify a download:**

```bash
sha256sum -c SHA256SUMS.txt --ignore-missing       # Linux / BSD
shasum -a 256 -c SHA256SUMS.txt --ignore-missing   # macOS
```

```powershell
Get-FileHash .\OpenAusBAS-<ver>-windows-x64.msi -Algorithm SHA256   # compare to SHA256SUMS.txt
```

On Windows you can also inspect the Authenticode signature with `Get-AuthenticodeSignature` or
`signtool verify /pa <file>`, and on macOS `codesign --verify --deep --strict OpenAusBAS.app` and
`spctl --assess --type execute OpenAusBAS.app` when a signed build was published. Android APKs can
be inspected with `apksigner verify --print-certs <apk>`.

**Continuous integration:** [`ci.yml`](.github/workflows/ci.yml) runs ruff, the desktop unit test
suite on Python 3.9, 3.11 and 3.13, demo workbook verification and the README link check. The
release and optional-build definitions live in [`.github/workflows/`](.github/workflows/).

## Repository layout

```text
open_ausbas/          Desktop Python/PySide6 package (BAS engine, UI, CLI, sync, updates)
docs/
  DESKTOP.md          Detailed desktop guide, tutorial, CLI, build, troubleshooting and FAQ
  screenshots/        Desktop screenshots (1400x820)
mobile/               Flutter mobile app (Android + Web/PWA) and its docs
  lib/                Dart core maths, SQLite .qbs data, receipts/OCR, services, UI
  assets/             Mobile rules.json, branding, fonts, sounds, OAuth template
  web/                PWA shell, manifest, service worker, sqlite3.wasm, Tesseract assets
  tools/              Web build/test, local HTTPS server, service-worker checks
  docs/               WEB.md, HOSTING.md, CLOUD_SYNC.md, mobile screenshots
  test/               Flutter unit and widget tests
packaging/            Desktop installers, PyInstaller builder and release notes
tools/                Desktop demo data, screenshots, README link checker, icon helpers
tests/                Desktop unit/UI tests and demo verification
rules.json            Desktop bundled ATO rate table (checked_on + source URLs)
ATO-VERIFICATION.md   What the bundled ATO rules were checked against
.github/workflows/    CI, release packaging and optional build workflows
```

The desktop packages and optional PyInstaller builds are driven by [`packaging/`](packaging/),
and the root [`rules.json`](rules.json) is the desktop table while
[`mobile/assets/rules.json`](mobile/assets/rules.json) is the mobile table. Update both with a
cited ATO source when rates change.

## Contributing, security and license

- **Contributing:** fork the repository, branch from `master`, keep `.qbs` schema compatibility
  and layering (desktop `open_ausbas/` stays importable without Qt for the engine/CLI; mobile
  `mobile/lib/core/` stays pure Dart with platform code behind platform adapters), and run the
  desktop and/or mobile checks above. When changing rates in either `rules.json`, cite the ATO
  source in the same commit. See [`docs/DESKTOP.md`](docs/DESKTOP.md) and
  [`mobile/README.md`](mobile/README.md) for module details.
- **Security and privacy:** no analytics, tracking or telemetry; no OpenAusBAS server or account.
  Report a vulnerability or privacy concern privately through GitHub's security advisory for
  `ThatPikaga/OpenAusBAS`.
- **License:** [MIT](LICENSE) — see also [`mobile/LICENSE`](mobile/LICENSE). Third-party
  dependencies (PySide6/Qt, google-auth-oauthlib, certifi, PyInstaller for builds; Flutter
  packages for mobile) are distributed under their own licenses.
- **Not tax advice:** an independent project, not affiliated with, sponsored by or endorsed by the
  ATO or any other software vendor. Nothing in this repository or the app is legal, financial or
  tax advice. **Always verify every figure against the ATO or your accountant before lodging a
  BAS.**
