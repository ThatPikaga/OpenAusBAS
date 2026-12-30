#!/usr/bin/env bash
# Build AppIcon.icns from the shipped icon PNGs (run on macOS: needs sips and iconutil).
#
#   packaging/macos/make-icns.sh open_ausbas/assets build/pyinstaller/AppIcon.icns
#
# The 1024 px master is resized into every size an .icns needs (16 to 512 px, with @2x).
set -euo pipefail

if [[ $# -ne 2 ]]; then
  echo "usage: $0 ASSETS_DIR OUT.icns" >&2
  exit 2
fi
ASSETS="$1"
OUT="$2"
MASTER="$ASSETS/icon_1024.png"
[[ -f "$MASTER" ]] || { echo "error: $MASTER not found" >&2; exit 1; }
command -v sips >/dev/null || { echo "error: sips not found (macOS only)" >&2; exit 1; }
command -v iconutil >/dev/null || { echo "error: iconutil not found (macOS only)" >&2; exit 1; }

WORK="$(mktemp -d "${TMPDIR:-/tmp}/openausbas-icns.XXXXXXXX")"
trap 'rm -rf "$WORK"' EXIT
SET="$WORK/AppIcon.iconset"
mkdir -p "$SET"
for base in 16 32 128 256 512; do
  sips -z "$base" "$base" "$MASTER" --out "$SET/icon_${base}x${base}.png" >/dev/null
  sips -z "$((base * 2))" "$((base * 2))" "$MASTER" --out "$SET/icon_${base}x${base}@2x.png" >/dev/null
done
mkdir -p "$(dirname "$OUT")"
iconutil -c icns "$SET" -o "$OUT"
echo "wrote $OUT"
