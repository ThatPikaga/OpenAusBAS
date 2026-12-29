#!/usr/bin/env python3
"""Build standalone OpenAusBAS release artifacts with PyInstaller.

Run from the repository root (in a venv with requirements.txt and
requirements-build.txt installed):

    python packaging/build.py

Outputs to dist/:
    macOS   OpenAusBAS-macOS-<arch>.zip  (contains OpenAusBAS.app)
            OpenAusBAS-macOS-<arch>.dmg  (drag-to-Applications disk image)
    Windows OpenAusBAS-Windows-<arch>.exe (single-file executable)
    Linux   OpenAusBAS-Linux-<arch>.tar.gz (executable + desktop installer)

PyInstaller cannot cross-compile: build each platform on that platform
(GitHub Actions does this in .github/workflows/build.yml).
"""
import json
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST = os.path.join(ROOT, "dist")
WORK = os.path.join(ROOT, "build", "pyinstaller")
ASSETS = os.path.join(ROOT, "open_ausbas", "assets")
APP_NAME = "OpenAusBAS"


def arch():
    m = platform.machine().lower()
    return {"amd64": "x86_64", "x86_64": "x86_64",
            "arm64": "arm64", "aarch64": "arm64"}.get(m, m)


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
        with open(os.path.join(staged, "google_oauth.json"), "w",
                  encoding="utf-8") as fh:
            json.dump(
                {"client_id": client_id, "client_secret": client_secret},
                fh,
                indent=2,
            )
    return staged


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
        icns = os.path.join(ROOT, "OpenAusBAS.app", "Contents", "Resources", "AppIcon.icns")
        if not os.path.exists(icns):
            env = dict(os.environ, QT_QPA_PLATFORM="offscreen")
            subprocess.run([sys.executable, os.path.join(ROOT, "tools", "make_icon.py")],
                           check=False, cwd=ROOT, env=env)
        cmd += ["--windowed", "--osx-bundle-identifier", "au.openausbas.app"]
        if os.path.exists(icns):
            cmd += ["--icon", icns]
    elif sys.platform == "win32":
        cmd += ["--onefile", "--windowed"]
        ico = os.path.join(ASSETS, "icon.ico")
        if os.path.exists(ico):
            cmd += ["--icon", ico]
    else:
        cmd += ["--onefile", "--windowed"]
    cmd.append(os.path.join(ROOT, "packaging", "entry.py"))
    print("Running:", " ".join(cmd))
    subprocess.run(cmd, check=True, cwd=ROOT)


def _make_macos_dmg(app_dir, out):
    """Build a compressed .dmg with OpenAusBAS.app plus /Applications link."""
    if not shutil.which("hdiutil"):
        print("hdiutil is not available; skipping", out)
        return None
    stage = tempfile.mkdtemp(prefix="openausbas-dmg-")
    try:
        target_app = os.path.join(stage, f"{APP_NAME}.app")
        if shutil.which("ditto"):
            subprocess.run(["ditto", app_dir, target_app], check=True)
        else:
            shutil.copytree(app_dir, target_app, symlinks=True)
        os.symlink("/Applications", os.path.join(stage, "Applications"))
        if os.path.exists(out):
            os.remove(out)
        subprocess.run(
            [
                "hdiutil", "create",
                "-volname", APP_NAME,
                "-srcfolder", os.path.abspath(stage),
                "-ov", "-format", "UDZO",
                os.path.abspath(out),
            ],
            check=True,
        )
    finally:
        shutil.rmtree(stage, ignore_errors=True)
    print("Built", out)
    return out


