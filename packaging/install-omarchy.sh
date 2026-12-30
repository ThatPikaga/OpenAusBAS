#!/bin/sh
# Install OpenAusBAS as an app on Omarchy (or any Arch desktop that reads
# ~/.local/share/applications).
#
# Source install (the normal release install; no root needed):
#   curl -fsSL https://raw.githubusercontent.com/ThatPikaga/OpenAusBAS/master/packaging/install-omarchy.sh | sh -s -- --release
#
# The --release option now delegates to packaging/install-linux.sh, which
# installs from the latest source with Python/PySide6 into
# ~/.local/opt/openausbas (or $XDG_DATA_HOME/openausbas). See install-linux.sh
# for OPENBAS_VERSION, OPENBAS_SOURCE and OPENBAS_INSTALL_DIR overrides.
#
# Build-and-install from a checkout (the original PyInstaller behaviour):
#   ./packaging/install-omarchy.sh
#
# Build mode:
#   1. builds the Linux release files with packaging/build-linux.sh (the tarball is used)
#   2. installs the binary to ~/.local/opt/openausbas
#   3. links ~/.local/bin/OpenAusBAS (plus a legacy OpenAusBAS-Desktop link)
#   4. writes ~/.local/share/applications/openausbas.desktop with the icon, so
#      it shows up in the app launcher (and refreshes legacy launchers)
#
# Safe to re-run. Existing ~/.local/opt/openausbas-desktop installs keep
# working; old launchers are migrated to the new folder.
set -eu

REPO="ThatPikaga/OpenAusBAS"
MODE="build"
for arg in "$@"; do
    case "$arg" in
        --release) MODE="release" ;;
        --build) MODE="build" ;;
        -h|--help)
            sed -n '2,32p' "$0" 2>/dev/null || true
            exit 0
            ;;
        *)
            echo "Unknown option: $arg (use --release or --build)" >&2
            exit 2
            ;;
    esac
done

APP_DIR="$HOME/.local/opt/openausbas"
LEGACY_APP_DIR="$HOME/.local/opt/openausbas-desktop"
APPS="$HOME/.local/share/applications"
BIN="$HOME/.local/bin"

work=$(mktemp -d)
cleanup() {
    rm -rf "$work"
}
trap cleanup 0 1 2 15

if [ "$MODE" = "release" ]; then
    # Keep the old archive test hook working with the source installer.
    if [ -n "${OPEN_AUS_BAS_ARCHIVE:-}" ] && [ -z "${OPENBAS_SOURCE:-}" ]; then
        OPENBAS_SOURCE=$OPEN_AUS_BAS_ARCHIVE
        export OPENBAS_SOURCE
    fi
    SELF_DIR=""
    case "$0" in
        */*)
            SELF_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" 2>/dev/null && pwd || true)
            ;;
    esac
    if [ -n "$SELF_DIR" ] && [ -f "$SELF_DIR/install-linux.sh" ]; then
        exec sh "$SELF_DIR/install-linux.sh"
    fi
    URL="https://raw.githubusercontent.com/$REPO/master/packaging/install-linux.sh"
    INSTALLER="$work/install-linux.sh"
    echo "Fetching the OpenAusBAS source installer from $URL ..."
    if command -v curl >/dev/null 2>&1; then
        curl -fsSL --retry 3 -o "$INSTALLER" "$URL"
    elif command -v wget >/dev/null 2>&1; then
        wget -qO "$INSTALLER" "$URL"
    else
        echo "curl or wget is required to download the installer." >&2
        exit 1
    fi
    sh "$INSTALLER"
    exit $?
fi

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
"$ROOT/packaging/build-linux.sh"
TARBALL=$(ls -t "$ROOT"/dist/release/OpenAusBAS-*-linux-*.tar.gz 2>/dev/null | head -n 1 || true)
if [ -z "${TARBALL:-}" ] || [ ! -f "$TARBALL" ]; then
    echo "No dist/release/OpenAusBAS-*-linux-*.tar.gz to install." >&2
    exit 1
fi

# The tarball is an FHS tree under one folder: OpenAusBAS-<version>-linux-<arch>/{bin,share}.
mkdir -p "$work/extract"
tar -xzf "$TARBALL" -C "$work/extract"
TREE=$(ls -d "$work"/extract/OpenAusBAS-*-linux-* 2>/dev/null | head -n 1 || true)
if [ -z "${TREE:-}" ] || [ ! -f "$TREE/bin/OpenAusBAS" ]; then
    echo "The tarball does not contain bin/OpenAusBAS." >&2
    exit 1
fi

echo "Installing into $APP_DIR ..."
mkdir -p "$APP_DIR" "$APPS" "$BIN"
install -m 0755 "$TREE/bin/OpenAusBAS" "$APP_DIR/.OpenAusBAS.new"
mv -f "$APP_DIR/.OpenAusBAS.new" "$APP_DIR/OpenAusBAS"
if [ -f "$TREE/share/icons/hicolor/256x256/apps/org.openausbas.OpenAusBAS.png" ]; then
    install -m 0644 "$TREE/share/icons/hicolor/256x256/apps/org.openausbas.OpenAusBAS.png" "$APP_DIR/OpenAusBAS.png"
fi

ln -sf ../opt/openausbas/OpenAusBAS "$BIN/OpenAusBAS"
# Keep the old command name working for scripts and existing launchers.
ln -sf ../opt/openausbas/OpenAusBAS "$BIN/OpenAusBAS-Desktop"

cat > "$APPS/openausbas.desktop" <<EOF
[Desktop Entry]
Type=Application
Version=1.0
Name=OpenAusBAS
GenericName=Business Activity Statement
Comment=Australian BAS calculator and .qbs editor
Exec=$APP_DIR/OpenAusBAS %f
TryExec=$APP_DIR/OpenAusBAS
Icon=$APP_DIR/OpenAusBAS.png
Terminal=false
StartupNotify=true
StartupWMClass=OpenAusBAS
Categories=Office;Finance;
Keywords=bas;gst;ato;qbs;tax;business;activity;statement;
EOF
# Migrate the old launcher entry (it used to point at the legacy folder/binary).
rm -f "$APPS/openausbas-desktop.desktop"

# If an old ~/.local/opt/openausbas-desktop install exists, leave its files in
# place for a currently running copy, but point its launcher command at the new
# binary so the next launch uses the new install.
if [ -d "$LEGACY_APP_DIR" ] && [ ! -e "$LEGACY_APP_DIR/OpenAusBAS" ]; then
    ln -sf "$APP_DIR/OpenAusBAS" "$LEGACY_APP_DIR/OpenAusBAS" 2>/dev/null || true
fi

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$APPS" >/dev/null 2>&1 || true
fi

cat <<EOF

Installed: $APP_DIR/OpenAusBAS
Launcher:  $APPS/openausbas.desktop
Command:   OpenAusBAS

Open it from the app launcher, or run "OpenAusBAS" (or "$BIN/OpenAusBAS").
Your data, backups and exports stay in ~/Documents/OpenAusBAS (unchanged from earlier versions).
EOF
