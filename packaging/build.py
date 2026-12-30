#!/usr/bin/env python3
"""Stage 1 of a release build: bundle OpenAusBAS with PyInstaller for the host OS.

Run from the repository root, in a venv with requirements.txt and requirements-build.txt:

    python3 packaging/build.py

Output goes to dist/pyinstaller/ (PyInstaller cannot cross-compile, so run it on each OS):

    Linux    OpenAusBAS          one-file executable
    Windows  OpenAusBAS.exe      one-file, windowed executable
    macOS    OpenAusBAS.app      windowed app bundle

Stage 2 is the platform packager, which takes this output and writes the release files:
packaging/linux/package.sh, packaging/macos/package.sh, packaging/windows/package.ps1. FreeBSD
packages the source tree instead (packaging/freebsd/package.sh) and does not run this script.
The Google OAuth client is baked in from GOOGLE_OAUTH_CLIENT_ID / _SECRET when those are set.
"""
import json
import os
import platform
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST = os.path.join(ROOT, "dist", "pyinstaller")
WORK = os.path.join(ROOT, "build", "pyinstaller")
ASSETS = os.path.join(ROOT, "open_ausbas", "assets")
APP_NAME = "OpenAusBAS"
BUNDLE_ID = "org.openausbas.OpenAusBAS"


def _stage_assets():
    """Copy assets to the build dir, injecting OAuth creds from the env."""
    staged = os.path.join(WORK, "assets")
    if os.path.isdir(staged):
        shutil.rmtree(staged)
    shutil.copytree(ASSETS, staged)
    client_id = (
        os.environ.get("OPENAUSBAS_GOOGLE_CLIENT_ID")
        or os.environ.get("GOOGLE_OAUTH_CLIENT_ID")
        or ""
    ).strip()
    client_secret = (
        os.environ.get("OPENAUSBAS_GOOGLE_CLIENT_SECRET")
        or os.environ.get("GOOGLE_OAUTH_CLIENT_SECRET")
        or ""
    ).strip()
    if client_id:
        with open(os.path.join(staged, "google_oauth.json"), "w", encoding="utf-8") as fh:
            json.dump({"client_id": client_id, "client_secret": client_secret}, fh, indent=2)
    else:
        print("note: no GOOGLE_OAUTH_CLIENT_ID set; Google sign-in will report not configured")
    dropbox_key = (
        os.environ.get("OPENAUSBAS_DROPBOX_APP_KEY")
        or os.environ.get("DROPBOX_APP_KEY")
        or ""
    ).strip()
    if dropbox_key:
        with open(os.path.join(staged, "dropbox_oauth.json"), "w", encoding="utf-8") as fh:
            json.dump({"app_key": dropbox_key}, fh, indent=2)
    else:
        print("note: no DROPBOX_APP_KEY set; Dropbox sign-in will report not configured")
    return staged


def _macos_icon():
    """Build AppIcon.icns from the shipped PNGs (macOS only, needs sips and iconutil)."""
    icns = os.path.join(WORK, "AppIcon.icns")
    subprocess.run(
        ["bash", os.path.join(ROOT, "packaging", "macos", "make-icns.sh"), ASSETS, icns],
        check=True,
        cwd=ROOT,
    )
    return icns


def run_pyinstaller():
    assets = _stage_assets()
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--clean",
        "--name", APP_NAME,
        "--distpath", DIST,
        "--workpath", WORK,
        "--specpath", WORK,
        "--paths", ROOT,
        # cloud_sync imports these lazily, so PyInstaller cannot see them.
        "--collect-submodules", "google_auth_oauthlib",
        "--collect-submodules", "google.auth",
        "--collect-submodules", "google.oauth2",
        "--hidden-import", "google_auth_oauthlib.flow",
        "--hidden-import", "google.auth.transport.requests",
        "--hidden-import", "google.oauth2.credentials",
        # Bundled CA store so HTTPS works inside the packaged Python.
        "--hidden-import", "certifi",
        "--collect-data", "certifi",
        "--add-data", f"{os.path.join(ROOT, 'rules.json')}{os.pathsep}.",
        "--add-data", f"{assets}{os.pathsep}{os.path.join('open_ausbas', 'assets')}",
    ]
    if sys.platform == "darwin":
        cmd += ["--windowed", "--osx-bundle-identifier", BUNDLE_ID, "--icon", _macos_icon()]
    elif sys.platform == "win32":
        cmd += ["--onefile", "--windowed", "--icon", os.path.join(ASSETS, "icon.ico")]
    else:
        cmd += ["--onefile"]
    cmd.append(os.path.join(ROOT, "packaging", "entry.py"))
    print("Running:", " ".join(cmd))
    subprocess.run(cmd, check=True, cwd=ROOT)


def expected_output():
    if sys.platform == "darwin":
        return os.path.join(DIST, f"{APP_NAME}.app")
    if sys.platform == "win32":
        return os.path.join(DIST, f"{APP_NAME}.exe")
    return os.path.join(DIST, APP_NAME)


def main():
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        raise SystemExit(
            "PyInstaller is not installed. Run: pip install -r requirements-build.txt"
        )
    os.makedirs(WORK, exist_ok=True)
    run_pyinstaller()
    out = expected_output()
    if not os.path.exists(out):
        raise SystemExit(f"PyInstaller did not produce {out}")
    print(f"Built {out} ({platform.machine() or 'unknown arch'})")


if __name__ == "__main__":
    main()
