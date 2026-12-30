#!/usr/bin/env bash
# Repackage the OpenAusBAS Linux tarball as a single-file Flatpak bundle:
#
#   $DIST/OpenAusBAS-<version>-linux-<arch>.flatpak
#
# Usage: packaging/linux/flatpak.sh [--no-test]
#
# Needs flatpak and flatpak-builder (apt install flatpak flatpak-builder). The org.freedesktop
# runtime and SDK (25.08) come from Flathub, per user. Run package.sh --formats tar first, or let
# this script read the tarball from $DIST. Unless --no-test, the bundle is installed per user and
# the launcher and its files are checked inside the sandbox (the GUI itself is not started).
set -euo pipefail
# shellcheck source=../env.sh
. "$(dirname "${BASH_SOURCE[0]}")/../env.sh"
HERE="$ROOT/packaging/linux"
PKG=OpenAusBAS
FLATHUB_REMOTE=https://dl.flathub.org/repo/flathub.flatpakrepo
RUNTIME_VERSION=25.08
TEST=1

while [[ $# -gt 0 ]]; do
  case "$1" in
    --no-test) TEST=0; shift ;;
    -h | --help) sed -n '2,10p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
done

case "$(uname -m)" in
  x86_64 | amd64) ARCH=x86_64 ;;
  aarch64 | arm64) ARCH=aarch64 ;;
  *) echo "unsupported architecture $(uname -m)" >&2; exit 2 ;;
esac
for tool in flatpak flatpak-builder; do
  command -v "$tool" >/dev/null || { echo "error: $tool not found (apt install flatpak flatpak-builder)" >&2; exit 1; }
done

BASENAME="$PKG-$VERSION-linux-$ARCH"
TARBALL="$DIST/$BASENAME.tar.gz"
[[ -f "$TARBALL" ]] || { echo "error: $TARBALL not found (run packaging/linux/package.sh --formats tar)" >&2; exit 1; }

echo "==> OpenAusBAS $VERSION Flatpak bundle for $ARCH"
WORK="$ROOT/build/flatpak"
rm -rf "$WORK"
mkdir -p "$WORK/stage"
tar -xzf "$TARBALL" -C "$WORK/stage" --strip-components=1
[[ -x "$WORK/stage/bin/$PKG" ]] || { echo "error: $TARBALL has no bin/$PKG" >&2; exit 1; }
sed "s|@STAGE@|$WORK/stage|g" "$HERE/flatpak/$APP_ID.yml" >"$WORK/$APP_ID.yml"

flatpak remote-add --user --if-not-exists flathub "$FLATHUB_REMOTE"
flatpak install --user -y --noninteractive flathub \
  "org.freedesktop.Platform//$RUNTIME_VERSION" "org.freedesktop.Sdk//$RUNTIME_VERSION"
# --disable-rofiles-fuse: no FUSE on containers and CI runners.
flatpak-builder --user --force-clean --disable-rofiles-fuse \
  --repo="$WORK/repo" --state-dir="$WORK/state" "$WORK/build" "$WORK/$APP_ID.yml"

OUT="$DIST/$BASENAME.flatpak"
rm -f "$OUT"
flatpak build-bundle --runtime-repo="$FLATHUB_REMOTE" "$WORK/repo" "$OUT" "$APP_ID"
[[ -s "$OUT" ]] || { echo "error: expected $OUT was not written" >&2; exit 1; }
echo "wrote $OUT"

if [[ "$TEST" = 1 ]]; then
  flatpak install --user -y --noninteractive --reinstall "$OUT"
  flatpak info --user "$APP_ID"
  flatpak run --command=sh "$APP_ID" -c \
    'test -x /app/bin/OpenAusBAS && test -f /app/share/applications/org.openausbas.OpenAusBAS.desktop && test -f /app/share/metainfo/org.openausbas.OpenAusBAS.metainfo.xml && echo "sandbox files ok"'
fi
echo "==> done"
ls -lh "$OUT"
