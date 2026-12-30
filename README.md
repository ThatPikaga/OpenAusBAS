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
  <a href="#screenshots">Screenshots</a> ·
  <a href="#build-from-source">Build from source</a> ·
  <a href="#release-pipeline-and-verification">Releases</a> ·
  <a href="https://github.com/ThatPikaga/OpenAusBAS">GitHub</a>
</p>

> [!WARNING]
> **Not tax advice, and it does not lodge anything.** OpenAusBAS calculates and exports figures
> from your entries and the bundled rate table. Check every number against the ATO or your
> accountant before submitting. See [`ATO-VERIFICATION.md`](ATO-VERIFICATION.md).

## What OpenAusBAS is

OpenAusBAS has two apps that open the same `.qbs` file. A `.qbs` file is a **plain SQLite 3
database**. Both apps apply the ATO's published BAS arithmetic to your income, expense and wage
rows, work offline by default, collect no telemetry and keep records on your device. There is no
OpenAusBAS server or account. Optional cloud sync (Google Drive, Dropbox or Nextcloud) shares one
`openausbas-sync.qbs` in your own storage.

| | Desktop app | Mobile app |
|---|---|---|
| **Runs on** | Windows, macOS, Linux and FreeBSD | Android (APK) and any modern browser as an offline-first PWA |
| **Built with** | Python 3.9+ and PySide6 / Qt 6 | Flutter / Dart |
| **Best for** | Full BAS sheet, Worksheet Manager, detailed reports, CLI scripting and backups | Bookkeeping on your phone, receipt scanning and quick BAS, records and reports |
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

Both apps share the same `.qbs` schema and `rules.json` rates. Move a workbook by file, or sync
both devices through the same cloud account.

## Downloads

