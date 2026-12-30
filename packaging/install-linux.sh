#!/bin/sh
# OpenAusBAS one-line source installer for Linux (Omarchy/Arch, Debian/Ubuntu,
# Fedora and other desktops).
#
#   curl -fsSL https://raw.githubusercontent.com/ThatPikaga/OpenAusBAS/master/packaging/install-linux.sh | sh
#
# What it does (no root/sudo needed):
#   1. downloads the latest OpenAusBAS source from GitHub (or uses OPENBAS_SOURCE)
#   2. installs it to ~/.local/opt/openausbas (or $XDG_DATA_HOME/openausbas)
#   3. creates/updates a Python virtual environment and installs requirements.txt
#   4. writes ~/.local/bin/OpenAusBAS and a desktop-menu entry
#
# Safe to re-run to update or reinstall. Your data, backups and exports live in
# ~/Documents/OpenAusBAS (or the folder you chose on first run), not in the app.
#
# Optional environment overrides:
#   OPENBAS_VERSION=v0.10.0     install a specific tag (default: master source)
#   OPENBAS_SOURCE=/path/file   install from a local source .tar.gz/.tgz/.zip or folder
#   OPENBAS_INSTALL_DIR=/path   choose the source + virtualenv folder
#   OPENBAS_BIN_DIR=/path       choose where the OpenAusBAS launcher is written
#   OPENBAS_PYTHON=python3      choose the system Python used to make the venv
set -eu

REPO="ThatPikaga/OpenAusBAS"
BRANCH="master"

say() { printf '%s\n' "$*"; }
die() { printf 'OpenAusBAS installer: %s\n' "$*" >&2; exit 1; }

[ -n "${HOME:-}" ] || die "HOME is not set."

if [ -n "${OPENBAS_INSTALL_DIR:-}" ]; then
    APP_DIR=$OPENBAS_INSTALL_DIR
elif [ -n "${XDG_DATA_HOME:-}" ]; then
    APP_DIR="$XDG_DATA_HOME/openausbas"
else
    APP_DIR="$HOME/.local/opt/openausbas"
fi
DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
BIN_DIR="${OPENBAS_BIN_DIR:-$HOME/.local/bin}"
APPS_DIR="$DATA_HOME/applications"
PYTHON="${OPENBAS_PYTHON:-python3}"

if ! command -v "$PYTHON" >/dev/null 2>&1; then
    cat >&2 <<'EOF'
OpenAusBAS needs Python 3.9 or newer (with the venv module).
Install python3 first, then run this installer again:
  Omarchy / Arch:  sudo pacman -S python
  Debian / Ubuntu: sudo apt install python3 python3-venv
  Fedora:          sudo dnf install python3
EOF
    exit 1
fi

if ! "$PYTHON" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 9) else 1)' >/dev/null 2>&1; then
    VERSION_STR=$("$PYTHON" -c 'import sys; print(".".join(map(str, sys.version_info[:3])))' 2>/dev/null || echo unknown)
    die "Python 3.9 or newer is required (found $VERSION_STR from $PYTHON)."
fi

if ! "$PYTHON" -c 'import venv, ensurepip' >/dev/null 2>&1; then
    cat >&2 <<'EOF'
OpenAusBAS needs Python's venv module. Install it, then run this installer again:
  Debian / Ubuntu: sudo apt install python3-venv
  Fedora:          sudo dnf install python3
  Omarchy / Arch:  the python package includes venv
EOF
    exit 1
fi

work=$(mktemp -d 2>/dev/null || mktemp -d -t openausbas)
cleanup() { rm -rf "$work"; }
trap cleanup 0 1 2 15

prepare_source() {
    mkdir -p "$work/extract"
    if [ -n "${OPENBAS_SOURCE:-}" ]; then
        if [ -d "$OPENBAS_SOURCE" ]; then
            say "Using local source folder $OPENBAS_SOURCE ..."
            mkdir -p "$work/extract/project"
            (cd "$OPENBAS_SOURCE" && tar -cf - --exclude=.git --exclude=.venv --exclude=__pycache__ .) \
                | tar -xf - -C "$work/extract/project"
            SRC_ROOT="$work/extract/project"
            return
        fi
        [ -f "$OPENBAS_SOURCE" ] || die "OPENBAS_SOURCE does not exist: $OPENBAS_SOURCE"
        say "Using local source archive $OPENBAS_SOURCE ..."
        ARCHIVE=$OPENBAS_SOURCE
    else
        VERSION="${OPENBAS_VERSION:-}"
        if [ -n "$VERSION" ] && [ "$VERSION" != "latest" ]; then
            case "$VERSION" in
                v*|V*) TAG=$VERSION ;;
                *) TAG="v$VERSION" ;;
            esac
            URL="https://github.com/$REPO/archive/refs/tags/$TAG.tar.gz"
        else
            URL="https://github.com/$REPO/archive/refs/heads/$BRANCH.tar.gz"
        fi
        ARCHIVE="$work/source.tar.gz"
        say "Downloading OpenAusBAS source from $URL ..."
        if command -v curl >/dev/null 2>&1; then
            curl -fsSL --retry 3 -o "$ARCHIVE" "$URL"
        elif command -v wget >/dev/null 2>&1; then
            wget -qO "$ARCHIVE" "$URL"
        else
            die "curl or wget is required to download the OpenAusBAS source."
        fi
    fi

    case "$ARCHIVE" in
        *.zip)
            "$PYTHON" - "$ARCHIVE" "$work/extract" <<'PY'
import sys
import zipfile

