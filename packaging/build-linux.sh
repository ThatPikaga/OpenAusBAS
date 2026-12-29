#!/bin/sh
# Build the OpenAusBAS-Desktop Linux release and drop the tarball in ~/Downloads.
#
# Needs python3 (with the venv module) and network access on the first run.
# The build virtualenv lives OUTSIDE this repository, in
# ~/.local/share/openausbas-desktop-build/venv, so the checkout stays clean.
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

echo "Building OpenAusBAS-Desktop ..."
"$VENV/bin/python" packaging/build.py

mkdir -p "$DOWNLOADS"
found=""
for f in dist/OpenAusBAS-Desktop-Linux-*.tar.gz; do
    [ -f "$f" ] || continue
    cp -f "$f" "$DOWNLOADS/"
    found="$DOWNLOADS/$(basename "$f")"
done

if [ -z "$found" ]; then
    echo "The build did not produce dist/OpenAusBAS-Desktop-Linux-*.tar.gz" >&2
    exit 1
fi

cat <<EOF

Built: $found

Extract it wherever you keep apps, then run the OpenAusBAS-Desktop file inside:

    mkdir -p ~/.local/opt/openausbas-desktop
    tar -xzf "$found" -C ~/.local/opt/openausbas-desktop
    ~/.local/opt/openausbas-desktop/OpenAusBAS-Desktop

On Omarchy, ./packaging/install-omarchy.sh does those steps for you and adds
it to the app launcher.
EOF
