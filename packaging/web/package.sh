#!/usr/bin/env bash
# Build the browser version of the companion app (mobile/) and zip it as a self-contained static site:
#
#   $DIST/OpenAusBAS-<version>-web.zip     OpenAusBAS-<version>-web/ with index.html, the Flutter
#                                          build, the service worker, SQLite and OCR files, plus
#                                          HOSTING.md and sample server headers
#
# Usage: packaging/web/package.sh [--skip-build]
#   --skip-build   zip an existing mobile/build/web
# Env: FLUTTER (default: flutter on PATH; CI uses Flutter 3.50.4), GOOGLE_OAUTH_CLIENT_ID (optional).
#
# The site is built for the root of a web host (base href "/"): see HOSTING.md for sub-paths.
set -euo pipefail
# shellcheck source=../env.sh
. "$(dirname "${BASH_SOURCE[0]}")/../env.sh"
HERE="$ROOT/packaging/web"
MOBILE="$ROOT/mobile"
SKIP_BUILD=0
[[ "${1:-}" == "--skip-build" ]] && SKIP_BUILD=1

if [[ "$SKIP_BUILD" == 0 ]]; then
  FLUTTER="${FLUTTER:-flutter}"
  command -v "$FLUTTER" >/dev/null || { echo "error: $FLUTTER not found (set FLUTTER=/path/to/flutter)" >&2; exit 1; }
  # build-web.sh does the Flutter build and its own checks: the service worker, tesseract, sqlite3.wasm.
  (cd "$MOBILE" && FLUTTER="$FLUTTER" bash tools/build-web.sh)
fi

SITE="$MOBILE/build/web"
for f in index.html main.dart.js flutter_bootstrap.js manifest.json sw.js version.json sqlite3.wasm; do
  [[ -s "$SITE/$f" ]] || { echo "error: $SITE/$f is missing; run without --skip-build" >&2; exit 1; }
done
[[ -f "$SITE/tesseract/tesseract.min.js" ]] || { echo "error: $SITE/tesseract is missing" >&2; exit 1; }
# The base href "/" is expected for a root build; any other root-absolute src/href would break
# when the site is hosted under a sub-path.
if grep -Eq '(src|href)="/[^/"]' "$SITE/index.html"; then
  echo "error: $SITE/index.html has unexpected root-absolute URLs" >&2
  exit 1
fi

NAME="$APP_NAME-$VERSION-web"
WORK="$ROOT/build/web-package"
rm -rf "$WORK"
mkdir -p "$WORK/$NAME"
cp -R "$SITE/." "$WORK/$NAME/"
cp "$HERE/_headers" "$HERE/.htaccess" "$HERE/HOSTING.md" "$WORK/$NAME/"
copy_docs "$WORK/$NAME"

OUT="$DIST/$NAME.zip"
rm -f "$OUT"
(cd "$WORK" && zip -qr9 "$OUT" "$NAME")
[[ -s "$OUT" ]] || { echo "error: expected $OUT was not written" >&2; exit 1; }
echo "wrote $OUT ($(du -h "$OUT" | cut -f1))"
