# OpenAusBAS 0.10.0

OpenAusBAS 0.10.0 is a source install release. There are no OS-specific
binaries attached; the one-liners below fetch the latest source, create a
private Python virtual environment with PySide6 and add a launcher or shortcut.
Re-run the same one-liner to update.

## Install from source

**Linux** (Omarchy/Arch, Debian/Ubuntu, Fedora and other desktops):

```bash
curl -fsSL https://raw.githubusercontent.com/ThatPikaga/OpenAusBAS/master/packaging/install-linux.sh | sh
```

Installs to `~/.local/opt/openausbas`, creates `~/.local/bin/OpenAusBAS` and
adds an app-launcher entry. Needs `python3` and its `venv` module; no root
password is required.

**macOS** (Apple Silicon and Intel):

```bash
curl -fsSL https://raw.githubusercontent.com/ThatPikaga/OpenAusBAS/master/packaging/install-macos.sh | sh
```

Installs to `~/.local/opt/openausbas`, creates `~/.local/bin/OpenAusBAS` and
`~/Applications/OpenAusBAS.app`. Needs `python3` (install Apple's Command Line
Tools with `xcode-select --install` if it is missing).

**Windows** (PowerShell):

```powershell
irm https://raw.githubusercontent.com/ThatPikaga/OpenAusBAS/master/packaging/install-windows.ps1 | iex
```

Installs to `%LOCALAPPDATA%\Programs\OpenAusBAS`, creates `OpenAusBAS.cmd`
(using `pythonw.exe`) and a Start Menu shortcut. Needs Python 3.9 or newer;
the script prints a `winget` / python.org hint if it is missing.

To install a specific tag instead of the latest source, set
`OPENBAS_VERSION=v0.10.0` (Linux/macOS) or `$env:OPENBAS_VERSION = "v0.10.0"`
(Windows) before running the one-liner.

## Demo workbook

Try OpenAusBAS with invented data:

[Download OpenAusBAS-demo.qbs](https://github.com/ThatPikaga/OpenAusBAS/releases/download/v0.10.0/OpenAusBAS-demo.qbs)

## Companion mobile app

[OpenAusBAS for Android / Web](https://github.com/ThatPikaga/OpenAusBAS.mobile)
(hosted PWA: <https://thatpikaga.github.io/OpenAusBAS.mobile/>) opens the same
`.qbs` files and can sync through optional Google Drive backup.

## Key changes in 0.10.0

- **Repeats dropdowns** for repeating income, expense and wage entries,
  including interval choices and a **Repeats Until** calendar picker.
- **Wages withheld types and W4:** PAYG Tax Withheld, Withheld No ABN and
  Withheld Other, with no-ABN amounts flowing into W4 and W5 = W2 + W3 + W4.
- **My BAS Form profiles** (Show All Options, Simpler BAS, Forms A/C/D/F/U/V/W/X)
  that hide unused fields on screen and in exports and persist per worksheet.
- **QuickBAS-style GST options:** Option 1 figures, Option 2 annual-report
  explanation, and Option 3 G21-G24 instalments with reason-code dropdown,
  help, Save and automatic G23 calculation.
- **Redesigned Monthly dialog:** July-June month tabs with GST Summary and PAYG
  Withholding cards and its own PDF.
- **New QuickBAS-style BAS PDF** with the selected form's fields and an
  OpenAusBAS branded footer showing version, print time and the GitHub repo.
- **ATO rate update progress bar** with a green **Up to Date** tick on success.
- **Data Health syringe icon**, desktop/mobile parity for the new BAS workflow,
  and updated tutorial, screenshots and README.

Full details: [CHANGELOG.md](https://github.com/ThatPikaga/OpenAusBAS/blob/master/CHANGELOG.md).
