#!/bin/sh
# Build the OpenAusBAS macOS app and its .dmg on this Mac, and copy the .dmg to ~/Downloads.
#
# Needs python3 (Xcode Command Line Tools provide it: `xcode-select --install`) and network access on
# the first run. The build virtualenv lives OUTSIDE this repository, in ~/.local/share/openausbas-build/venv.
#
# Run it on the Mac you want to support: an Apple Silicon Mac produces the aarch64 .dmg, an Intel Mac
# the x86_64 one. Without a Developer ID certificate the app is ad-hoc signed and not notarized.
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

echo "Bundling OpenAusBAS with PyInstaller ..."
"$VENV/bin/python" packaging/build.py

case "$(uname -m)" in
    arm64 | aarch64) arch=aarch64 ;;
    *) arch=x86_64 ;;
esac
echo "Packaging the macOS disk image ($arch) ..."
bash packaging/macos/package.sh --arch "$arch"

mkdir -p "$DOWNLOADS"
dmg="dist/release/OpenAusBAS-$(python3 packaging/version.py)-macos-$arch.dmg"
[ -f "$dmg" ] || { echo "The build did not produce $dmg" >&2; exit 1; }
cp -f "$dmg" "$DOWNLOADS/"

cat <<EOM

Built: $DOWNLOADS/$(basename "$dmg")

Open the .dmg and drag OpenAusBAS.app into Applications, then right-click the app and choose
Open the first time (without a Developer ID certificate it is ad-hoc signed, not notarized).
EOM
