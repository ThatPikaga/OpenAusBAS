# Changelog

## 0.9.1

### Fixed

- Switching, importing or deleting a ledger no longer overwrites the cloud copy
  with a different set of books. The conflict prompt appears instead.
- Edits made while a sync is running are no longer lost or left un-uploaded.
- Ledger, backup and settings files are written atomically; restore checks the
  backup before replacing the ledger.
- Cloud requests time out instead of blocking sync until restart; downloaded
  files are validated.
- A receipt's GST correction is saved and used for 1B.
- An explicit $0 PAYG or GST variation is honoured.
- Recurring expected dates are DST-safe.

### Security and privacy

- Android Auto Backup is disabled, so cloud passwords and the ledger are not
  copied to Google.
- Nextcloud servers must use https://.

## 0.9.0

### Changed

- Moved into the OpenAusBAS monorepo under `mobile/`, sharing releases with the
  desktop app.
- Added root monorepo documentation, CI test job, GitHub Pages workflow and
  multi-platform release packaging (web ZIP and Android APKs).
- Updated hosted web/PWA paths to the main repository Pages deployment.
- **Guided tutorial rewritten** as a 30-step, 7-chapter interactive,
  non-blocking walkthrough. It uses animated fake-tap indicators and highlights
  real controls across BAS, Records, Reports and Settings, advances when you tap
  the highlighted target, shows a gentle hint on wrong taps and keeps the real
  app usable underneath.
- Version bumped to 0.9.0+10.

## 0.8.0

### Added

- **Online ATO rate checks**: the published `rules.json` is downloaded with a
  streamed progress bar on the ATO rates card in Settings and the BAS footer,
  followed by an **Up to Date** tick when the table is current. The app also
  checks quietly on launch and falls back to the bundled rate table offline.
- **Repeating entries** on new income, expense and wage rows: **Repeats** is
  Never, Daily, Weekly or Monthly, with **Repeats Every** choices (1–7 Days,
  Week–6 Weeks, Month–6 Months), a **Repeats Until** calendar date picker and
  multi-entry save with per-date duplicate checks (up to 500 entries).
- **My BAS Form picker**: Show All Options, Simpler BAS, or Form A, C, D, F, U,
  V, W or X, saved with the worksheet. Cards and the BAS PDF show only that
  form's fields, with a note listing any hidden non-zero amounts that still
  count in the totals.
- **GST reporting options** match desktop: Option 1 labels, the Option 2 annual
  GST report explanation, and an Option 3 instalment block with G21, OR, G22,
  G23 (worked out from G22 when blank, with formula help), G24 reason codes
  22–26 and Save. Under Option 3, 1A reads **GST Instalment** and 1B is blank.
- **Monthly summary** from the BAS Period bar: July–June month tabs, an
  important monthly-reporting note, GST Summary and PAYG Withholding cards for
  the selected month, and **Export PDF** for that month.
- **QuickBAS-style BAS and monthly PDFs** matching the desktop layout: header
  block, GST/PAYG sections, form-filtered rows and the OpenAusBAS footer with
  version, print time and project URL (`github.com/ThatPikaga/OpenAusBAS`).
- **Wages withholding types**: PAYG Tax Withheld, Withheld No ABN and Withheld
  Other, feeding W2, W4 and W3 respectively (legacy names keep counting toward
  W3). Records shows PAYG, No ABN and Other columns on screen and in CSV, TSV
  and PDF exports.

### Changed

- **Tutorial expanded to 21 steps** across the same 11 chapters, adding a
  Repeating entries step and updating wages, reporting options, BAS forms,
  monthly summary and rate-check text.
- **Data health** uses the vaccine/syringe icon on the BAS card and Settings.
- Version bumped to 0.8.0+9.

## 0.7.0

### Changed

- **Calculator tab removed.** Its BAS/GST/PAYG scratchpad now lives in the BAS
  tab, so the app has four tabs: BAS, Records, Reports and Settings.
- **Records screens reworked**: period, category and search filters with a
  Filter mode, footer TOTAL / FILTERED totals with an ITEMS count, compact rows,
  a sort menu, long-press multi-select with batch edit for income and expenses,
  and Delete This Entry in the editor.
