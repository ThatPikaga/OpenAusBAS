#!/usr/bin/env bash
# Build the shareable OpenAusBAS web app into build/web.
#
#   bash tools/build-web.sh
#   FLUTTER=~/.local/share/dev/flutter/bin/flutter bash tools/build-web.sh
#
# Then serve it to your phone with:
#
#   python3 tools/serve.py
#
# Notes
#   --pwa-strategy=none   we ship our own service worker (web/sw.js); Flutter's
#                         generated one would fight it for the cache.
#   --no-web-resources-cdn
#                         canvaskit + engine files are bundled locally, so the
#                         app works on a home network with no internet at all.
#   --dart-define=BAS_MATE_WEB=true
#                         lets the Dart side know it is running as a web build
#                         (storage, share and file-picker paths differ there).
#   GOOGLE_OAUTH_CLIENT_ID
#                         optional OAuth web client ID baked in as a
#                         --dart-define; when unset the app reads
#                         assets/google_auth.json (or reports not configured).
#   BASE_HREF             optional --base-href for sub-path hosting, e.g.
#                         BASE_HREF=/OpenAusBAS/ for GitHub Pages.

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
cd "$REPO_ROOT"

FLUTTER="${FLUTTER:-flutter}"
OUT_DIR="build/web"

say() { printf '%s\n' "$*"; }
warn() { printf 'warning: %s\n' "$*" >&2; }
fail() { printf 'error: %s\n' "$*" >&2; exit 1; }

# --- pre-flight -------------------------------------------------------------

if ! command -v "$FLUTTER" >/dev/null 2>&1; then
  fail "Flutter not found (tried '$FLUTTER'). Install the Flutter SDK, or set
       FLUTTER=/path/to/flutter and run again."
fi

[ -f web/index.html ] || fail "web/index.html is missing - is this the repo root?"
[ -f web/sw.js ] || fail "web/sw.js is missing (the offline service worker)."
[ -d web/tesseract ] || fail "web/tesseract/ is missing (self-hosted receipt OCR)."

SQLITE_WEB="web/sqlite3.wasm"
if [ ! -f "$SQLITE_WEB" ]; then
  warn "web/sqlite3.wasm is missing."
  warn "The built app will not be able to open its local database in a browser."
  warn "Get it from the sqlite3.dart release that matches pubspec.lock, e.g.:"
  warn "  curl -L -o web/sqlite3.wasm \\
      https://github.com/simolus3/sqlite3.dart/releases/download/sqlite3-3.9.4/sqlite3.wasm"
fi

# --- version (from pubspec.yaml) -------------------------------------------

PUBSPEC_VERSION="$(sed -n 's/^version:[[:space:]]*\([^[:space:]#]*\).*/\1/p' pubspec.yaml | head -n 1)"
[ -n "$PUBSPEC_VERSION" ] || fail "Could not read 'version:' from pubspec.yaml"
APP_VERSION="${PUBSPEC_VERSION%%+*}"
APP_BUILD="${PUBSPEC_VERSION#*+}"
if [ "$APP_BUILD" = "$PUBSPEC_VERSION" ]; then
  APP_BUILD=0
fi
case "$APP_VERSION" in
  ''|*[!0-9.]*) fail "Invalid app version '$APP_VERSION' in pubspec.yaml" ;;
esac
case "$APP_BUILD" in
  ''|*[!0-9]*) fail "Invalid build number '$APP_BUILD' in pubspec.yaml" ;;
esac
say "Version $APP_VERSION+$APP_BUILD (from pubspec.yaml)"

# --- build ------------------------------------------------------------------

DEFINES=(
  --dart-define=BAS_MATE_WEB=true
  --dart-define=APP_VERSION="$APP_VERSION"
  --dart-define=APP_BUILD="$APP_BUILD"
)
if [ -n "${GOOGLE_OAUTH_CLIENT_ID:-}" ]; then
  DEFINES+=(--dart-define=GOOGLE_OAUTH_CLIENT_ID="$GOOGLE_OAUTH_CLIENT_ID")
fi
if [ -n "${DROPBOX_APP_KEY:-}" ]; then
  DEFINES+=(--dart-define=DROPBOX_APP_KEY="$DROPBOX_APP_KEY")
fi

BUILD_ARGS=(--release --pwa-strategy=none --no-web-resources-cdn "${DEFINES[@]}")
if [ -n "${BASE_HREF:-}" ]; then
  BUILD_ARGS+=(--base-href "$BASE_HREF")
fi

say "Building OpenAusBAS for the web (release)..."
say "  $FLUTTER build web ${BUILD_ARGS[*]}"
say ""

"$FLUTTER" build web "${BUILD_ARGS[@]}"

# Publish the deployed version next to index.html so a running web/PWA copy can
# ask the same origin whether a newer build is available. Relative URL, so a
# sub-path base href works unchanged.
cat > "$OUT_DIR/version.json" <<EOF
{
  "version": "$APP_VERSION",
  "build": $APP_BUILD
}
EOF
say "  wrote  version.json ($APP_VERSION+$APP_BUILD)"

# --- verify -----------------------------------------------------------------

say ""
say "Verifying $OUT_DIR ..."

STATUS=0

check_file() {
  local name="$1"
  if [ -f "$OUT_DIR/$name" ]; then
    say "  ok    $name"
  else
    printf '  MISSING  %s\n' "$name" >&2
    STATUS=1
  fi
}

check_file "index.html"
check_file "flutter_bootstrap.js"
check_file "main.dart.js"
check_file "manifest.json"
check_file "sw.js"
check_file "version.json"

if [ -d "$OUT_DIR/tesseract" ] && [ -f "$OUT_DIR/tesseract/tesseract.min.js" ]; then
  say "  ok    tesseract/"
else
  printf '  MISSING  tesseract/\n' >&2
  STATUS=1
fi

SQLITE_STATUS="ok"
if [ -f "$OUT_DIR/sqlite3.wasm" ]; then
  say "  ok    sqlite3.wasm"
else
  SQLITE_STATUS="missing"
  warn "build/web/sqlite3.wasm is missing: the Dart app cannot open its database"
  warn "in the browser until the SQLite WASM binary is placed in web/ (see above)."
fi

# --- summary ----------------------------------------------------------------

TOTAL="$(du -sh "$OUT_DIR" 2>/dev/null | cut -f1 || echo '?')"

say ""
say "Build size: $TOTAL  ($OUT_DIR)"
if [ "$SQLITE_STATUS" != "ok" ]; then
  warn "Build finished with a warning (sqlite3.wasm missing)."
fi
if [ "$STATUS" -ne 0 ]; then
  fail "The build is incomplete (see MISSING entries above)."
fi

say ""
say "Next:"
say "  python3 tools/serve.py"
say ""
say "That prints a QR code and the LAN URL for your phone. For a quick check of"
say "this build without starting a server:"
say "  python3 tools/serve.py --check"
