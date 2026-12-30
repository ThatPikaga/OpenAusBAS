#!/usr/bin/env bash
# Package OpenAusBAS for Linux from the PyInstaller executable (dist/pyinstaller/OpenAusBAS):
#
#   $DIST/OpenAusBAS-<version>-linux-<arch>.tar.gz        FHS tree: bin/, share/ (extract under /usr/local or ~/.local)
#   $DIST/OpenAusBAS-<version>-linux-<arch>.deb           Debian, Ubuntu, Mint, Pop!_OS (nfpm)
#   $DIST/OpenAusBAS-<version>-linux-<arch>.rpm           Fedora, openSUSE, RHEL (nfpm)
#   $DIST/OpenAusBAS-<version>-linux-<arch>.AppImage      any distro with a compatible glibc (appimagetool)
#
# The Flatpak bundle is packaging/linux/flatpak.sh, which repackages the tarball.
#
# Usage: packaging/linux/package.sh [--formats tar,deb,rpm,appimage] [--arch x86_64|aarch64]
#
# Needs: bash, python3, curl (downloads pinned tools into build/tools when they are not on PATH),
# nfpm for deb/rpm, and for the AppImage nothing beyond curl and a POSIX shell. CI builds on
# Ubuntu 22.04 (x86_64) and Ubuntu 24.04 arm (aarch64), so the executable runs on glibc >= 2.35.
set -euo pipefail
# shellcheck source=../env.sh
. "$(dirname "${BASH_SOURCE[0]}")/../env.sh"
HERE="$ROOT/packaging/linux"
PKG=OpenAusBAS
FORMATS="tar,deb,rpm,appimage"
ARCH=""

# Pinned third-party tools. Each download is checked against the digest written here.
NFPM_VERSION=2.49.2
NFPM_SHA256_x86_64=494554fc9105c0bcea5c5e8e6cb9b4ac155ff5b22f27501c9e9e8d8803ca1c15
NFPM_SHA256_aarch64=c8fbda66464c76d0dff238ac6edbca5d818c14b333a10611f7dd9a492b7cefde
APPIMAGETOOL_VERSION=1.9.1
APPIMAGETOOL_SHA256_x86_64=ed4ce84f0d9caff66f50bcca6ff6f35aae54ce8135408b3fa33abfc3cb384eb0
APPIMAGETOOL_SHA256_aarch64=f0837e7448a0c1e4e650a93bb3e85802546e60654ef287576f46c71c126a9158
APPIMAGE_RUNTIME_VERSION=20251108
APPIMAGE_RUNTIME_SHA256_x86_64=2fca8b443c92510f1483a883f60061ad09b46b978b2631c807cd873a47ec260d
APPIMAGE_RUNTIME_SHA256_aarch64=00cbdfcf917cc6c0ff6d3347d59e0ca1f7f45a6df1a428a0d6d8a78664d87444
# Oldest glibc the binary is built against (Ubuntu 22.04). Written into the deb and rpm depends.
GLIBC_FLOOR=2.35

usage() {
  sed -n '2,15p' "$0" | sed 's/^# \{0,1\}//'
  exit "${1:-0}"
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --formats) FORMATS="$2"; shift 2 ;;
    --arch) ARCH="$2"; shift 2 ;;
    -h | --help) usage 0 ;;
    *) echo "unknown argument: $1" >&2; usage 2 ;;
  esac
done
FORMATS="$(printf %s "$FORMATS" | tr ',' ' ')"
for fmt in $FORMATS; do
  case "$fmt" in
    tar | deb | rpm | appimage) ;;
    *) echo "unknown format: $fmt (expected tar, deb, rpm or appimage)" >&2; exit 2 ;;
  esac
done
has() { case " $FORMATS " in *" $1 "*) return 0 ;; *) return 1 ;; esac; }

# ---- architecture --------------------------------------------------------------------------------
case "$(uname -m)" in
  x86_64 | amd64) HOST_ARCH=x86_64 ;;
  aarch64 | arm64) HOST_ARCH=aarch64 ;;
  *) echo "unsupported architecture $(uname -m)" >&2; exit 2 ;;
