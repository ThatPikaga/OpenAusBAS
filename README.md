# OpenAusBAS

An independent Australian BAS reader, editor and calculator for `.qbs` files,
running on Windows, macOS and Arch Linux. Work in progress — when run from
source it lives in its project folder; packaged builds keep data, backups and
exports in `~/Documents/OpenAusBAS`.

Your `.qbs` file is a **plain SQLite 3 database**. OpenAusBAS reads and edits
it and applies the ATO's published BAS rules. Verification against ATO sources
is recorded in `ATO-VERIFICATION.md`.

Icon: a kangaroo with a briefcase (original artwork generated in
`tools/make_icon.py`).

## Folder layout

    ~/Documents/OpenAusBAS/
      OpenAusBAS             launcher script (macOS + Linux)
      OpenAusBAS.app/        macOS app bundle with the kangaroo icon
      OpenAusBAS.desktop     Linux desktop entry
      open_ausbas/           Python package (app code + assets/icon)
      data/                  working copy of the .qbs that OpenAusBAS opens (gitignored)
      backups/               timestamped copies made before the first change (gitignored)
      exports/               PDF / CSV / HTML output, default location (gitignored)
      rules.json             ATO rates by financial year
      tools/make_icon.py     generates the app icon
      tests/                 verification scripts

Nothing OpenAusBAS writes goes anywhere else. Override the root with the
`OPEN_AUS_BAS_HOME` environment variable if needed.

## Download (no Python needed)

Prebuilt releases are attached to GitHub Releases (built automatically by
`.github/workflows/build.yml`):

- **Windows** — download `OpenAusBAS-Windows-x86_64.exe` and double-click it.
  SmartScreen may warn because the app is unsigned; click **More info → Run anyway**.
- **macOS** — download `OpenAusBAS-macOS-arm64.zip` (Apple Silicon) or
  `OpenAusBAS-macOS-x86_64.zip` (Intel), unzip, and drag `OpenAusBAS.app` to
  Applications. First launch: right-click the app → **Open** (it is ad-hoc signed,
  not notarized).
- **Arch Linux** — download `OpenAusBAS-Linux-x86_64.tar.gz`, extract, then run
  `./OpenAusBAS`. Optional: `./install-desktop.sh` adds a menu entry.

Packaged builds store your files in `~/Documents/OpenAusBAS` (override with
`OPEN_AUS_BAS_HOME`), so they never write inside the app bundle.

## Private data

`data/`, `backups/` and `exports/` contain your own financial records and are
excluded by `.gitignore` — never commit or publish them. To keep them outside
the repository, point `OPEN_AUS_BAS_HOME` at another folder (with the same
`data/`, `backups/`, `exports/` layout):

    OPEN_AUS_BAS_HOME=~/OpenAusBAS-data ./OpenAusBAS

## Why it is risky to rely on for lodging

I am not a tax adviser and this is not financial advice. The app calculates
from your data and the rate table in `rules.json`. **Check the numbers against
the ATO / your accountant before lodging.** A stale rate table or a wrong GST
treatment means an amended BAS and penalties.

The "up to date" part is `rules.json` — a small data file you can read and
verify against ato.gov.au each July. That is deliberately transparent rather
than hidden in a binary.

## Install

Arch Linux:

    sudo pacman -S python python-pyqt6 sqlite

macOS (Python 3.9–3.12, venv already created):

    python3 -m venv .venv
    .venv/bin/pip install -r requirements.txt
    # On macOS 12 or older, pin Qt 6.5 (Qt 6.6+ needs macOS 13+):
    # .venv/bin/pip install "PyQt6==6.5.3" "PyQt6-Qt6==6.5.3"

The CLI, BAS engine, CSV and PDF export need only the Python standard library.
PyQt6 is only needed for the GUI.

## Build standalone releases

Install the build dependency, then run the build script:

    .venv/bin/pip install -r requirements-build.txt
    .venv/bin/python packaging/build.py

Outputs in `dist/`: `OpenAusBAS-macOS-<arch>.zip` (on macOS),
`OpenAusBAS-Windows-<arch>.exe` (on Windows), and
`OpenAusBAS-Linux-<arch>.tar.gz` (on Linux). PyInstaller cannot cross-compile,
so each OS must be built on that OS; GitHub Actions builds all three
(including both Intel and Apple Silicon macOS) when you push a `v*` tag or run
the workflow manually.

