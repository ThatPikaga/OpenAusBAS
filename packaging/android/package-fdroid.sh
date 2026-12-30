#!/usr/bin/env bash
# Build the F-Droid-compatible Android APKs of the companion app.
#
# This flavour is disconnected from Google Play Services and ML Kit:
#   * no google_sign_in / Google Drive (Dropbox and Nextcloud sync still work)
#   * Tesseract OCR on the device instead of Google ML Kit
#   * built with tesseract_ocr and the bundled English trained data
#
# It stages a copy of mobile/ in build/fdroid-mobile, swaps in the F-Droid
# pubspec and the FOSS auth/OCR implementations, builds, and writes:
#
#   $DIST/OpenAusBAS-mobile-<version>-fdroid-android-arm64.apk
#   $DIST/OpenAusBAS-mobile-<version>-fdroid-android-armv7.apk
#   $DIST/OpenAusBAS-mobile-<version>-fdroid-android-x86_64.apk
#
# Usage: packaging/android/package-fdroid.sh [--skip-build]
# Needs Flutter and the Android SDK/JDK 17.
set -euo pipefail
# shellcheck source=../env.sh
. "$(dirname "${BASH_SOURCE[0]}")/../env.sh"
MOBILE="$ROOT/mobile"
HERE="$MOBILE/fdroid"
STAGE="$ROOT/build/fdroid-mobile"
FLUTTER="${FLUTTER:-flutter}"
SKIP_BUILD=0
[[ "${1:-}" == "--skip-build" ]] && SKIP_BUILD=1

if [[ -z "${ANDROID_KEYSTORE_PATH:-}" ]]; then
  warn "F-Droid APKs will be signed with the debug key (set ANDROID_KEYSTORE_PATH, ANDROID_KEYSTORE_PASSWORD and ANDROID_KEY_ALIAS for release signing)"
else
  echo "F-Droid APKs will be signed with the release keystore at $ANDROID_KEYSTORE_PATH"
fi

if [[ "$SKIP_BUILD" == 0 ]]; then
  command -v "$FLUTTER" >/dev/null || { echo "error: $FLUTTER not found (set FLUTTER=/path/to/flutter)" >&2; exit 1; }
  rm -rf "$STAGE"
  mkdir -p "$STAGE"
  # Copy the mobile project without build outputs.
  tar -C "$MOBILE" \
    --exclude='./build' \
    --exclude='./.dart_tool' \
    --exclude='./linux/flutter/ephemeral' \
    --exclude='./android/.gradle' \
    -cf - . | tar -C "$STAGE" -xf -

  cp "$MOBILE/pubspec_fdroid.yaml" "$STAGE/pubspec.yaml"
  cp "$HERE/google_drive_auth.dart" "$STAGE/lib/services/google_drive_auth.dart"
  cp "$HERE/ocr_android.dart" "$STAGE/lib/receipts/ocr/ocr_android.dart"

  DEFINES=(--dart-define=FDROID_BUILD=true)
  if [[ -n "${DROPBOX_APP_KEY:-}" ]]; then
    DEFINES+=("--dart-define=DROPBOX_APP_KEY=$DROPBOX_APP_KEY")
  fi
  (cd "$STAGE" && "$FLUTTER" pub get && "$FLUTTER" build apk --release --split-per-abi "${DEFINES[@]}")
fi

OUTDIR="$STAGE/build/app/outputs/flutter-apk"
rename_apk() {
  local src="$OUTDIR/$1" dst="$DIST/$APP_NAME-mobile-$MOBILE_VERSION-fdroid-android-$2.apk"
  [[ -s "$src" ]] || { echo "error: $src was not built" >&2; exit 1; }
  cp -f "$src" "$dst"
  echo "wrote $dst"
}
rename_apk app-arm64-v8a-release.apk arm64
rename_apk app-armeabi-v7a-release.apk armv7
rename_apk app-x86_64-release.apk x86_64
