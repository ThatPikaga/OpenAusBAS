#!/bin/sh
# Install OpenAusBAS-Desktop as an app on Omarchy (or any Arch desktop that reads
# ~/.local/share/applications).
#
# Release install (no Python or build tools needed):
#   curl -fsSL https://raw.githubusercontent.com/ThatPikaga/OpenAusBAS/master/packaging/install-omarchy.sh | sh -s -- --release
#
# Build-and-install from a checkout (the original behaviour):
#   ./packaging/install-omarchy.sh
#
# What it does:
#   1. gets the Linux tarball (latest GitHub release, or a local build)
#   2. installs the binary to ~/.local/opt/openausbas-desktop
#   3. links ~/.local/bin/OpenAusBAS-Desktop
#   4. writes ~/.local/share/applications/openausbas-desktop.desktop with the icon, so
#      it shows up in the app launcher
#
# Safe to re-run: the running app is replaced by an atomic rename, never
# overwritten in place.
#
# Test hooks:
#   OPEN_AUS_BAS_ARCHIVE=/path/to/OpenAusBAS-Desktop-Linux-x86_64.tar.gz
#   OPEN_AUS_BAS_URL=https://example/OpenAusBAS-Desktop-Linux-x86_64.tar.gz
set -eu

REPO="ThatPikaga/OpenAusBAS"
MODE="build"
for arg in "$@"; do
    case "$arg" in
        --release) MODE="release" ;;
        --build) MODE="build" ;;
        -h|--help)
            sed -n '2,16p' "$0" 2>/dev/null || true
            exit 0
            ;;
        *)
            echo "Unknown option: $arg (use --release or --build)" >&2
            exit 2
            ;;
    esac
done

APP_DIR="$HOME/.local/opt/openausbas-desktop"
APPS="$HOME/.local/share/applications"
BIN="$HOME/.local/bin"

work=$(mktemp -d)
cleanup() {
    rm -rf "$work"
}
trap cleanup 0 1 2 15

if [ "$MODE" = "build" ]; then
    ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
    "$ROOT/packaging/build-linux.sh"
    TARBALL=$(ls -t "$ROOT"/dist/OpenAusBAS-Desktop-Linux-*.tar.gz 2>/dev/null | head -n 1 || true)
    if [ -z "${TARBALL:-}" ] || [ ! -f "$TARBALL" ]; then
        echo "No dist/OpenAusBAS-Desktop-Linux-*.tar.gz to install." >&2
        exit 1
    fi
else
    case "$(uname -m)" in
        x86_64|amd64) ASSET="OpenAusBAS-Desktop-Linux-x86_64.tar.gz" ;;
        *)
            echo "No prebuilt Linux release for $(uname -m)." >&2
            echo "Use the checkout installer instead: ./packaging/install-omarchy.sh" >&2
            exit 1
            ;;
    esac
    ASSET="${OPEN_AUS_BAS_ASSET:-$ASSET}"
    TARBALL="$work/$ASSET"
    if [ -n "${OPEN_AUS_BAS_ARCHIVE:-}" ]; then
        cp "$OPEN_AUS_BAS_ARCHIVE" "$TARBALL"
    else
        URL="${OPEN_AUS_BAS_URL:-https://github.com/$REPO/releases/latest/download/$ASSET}"
        echo "Downloading $URL ..."
        if command -v curl >/dev/null 2>&1; then
            curl -fL --retry 3 -o "$TARBALL" "$URL"
        elif command -v wget >/dev/null 2>&1; then
            wget -O "$TARBALL" "$URL"
        else
            echo "curl or wget is required to download the release." >&2
            exit 1
        fi
    fi
fi

mkdir -p "$work/extract"
tar -xzf "$TARBALL" -C "$work/extract"
if [ ! -f "$work/extract/OpenAusBAS-Desktop" ]; then
    echo "The tarball does not contain OpenAusBAS-Desktop." >&2
    exit 1
fi

echo "Installing into $APP_DIR ..."
mkdir -p "$APP_DIR" "$APPS" "$BIN"
install -m 0755 "$work/extract/OpenAusBAS-Desktop" "$APP_DIR/.OpenAusBAS-Desktop.new"
mv -f "$APP_DIR/.OpenAusBAS-Desktop.new" "$APP_DIR/OpenAusBAS-Desktop"
if [ -f "$work/extract/OpenAusBAS-Desktop.png" ]; then
    install -m 0644 "$work/extract/OpenAusBAS-Desktop.png" "$APP_DIR/OpenAusBAS-Desktop.png"
fi
if [ -f "$work/extract/README.txt" ]; then
    install -m 0644 "$work/extract/README.txt" "$APP_DIR/README.txt"
fi
ln -sf ../opt/openausbas-desktop/OpenAusBAS-Desktop "$BIN/OpenAusBAS-Desktop"

cat > "$APPS/openausbas-desktop.desktop" <<EOF
[Desktop Entry]
Type=Application
Version=1.0
Name=OpenAusBAS-Desktop
GenericName=Business Activity Statement
Comment=Australian BAS calculator and .qbs editor
Exec=$APP_DIR/OpenAusBAS-Desktop %f
TryExec=$APP_DIR/OpenAusBAS-Desktop
Icon=$APP_DIR/OpenAusBAS-Desktop.png
Terminal=false
StartupNotify=true
StartupWMClass=OpenAusBAS-Desktop
Categories=Office;Finance;
Keywords=bas;gst;ato;qbs;tax;business;activity;statement;
EOF

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$APPS" >/dev/null 2>&1 || true
fi

cat <<EOF

Installed: $APP_DIR/OpenAusBAS-Desktop
Launcher:  $APPS/openausbas-desktop.desktop
Command:   OpenAusBAS-Desktop

Open it from the app launcher, or run "OpenAusBAS-Desktop" (or "$BIN/OpenAusBAS-Desktop").
Your data, backups and exports stay in ~/Documents/OpenAusBAS (unchanged from earlier versions).
EOF