with zipfile.ZipFile(sys.argv[1]) as archive:
    archive.extractall(sys.argv[2])
PY
            ;;
        *.tar.gz|*.tgz)
            tar -xzf "$ARCHIVE" -C "$work/extract"
            ;;
        *)
            die "Unsupported source archive (expected .tar.gz, .tgz or .zip): $ARCHIVE"
            ;;
    esac

    if [ -f "$work/extract/pyproject.toml" ] && [ -d "$work/extract/open_ausbas" ]; then
        SRC_ROOT="$work/extract"
    else
        SRC_ROOT=""
        for candidate in "$work/extract"/*; do
            if [ -d "$candidate" ] && [ -f "$candidate/pyproject.toml" ] \
                    && [ -d "$candidate/open_ausbas" ]; then
                SRC_ROOT=$candidate
                break
            fi
        done
    fi
    [ -n "${SRC_ROOT:-}" ] || die "Could not find pyproject.toml and open_ausbas/ in the OpenAusBAS source."
}

prepare_source

say "Installing OpenAusBAS source into $APP_DIR ..."
mkdir -p "$APP_DIR" "$BIN_DIR" "$APPS_DIR"
APP_SRC="$APP_DIR/app"
STAGE="$APP_DIR/.app.new"
OLD="$APP_DIR/.app.old"
rm -rf "$STAGE" "$OLD"
mkdir -p "$STAGE"
cp -R "$SRC_ROOT/." "$STAGE/"
rm -rf "$STAGE/.git" "$STAGE/.venv" "$STAGE/__pycache__" "$STAGE/open_ausbas/__pycache__"
# Marker so the app keeps data in ~/Documents/OpenAusBAS for source installs.
: > "$STAGE/.openausbas-source-install"

if [ -e "$APP_SRC" ]; then
    mv "$APP_SRC" "$OLD"
fi
if ! mv "$STAGE" "$APP_SRC"; then
    if [ -e "$OLD" ]; then
        mv "$OLD" "$APP_SRC" 2>/dev/null || true
    fi
    die "Could not replace $APP_SRC."
fi
rm -rf "$OLD"

VENV="$APP_DIR/venv"
if [ ! -x "$VENV/bin/python" ] || ! "$VENV/bin/python" -c 'import sys' >/dev/null 2>&1; then
    say "Creating Python virtual environment in $VENV ..."
    rm -rf "$VENV"
    if ! "$PYTHON" -m venv "$VENV"; then
        die "Could not create a virtual environment. On Debian/Ubuntu install python3-venv and try again."
    fi
fi

say "Installing dependencies (PySide6, google-auth-oauthlib, certifi) ..."
if ! "$VENV/bin/python" -m pip install --disable-pip-version-check --quiet --upgrade pip; then
    say "Note: could not upgrade pip; continuing with the existing pip."
fi
if ! "$VENV/bin/python" -m pip install --disable-pip-version-check --quiet -r "$APP_SRC/requirements.txt"; then
    die "Installing the OpenAusBAS dependencies failed. Check your internet connection and try again."
fi

ICON_SRC="$APP_SRC/open_ausbas/assets/icon_512.png"
ICON="$APP_DIR/OpenAusBAS.png"
if [ -f "$ICON_SRC" ]; then
    cp -f "$ICON_SRC" "$ICON"
fi

LAUNCHER="$BIN_DIR/OpenAusBAS"
LAUNCHER_TMP="$BIN_DIR/.OpenAusBAS.new"
cat > "$LAUNCHER_TMP" <<EOF
#!/bin/sh
APP_DIR="$APP_DIR"
cd "\$APP_DIR/app" || exit 1
export PYTHONPATH="\$APP_DIR/app\${PYTHONPATH:+:\$PYTHONPATH}"
exec "\$APP_DIR/venv/bin/python" -m open_ausbas.gui_qt "\$@"
EOF
chmod 0755 "$LAUNCHER_TMP"
mv -f "$LAUNCHER_TMP" "$LAUNCHER"
ln -sf OpenAusBAS "$BIN_DIR/OpenAusBAS-Desktop"

DESKTOP_TMP="$APPS_DIR/.openausbas.desktop.new"
cat > "$DESKTOP_TMP" <<EOF
[Desktop Entry]
Type=Application
Version=1.0
Name=OpenAusBAS
GenericName=Business Activity Statement
Comment=Australian BAS calculator and .qbs editor
Exec="$LAUNCHER" %f
TryExec=$LAUNCHER
Icon=$ICON
Terminal=false
StartupNotify=true
StartupWMClass=OpenAusBAS
Categories=Office;Finance;
Keywords=bas;gst;ato;qbs;tax;business;activity;statement;
EOF
mv -f "$DESKTOP_TMP" "$APPS_DIR/openausbas.desktop"
rm -f "$APPS_DIR/openausbas-desktop.desktop"

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$APPS_DIR" >/dev/null 2>&1 || true
fi

VERSION=$(sed -n 's/^__version__ = "\(.*\)"/\1/p' "$APP_SRC/open_ausbas/__init__.py" 2>/dev/null | head -n 1 || true)
cat <<EOF

OpenAusBAS${VERSION:+ $VERSION} installed from source.

Source:   $APP_SRC
Venv:     $VENV
Launcher: $LAUNCHER
Desktop:  $APPS_DIR/openausbas.desktop

Open it from the app launcher, or run: OpenAusBAS
(or "$LAUNCHER"). If ~/.local/bin is not on your PATH, run the full path.
Your data, backups and exports are kept in ~/Documents/OpenAusBAS (or the
folder you choose on first run).
EOF
