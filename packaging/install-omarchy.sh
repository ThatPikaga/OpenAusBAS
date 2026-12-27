#!/bin/sh
# Build OpenAusBAS and install it as an app on Omarchy (or any Arch desktop
# that reads ~/.local/share/applications).
#
# What it does:
#   1. builds the Linux release (via packaging/build-linux.sh, so the tarball
#      also lands in ~/Downloads for sharing)
#   2. installs the binary to ~/.local/opt/openausbas
#   3. links ~/.local/bin/OpenAusBAS
#   4. writes ~/.local/share/applications/openausbas.desktop with the icon, so
#      it shows up in the app launcher
#
# Safe to re-run: the running app is replaced by an atomic rename, never
# overwritten in place.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
APP_DIR="$HOME/.local/opt/openausbas"
APPS="$HOME/.local/share/applications"
BIN="$HOME/.local/bin"

"$ROOT/packaging/build-linux.sh"

TARBALL=$(ls -t "$ROOT"/dist/OpenAusBAS-Linux-*.tar.gz 2>/dev/null | head -n 1 || true)
if [ -z "${TARBALL:-}" ] || [ ! -f "$TARBALL" ]; then
    echo "No dist/OpenAusBAS-Linux-*.tar.gz to install." >&2
    exit 1
fi

echo "Installing into $APP_DIR ..."
stage=$(mktemp -d)
trap 'rm -rf "$stage"' 0 1 2 15
tar -xzf "$TARBALL" -C "$stage"

mkdir -p "$APP_DIR" "$APPS" "$BIN"
install -m 0755 "$stage/OpenAusBAS" "$APP_DIR/.OpenAusBAS.new"
mv -f "$APP_DIR/.OpenAusBAS.new" "$APP_DIR/OpenAusBAS"
if [ -f "$stage/OpenAusBAS.png" ]; then
    install -m 0644 "$stage/OpenAusBAS.png" "$APP_DIR/OpenAusBAS.png"
fi
if [ -f "$stage/README.txt" ]; then
    install -m 0644 "$stage/README.txt" "$APP_DIR/README.txt"
fi
ln -sf ../opt/openausbas/OpenAusBAS "$BIN/OpenAusBAS"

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

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$APPS" >/dev/null 2>&1 || true
fi

cat <<EOF

Installed: $APP_DIR/OpenAusBAS
Launcher:  $APPS/openausbas.desktop
Command:   OpenAusBAS

Open it from the app launcher, or run "OpenAusBAS" (or "$BIN/OpenAusBAS").
Your data, backups and exports stay in ~/Documents/OpenAusBAS.
EOF
