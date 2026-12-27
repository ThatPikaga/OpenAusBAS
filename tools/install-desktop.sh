#!/bin/sh
# Install an Arch Linux / freedesktop launcher for OpenAusBAS.
# Writes ~/.local/share/applications/openausbas.desktop with absolute paths.
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
APPS="$HOME/.local/share/applications"
mkdir -p "$APPS"
cat > "$APPS/openausbas.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=OpenAusBAS
Comment=Australian BAS calculator and .qbs editor
Exec=$ROOT/OpenAusBAS
Icon=$ROOT/open_ausbas/assets/icon_512.png
Terminal=false
Categories=Office;Finance;
StartupWMClass=OpenAusBAS
EOF
echo "Installed $APPS/openausbas.desktop"