## Use

    cd ~/Documents/OpenAusBAS
    .venv/bin/python -m open_ausbas.gui_qt
    # or with a specific file:
    .venv/bin/python -m open_ausbas.gui_qt data/OpenAusBAS.qbs

On macOS you can also open `OpenAusBAS.app` (in Finder or with `open`), or run
`./OpenAusBAS`. With no argument OpenAusBAS opens `data/OpenAusBAS.qbs` (or,
in a packaged build, `~/Documents/OpenAusBAS/data/OpenAusBAS.qbs`). The
**Import .qbs** button copies any `.qbs` into `data/`.

On first run, if no `.qbs` file exists yet, OpenAusBAS asks where to keep your
data (you can choose a folder, use the default, or open an existing `.qbs`),
creates a fresh file if needed, and prompts for your first worksheet. The chosen
folder is remembered in the OS user-config directory. Memory of that folder is
overridden by `OPEN_AUS_BAS_HOME`.

CLI:

    .venv/bin/python -m open_ausbas.cli list   data/OpenAusBAS.qbs
    .venv/bin/python -m open_ausbas.cli bas    data/OpenAusBAS.qbs --year 2024 --pdf exports/BAS-2024.pdf
    .venv/bin/python -m open_ausbas.cli bas    data/OpenAusBAS.qbs --year 2024 --quarter 2
    .venv/bin/python -m open_ausbas.cli export data/OpenAusBAS.qbs --year 2024
    .venv/bin/python -m open_ausbas.cli new    data/OpenAusBAS.qbs --business "My Biz" --year 2027 --abn "12 345 678 901"
    .venv/bin/python -m open_ausbas.cli delete data/OpenAusBAS.qbs --year 2027 --business "My Biz" --yes

## Features

- **Worksheets** — one per business per financial year. Create and delete from
  the GUI (or CLI); new worksheets clone table columns from an existing
  worksheet and copy its categories so the file stays compatible with other
  BAS software.
- **Categories** — editable screen with Income Categories, Expense Categories
  and Employees panels. Click a row to edit (name, GST, business use %, capital,
  super %) or use the New panel to add; delete with confirmation. Renaming a
  category also renames it on every transaction of that category in the current
  worksheet, and the reports update.
- **Income / Expenses / Wages** tabs — inline entry panels with live GST
  calculation, repeats, period filter and search; colour-coded rows (jade
  income, clay expenses, gold wages) and split columns.
- **Reports** — choose Income, Expenses, Wages, Superannuation or Profit and
  Loss; Monthly / Quarterly / Annual; Inc. GST / Ex. GST / GST (Inc. Tax / Ex.
  Tax / Tax for wages); P&L period selector. Tables show categories by period
  with an Annual column. An **Export** button top-right lets you choose PDF,
  CSV or HTML for the report on screen.
- **BAS** — quarterly or annual: G1, G2, G3, G10, G11, 1A, 1B, W1–W5, 5A/5B,
  6A/6B, 7, 1C–1F, 7C/7D, 8A, 8B, 9; reads the `extras` table; super estimate
  from `rules.json`; GST option 3 and PAYG instalment option 2 rules.
- **Transaction exports** — income/expense/wages CSV and PDF, BAS PDF and HTML.
- **PDF export** — dependency-free PDF 1.4 writer; works from CLI and GUI.
- **Data safety** — the core API is read-only by default; the GUI opens a file
  for editing and makes a timestamped backup in `backups/` before the first
  change.
- **Responsive window** — sizes itself to the screen on launch, minimum
  860×540, panels and tables scale with the window.

## Verify

    .venv/bin/python tests/verify.py data/OpenAusBAS.qbs   # arithmetic vs stored data
    .venv/bin/python tests/test_bas.py                     # unit tests

BAS rules were checked against ATO sources — see `ATO-VERIFICATION.md`.

## Not included (and why)

- **Lodging / ATO submission** — there is no public ATO API for BAS lodgement;
  you copy figures into myGov.
- **Automatic rule updates** — the ATO publishes rates as web pages/PDF/XLSX,
  not a stable API. `rules.json` is the versioned table; update it yearly.
- **ABN validation** — not done; could later use the ABN Lookup web service.
- **Backup/restore UI, passcode, attachments** — not yet.

## Legal note

This is an independent project, not affiliated with or endorsed by any other
software vendor. It reads and edits `.qbs` data files you own and copies no
third-party code, images or trademarks. Not legal advice.

Licensed under the MIT License — see `LICENSE`.
