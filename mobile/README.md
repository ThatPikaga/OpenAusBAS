# OpenAusBAS Mobile

[Main repository README](../README.md) · [Downloads](../README.md#downloads) ·
[Desktop app](../docs/DESKTOP.md)

## Download and install

- **Hosted PWA (phone and computer):** **https://thatpikaga.github.io/OpenAusBAS/**
  Open it in Chrome on Android (menu → **Install app**) or Safari on iPhone/iPad
  (**Share → Add to Home Screen**). It works offline after the first visit and
  updates automatically when a new build is deployed.
- **Latest release:** **https://github.com/ThatPikaga/OpenAusBAS/releases/latest**
  Download `OpenAusBAS-mobile-<ver>-android-<abi>.apk` for Android, or
  `OpenAusBAS-<ver>-web.zip` for a static web build: unzip it and serve the
  folder, or upload it to any static host. From `mobile/`,
  `bash tools/build-web.sh` also produces the same `build/web/` output from
  source.
- **Android build:** there is no Play Store listing. Prebuilt APKs are attached
  to releases (split per ABI: `arm64` for modern phones, `armv7` for
  older 32-bit ARM devices and `x86_64` for emulators). To build locally from `mobile/`
  with Flutter and the Android SDK:
  `flutter build apk --release --split-per-abi`. The application ID is
  `au.openausbas.app`; Android bundles ML Kit text recognition so receipt scanning
  works offline. An **F-Droid-compatible flavour** (`bash packaging/android/package-fdroid.sh`)
  removes Google Play Services/ML Kit, hides Google Drive sync and uses Tesseract
  on-device OCR; see [`../docs/FDROID.md`](../docs/FDROID.md). Release signing reads `ANDROID_KEYSTORE_PATH`, `ANDROID_KEYSTORE_PASSWORD`,
  `ANDROID_KEY_ALIAS` and optional `ANDROID_KEY_PASSWORD` from the environment or Gradle
  properties; without them builds fall back to the debug key.
- **Companion desktop app:** [OpenAusBAS Desktop](../README.md) (Python/PySide6)
  for Windows, macOS, Linux and FreeBSD lives in the same repository and opens
  the same `.qbs` files; it can share optional Google Drive, Dropbox or Nextcloud sync.

<p align="center">
  <img src="assets/branding/icon.png" alt="OpenAusBAS app icon" width="128" height="128" />
</p>

[![latest release](https://img.shields.io/github/v/release/ThatPikaga/OpenAusBAS?label=release&color=0A5A46)](https://github.com/ThatPikaga/OpenAusBAS/releases/latest)
[![PWA](https://img.shields.io/badge/PWA-offline--first-blue?logo=pwa)](https://developer.mozilla.org/en-US/docs/Web/Progressive_web_apps)
[![Flutter](https://img.shields.io/badge/Flutter-Android_%2B_Web-02569B?logo=flutter&logoColor=white)](https://flutter.dev)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

## What OpenAusBAS is

OpenAusBAS is Australian BAS, GST and PAYG bookkeeping for a phone or browser.
It reads and edits a plain SQLite `.qbs` ledger file that you own, works out the
BAS labels from your income, expense and wage rows, and keeps everything local
and offline by default. There is no account, no subscription and no telemetry.
The app only uses the network when it checks the OpenAusBAS `rules.json` rate
table (published on GitHub and updated from ATO sources — not a live
ato.gov.au API) or when you tap **Sign in with Google** for optional Google
Drive backup/sync.

The hosted copy is a static GitHub Pages PWA. The Android app is built from the
same Dart/Flutter source. The desktop companion, OpenAusBAS Desktop, lives in
the same repository at the root and shares the `.qbs` format and the optional
cloud-sync protocol.

### At a glance

| | |
|---|---|
| **BAS** | G1, G2, G3, G10, G11, 1A, 1B, W1–W5, 5A, 5B, 6A, 6B, 1C–1F, 7, 7C, 7D, 8A, 8B and 9, for the year, a quarter or a month. **My BAS Form** filters cards and PDFs, GST options 1–3 include G21–G24, and Monthly opens a July–June GST/PAYG summary with PDF. |
| **Records** | Income, expenses and wages with withheld type (PAYG / No ABN / Other), repeating entries, kind selector, period/category/search filters, footer totals, sort, multi-select batch edit and PDF/CSV/TSV export of the visible rows. |
| **Receipts** | On-device OCR (ML Kit on Android, Tesseract in the browser), parsing, category suggestions and a review screen before anything is saved. |
| **Reports** | Income, expenses, wages, super and profit & loss by month, quarter or year, with PDF, CSV and TSV export. |
| **Rates** | OpenAusBAS `rules.json` rate table check (hosted on GitHub, updated from ATO sources) on launch and on demand, with download progress, an **Up to Date** tick and the bundled fallback. |
| **Data** | Real `.qbs` files, automatic timestamped backups, import/export, and data-health checks with the vaccine/syringe icon. |
| **Tutorial** | A 30-step, 7-chapter interactive, non-blocking tour with animated fake-tap indicators. It lets you tap the real highlighted nav, chips and controls while the app stays usable, replayable from Settings. |
| **Look** | System / Light / Dark theme and sound effects; classic layout with rounded cards everywhere. |
| **Sync** | Optional Google Drive, Dropbox or Nextcloud sync through a hidden `openausbas-sync.qbs` file in your own storage. |

## Screenshots

Captured from the web/PWA build with the built-in demo data (all figures are
invented). The app uses the classic layout with rounded cards and a
System/Light/Dark appearance setting.

<table>
  <tr>
    <td width="33%"><img src="docs/screenshots/bas.png" alt="BAS screen leading with the amount to pay, period chips and a combined Reporting option and form row"><br><sub><b>BAS</b> — amount to pay, periods, quick actions and combined option/form row</sub></td>
    <td width="33%"><img src="docs/screenshots/records.png" alt="Records screen listing income transactions"><br><sub><b>Records</b> — income, expenses and wages with search, filters and footer totals</sub></td>
    <td width="33%"><img src="docs/screenshots/reports.png" alt="Reports screen with profit and loss"><br><sub><b>Reports</b> — category and P&amp;L tables with PDF, CSV and TSV export</sub></td>
  </tr>
  <tr>
    <td width="33%"><img src="docs/screenshots/categories.png" alt="Categories sheet with search field"><br><sub><b>Categories</b> — search, edit and add categories and employees</sub></td>
    <td width="33%"><img src="docs/screenshots/category-picker.png" alt="Category picker sheet with search field"><br><sub><b>Category picker</b> — search or create a category while adding a row</sub></td>
    <td width="33%"><img src="docs/screenshots/settings-cloud.png" alt="Settings screen showing Current worksheet details and cloud backup controls"><br><sub><b>Cloud backup</b> — opt-in Google Drive, Dropbox or Nextcloud sync</sub></td>
  </tr>
  <tr>
    <td width="33%"><img src="docs/screenshots/monthly.png" alt="Monthly summary sheet with July-June tabs and GST and PAYG cards"><br><sub><b>Monthly</b> — July–June tabs, GST Summary, PAYG Withholding and Export PDF</sub></td>
    <td width="33%"><img src="docs/screenshots/repeats.png" alt="Add expense form showing Repeats Monthly, Repeats Every Month and Repeats Until date"><br><sub><b>Repeats</b> — Daily/Weekly/Monthly, Repeats Every and Repeats Until on new entries</sub></td>
    <td width="33%"><img src="docs/screenshots/wages.png" alt="Add wage form showing PAYG Tax Withheld, Withheld No ABN and Withheld Other choices"><br><sub><b>Wages</b> — PAYG Tax Withheld / Withheld No ABN / Withheld Other, super and repeats</sub></td>
  </tr>
  <tr>
    <td width="33%"><img src="docs/screenshots/rates.png" alt="Settings Rates card with GST and super rates and an Up to Date tick"><br><sub><b>Rates</b> — checked date, GST/super rates, Check for updates and Up to Date tick</sub></td>
    <td width="33%"><sub><b>BAS tab</b> — periods, GST and PAYG cards, owe/owed cards, payment workings and PDF, CSV and TSV share.</sub></td>
    <td width="33%"><sub>Data health uses the vaccine/syringe icon; data files, automatic backups, imports and exports live under <b>Settings → Data</b>.</sub></td>
  </tr>
</table>

The screenshots are reproducible from the web build (run from `mobile/`):
`bash tools/build-web.sh`, serve `build/web`, and capture at a 393×851 phone
viewport with the demo data loaded.

## Features

### The BAS tab

The first tab is **BAS**. It works from the same ledger as the other tabs:

- **Periods:** Annual, Q1–Q4 and Monthly chips. Monthly opens the July–June
  summary with month tabs (labelled with the financial-year years), GST Summary
  and PAYG Withholding cards for the selected month, a short info note, and
  **Export PDF** / **Done**.
- **Reporting option & form:** one compact row (for example `Option 1 · All
  fields`) opens a sheet with both choices. The GST reporting option is per
  quarter: Option 1 **Calculate GST and report quarterly**, Option 2
  **Calculate GST quarterly, report annually** (with the annual GST report
  explanation), and Option 3 **Pay GST instalment amount quarterly** with G21,
  OR, G22, G23 (auto-worked from G22 when blank, with the **?** formula help),
  G24 reason codes 22–26 and **Save**. Under Option 3, 1A reads **GST
  Instalment** and 1B is blank. My BAS Form picks Show All Options, Simpler
  BAS, or Form A, C, D, F, U, V, W or X. The choice is saved with the
  worksheet, filters the BAS cards and PDF, and notes any hidden non-zero
  amounts that still count in the totals.
- **GST and PAYG cards:** the label groups for the period, each with its workings.
- **Owe and owed cards:** amounts you owe (8A) and amounts the ATO owes (8B). Each
  has an **Edit** for that quarter's PAYG instalment settings (5A, T7, T8 and T9).
- **Payment strip:** the 9 payment or refund figure, with its workings.
- **Share:** the BAS summary text, desktop-style BAS PDF, CSV and TSV for the
  period on screen.

### BAS and ATO labels

- **Sales:** G1 Total sales, G2 Export sales, G3 Other GST-free sales and 1A
  GST on sales. 1A is the GST inside G1 − G2 − G3, normally one eleventh when
  sales include GST, or the option-3 instalment amount when selected.
- **Purchases:** G10 Capital purchases, G11 Non-capital purchases and 1B GST
  credits, using each expense's business-use percentage.
- **PAYG withholding:** W1 Total salary and wages, W2 Amounts withheld from
  W1, W4 Withheld with no ABN quoted, W3 Other amounts withheld and W5 Total
  withheld (W2 + W4 + W3). Wage rows use their withheld type to fill W2, W4
  or W3; a quarterly W4 amount can also be entered from the labels sheet.
- **Other labels and extras:** 5A PAYG instalment, 5B credit from PAYG
  variation, 6A/6B FBT instalment and credit, 1C/1D WET and refund, 1E/1F
  luxury car tax and refund, 7 deferred company instalment, 7C/7D fuel tax
  credit over-claim and credit, G21–G24 for GST option 3, and the PAYG
  instalment method fields T1, T2, T3, T7, T8, T9 and T11.
- **Totals:** 8A amounts you owe, 8B amounts the ATO owes and 9 payment or
  refund (8A − 8B; negative means a refund), with a quarter-by-quarter chart and
  annual reconciliation.
- **Validation and smart checks:** dates outside the year, missing categories
  or employees, negative amounts, zero business use, invalid ABN checksums, GST
  anomalies, repeating bills, missing categories and empty quarters.
- **Deadlines:** BAS due-date countdown and superannuation reminders based on
  the ATO calendar.

### Records, categories and receipts

- **Records tab:** pick **Income**, **Expenses** or **Wages**. The period chips
  (All, Q1–Q4) and the category filter narrow the list. The search box only
  narrows it in **Filter mode** (the filter button). A footer shows **TOTAL** or
  **FILTERED** for the visible rows, with an **ITEMS** count. Rows are compact and
  the **Sort** menu reorders them. Long-press rows to multi-select, then use
  **Edit** (batch edit for income and expenses) or **Delete**, which keeps a
  backup. The entry editor has **Delete This Entry**. The Records export menu
  writes exactly the visible rows as PDF, CSV or TSV. On **Wages**, rows and
  exports show **PAYG**, **No ABN** and **Other** columns alongside total wages.

- Income rows store amount, category, GST treatment (GST-free, export or
  GST-inclusive), date and notes.
- Expense rows store amount, category, expense type (non-capital, capital,
  GST-free or input-taxed), business-use percentage, date, notes and an optional
  receipt photo.
- Wage rows store employee, gross wage, PAYG withheld, withheld type (**PAYG
  Tax Withheld**, **Withheld No ABN** or **Withheld Other**), super (suggested
  at the ATO rate and editable), date and notes.
- **Repeating entries:** new income, expense and wage forms have **Repeats**
  (Never, Daily, Weekly, Monthly, default Never). **Repeats Every** lists 1–7
  Days, Week–6 Weeks or Month–6 Months; **Repeats Until** opens a calendar date
  picker. Both stay blank and disabled for Never. Saving adds one entry per
  date up to 500, checks each date for duplicates (Cancel skips that entry) and
  labels the button **Add N entries** when more than one will be created.
  Repeats only apply to new entries, not edits.
- **Categories:** 164 Australian income/expense presets with GST treatment,
  default business-use percentage and notes, plus employee records with a
  superannuation rate. Renaming a category updates existing rows. Search works
  in both the category picker and Categories sheet.
- **Receipt scanning:** camera or photo-library capture, downscaling, OCR,
  merchant/ABN/date/total/GST parsing, a six-step categoriser (history, merchant
  base, keywords, known ABNs, amount heuristics, fallback), GST mismatch
  warnings and a full review screen. The photo is kept with the expense row.
  Attach, replace or view a receipt later from the expense editor.
- **Duplicates:** duplicate income, expense, wage or category entries prompt for
  confirmation before saving.

### Reports, exports and backups

- **Reports:** income, expenses, wages, superannuation and profit & loss, with
  month, quarter and annual views and GST-inclusive, GST-exclusive or GST-only
  modes (tax included/excluded/only for wages).
- **Exports:** BAS summary text, desktop-style BAS PDF, monthly PDF, BAS CSV
  and TSV, Records PDF, CSV and TSV, report PDF, CSV and TSV, and `.qbs` copies
  through the Android share sheet or browser download. BAS and monthly PDFs
  follow the QuickBAS/desktop layout, respect the chosen **My BAS Form** and GST
  option, and end with an OpenAusBAS footer carrying the app version, print
  time and project URL (`github.com/ThatPikaga/OpenAusBAS`). Records PDFs
  follow the selected kind, quarter filter and search, and include totals and
  PAYG/No ABN/Other columns; report PDFs include headers, totals and page
  numbers. Records, report and other paged PDFs use `Page N of M` footers.
- **Files and backups:** multiple `.qbs` data files, multiple worksheets per
  file, automatic timestamped backups before the first change and before
  restores, manual backups, one-tap restore with a safety copy, and validated
  `.qbs` import.
- **Data health:** annual-versus-quarters check, row warnings, GST checks,
  superannuation estimate and direct links to offending rows and backups,
  opened from the BAS quality card (vaccine/syringe icon) or Settings → Data
  health.

### Guided tutorial and help

The first launch opens a **30-step interactive guided tour grouped into 7 chapters**:

1. **Getting started** — welcome and how to move through the tour.
2. **BAS & worksheets** — tap the real BAS tab, switch quarters on the period
   chips, open the monthly summary, use the income / expense / wage quick
   actions, and review GST reporting options 1–3, My BAS Form and PDF/CSV/TSV
   sharing.
3. **BAS labels & lodging** — GST rows G1/G2/G3/G10/G11 and 1A/1B, PAYG
   W1–W5, editable rows, summaries, payment workings, smart checks and the
   lodging disclaimer.
4. **Records & categories** — tap the real Records tab, switch income /
   expenses / wages, filter by period, toggle the search filter, add a row,
   open Categories and edit or export rows.
5. **Reports & exports** — tap the real Reports tab, choose a report, period
   and GST mode, read the summary table and share PDF/CSV/TSV.
6. **Settings & data** — tap the real Settings tab, try System/Light/Dark,
   check the rate table, review optional cloud backup, data files, backups
   and Data health, and find the Tutorial replay in About.
7. **All set** — recap and Done.

The tour is **non-blocking**: the scrim ignores pointers so taps outside the
card reach the real app underneath, and the card sits above or below the
highlighted target so it never covers the control it is explaining. Interactive
steps show an animated fake finger, expanding tap rings and a pulsing highlight,
and listen for the real tap on the highlighted target to advance automatically
(wrong taps still work in the app and show a gentle hint instead). The Next
button reads **Tap above** and stays disabled on those steps; Back, Skip and the
close button are always available. The card body scrolls on short phones, the
underlying screen scrolls the target into view, reduce-motion is respected, and
accessible Semantics announce each chapter and step.

Completing or skipping saves `tutorialSeen` and waits for the file system flush
before closing, so the tour only auto-shows once across reloads and installed
PWA restarts. Replay it any time from **Settings → Tutorial**.

### Appearance and sound

Settings → Appearance contains only:

- **System / Light / Dark** — follows the device or forces light or dark.
- **Sound effects** — subtle tap, success and delete sounds.

The classic layout and rounded card/button style are used everywhere. Older
versions stored `layout` and `uiStyle` values in `config.json`; those keys are
ignored on load and removed on the next save, so nobody can be stranded in an
unreachable old theme.

### Optional cloud backup and sync

Cloud backup is off by default. Open **Settings → Cloud backup** and choose
**Google Drive**, **Dropbox** or **Nextcloud**. No OpenAusBAS server or account
sits in the middle. Each provider stores the same hidden `openausbas-sync.qbs`
file in your own storage — Google Drive appDataFolder, or
`OpenAusBAS/openausbas-sync.qbs` for Dropbox and Nextcloud.

- **Same provider and account as desktop:** connect the phone and desktop to the
  same provider and account (for Google Drive, the same Google account and OAuth
  project) to share the workbook.
- **Hidden shared file:** Google Drive stores `openausbas-sync.qbs` in its
  private `appDataFolder`; Dropbox and Nextcloud store it at
  `OpenAusBAS/openausbas-sync.qbs` in your own account.
- **Nextcloud:** enter the server URL, username and a Nextcloud app password.
- **Dropbox:** connect through Dropbox PKCE OAuth, approve in your browser and
  paste the code Dropbox shows.
- **Behaviour:** Auto sync pulls on open and uploads a consistent SQLite
  snapshot shortly after edits; **Sync now** runs a full check; **Disconnect**
  clears the local token and stops sync without touching local books.
- **Conflicts:** if both sides changed since the last sync (including a first
  connection with books on both sides), a **Sync conflict** dialog asks which
  copy to keep — **Use this device** or **Use <provider>** — and **Not now**
  leaves both copies untouched for the next sync. The copy not kept is saved
  first in the app's backups folder as a timestamped `openausbas-conflict-*.qbs`
  (local) or `openausbas-conflict-remote-*.qbs` (cloud) file, and
  downloads are validated before replacing local data.
- **Credentials:** the OAuth client is app-owned and configured at build time
  through `assets/google_auth.json` (`web_client_id`) or
  `--dart-define=GOOGLE_OAUTH_CLIENT_ID=...`. The old manual Client ID field is
  gone from Settings.
- **Google Drive publisher setup:** create a Google Cloud project, enable **Google Drive
  API** and **People API** (mobile Google Sign-In reads the signed-in profile
  and email; without People API it fails with 403 `PERMISSION_DENIED` /
  `SERVICE_DISABLED`), configure the OAuth consent screen with scopes
  `drive.appdata`, `userinfo.email` and `openid`, and add **Test users** while
  the consent screen is in Testing mode (testing tokens may expire after about
  seven days; publishing the app avoids weekly sign-outs). Create Android
  (`au.openausbas.app` + signing SHA-1), Web (exact JavaScript origins and redirect
  URIs including the GitHub Pages origin) and Desktop (loopback) clients as
  needed.
- **Dropbox publisher setup:** create a Dropbox app in the App Console with
  App Folder access and `files.content.read` / `files.content.write` /
  `account_info.read` permissions (public PKCE client, no secret), then set the
  repository/build secret `DROPBOX_APP_KEY` or put the app key in
  `assets/dropbox_auth.json`. Regular Dropbox users only click Connect Dropbox.

Full publisher and troubleshooting steps are in
[`docs/CLOUD_SYNC.md`](docs/CLOUD_SYNC.md).

## Data and privacy

- **Local by default:** books stay in SQLite `.qbs` files on Android and in
  SQLite-WASM over IndexedDB in the browser. There is no OpenAusBAS account,
  server-side copy or analytics.
- **Network use:** the app only contacts the network when it checks the
  published OpenAusBAS `rules.json` rate table on GitHub on launch (or you
  press **Check for updates** on the rates card), when you tap **Sign in with
  Google** for cloud backup, or
  when the hosted web build fetches its own `version.json` to show the **New
  version available** prompt.
- **Clearing storage:** clearing browser site data, clearing app storage or
  uninstalling the browser/app removes local books. Keep `.qbs` copies in
  **Settings → Data** and use **Backups → Back up now** / **Share a copy of this file**.
- **Receipt photos:** OCR runs on the device (ML Kit bundled in Android,
  Tesseract assets bundled in the web build). Photos stay in the local `.qbs`
  unless you export or sync it.
- **Not tax advice, does not lodge:** OpenAusBAS calculates figures from your
  ledger and applies published ATO rules. It does not submit a BAS or give tax
  advice. Check every figure against the ATO or your accountant.

## Rates data source

Rates live in `assets/rules.json` and are bundled with every build. A user
override can live in the app's private `rules.json` next to the ledger. The
**Rates** card in Settings shows GST and super rates by financial year and
the `checked_on` date. It checks the project's published GitHub file,
`https://raw.githubusercontent.com/ThatPikaga/OpenAusBAS/master/rules.json`,
quietly on launch and when you press **Check for updates** — it does not scrape
ato.gov.au directly; the maintainer updates that file from ATO sources. The download is
streamed with a progress bar, shows **Up to Date** with a tick when the table
is current, and keeps the bundled copy as an offline fallback. The BAS footer
shows the same check progress and **Up to Date** status.

```json
{
  "checked_on": "2026-12-28",
  "gst_rate": 0.10,
  "financial_years": {
    "2025-26": { "super_rate": 0.120 },
    "2026-27": { "super_rate": 0.120 }
  }
}
```

Set `gst_rate` to `0.0` for a GST-free business or add the next financial year.
Each rate should cite its ATO source in the same commit when updated.

## Local hosting and GitHub Pages

### Automatic GitHub Pages deployment

The hosted PWA at **https://thatpikaga.github.io/OpenAusBAS/** is built
and deployed by the repository's GitHub Pages workflow on every push to
`master` (or a manual workflow dispatch). It runs
`BASE_HREF=/OpenAusBAS/ bash tools/build-web.sh` from `mobile/`, uploads
`build/web` and deploys to Pages. `version.json` is written from `pubspec.yaml`
so running installs can detect a newer deployment and show the update prompt.

### Host it yourself

```bash
bash tools/build-web.sh        # build/web/
python3 tools/serve.py --check # PASS/FAIL sanity table
python3 tools/serve.py         # HTTPS :8443 with QR code + local CA help
```

`tools/serve.py` is a dependency-free Python static server for your home LAN
with a generated local certificate authority, HTTP mode, headers and caching
suited to the service worker. Paths with spaces are supported, and
`FLUTTER=/path/to/flutter/bin/flutter bash tools/build-web.sh` overrides the
Flutter binary. To deploy under a sub-path, pass `BASE_HREF=/your/path/`.

Plain static hosts (Cloudflare Pages, Netlify, Vercel, nginx, GitHub Pages) work
because all asset paths are relative and the app ships its own service worker
and bundled CanvasKit/SQLite WASM/Tesseract assets with no CDN dependency. For
phone installation the site must be served over HTTPS with a trusted
certificate. See [`docs/WEB.md`](docs/WEB.md) and
[`docs/HOSTING.md`](docs/HOSTING.md) for the full hosting, certificate, caching,
service-worker and troubleshooting guides.

The hosted PWA also detects new deployments through `version.json`. When a newer
build is available it shows **New version available** with Later / Update;
updating activates the new service worker, clears stale caches and reloads.

## Build and test

The mobile app lives in `mobile/` in the
[OpenAusBAS monorepo](https://github.com/ThatPikaga/OpenAusBAS). Run the
commands in this guide from `mobile/` (prefix paths with `mobile/` if you run
them from the repository root):

```bash
git clone https://github.com/ThatPikaga/OpenAusBAS.git
cd OpenAusBAS/mobile
flutter pub get
flutter analyze
flutter test
bash tools/test-web.sh
bash tools/build-web.sh
BASE_HREF=/OpenAusBAS/ bash tools/build-web.sh
```

Requirements: Flutter SDK with Dart 3.14+ (the Pages workflow uses Flutter
3.50.4), Android SDK for APKs, plus `python3`, `node` and `openssl` for the web
verification and local HTTPS server. Useful extras:

```bash
flutter build apk --release --split-per-abi
python3 tools/serve.py --check
node tools/test-sw.mjs
node tools/cdp_check.mjs http://localhost:8080/ /tmp/shot.png
```

Project map (inside `mobile/`):

```text
lib/
  core/                 BAS/GST/PAYG maths, money, rules, automation, reports
  data/                 SQLite .qbs database, categories, demo data, platform FS
  receipts/             capture, OCR adapters, parser, categoriser, models
  services/             sound, cloud sync and web update helpers
  ui/                   screens, theme, tutorial overlay, widgets
assets/                 rules.json, branding, fonts, sounds, OAuth template
web/                    PWA shell, manifest, service worker, sqlite3.wasm, OCR
tools/                  build-web.sh, test-web.sh, test-sw.mjs, serve.py
docs/                   WEB.md, HOSTING.md, CLOUD_SYNC.md, screenshots
test/                   unit and widget tests
```

## Troubleshooting

| Symptom | What to try |
| --- | --- |
| The tutorial keeps showing every launch | Make sure you are on 0.5.0+; completing or skipping now waits for the config flush. If an old build lost the flag, complete/skip once on the new build or clear the site/app data and restore a backup. |
| Hosted PWA still shows an old version | Accept **New version available** with Update, or close and reopen the installed app. The shell is `no-store`; `version.json` is checked on launch, resume and periodically. |
| Blank screen / "OpenAusBAS could not start" on a local server | Check `python3 tools/serve.py` is running and the phone is on the same Wi-Fi; run `python3 tools/serve.py --check`; reload. |
| Phone cannot reach the local server | Use the LAN `https://192.168.x.x:8443/` address or QR code, not `localhost`; check Wi-Fi/firewall/AP isolation and port 8443. |
| Certificate warning on every visit | Install `certs/bas-mate-ca.crt` on Android, or install the profile and enable full trust on iOS; see `docs/WEB.md` section 6. |
| Install prompt never appears | Use HTTPS with a trusted cert, load the page once fully, then reload. iOS installs only from Safari via Share → Add to Home Screen. |
| Camera does not open for receipts | Allow camera permission for the site; use HTTPS rather than plain HTTP on a LAN address. |
| Receipt OCR is slow or wrong | Use good light, crop to the receipt, or type the expense by hand; OCR runs entirely on the device. |
| `sqlite3.wasm` missing warning | Place the sqlite3.dart release matching `pubspec.lock` in `web/sqlite3.wasm` and rebuild. The built app cannot open a browser database without it. |
| Data disappeared after clearing browser/app data | Browser storage was wiped. Restore the latest `.qbs` with **Settings → Data → Data files → Import a .qbs file**. |
| Google Sign-In says not configured | The build has no OAuth client ID. Fill `assets/google_auth.json` or build with `GOOGLE_OAUTH_CLIENT_ID=...`; see `docs/CLOUD_SYNC.md`. |
| Google sign-in 403 / `PERMISSION_DENIED` | Enable **People API** and **Google Drive API** in the same Cloud project; add the account as a Test user or publish the consent screen. |
| Dropbox says not configured | Build with the `DROPBOX_APP_KEY` secret or put the Dropbox app key in `assets/dropbox_auth.json`; the Dropbox app must be a public PKCE app. |
| Nextcloud sign-in fails (401/403) | Use a Nextcloud app password from Settings → Security → Devices & sessions, not the main account password, and check the server URL. |
| `redirect_uri_mismatch` on web | Add the exact origin (scheme, host, port) to Authorised JavaScript origins and the same URL with `/` to Authorised redirect URIs. |
| Sync asks to reconnect weekly | The OAuth consent screen is in Testing mode; add the account as a Test user or publish the app. |
| A conflict backup appeared | Both local and remote changed between syncs; nothing is lost. Pick a copy in the **Sync conflict** dialog, then find the other copy as timestamped `openausbas-conflict-*.qbs` or `openausbas-conflict-remote-*.qbs` in Backups. |
| Phone and desktop don't share data | Both must use the same Google account (and normally the same OAuth project/client). Check the connected email in each app. |
| Phone app and web app have different books | Android and the browser keep separate local databases. Move a `.qbs` file between them or connect both to the same cloud sync provider. |

More detail: [`docs/WEB.md`](docs/WEB.md), [`docs/HOSTING.md`](docs/HOSTING.md),
[`docs/CLOUD_SYNC.md`](docs/CLOUD_SYNC.md).

## Version

Current version: **0.9.0+10**. See [`CHANGELOG.md`](CHANGELOG.md) for the release
history.

## Contributing and license

1. Fork the repository and branch from `master`.
2. Keep layering: `lib/core/` stays pure Dart (no Flutter or `dart:io`), platform
   code stays behind `lib/data/platform/`, and the receipt parser must never
   throw on bad input.
3. From `mobile/`, run `flutter analyze`, `flutter test` and
   `bash tools/test-web.sh`.
4. Open a pull request explaining the change; if you update a rate in
   `assets/rules.json`, cite the ATO source.

MIT licensed — see [`LICENSE`](LICENSE).

> Not tax advice, and it does not lodge anything. Check every figure against the
> ATO or your accountant.