esac
ARCH="${ARCH:-$HOST_ARCH}"
case "$ARCH" in
  x86_64) DEB_ARCH=amd64 ;;
  aarch64) DEB_ARCH=arm64 ;;
  *) echo "unsupported --arch $ARCH" >&2; exit 2 ;;
esac
if [[ "$ARCH" != "$HOST_ARCH" ]]; then
  echo "error: --arch $ARCH must be built on a $ARCH host (PyInstaller bundled $HOST_ARCH code)" >&2
  exit 2
fi

BASENAME="$PKG-$VERSION-linux-$ARCH"
BIN_IN="$PYINSTALLER_DIST/$PKG"
TOOLS="$ROOT/build/tools"
WORK="$ROOT/build/linux-package"
STAGE="$WORK/root"
echo "==> OpenAusBAS $VERSION for Linux $ARCH ($FORMATS)"
require_pyinstaller_output "$BIN_IN"
rm -rf "$WORK"
mkdir -p "$WORK" "$TOOLS"

# Download $1 to $2 and check its SHA-256 against $3; reuse a cached copy that still matches.
fetch_pinned() {
  local url="$1" dest="$2" digest="$3"
  if [[ -f "$dest" ]] && [[ "$(sha256 "$dest")" == "$digest" ]]; then return 0; fi
  echo "downloading $url"
  curl --proto '=https' --tlsv1.2 -fsSL --retry 3 -o "$dest.part" "$url"
  if [[ "$(sha256 "$dest.part")" != "$digest" ]]; then
    rm -f "$dest.part"
    echo "error: checksum mismatch for $url" >&2
    exit 1
  fi
  chmod 755 "$dest.part" 2>/dev/null || true
  mv -f "$dest.part" "$dest"
}

# ---- stage one FHS tree (shared by every format) -------------------------------------------------
install -Dm755 "$BIN_IN" "$STAGE/bin/$PKG"
install -Dm644 "$HERE/$APP_ID.desktop" "$STAGE/share/applications/$APP_ID.desktop"
mkdir -p "$STAGE/share/metainfo"
sed -e "s/@VERSION@/$VERSION/g" -e "s/@DATE@/${OPENAUSBAS_BUILD_DATE:-$(date -u +%Y-%m-%d)}/g" \
  "$HERE/$APP_ID.metainfo.xml.in" >"$STAGE/share/metainfo/$APP_ID.metainfo.xml"
for size in 64 128 256 512 1024; do
  install -Dm644 "$ROOT/open_ausbas/assets/icon_$size.png" \
    "$STAGE/share/icons/hicolor/${size}x${size}/apps/$APP_ID.png"
done
copy_docs "$STAGE/share/doc/openausbas"

if command -v desktop-file-validate >/dev/null 2>&1; then
  desktop-file-validate "$STAGE/share/applications/$APP_ID.desktop"
else
  warn "desktop-file-validate not found; skipping the .desktop check"
fi
if command -v appstreamcli >/dev/null 2>&1; then
  appstreamcli validate --no-net --explain "$STAGE/share/metainfo/$APP_ID.metainfo.xml" ||
    warn "appstreamcli reported problems with the metainfo file"
else
  warn "appstreamcli not found; skipping the AppStream check"
fi

# ---- .tar.gz ------------------------------------------------------------------------------------
if has tar; then
  mkdir -p "$WORK/tar"
  cp -R "$STAGE" "$WORK/tar/$BASENAME"
  tar -C "$WORK/tar" --owner=0 --group=0 -czf "$DIST/$BASENAME.tar.gz" "$BASENAME"
  echo "wrote $DIST/$BASENAME.tar.gz"
fi