- **PDF spacing rewritten** for Records, Reports and BAS exports, with
  `Page N of M` footers.
- **TSV added** to the Records, Reports and BAS share menus, alongside PDF and
  CSV. Exports match the rows and figures on screen.
- **Tutorial rewritten** as a 19-step tour in 11 chapters.
- Version bumped to 0.7.0+8.

### Removed

- **Full export** removed for parity with the desktop app.
- Redundant controls removed: swipe-to-delete on Records rows and the row
  receipt long-press. Receipt view and attach now live in the expense editor.

## 0.6.0

### Added

- **PDF export everywhere the desktop app offers it**: Records lists
  (Income, Expenses, Wages), the BAS share sheet and Reports now export real
  PDF bytes offline on Android and web through the existing share/download
  layer with `application/pdf`.
- **Records PDFs** follow the selected kind, quarter filter and search, and
  include the desktop-style detailed columns, business name and ABN header,
  right-aligned money, a totals row, page breaks and page footers.
- **BAS PDF** includes the BAS title, ABN, period, summary fields/totals,
  superannuation estimate, reconciliation and the not-tax-advice disclaimer.
- **Report PDFs** include the report title, business/ABN/FY subtitle, table
  headers, rows, bold totals and page numbers, alongside the existing CSV
  option in the Reports share sheet.
- Dependency-free pure-Dart PDF writer (`lib/core/pdf.dart`) ported from the
  desktop app, with unit tests for real `%PDF` output, labels, rows, totals and
  multi-page footers.

### Changed

- Version bumped to 0.6.0+7.

### Removed

- Removed redundant controls to reduce clutter: the Records toolbar scan-receipt
  icon (the + button still offers Scan a receipt / Type it in), the BAS app-bar
  Data health heart icon (warning banner, quality card and Settings → Data
  health remain), Settings' duplicate Import and Back up now tiles (available
  inside Data files and Backups), and the calculator menu's duplicate Copy
  summary item (still on the workings sheet).
- Updated the in-app tutorial, README and web docs for PDF export and the
  simplified controls.

## 0.5.1

### Added

- **Explicit cloud sync conflict chooser**: when both this device and Google
  Drive changed since the last sync (including a first connection with data on
  both sides), OpenAusBAS now asks which copy to keep instead of silently
  choosing by timestamp. The **Sync conflict** dialog shows local and Google
  Drive last-modified times and sizes, with **Use this device**, **Use Google
  Drive** and **Not now** choices.
- The copy that is not kept is always saved to `backups/` first with a
  timestamped conflict filename; **Use Google Drive** validates the download
  before replacing the open local ledger and reloads the UI safely.
- `CloudSyncEngine` now returns a non-mutating pending conflict result and
  exposes `resolve(choice: 'local' | 'remote')`; widget and engine tests cover
  the dialog, both choices, backups, validation and unchanged sync state.
- Version bumped to 0.5.1+6.

### Changed

- **Not now** leaves both copies and the last-sync markers untouched; the next
  sync asks again. Auto-sync after edits now prompts on a conflict instead of
  overwriting the Drive copy.


## 0.5.0

### Added

- **In-depth guided tutorial**: the first-launch tour is now 20 spotlight steps
  grouped into chapters covering worksheets, categories and employees, income,
  expenses and receipt scanning, wages and super, every BAS/PAYG label and the
  extras sheet, data health, reports and CSV exports, the calculator, records,
  backups, Google Drive sync, and settings/rates/updates. The card has a
  chapter label, step progress, scrollable content, Back/Next/Skip/Done and
  screen-reader semantics, and still replays from **Settings → Tutorial**.
- Regression tests proving the tutorial-seen flag is flushed before the tour
  closes and survives a simulated full reload.

### Changed

- **Simpler Appearance**: Settings → Appearance now only has the
  **System / Light / Dark** control and the **Sound effects** toggle. The Layout
  and UI Style lists were removed; the app always uses the classic layout and
  rounded style, and old saved `layout` / `uiStyle` values are ignored and
  dropped on the next save.
