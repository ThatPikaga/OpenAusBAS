#!/bin/sh
# Build the OpenAusBAS-Desktop macOS app bundle and drop the zip in ~/Downloads.
#
# Needs python3 (Xcode Command Line Tools provide it: `xcode-select --install`)
# and network access on the first run. The build virtualenv lives OUTSIDE this
# repository, in ~/.local/share/openausbas-desktop-build/venv.
#
# Run on the Mac you want to support: an Apple Silicon Mac produces the arm64
# zip, an Intel Mac the x86_64 one. Build on both to cover both.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
VENV="${XDG_DATA_HOME:-$HOME/.local/share}/openausbas-build/venv"
DOWNLOADS="$HOME/Downloads"
PY="${PYTHON:-python3}"

cd "$ROOT"

if ! command -v "$PY" >/dev/null 2>&1; then
    echo "python3 was not found. Install Apple's command line tools:" >&2
    echo "    xcode-select --install" >&2
    exit 1
fi

if ! "$PY" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)'; then
    echo "Python 3.9 or newer is required (the app uses PySide6)." >&2
    exit 1
fi

if [ ! -x "$VENV/bin/python" ]; then
    echo "Creating the build virtualenv in $VENV ..."
    if ! "$PY" -m venv "$VENV"; then
        echo "Could not create a virtualenv with $PY." >&2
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
for f in dist/OpenAusBAS-Desktop-macOS-*.zip; do
    [ -f "$f" ] || continue
    cp -f "$f" "$DOWNLOADS/"
    found="$DOWNLOADS/$(basename "$f")"
done

if [ -z "$found" ]; then
    echo "The build did not produce dist/OpenAusBAS-Desktop-macOS-*.zip" >&2
    exit 1
fi

cat <<EOF

Built: $found

To use it: unzip, drag OpenAusBAS-Desktop.app into /Applications, then
right-click the app and choose Open the first time (it is ad-hoc signed,
not notarized).
EOF
