# OpenAusBAS @VERSION@ — Stable

Packaged builds for every platform below, plus the companion mobile app (@MOBILE_VERSION@ for
Android and web). All files are attached to this release and listed in `SHA256SUMS.txt`.
The release notes for each version are in [CHANGELOG.md](https://github.com/ThatPikaga/OpenAusBAS/blob/master/CHANGELOG.md).

## Desktop downloads

| Platform | File | Notes |
| --- | --- | --- |
| Windows x64 | `OpenAusBAS-@VERSION@-windows-x64.msi` | Per-user installer (no admin prompt), Start menu and optional desktop shortcut |
| Windows x64 (portable) | `OpenAusBAS-@VERSION@-windows-x64-portable.zip` | Unzip and run `OpenAusBAS.exe`; nothing is installed |
| Windows ARM64 | `OpenAusBAS-@VERSION@-windows-arm64.msi` | Per-user installer for Windows on ARM |
| Windows ARM64 (portable) | `OpenAusBAS-@VERSION@-windows-arm64-portable.zip` | Portable, for Windows on ARM |
| macOS Apple silicon | `OpenAusBAS-@VERSION@-macos-aarch64.dmg` | Drag `OpenAusBAS.app` into Applications |
| macOS Intel | `OpenAusBAS-@VERSION@-macos-x86_64.dmg` | Drag `OpenAusBAS.app` into Applications |
| Linux x86_64 | `OpenAusBAS-@VERSION@-linux-x86_64.AppImage` | `chmod +x` and run; works on most distributions |
| Linux x86_64 | `OpenAusBAS-@VERSION@-linux-x86_64.deb` | Debian, Ubuntu, Mint, Pop!_OS |
| Linux x86_64 | `OpenAusBAS-@VERSION@-linux-x86_64.rpm` | Fedora, openSUSE, RHEL and derivatives |
| Linux x86_64 | `OpenAusBAS-@VERSION@-linux-x86_64.flatpak` | `flatpak install --user ./<file>` (installs the Freedesktop runtime from Flathub) |
| Linux x86_64 | `OpenAusBAS-@VERSION@-linux-x86_64.tar.gz` | FHS tree (`bin/`, `share/`) for `~/.local` or `/usr/local` |
| Linux ARM64 | the same five files with `aarch64` in the name | Built on Ubuntu 24.04 ARM |
| FreeBSD x86_64 | `OpenAusBAS-@VERSION@-freebsd-x86_64.pkg` | `pkg add` after installing the Python and Qt ports (see below) |
| FreeBSD x86_64 | `OpenAusBAS-@VERSION@-freebsd-x86_64.tar.gz` | `/usr/local`-style tree |
| FreeBSD ARM64 | `OpenAusBAS-@VERSION@-freebsd-aarch64.pkg` and `.tar.gz` | Same as x86_64 |
| Demo workbook | `OpenAusBAS-demo.qbs` | Invented business data, to try the app |

## Companion app (@MOBILE_VERSION@)

| Platform | File | Notes |
| --- | --- | --- |
| Android (most phones) | `OpenAusBAS-mobile-@MOBILE_VERSION@-android-arm64.apk` | Sideload: allow installs from your browser or files app first |
| Android (older 32-bit) | `OpenAusBAS-mobile-@MOBILE_VERSION@-android-armv7.apk` | |
| Android (emulator, x86) | `OpenAusBAS-mobile-@MOBILE_VERSION@-android-x86_64.apk` | |
| Android F-Droid flavour (most phones) | `OpenAusBAS-mobile-@MOBILE_VERSION@-fdroid-android-arm64.apk` | No Google Play Services or ML Kit; Tesseract on-device OCR; Dropbox/Nextcloud sync |
| Android F-Droid flavour (32-bit / x86) | the same with `armv7` or `x86_64` in the name | |
| Web | `OpenAusBAS-@VERSION@-web.zip` | Static site: unzip and host it, see `HOSTING.md` inside. Also hosted at <https://thatpikaga.github.io/OpenAusBAS/> |

## Verify your download

Download `SHA256SUMS.txt` with the files, then check them in the folder you saved them to:

```bash
sha256sum -c SHA256SUMS.txt --ignore-missing          # Linux (GNU coreutils)
shasum -a 256 -c SHA256SUMS.txt --ignore-missing      # macOS
```

PowerShell (Windows):

```powershell
Get-FileHash .\OpenAusBAS-@VERSION@-windows-x64.msi -Algorithm SHA256
```

Compare the hash with the matching line in `SHA256SUMS.txt`. If `SHA256SUMS.txt.asc` is attached,
it is a detached GPG signature of that file, made with the project's Linux release key.

## Signing

- **Windows**: the executables and the MSI are Authenticode-signed when the release has the signing
  secrets. Unsigned builds show a SmartScreen warning: choose *More info*, then *Run anyway*.
- **macOS**: the app is Developer ID signed and notarized when the release has the Apple secrets.
  Otherwise it is ad-hoc signed: right-click the app and choose *Open* the first time.
- **Linux**: the AppImage, packages and tarball are not signed. Verify them with `SHA256SUMS.txt`.
- **Android**: the APKs are signed with the OpenAusBAS release key when the Android signing
  secrets are configured (otherwise they fall back to the debug key for testing only).

## Install from source (fallback)

If no binary fits your system, these one-liners install the latest source with a private Python
environment and add a launcher. Re-running them updates the install.

```bash
# Linux (Omarchy/Arch, Debian/Ubuntu, Fedora and other desktops)
curl -fsSL https://raw.githubusercontent.com/ThatPikaga/OpenAusBAS/master/packaging/install-linux.sh | sh

# macOS (Apple silicon and Intel)
curl -fsSL https://raw.githubusercontent.com/ThatPikaga/OpenAusBAS/master/packaging/install-macos.sh | sh

# FreeBSD (run as root; installs the native package from this release, checksum-verified)
fetch -o install-freebsd.sh https://raw.githubusercontent.com/ThatPikaga/OpenAusBAS/master/packaging/install-freebsd.sh
su -l root -c "sh $PWD/install-freebsd.sh"
```

```powershell
# Windows (PowerShell)
irm https://raw.githubusercontent.com/ThatPikaga/OpenAusBAS/master/packaging/install-windows.ps1 | iex
```

To install this exact release from source instead of `master`, set `OPENBAS_VERSION=v@VERSION@`
(Linux, macOS and FreeBSD) or `$env:OPENBAS_VERSION = "v@VERSION@"` (Windows) first.

FreeBSD packages need Python 3.12 and the Qt bindings from the ports. The installer adds them with:
`pkg install python312 py312-pyside6 py312-google-auth-oauthlib py312-certifi`.

## Your data

OpenAusBAS keeps your `.qbs` workbooks, backups and exports in `~/Documents/OpenAusBAS` (on Windows,
`Documents\OpenAusBAS`), or in the folder you choose on first run. Uninstalling the app leaves them alone.
