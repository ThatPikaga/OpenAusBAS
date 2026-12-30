#!/bin/sh
# Package OpenAusBAS for FreeBSD (run inside the FreeBSD VM, as root, by release.yml):
#
#   $OUT/OpenAusBAS-<version>-freebsd-<arch>.pkg     native package: pkg add <file>
#   $OUT/OpenAusBAS-<version>-freebsd-<arch>.tar.gz  /usr/local-style tree: bin/ and share/
#
# FreeBSD has no PyInstaller bootloader in its ports, so the package ships the Python source
# (open_ausbas/, rules.json, assets) under /usr/local/share/openausbas and a launcher script,
# and depends on the FreeBSD ports for Python 3.12, PySide6 (Qt 6), google-auth-oauthlib and
# certifi. Those ports exist for both amd64 and aarch64, so the same package recipe serves both.
#
# Usage: packaging/freebsd/package.sh [--skip-smoke]
#   OPENAUSBAS_VERSION   version to package (default: packaging/version.py, which reads pyproject.toml)
#   OUT                  output directory (default: dist/release)
#
# Needs: pkg, python3.12 and the packages py312-pyside6, py312-google-auth-oauthlib, py312-certifi
# (installed by the release workflow's prepare step). The script refuses to run without them.
set -eu

ROOT=$(cd "$(dirname "$0")/../.." && pwd)
PKG=OpenAusBAS
SHORT=openausbas
PY=/usr/local/bin/python3.12
SMOKE=1
[ "${1:-}" = "--skip-smoke" ] && SMOKE=0

die() { echo "error: $*" >&2; exit 1; }

# ---- version and architecture --------------------------------------------------------------------
if [ -n "${OPENAUSBAS_VERSION:-}" ]; then
  VERSION=$(printf '%s' "$OPENAUSBAS_VERSION" | sed 's/^v//')
else
  VERSION=$("$PY" "$ROOT/packaging/version.py" 2>/dev/null) || VERSION=$(python3 "$ROOT/packaging/version.py")
fi
[ -n "$VERSION" ] || die "could not read the version"
# pkg names use dots and underscores; a hyphen would be read as a revision separator.
PKG_VERSION=$(printf '%s' "$VERSION" | tr '-' '.')

case "$(uname -m)" in
  amd64 | x86_64) ARCH=x86_64 ;;
  arm64 | aarch64) ARCH=aarch64 ;;
  *) die "unsupported architecture $(uname -m)" ;;
esac
OUT=${OUT:-$ROOT/dist/release}
BASENAME="$PKG-$VERSION-freebsd-$ARCH"
WORK="$ROOT/build/freebsd-package"
STAGE_ROOT="$WORK/root"        # pkg create -r: paths below it are installed relative to /
STAGE="$STAGE_ROOT/usr/local"  # the /usr/local prefix

[ "$(uname -s)" = FreeBSD ] || die "build on FreeBSD (this is $(uname -s))"
command -v pkg >/dev/null || die "pkg not found"
[ -x "$PY" ] || die "$PY not found (pkg install python312 py312-pyside6 py312-google-auth-oauthlib py312-certifi)"
echo "==> OpenAusBAS $VERSION for FreeBSD $ARCH"

# ---- stage ---------------------------------------------------------------------------------------
rm -rf "$WORK"
mkdir -p "$STAGE/bin" "$STAGE/share/$SHORT" "$STAGE/share/applications" "$STAGE/share/metainfo" \
  "$STAGE/share/doc/$SHORT" "$OUT"

# The Python source, without bytecode caches, plus the data it reads at run time.
cp -R "$ROOT/open_ausbas" "$STAGE/share/$SHORT/"
find "$STAGE/share/$SHORT/open_ausbas" -name __pycache__ -type d -prune -exec rm -rf {} +
cp "$ROOT/rules.json" "$STAGE/share/$SHORT/"
# Marks a source install: the app then keeps its data in ~/Documents/OpenAusBAS, not beside the code.
: >"$STAGE/share/$SHORT/.openausbas-source-install"

cat >"$STAGE/bin/$PKG" <<EOF
#!/bin/sh
# OpenAusBAS launcher (FreeBSD package openausbas). Runs the source under share/openausbas with
# the ports Python 3.12, which provides PySide6, google-auth-oauthlib and certifi.
PYTHONPATH=/usr/local/share/$SHORT\${PYTHONPATH:+:\$PYTHONPATH}
export PYTHONPATH
exec $PY -m open_ausbas.gui_qt "\$@"
EOF
chmod 755 "$STAGE/bin/$PKG"

