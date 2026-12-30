#!/usr/bin/env bash
# Package OpenAusBAS for macOS: the PyInstaller app bundle, signed, notarized when possible, on a DMG.
#
#   $DIST/OpenAusBAS-<version>-macos-<arch>.dmg     OpenAusBAS.app next to an Applications link
#
# Usage: packaging/macos/package.sh [--arch aarch64|x86_64]
#   Run it on a Mac of that architecture (CI: macos-latest for aarch64, macos-15-intel for x86_64).
#
# Signing (env):
#   MACOS_SIGN_IDENTITY  codesign identity (name or SHA-1). Unset or "-" = ad-hoc: the bundle is
#                        internally consistent, but Gatekeeper rejects it on other Macs until the
#                        user allows it. import-cert.sh sets this in CI when a certificate is present.
#   MACOS_KEYCHAIN       keychain holding the identity (optional)
# Notarization (env; needs a real identity and all three):
#   APPLE_ID, APPLE_PASSWORD (app-specific password), APPLE_TEAM_ID
set -euo pipefail
# shellcheck source=../env.sh
. "$(dirname "${BASH_SOURCE[0]}")/../env.sh"
HERE="$ROOT/packaging/macos"
ARCH=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --arch) ARCH="$2"; shift 2 ;;
    -h | --help) sed -n '2,15p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
done

case "$(uname -m)" in
  arm64 | aarch64) HOST_ARCH=aarch64 ;;
  x86_64) HOST_ARCH=x86_64 ;;
  *) echo "unsupported architecture $(uname -m)" >&2; exit 2 ;;
esac
ARCH="${ARCH:-$HOST_ARCH}"
case "$ARCH" in
  aarch64) LIPO_NAME=arm64 ;;
  x86_64) LIPO_NAME=x86_64 ;;
  *) echo "unknown --arch $ARCH (expected aarch64 or x86_64)" >&2; exit 2 ;;
esac
if [[ "$ARCH" != "$HOST_ARCH" ]]; then
  echo "error: --arch $ARCH must be built on a $ARCH Mac (this is $HOST_ARCH)" >&2
  exit 2
fi

IDENTITY="${MACOS_SIGN_IDENTITY:--}"
NOTARIZE=0
if [[ "$IDENTITY" == "-" ]]; then
  warn "macOS: no MACOS_SIGN_IDENTITY, so the app is ad-hoc signed and not notarized"
elif [[ -n "${APPLE_ID:-}" && -n "${APPLE_PASSWORD:-}" && -n "${APPLE_TEAM_ID:-}" ]]; then
  NOTARIZE=1
else
  warn "macOS: APPLE_ID, APPLE_PASSWORD or APPLE_TEAM_ID is missing: signed but not notarized"
fi

APP_SRC="$PYINSTALLER_DIST/$APP_NAME.app"
WORK="$ROOT/build/macos-package"
APP="$WORK/$APP_NAME.app"
DMG="$DIST/$APP_NAME-$VERSION-macos-$ARCH.dmg"
ENTITLEMENTS="$HERE/entitlements.plist"
echo "==> OpenAusBAS $VERSION for macOS $ARCH, identity: $IDENTITY, notarize: $NOTARIZE"
require_pyinstaller_output "$APP_SRC"

# ---- signing helpers -----------------------------------------------------------------------------
sign() {
  # Hardened runtime and a secure timestamp for a real identity; ad-hoc signing takes neither.
  local kc=() ts=(--timestamp)
  [[ "$IDENTITY" == "-" ]] && ts=(--timestamp=none)
  [[ -n "${MACOS_KEYCHAIN:-}" ]] && kc=(--keychain "$MACOS_KEYCHAIN")
  if [[ "$IDENTITY" == "-" ]]; then
    codesign --force --sign - "$@"
  else
    codesign --force --sign "$IDENTITY" ${kc[@]+"${kc[@]}"} "${ts[@]}" --options runtime "$@"
  fi
}

notarize() {
  local file="$1" out id status
  echo "==> notarizing $(basename "$file") (Apple usually takes a few minutes)"
  out="$(xcrun notarytool submit "$file" --apple-id "$APPLE_ID" --password "$APPLE_PASSWORD" \
    --team-id "$APPLE_TEAM_ID" --wait --output-format json)" || true
  echo "$out"
  id="$(printf '%s' "$out" | python3 -c 'import json,sys; print(json.load(sys.stdin).get("id",""))' 2>/dev/null || true)"
  status="$(printf '%s' "$out" | python3 -c 'import json,sys; print(json.load(sys.stdin).get("status",""))' 2>/dev/null || true)"
  if [[ "$status" != "Accepted" ]]; then
    if [[ -n "$id" ]]; then
      xcrun notarytool log "$id" --apple-id "$APPLE_ID" --password "$APPLE_PASSWORD" --team-id "$APPLE_TEAM_ID" || true
    fi
    echo "error: notarization of $(basename "$file") failed (status: ${status:-unknown})" >&2
    exit 1
  fi
}

