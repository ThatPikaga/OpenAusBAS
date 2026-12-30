#!/usr/bin/env python3
"""The exact set of files one OpenAusBAS release publishes, and a check that they are all there.

    python3 packaging/release_assets.py --version 0.11.0 --mobile-version 0.9.0 --dir assets
    python3 packaging/release_assets.py --version 0.11.0 --mobile-version 0.9.0 --list

The release workflow runs the check after downloading every build artifact: a platform whose job
produced nothing fails the release instead of quietly shipping without it. SHA256SUMS.txt is not
listed here; checksums.sh writes it after this check passes. Extra files are reported, not fatal.
"""
import argparse
import os
import sys


def expected_assets(version, mobile_version):
    """Return the expected file names, in release order."""
    names = []
    # Windows: per-user MSI (WiX v5) and a portable zip, for x64 and ARM64.
    for arch in ("x64", "arm64"):
        names.append(f"OpenAusBAS-{version}-windows-{arch}.msi")
        names.append(f"OpenAusBAS-{version}-windows-{arch}-portable.zip")
    # macOS: disk images for Apple silicon and Intel.
    for arch in ("aarch64", "x86_64"):
        names.append(f"OpenAusBAS-{version}-macos-{arch}.dmg")
    # Linux: AppImage, deb, rpm, Flatpak bundle and FHS tarball.
    for arch in ("x86_64", "aarch64"):
        for ext in ("AppImage", "deb", "rpm", "flatpak", "tar.gz"):
            names.append(f"OpenAusBAS-{version}-linux-{arch}.{ext}")
    # FreeBSD: native pkg and the /usr/local-style tarball.
    for arch in ("x86_64", "aarch64"):
        for ext in ("pkg", "tar.gz"):
            names.append(f"OpenAusBAS-{version}-freebsd-{arch}.{ext}")
    # Browser build of the companion mobile app, served from any static host.
    names.append(f"OpenAusBAS-{version}-web.zip")
    # Companion Android app, one APK per ABI (arm64 is the one most phones need).
    for abi in ("arm64", "armv7", "x86_64"):
        names.append(f"OpenAusBAS-mobile-{mobile_version}-android-{abi}.apk")
    # F-Droid-compatible flavour: no Google Play Services/ML Kit; Tesseract OCR.
    for abi in ("arm64", "armv7", "x86_64"):
        names.append(f"OpenAusBAS-mobile-{mobile_version}-fdroid-android-{abi}.apk")
    # Demo workbook and the one-line source installers.
    names.append("OpenAusBAS-demo.qbs")
    for script in ("install-linux.sh", "install-macos.sh", "install-windows.ps1", "install-freebsd.sh"):
        names.append(script)
    return names


def check(directory, version, mobile_version):
    """Return (missing, extra) lists of file names in ``directory``."""
    wanted = expected_assets(version, mobile_version)
    present = {n for n in os.listdir(directory) if os.path.isfile(os.path.join(directory, n))}
    present.discard("SHA256SUMS.txt")
    present.discard("SHA256SUMS.txt.asc")
    missing = [n for n in wanted if n not in present]
    extra = sorted(present - set(wanted))
    return missing, extra


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--version", required=True)
    parser.add_argument("--mobile-version", required=True)
    parser.add_argument("--dir", help="directory holding the downloaded release files")
    parser.add_argument("--list", action="store_true", help="print the expected names and exit")
    args = parser.parse_args(argv)

    if args.list:
        print("\n".join(expected_assets(args.version, args.mobile_version)))
        return 0
    if not args.dir:
        parser.error("--dir is required unless --list is given")
    missing, extra = check(args.dir, args.version, args.mobile_version)
    for name in extra:
        print(f"note: unexpected file not in the release manifest: {name}")
    if missing:
        for name in missing:
            print(f"error: missing release asset: {name}", file=sys.stderr)
        return 1
    print(f"all {len(expected_assets(args.version, args.mobile_version))} release assets present")
    return 0


if __name__ == "__main__":
    sys.exit(main())