# Desktop entry, AppStream metadata and icons are the same freedesktop files the Linux packages use.
LINUX="$ROOT/packaging/linux"
cp "$LINUX/org.openausbas.OpenAusBAS.desktop" "$STAGE/share/applications/"
sed -e "s/@VERSION@/$VERSION/g" -e "s/@DATE@/${OPENAUSBAS_BUILD_DATE:-$(date -u +%Y-%m-%d)}/g" \
  "$LINUX/org.openausbas.OpenAusBAS.metainfo.xml.in" >"$STAGE/share/metainfo/org.openausbas.OpenAusBAS.metainfo.xml"
for size in 64 128 256 512 1024; do
  mkdir -p "$STAGE/share/icons/hicolor/${size}x${size}/apps"
  cp "$ROOT/open_ausbas/assets/icon_$size.png" "$STAGE/share/icons/hicolor/${size}x${size}/apps/org.openausbas.OpenAusBAS.png"
done
cp "$ROOT/LICENSE" "$ROOT/README.md" "$STAGE/share/doc/$SHORT/"

# Smoke test: the source must import under the ports Python with its Qt bindings (no display needed).
if [ "$SMOKE" = 1 ]; then
  QT_QPA_PLATFORM=offscreen PYTHONPATH="$STAGE/share/$SHORT" "$PY" -c \
    'import open_ausbas, PySide6.QtWidgets, google_auth_oauthlib; print("smoke ok: open_ausbas", open_ausbas.__version__)' ||
    die "the staged source does not import under $PY"
fi

# ---- package metadata ----------------------------------------------------------------------------
# Dependencies are the installed ports, so the recorded versions match what this package was built and tested with.
META="$WORK/meta"
mkdir -p "$META"
dep_line() {
  name="$1"
  # Word splitting of the three fields is intended.
  # shellcheck disable=SC2046
  set -- $(pkg query '%n %o %v' "$name" 2>/dev/null) || true
  [ -n "${2:-}" ] || die "$name is not installed; the package would have no origin"
  printf '  %s: { origin: "%s", version: "%s" },\n' "$1" "$2" "$3"
}
{
  cat <<EOF
name: "$SHORT"
version: "$PKG_VERSION"
origin: "misc/$SHORT"
comment: "Australian BAS calculator and .qbs editor"
desc: "OpenAusBAS works out your Business Activity Statement, GST, PAYG withholding and wages from the records in a .qbs workbook, using the ATO's published rates. Everything stays on this computer."
www: "https://github.com/ThatPikaga/OpenAusBAS"
maintainer: "ThatPikaga <https://github.com/ThatPikaga/OpenAusBAS>"
prefix: "/usr/local"
licenselogic: "single"
licenses: ["MIT"]
deps: {
EOF
  dep_line py312-pyside6
  dep_line py312-google-auth-oauthlib
  dep_line py312-certifi
  echo "}"
} >"$META/+MANIFEST"
printf 'OpenAusBAS is an Australian BAS calculator and .qbs editor.\n' >"$META/+DESC"

# ---- .pkg and .tar.gz ----------------------------------------------------------------------------
pkg create -q -M "$META" -r "$STAGE_ROOT" -o "$WORK/pkg"
set -- "$WORK/pkg/$SHORT"-*.pkg
[ -f "$1" ] || die "pkg create wrote no $SHORT-*.pkg"
cp "$1" "$OUT/$BASENAME.pkg"
echo "wrote $OUT/$BASENAME.pkg"

mkdir -p "$WORK/tar/$BASENAME"
cp -R "$STAGE/bin" "$STAGE/share" "$WORK/tar/$BASENAME/"
tar -C "$WORK/tar" --uid 0 --gid 0 -czf "$OUT/$BASENAME.tar.gz" "$BASENAME"
echo "wrote $OUT/$BASENAME.tar.gz"

# ---- check the outputs ---------------------------------------------------------------------------
for f in "$OUT/$BASENAME.pkg" "$OUT/$BASENAME.tar.gz"; do
  [ -s "$f" ] || die "expected $f was not written"
done
pkg info -F "$OUT/$BASENAME.pkg" | sed -n '1,4p'
tar -tzf "$OUT/$BASENAME.tar.gz" | grep -q "^$BASENAME/bin/$PKG\$" || die "tarball has no $BASENAME/bin/$PKG"
echo "==> done"
for f in "$OUT/$BASENAME".*; do ls -lh "$f"; done