Download from the [latest release](https://github.com/ThatPikaga/OpenAusBAS/releases/latest), or
browse [all releases](https://github.com/ThatPikaga/OpenAusBAS/releases). Each release includes
`SHA256SUMS.txt` and the demo workbook `OpenAusBAS-demo.qbs` (invented data).

In the file names below, `<ver>` is the **desktop** version (for example `0.11.0`) and
`<mobile-ver>` is the **mobile** version (for example `0.9.0`). They are released independently.

### Desktop downloads

| System | Arch | Files | Install / notes |
|---|---|---|---|
| **Windows** | x64 | `OpenAusBAS-<ver>-windows-x64.msi`<br>`OpenAusBAS-<ver>-windows-x64-portable.zip` | Run the `.msi`, or unzip the portable build and run `OpenAusBAS.exe`. The portable build installs nothing; data still goes to `Documents\OpenAusBAS` |
| **Windows** | arm64 | `OpenAusBAS-<ver>-windows-arm64.msi`<br>`OpenAusBAS-<ver>-windows-arm64-portable.zip` | Windows on Arm (Snapdragon and other Arm PCs) |
| **macOS** | aarch64 | `OpenAusBAS-<ver>-macos-aarch64.dmg` | Apple silicon; drag OpenAusBAS to Applications |
| **macOS** | x86_64 | `OpenAusBAS-<ver>-macos-x86_64.dmg` | Intel Macs; drag OpenAusBAS to Applications |
| **Linux** | x86_64 | `OpenAusBAS-<ver>-linux-x86_64.AppImage`, `.deb`, `.rpm`, `.flatpak`, `.tar.gz` | AppImage: `chmod +x` and run. Debian/Ubuntu: `sudo apt install ./…deb`. Fedora/openSUSE: `sudo dnf install ./…rpm`. Flatpak: `flatpak install --user ./…flatpak`. Tarball: plain tree for scripts |
| **Linux** | aarch64 | `OpenAusBAS-<ver>-linux-aarch64.*` (same five formats) | ARM64 Linux builds |
| **FreeBSD** | x86_64 | `OpenAusBAS-<ver>-freebsd-x86_64.pkg`, `.tar.gz` | `pkg install ./…pkg`, or unpack the tarball under `/usr/local` |
| **FreeBSD** | aarch64 | `OpenAusBAS-<ver>-freebsd-aarch64.pkg`, `.tar.gz` | ARM64 FreeBSD builds |

### Mobile downloads

| System | File / link | Install / notes |
|---|---|---|
| **Android** | `OpenAusBAS-mobile-<mobile-ver>-android-arm64.apk` (most phones), `-armv7.apk` (older 32-bit), `-x86_64.apk` (emulators) | Download from the [latest release](https://github.com/ThatPikaga/OpenAusBAS/releases/latest) and allow installing from your browser or file manager. No Play Store listing |
| **Android (F-Droid build)** | `OpenAusBAS-mobile-<mobile-ver>-fdroid-android-arm64.apk`, `-armv7.apk`, `-x86_64.apk` | Same app without Google services: Dropbox/Nextcloud sync and on-device Tesseract OCR. See [`docs/FDROID.md`](docs/FDROID.md) |
| **Web / PWA** | [Hosted app](https://thatpikaga.github.io/OpenAusBAS/) or `OpenAusBAS-<ver>-web.zip` | Chrome (Android): menu → **Install app**. Safari (iPhone/iPad): **Share → Add to Home Screen**. The zip can be served from any static HTTPS host |

### Source installers (desktop fallback)

If no package fits your system, these one-liners install the latest source into a private
virtual environment, need no root or admin rights, and can be re-run to update:

```bash
# Linux (Omarchy/Arch, Debian/Ubuntu, Fedora and others)
curl -fsSL https://raw.githubusercontent.com/ThatPikaga/OpenAusBAS/master/packaging/install-linux.sh | sh
# macOS (Apple silicon and Intel)
curl -fsSL https://raw.githubusercontent.com/ThatPikaga/OpenAusBAS/master/packaging/install-macos.sh | sh
# FreeBSD (as root; see packaging/install-freebsd.sh)
fetch -o install-freebsd.sh https://raw.githubusercontent.com/ThatPikaga/OpenAusBAS/master/packaging/install-freebsd.sh
```

```powershell
# Windows (PowerShell)
irm https://raw.githubusercontent.com/ThatPikaga/OpenAusBAS/master/packaging/install-windows.ps1 | iex
```

Pin a release with `OPENBAS_VERSION=v0.11.0`, or install from a local archive with
`OPENBAS_SOURCE=...`. Full steps are in [`docs/DESKTOP.md`](docs/DESKTOP.md#one-line-installers).

### Verify your download

Check the file against `SHA256SUMS.txt` before installing:

```bash
sha256sum -c SHA256SUMS.txt --ignore-missing       # Linux / BSD
shasum -a 256 -c SHA256SUMS.txt --ignore-missing   # macOS
```

```powershell
Get-FileHash .\OpenAusBAS-<ver>-windows-x64.msi -Algorithm SHA256   # compare with SHA256SUMS.txt
```

Windows and macOS builds are signed and notarised only when the release has the signing secrets;
otherwise the OS may warn before opening. Linux and FreeBSD packages are not code-signed. Details
are in [Release pipeline and verification](#release-pipeline-and-verification).

## Desktop app

OpenAusBAS Desktop is a Python/PySide6 application for working with `.qbs` ledgers on a computer.

**Quick start:**

1. Install the package for your system from [Desktop downloads](#desktop-downloads), or use the
   [source installer](#source-installers-desktop-fallback).
2. Launch OpenAusBAS. On first launch choose a data folder, click **Open existing .qbs**, or create a
   new worksheet.
3. Try it with invented data first: open
   [`OpenAusBAS-demo.qbs`](https://github.com/ThatPikaga/OpenAusBAS/releases/latest/download/OpenAusBAS-demo.qbs)
   from the latest release.
4. Read the [desktop guide](docs/DESKTOP.md) for every tab, field, export, backup location and
   troubleshooting step.

**At a glance:** BAS sheet with My BAS Form profiles, GST options 1–3 and a July–June monthly view;
Income, Expenses and Wages records with repeating entries; Reports and branded PDF, CSV, TSV and HTML
exports; a full-page Worksheet Manager with Data Health checks; themes, layouts and a scriptable CLI.
Feature detail is in [`docs/DESKTOP.md`](docs/DESKTOP.md#what-openausbas-is).

### Screenshots

Screenshots use invented demo data for **Kangaroo Coast Coffee Roasters** and a checksum-valid
sample ABN. More captures are in [`docs/DESKTOP.md`](docs/DESKTOP.md#screenshots).

<table>
  <tr>
    <td width="50%"><img src="docs/screenshots/bas-sheet.png" alt="BAS sheet with My BAS Form picker, GST option, PAYG card, owe and owed summaries and Up to Date rate status"><br><sub><b>BAS sheet</b> — form picker, GST option, PAYG, owe/owed and rate status</sub></td>
    <td width="50%"><img src="docs/screenshots/worksheets.png" alt="Full-page Worksheet Manager with Show All/Hide Completed toggle, sidebar and worksheet table"><br><sub><b>Worksheet Manager</b> — New/Duplicate/Edit, completed filter and Import .qbs</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/screenshots/records-income.png" alt="Income tab with filters, repeating entries, table and TOTAL footer"><br><sub><b>Income</b> — filters, repeats, search, entry panel and TOTAL footer</sub></td>
    <td width="50%"><img src="docs/screenshots/export-pdf.png" alt="Exported BAS PDF with QuickBAS-style sections and OpenAusBAS branded footer"><br><sub><b>PDF export</b> — selected form fields and OpenAusBAS branded footer</sub></td>
  </tr>
</table>

### Data, backups and cloud sync

- **Data root:** `~/Documents/OpenAusBAS` (or the checkout folder when running from source). Override
  with `OPEN_AUS_BAS_HOME`. It holds `data/` (working `.qbs`), `backups/` and `exports/`.
- **Backups:** a timestamped SQLite snapshot is written before the first change and before
  destructive edits. Details are in [`docs/DESKTOP.md`](docs/DESKTOP.md#files-backups-and-data-locations).
- **Cloud sync:** off until you connect Google Drive, Dropbox or Nextcloud in Settings → Cloud Backup.
  Desktop and mobile share one `openausbas-sync.qbs`: a hidden app-data file on Google Drive, or
  `OpenAusBAS/openausbas-sync.qbs` on Dropbox and Nextcloud. If both sides changed, the app asks
  which copy to keep and saves the other as a backup first. See
  [`docs/DESKTOP.md`](docs/DESKTOP.md#cloud-sync-google-drive-dropbox-and-nextcloud) and
  [`mobile/docs/CLOUD_SYNC.md`](mobile/docs/CLOUD_SYNC.md).

### System requirements

| | Requirement |
|---|---|
| **Windows** | Windows 10/11, x64 or arm64 |
| **macOS** | Modern macOS on Apple silicon or Intel; DMG drag-to-Applications install |
| **Linux** | x86_64 or aarch64 with glibc 2.39 or newer (the packages are built on Ubuntu 24.04). AppImage needs FUSE or can be extracted |
| **FreeBSD** | FreeBSD 14+, x86_64 or aarch64 |
| **From source** | Python 3.9+ with `venv`, PySide6 and the packages in [`requirements.txt`](requirements.txt); about 200 MB of disk for the virtualenv |
| **Display** | A resizable window, 1280×720 or larger recommended |

## Mobile app

OpenAusBAS Mobile is the Flutter app for Android and the web/PWA. It opens the same `.qbs` workbooks
and offers the BAS, Records, Reports and Settings workflow on a phone or in a browser, with
on-device receipt OCR and a guided tutorial.

**Highlights:** BAS tab with the same form profiles and GST options as desktop; Records with
repeating entries and wage withholding types; receipt capture and on-device OCR with a review
screen before saving; PDF, CSV and TSV reports and exports; ATO rate-table checks; optional cloud
sync; and a replayable tutorial. Full feature detail is in [`mobile/README.md`](mobile/README.md#features).

### Mobile screenshots

Captured from the web/PWA build with the invented demo data.

<table>
  <tr>
    <td width="33%" align="center"><img src="mobile/docs/screenshots/bas.png" alt="Mobile BAS screen leading with amount to pay, period chips and a combined Reporting option and form row" width="240"><br><sub><b>BAS</b> — amount to pay, periods, quick actions and combined option/form row</sub></td>
    <td width="33%" align="center"><img src="mobile/docs/screenshots/records.png" alt="Mobile Records screen listing income transactions" width="240"><br><sub><b>Records</b> — income, expenses and wages with filters and totals</sub></td>
    <td width="33%" align="center"><img src="mobile/docs/screenshots/reports.png" alt="Mobile Reports screen with profit and loss" width="240"><br><sub><b>Reports</b> — category and P&amp;L tables with PDF, CSV and TSV export</sub></td>
  </tr>
</table>

More mobile captures are in [`mobile/README.md`](mobile/README.md#screenshots).

## Build from source

### Desktop

Requires Python 3.9 or newer:

```bash
git clone https://github.com/ThatPikaga/OpenAusBAS.git
cd OpenAusBAS
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
./OpenAusBAS                       # macOS / Linux launcher
```

On Windows use `py -3 -m venv .venv`, `.venv\Scripts\python -m pip install -r requirements.txt`, then
`.venv\Scripts\python -m open_ausbas.gui_qt`. Checks and PyInstaller builds are described in
[`docs/DESKTOP.md`](docs/DESKTOP.md#build-test-and-release).

### Mobile

Requires Flutter 3.50.4 (Dart 3.14+) and the Android SDK for APKs:

```bash
cd mobile
flutter pub get
flutter analyze
flutter test
flutter build apk --release --split-per-abi
```

Web builds, service-worker checks and hosting are in [`mobile/README.md`](mobile/README.md#build-and-test).

## Release pipeline and verification

A `v*` tag publishes the desktop packages and companion mobile files as one GitHub release with
`SHA256SUMS.txt`. Pushes to `master` that change `mobile/` redeploy the hosted web app. The F-Droid
build is separate and follows `mobile-v*` tags.

- Release steps and what each CI job builds: [`docs/RELEASING_MOBILE.md`](docs/RELEASING_MOBILE.md)
  and [`docs/DESKTOP.md`](docs/DESKTOP.md#build-test-and-release).
- Release notes template: [`packaging/RELEASE_BODY.md`](packaging/RELEASE_BODY.md).
- F-Droid recipe and status: [`docs/FDROID.md`](docs/FDROID.md).

**Signing.** Windows Authenticode and macOS Developer ID signing and notarisation run only when the
release signing secrets are configured; otherwise those builds are ad-hoc signed or unsigned.
Android release APKs use the release keystore when it is configured. Linux and FreeBSD packages are
not code-signed. Compare every download with `SHA256SUMS.txt`.

**Desktop auto-update.** The desktop app checks GitHub releases on launch. **Update now** downloads
the package for your OS and architecture, verifies its SHA-256 against `SHA256SUMS.txt`, then
restarts and keeps your data. Offline checks fail quietly and offer **Open release page**.

**Continuous integration:** [`ci.yml`](.github/workflows/ci.yml) runs `ruff`, the desktop unit tests
on Python 3.9, 3.11 and 3.13, demo-workbook verification, the README link check, and the mobile
`flutter analyze` and `flutter test` jobs, including a staged F-Droid-flavour analysis.

## Repository layout

```text
open_ausbas/     Desktop Python/PySide6 package (BAS engine, UI, CLI, sync, updates)
mobile/          Flutter app for Android and the web/PWA (see mobile/README.md)
docs/            Desktop guide, F-Droid and mobile release runbooks, screenshots
packaging/       Desktop installers, PyInstaller builder, Android and web packaging
tools/ tests/    Desktop demo and screenshot tools; desktop unit tests
rules.json       Desktop ATO rate table (mobile has its own in mobile/assets/)
.github/workflows/  CI, release packaging and the mobile web deployment
```

The ATO rate tables are `rules.json` (desktop) and `mobile/assets/rules.json` (mobile). When rates
change, update both and cite the ATO source in the same commit.

## Contributing, security and license

- **Contributing:** fork the repository, branch from `master`, keep `.qbs` schema compatibility, and
  run the checks above. Module rules are in [`docs/DESKTOP.md`](docs/DESKTOP.md#repo-layout) and
  [`mobile/README.md`](mobile/README.md).
- **Security and privacy:** no analytics, tracking or telemetry. Report a vulnerability or privacy
  concern privately through GitHub's security advisory for `ThatPikaga/OpenAusBAS`. The privacy
  policy is [`PRIVACY.md`](PRIVACY.md).
- **License:** [MIT](LICENSE), also [`mobile/LICENSE`](mobile/LICENSE). Third-party dependencies keep
  their own licences.
- **Not tax advice:** OpenAusBAS is an independent project, not affiliated with or endorsed by the ATO
  or any software vendor. Always verify every figure against the ATO or your accountant before
  lodging a BAS.