# ---- .deb / .rpm --------------------------------------------------------------------------------
if has deb || has rpm; then
  NFPM="$(command -v nfpm || true)"
  if [[ -z "$NFPM" ]]; then
    # nfpm names its release files x86_64 and arm64 (not aarch64).
    case "$ARCH" in
      x86_64) nfpm_name=x86_64; nfpm_digest="$NFPM_SHA256_x86_64" ;;
      aarch64) nfpm_name=arm64; nfpm_digest="$NFPM_SHA256_aarch64" ;;
    esac
    fetch_pinned "https://github.com/goreleaser/nfpm/releases/download/v$NFPM_VERSION/nfpm_${NFPM_VERSION}_Linux_${nfpm_name}.tar.gz" \
      "$TOOLS/nfpm_${NFPM_VERSION}_${ARCH}.tar.gz" "$nfpm_digest"
    tar -xzf "$TOOLS/nfpm_${NFPM_VERSION}_${ARCH}.tar.gz" -C "$TOOLS" nfpm
    NFPM="$TOOLS/nfpm"
  fi
  sed -e "s|@NFPM_ARCH@|$DEB_ARCH|g" -e "s|@VERSION@|$VERSION|g" -e "s|@GLIBC_FLOOR@|$GLIBC_FLOOR|g" \
    -e "s|@STAGE@|$STAGE|g" -e "s|@POSTINSTALL@|$HERE/postinstall.sh|g" \
    "$HERE/nfpm.yaml" >"$WORK/nfpm.yaml"
  for fmt in deb rpm; do
    if has "$fmt"; then
      (cd "$WORK" && "$NFPM" package -f "$WORK/nfpm.yaml" -p "$fmt" -t "$DIST/$BASENAME.$fmt")
      echo "wrote $DIST/$BASENAME.$fmt"
    fi
  done
fi

# ---- AppImage -----------------------------------------------------------------------------------
if has appimage; then
  case "$ARCH" in
    x86_64) tool_digest="$APPIMAGETOOL_SHA256_x86_64"; runtime_digest="$APPIMAGE_RUNTIME_SHA256_x86_64" ;;
    aarch64) tool_digest="$APPIMAGETOOL_SHA256_aarch64"; runtime_digest="$APPIMAGE_RUNTIME_SHA256_aarch64" ;;
  esac
  # appimagetool and the runtime are pinned: an unpinned runtime would change the output silently.
  TOOL="${APPIMAGETOOL:-$(command -v appimagetool || true)}"
  if [[ -z "$TOOL" ]]; then
    TOOL="$TOOLS/appimagetool-$APPIMAGETOOL_VERSION-$ARCH.AppImage"
    fetch_pinned "https://github.com/AppImage/appimagetool/releases/download/$APPIMAGETOOL_VERSION/appimagetool-$ARCH.AppImage" \
      "$TOOL" "$tool_digest"
  fi
  RUNTIME="$TOOLS/appimage-runtime-$APPIMAGE_RUNTIME_VERSION-$ARCH"
  fetch_pinned "https://github.com/AppImage/type2-runtime/releases/download/$APPIMAGE_RUNTIME_VERSION/runtime-$ARCH" \
    "$RUNTIME" "$runtime_digest"

  APPDIR="$WORK/$APP_ID.AppDir"
  mkdir -p "$APPDIR/usr"
  cp -R "$STAGE/bin" "$STAGE/share" "$APPDIR/usr/"
  install -Dm755 "$HERE/AppRun" "$APPDIR/AppRun"
  cp "$HERE/$APP_ID.desktop" "$APPDIR/$APP_ID.desktop"
  cp "$ROOT/open_ausbas/assets/icon_256.png" "$APPDIR/$APP_ID.png"
  ln -s "$APP_ID.png" "$APPDIR/.DirIcon"

  OUT="$DIST/$BASENAME.AppImage"
  rm -f "$OUT"
  # --appimage-extract-and-run: works without FUSE (containers and CI runners).
  ARCH="$ARCH" APPIMAGE_EXTRACT_AND_RUN=1 "$TOOL" --no-appstream --runtime-file "$RUNTIME" "$APPDIR" "$OUT"
  chmod 755 "$OUT"
  echo "wrote $OUT"
fi

# ---- every requested format must exist and be non-empty: a format that silently produced
# nothing would otherwise go unnoticed until the release is missing a file.
for fmt in $FORMATS; do
  case "$fmt" in
    tar) out="$DIST/$BASENAME.tar.gz" ;;
    deb | rpm) out="$DIST/$BASENAME.$fmt" ;;
    appimage) out="$DIST/$BASENAME.AppImage" ;;
  esac
  if [[ ! -s "$out" ]]; then
    echo "error: expected $out was not written" >&2
    exit 1
  fi
done
echo "==> done"
for f in "$DIST/$BASENAME".*; do ls -lh "$f"; done
