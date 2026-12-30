#!/usr/bin/env bash
# Build the Android APKs of the companion app (mobile/), one per CPU architecture:
#
#   $DIST/OpenAusBAS-mobile-<mobile-version>-android-arm64.apk    phones and tablets (most devices)
#   $DIST/OpenAusBAS-mobile-<mobile-version>-android-armv7.apk    older 32-bit phones
#   $DIST/OpenAusBAS-mobile-<mobile-version>-android-x86_64.apk   emulators and x86 tablets
#
# Usage: packaging/android/package.sh [--skip-build]
# Needs Flutter, the Android SDK (with the NDK Flutter asks for) and JDK 17. CI installs them.
# Env: FLUTTER (default flutter on PATH), GOOGLE_OAUTH_CLIENT_ID (optional, compile-time define),
#      ANDROID_KEYSTORE_PATH / ANDROID_KEYSTORE_PASSWORD / ANDROID_KEY_ALIAS / ANDROID_KEY_PASSWORD
#      (optional release signing; without them the APKs fall back to the debug key).
set -euo pipefail
# shellcheck source=../env.sh
. "$(dirname "${BASH_SOURCE[0]}")/../env.sh"
MOBILE="$ROOT/mobile"
FLUTTER="${FLUTTER:-flutter}"
SKIP_BUILD=0
[[ "${1:-}" == "--skip-build" ]] && SKIP_BUILD=1

if [[ -z "${ANDROID_KEYSTORE_PATH:-}" ]]; then
  warn "Android APKs will be signed with the debug key (set ANDROID_KEYSTORE_PATH, ANDROID_KEYSTORE_PASSWORD and ANDROID_KEY_ALIAS for release signing)"
else
  echo "Android APKs will be signed with the release keystore at $ANDROID_KEYSTORE_PATH"
fi

if [[ "$SKIP_BUILD" == 0 ]]; then
  command -v "$FLUTTER" >/dev/null || { echo "error: $FLUTTER not found (set FLUTTER=/path/to/flutter)" >&2; exit 1; }
  DEFINES=()
  if [[ -n "${GOOGLE_OAUTH_CLIENT_ID:-}" ]]; then
    DEFINES+=("--dart-define=GOOGLE_OAUTH_CLIENT_ID=$GOOGLE_OAUTH_CLIENT_ID")
  fi
  if [[ -n "${DROPBOX_APP_KEY:-}" ]]; then
    DEFINES+=("--dart-define=DROPBOX_APP_KEY=$DROPBOX_APP_KEY")
  fi
  (cd "$MOBILE" && "$FLUTTER" pub get && "$FLUTTER" build apk --release --split-per-abi ${DEFINES[@]+"${DEFINES[@]}"})
fi

OUTDIR="$MOBILE/build/app/outputs/flutter-apk"
rename_apk() {
  local src="$OUTDIR/$1" dst="$DIST/$APP_NAME-mobile-$MOBILE_VERSION-android-$2.apk"
  [[ -s "$src" ]] || { echo "error: $src was not built" >&2; exit 1; }
  cp -f "$src" "$dst"
  echo "wrote $dst"
}
rename_apk app-arm64-v8a-release.apk arm64
rename_apk app-armeabi-v7a-release.apk armv7
rename_apk app-x86_64-release.apk x86_64