def package_macos():
    app_dir = os.path.join(DIST, f"{APP_NAME}.app")
    if not os.path.isdir(app_dir):
        raise SystemExit(
            f"macOS build did not produce dist/{APP_NAME}.app"
        )
    # Ad-hoc sign so the bundle is internally consistent; it is not notarized.
    if shutil.which("codesign"):
        subprocess.run(["codesign", "--force", "--deep", "--sign", "-", app_dir],
                       check=False)
    zip_out = os.path.join(DIST, f"{APP_NAME}-macOS-{arch()}.zip")
    if os.path.exists(zip_out):
        os.remove(zip_out)
    if shutil.which("ditto"):
        subprocess.run(
            ["ditto", "-c", "-k", "--keepParent", app_dir, zip_out],
            check=True,
        )
    else:
        shutil.make_archive(zip_out[:-4], "zip", DIST, f"{APP_NAME}.app")
    print("Built", zip_out)
    dmg_out = os.path.join(DIST, f"{APP_NAME}-macOS-{arch()}.dmg")
    _make_macos_dmg(app_dir, dmg_out)
    # PyInstaller also leaves a bare onedir folder; the .app bundle is self-contained.
    raw = os.path.join(DIST, APP_NAME)
    if os.path.isdir(raw) and not os.path.islink(raw):
        shutil.rmtree(raw, ignore_errors=True)


def package_windows():
    exe = os.path.join(DIST, f"{APP_NAME}.exe")
    if not os.path.isfile(exe):
        raise SystemExit(f"Windows build did not produce dist/{APP_NAME}.exe")
    out = os.path.join(DIST, f"{APP_NAME}-Windows-{arch()}.exe")
    if os.path.abspath(out) != os.path.abspath(exe):
        if os.path.exists(out):
            os.remove(out)
        shutil.move(exe, out)
    print("Built", out)


def package_linux():
    exe = os.path.join(DIST, APP_NAME)
    if not os.path.isfile(exe):
        raise SystemExit(f"Linux build did not produce dist/{APP_NAME}")
    out = os.path.join(DIST, f"{APP_NAME}-Linux-{arch()}.tar.gz")
    stage = tempfile.mkdtemp(prefix="openausbas-linux-")
    try:
        shutil.copy2(exe, os.path.join(stage, APP_NAME))
        os.chmod(os.path.join(stage, APP_NAME), 0o755)
        shutil.copy2(os.path.join(ASSETS, "icon_512.png"),
                     os.path.join(stage, f"{APP_NAME}.png"))

        installer = os.path.join(stage, "install-desktop.sh")
        with open(installer, "w", encoding="utf-8") as f:
            f.write(f"""#!/bin/sh
# Add {APP_NAME} to your application menu.
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"
APPS="$HOME/.local/share/applications"
mkdir -p "$APPS"
cat > "$APPS/openausbas.desktop" <<EOF
[Desktop Entry]
Type=Application
Name={APP_NAME}
Comment=Australian BAS calculator and .qbs editor
Exec=$DIR/{APP_NAME}
Icon=$DIR/{APP_NAME}.png
Terminal=false
Categories=Office;Finance;
StartupWMClass={APP_NAME}
EOF
if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$APPS" >/dev/null 2>&1 || true
fi
echo "Installed $APPS/openausbas.desktop"
""")
        os.chmod(installer, 0o755)

        with open(os.path.join(stage, "README.txt"), "w", encoding="utf-8") as f:
            f.write(f"""OpenAusBAS for Linux ({arch()})

1. Keep this folder together and make sure {APP_NAME} is executable:
       chmod +x {APP_NAME}
2. Run it:
       ./{APP_NAME}
3. Optional: add a menu entry:
       ./install-desktop.sh

Your data, backups and exports are stored in ~/Documents/OpenAusBAS.
You can override that with OPEN_AUS_BAS_HOME=/path/to/folder.
""")
        with tarfile.open(out, "w:gz") as tar:
            for name in (APP_NAME, "install-desktop.sh",
                         f"{APP_NAME}.png", "README.txt"):
                tar.add(os.path.join(stage, name), arcname=name)
    finally:
        shutil.rmtree(stage, ignore_errors=True)
    print("Built", out)


def main():
    if not shutil.which(sys.executable):
        raise SystemExit("python not found")
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        raise SystemExit("PyInstaller is not installed. Run: "
                         "pip install -r requirements-build.txt")
    os.makedirs(DIST, exist_ok=True)
    os.makedirs(WORK, exist_ok=True)
    run_pyinstaller()
    if sys.platform == "darwin":
        package_macos()
    elif sys.platform == "win32":
        package_windows()
    else:
        package_linux()


if __name__ == "__main__":
    main()