- Rewrote `README.md` and refreshed the web, hosting, cloud-sync and tutorial
  documentation; removed all third-party BAS product references and replaced
  calculator wording with original BAS/GST/PAYG scratchpad text.
- Version bumped to 0.5.0+5.

### Fixed

- **Tutorial no longer reappears after reload or PWA restart**: every config
  save now awaits `paths.fs.flush()` so web/IndexedDB writes reach durable
  storage, and finishing or skipping the tour waits for the save before closing
  the overlay.

## 0.4.0

### Added

- **First-launch guided tour**: after onboarding, a step-by-step coach-mark
  tour highlights the BAS, Records, Reports, Calculator and Settings tabs.
  It has Back, Skip and Done controls, remembers that it has been seen, and
  can be replayed any time from **Settings → Tutorial**.
- **Web/PWA update prompt**: the hosted web app checks `version.json` on the
  same origin on launch, resume and periodically. When a newer build is
  deployed it shows **New version available** with Later / Update; updating
  activates the new service worker, clears stale caches and reloads into the
  new version.
- BAS home quick actions now use the same add flows as the Records tab,
  including the scan-receipt / type-it-in choice for expenses.

### Changed

- Web builds now bake the version and build number from `pubspec.yaml` via
  `--dart-define` and publish `version.json` alongside `index.html`.

## 0.3.0

### Added

- **Four new themes**: **Ocean** (cool blue and teal), **Sunset** (warm amber
  and terracotta with floating navigation), **Violet** (purple and slate with a
  gold accent) and **High Contrast** (accessible black, white and yellow with
  strong borders). Together with Classic, Emerald and Compact there are now
  **seven themes** in Settings → Appearance.
- **Independent UI styles**: **Rounded** (default), **Flat**, **Sharp** and
  **Outlined** in Settings → Appearance. Shapes, borders and elevation can be
  changed without changing the colour theme or navigation.
- **Duplicate confirmation**: before adding or saving income, expenses, wages
  or categories that match an existing entry, OpenAusBAS asks for confirmation
  and offers an **Add anyway?** choice.

### Changed

- Google Drive cloud backup now uses a single-click **Sign in with Google**
  flow. The Client ID field was removed from Settings; OAuth credentials are
  app-owned and configured at build time via the bundled
  `assets/google_auth.json` asset or `--dart-define=GOOGLE_OAUTH_CLIENT_ID=...`.
  Legacy stored client IDs still work silently as a fallback.

## 0.2.0

### Added

- Optional **Google Drive backup & sync** using your own Google OAuth client
  (shared `openausbas-sync.qbs` appdata file with OpenAusBAS-Desktop).
  Auto-pulls remote changes on open, debounced auto-upload after data changes,
  manual Sync now / Disconnect / Auto sync controls, and timestamped conflict
  backups. Stays local and offline when disconnected. See
  [`docs/CLOUD_SYNC.md`](docs/CLOUD_SYNC.md).
- **Category search** in the transaction category picker for income, expenses
  and wages, and in the Categories sheet for editing or adding categories.
- **Three UI layouts** in Settings: **Classic** (default original look),
  **Emerald** (modern green & gold with floating pill navigation) and
  **Compact** (denser, smaller navigation).
- Subtle **sound effects** (tap, success, delete) on key actions, with a
  **Sound effects** toggle in Settings.

### Changed

- Renamed the app to **OpenAusBAS** across the interface, Android launcher,
  web/PWA manifest and shell, Linux window title, docs and release artifacts.
- Onboarding now uses the OpenAusBAS name and the shared dark blue & gold
  kangaroo-head / Southern Cross app icon.
- Linked the companion desktop app, **OpenAusBAS-Desktop** (PySide6), from the
  README, and updated cloud-sync/project docs.

### Fixed

- Cloud-pulled `.qbs` files are validated before replacing local data, and both
  local and remote copies are preserved as backups on conflict.
- Disconnecting cloud sync clears the stored sync markers so reconnecting to a
  different Google account starts safely from a fresh comparison.

## 0.1.0

- First release: Australian BAS, GST and PAYG bookkeeping in a PWA, with
  on-device receipt scanning/OCR, 164 categories, reports, automation,
  validation, backups and `.qbs` import/export.