# stapler fetches the ticket from Apple's servers and a dropped connection fails it although the
# notarization worked. Both actions are idempotent, so retry with a pause.
stapler_retry() {
  local action="$1" target="$2" try
  for try in 1 2 3 4; do
    xcrun stapler "$action" "$target" && return 0
    [[ "$try" == 4 ]] && break
    echo "stapler $action failed (try $try of 4); retrying in $((try * 20)) s" >&2
    sleep $((try * 20))
  done
  echo "error: stapler $action $(basename "$target") failed 4 times" >&2
  exit 1
}

# ---- assemble the app ----------------------------------------------------------------------------
rm -rf "$WORK"
mkdir -p "$WORK"
ditto "$APP_SRC" "$APP"
PLIST="$APP/Contents/Info.plist"
set_plist() {
  /usr/libexec/PlistBuddy -c "Set :$1 $2" "$PLIST" 2>/dev/null ||
    /usr/libexec/PlistBuddy -c "Add :$1 string $2" "$PLIST"
}
set_plist CFBundleShortVersionString "$VERSION"
set_plist CFBundleVersion "$VERSION"
set_plist CFBundleDisplayName "$APP_NAME"
set_plist NSHumanReadableCopyright "Copyright 2026 ThatPikaga. MIT License."
plutil -lint "$PLIST" >/dev/null

BIN="$APP/Contents/MacOS/$APP_NAME"
LIPO_INFO="$(lipo -info "$BIN" 2>/dev/null || true)"
case " $LIPO_INFO " in
  *" $LIPO_NAME "*) ;;
  *) echo "error: $BIN is not a $LIPO_NAME binary: $LIPO_INFO" >&2; exit 1 ;;
esac
# Extended attributes (quarantine, FinderInfo) break `codesign --verify --strict`; drop them first.
xattr -cr "$APP"

# ---- sign ----------------------------------------------------------------------------------------
echo "==> signing $APP_NAME.app"
if [[ "$IDENTITY" != "-" ]]; then
  # Inside-out: every nested Mach-O (libraries, Python and Qt frameworks), then the executable,
  # then the bundle. Nothing is signed with --deep, which would hide per-file mistakes.
  find "$APP/Contents" -type f -print0 | while IFS= read -r -d '' f; do
    if [[ "$f" != "$BIN" && "$(file -b "$f")" == *Mach-O* ]]; then
      sign "$f"
    fi
  done
  sign --entitlements "$ENTITLEMENTS" "$BIN"
  sign --entitlements "$ENTITLEMENTS" "$APP"
else
  sign "$APP"
fi
codesign --verify --strict --verbose=2 "$APP"

if [[ "$NOTARIZE" == 1 ]]; then
  ditto -c -k --keepParent "$APP" "$WORK/notarize.zip"
  notarize "$WORK/notarize.zip"
  stapler_retry staple "$APP"
  stapler_retry validate "$APP"
fi

# ---- DMG -----------------------------------------------------------------------------------------
echo "==> building $(basename "$DMG")"
STAGE="$WORK/dmg"
mkdir -p "$STAGE"
ditto "$APP" "$STAGE/$APP_NAME.app"
ln -s /Applications "$STAGE/Applications"
rm -f "$DMG"
# hdiutil attaches a device while it copies, which fails now and then on CI runners: retry.
hdiutil_retry() {
  local attempt
  for attempt in 1 2 3 4 5; do
    if hdiutil create -volname "$APP_NAME" -srcfolder "$STAGE" -fs HFS+ -format UDZO \
      -imagekey zlib-level=9 -ov "$DMG"; then
      return 0
    fi
    [[ "$attempt" == 5 ]] && { echo "hdiutil create failed 5 times" >&2; return 1; }
    warn "hdiutil create failed (attempt $attempt of 5); retrying in $((attempt * 10))s"
    sleep $((attempt * 10))
  done
}
hdiutil_retry
if [[ "$IDENTITY" != "-" ]]; then
  sign "$DMG"
fi
if [[ "$NOTARIZE" == 1 ]]; then
  notarize "$DMG"
  stapler_retry staple "$DMG"
  stapler_retry validate "$DMG"
fi
hdiutil verify "$DMG" >/dev/null

if [[ ! -s "$DMG" ]]; then
  echo "error: expected $DMG was not written" >&2
  exit 1
fi
echo "wrote $DMG"
for f in "$DIST/$APP_NAME-$VERSION-macos-$ARCH".*; do ls -lh "$f"; done
