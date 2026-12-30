#!/bin/sh
# Build the OpenAusBAS Linux release files on this machine and copy them to ~/Downloads:
#   OpenAusBAS-<version>-linux-<arch>.tar.gz, .AppImage, .deb, .rpm and .flatpak (Flatpak needs flatpak-builder)
#
# Needs python3 (with the venv module) and network access on the first run. The build virtualenv
# lives OUTSIDE this repository, in ~/.local/share/openausbas-build/venv, so the checkout stays clean.
# The release pipeline builds the same files in CI (.github/workflows/release.yml).
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
VENV="${XDG_DATA_HOME:-$HOME/.local/share}/openausbas-build/venv"
DOWNLOADS="$HOME/Downloads"
PY="${PYTHON:-python3}"

cd "$ROOT"

if ! command -v "$PY" >/dev/null 2>&1; then
    echo "python3 was not found. Install it first:" >&2
    echo "  Arch:   sudo pacman -S python" >&2
    echo "  Debian: sudo apt install python3 python3-venv" >&2
    exit 1
fi

if ! "$PY" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)'; then
    echo "Python 3.9 or newer is required (the app uses PySide6)." >&2
    exit 1
fi

if [ ! -x "$VENV/bin/python" ]; then
    echo "Creating the build virtualenv in $VENV ..."
    if ! "$PY" -m venv "$VENV"; then
        echo "Could not create a virtualenv. On Debian/Ubuntu install python3-venv." >&2
        exit 1
    fi
fi

echo "Installing build dependencies ..."
"$VENV/bin/python" -m pip install --quiet --upgrade pip
"$VENV/bin/python" -m pip install --quiet -r requirements.txt -r requirements-build.txt

echo "Bundling OpenAusBAS with PyInstaller ..."
"$VENV/bin/python" packaging/build.py

echo "Packaging the Linux release files ..."
bash packaging/linux/package.sh --formats tar,deb,rpm,appimage
if command -v flatpak-builder >/dev/null 2>&1; then
    bash packaging/linux/flatpak.sh
else
    echo "flatpak-builder not found: skipping the .flatpak bundle (apt install flatpak flatpak-builder)"
fi

mkdir -p "$DOWNLOADS"
found=""
for f in dist/release/OpenAusBAS-*-linux-*; do
    [ -f "$f" ] || continue
    cp -f "$f" "$DOWNLOADS/"
    found="${found}${found:+
}$DOWNLOADS/$(basename "$f")"
done

if [ -z "$found" ]; then
    echo "The build did not produce dist/release/OpenAusBAS-*-linux-*" >&2
    exit 1
fi

cat <<EOM

Built:
$found

Unpack the .tar.gz under ~/.local (its bin/ and share/ folders) or install the .deb/.rpm with
your package manager. The .AppImage runs directly after chmod +x.
EOM
