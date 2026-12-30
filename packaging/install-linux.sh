#!/bin/sh
# OpenAusBAS one-line source installer for Linux (Omarchy/Arch, Debian/Ubuntu,
# Fedora and other desktops).
#
#   curl -fsSL https://raw.githubusercontent.com/ThatPikaga/OpenAusBAS/master/packaging/install-linux.sh | sh
#
# What it does (no root/sudo needed):
#   1. finds the best available Python 3 (newest found; native architecture
#      preferred, so a 32-bit or emulated Python is skipped)
#   2. downloads the latest OpenAusBAS source from GitHub (or uses OPENBAS_SOURCE)
#   3. installs it to ~/.local/opt/openausbas (or $XDG_DATA_HOME/openausbas)
#   4. creates/updates a Python virtual environment and installs requirements.txt
#      with pip constraints so every dependency comes from a prebuilt wheel
#      (cryptography 49+ dropped Python 3.9 wheels and older distros should not
#      need Rust + OpenSSL headers to build it)
#   5. writes ~/.local/bin/OpenAusBAS and a desktop-menu entry
#
# Safe to re-run to update or reinstall. Your data, backups and exports live in
# ~/Documents/OpenAusBAS (or the folder you chose on first run), not in the app.
#
# Optional environment overrides:
#   OPENBAS_VERSION=v0.11.0     install a specific tag (default: master source)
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
HOST_ARCH=$(uname -m 2>/dev/null || echo "")

work=$(mktemp -d 2>/dev/null || mktemp -d -t openausbas)
cleanup() { rm -rf "$work"; }
trap cleanup 0 1 2 15

python_usable() {
    [ -x "$1" ] || return 1
    "$1" -c 'import sys, venv, ensurepip; raise SystemExit(0 if sys.version_info >= (3, 9) else 1)' >/dev/null 2>&1
}

python_arch() {
    "$1" -c 'import platform; print(platform.machine())' 2>/dev/null || echo ""
}

normalize_arch() {
    case "$(printf '%s' "$1" | tr '[:upper:]' '[:lower:]')" in
        x86_64|amd64) echo "x86_64" ;;
        arm64|aarch64|armv8l) echo "aarch64" ;;
        *) printf '%s' "$1" | tr '[:upper:]' '[:lower:]' ;;
    esac
}

python_arch_ok() {
    host=$(normalize_arch "$HOST_ARCH")
    p_arch=$(normalize_arch "$(python_arch "$1")")
    [ -n "$host" ] && [ -n "$p_arch" ] || return 0
    [ "$host" = "$p_arch" ]
}

python_version() {
    "$1" -c 'import sys; print("%d.%d.%d" % sys.version_info[:3])' 2>/dev/null || echo "0.0.0"
}

version_key() {
    printf '%s' "$1" | awk -F. '{ printf "%d", ($1 * 10000) + ($2 * 100) + $3 }'
}

list_python_candidates() {
    # Common names on PATH first (system, distro packages, uv, pyenv).
    for name in python3.14 python3.13 python3.12 python3.11 python3.10 python3.9 python3; do
        found=$(command -v "$name" 2>/dev/null || true)
        [ -n "$found" ] && printf '%s\n' "$found"
    done
    # Standard install locations, so a Python that is not on PATH still counts.
    for dir in /usr/local/bin /usr/bin /opt/local/bin "$HOME/.local/bin"; do
        for v in 3.14 3.13 3.12 3.11 3.10 3.9; do
            [ -x "$dir/python$v" ] && printf '%s\n' "$dir/python$v"
        done
        [ -x "$dir/python3" ] && printf '%s\n' "$dir/python3"
    done
    for candidate in "$HOME"/.pyenv/versions/3.*/bin/python3; do
        [ -x "$candidate" ] && printf '%s\n' "$candidate"
    done
    for candidate in "$HOME"/.local/share/uv/python/cpython-3.*/bin/python3; do
        [ -x "$candidate" ] && printf '%s\n' "$candidate"
    done
}

pick_python() {
    # $1 = "native" to require the host architecture, "any" to allow any.
    best=""
    best_key=0
    while IFS= read -r candidate; do
        python_usable "$candidate" || continue
        if [ "$1" = "native" ]; then
            python_arch_ok "$candidate" || continue
        fi
        key=$(version_key "$(python_version "$candidate")")
        if [ "${key:-0}" -gt "$best_key" ]; then
            best=$candidate
            best_key=$key
        fi
    done < "$work/python-candidates"
    [ -n "$best" ] || return 1
    printf '%s\n' "$best"
}

if [ -n "${OPENBAS_PYTHON:-}" ]; then
    PYTHON=$(command -v "$OPENBAS_PYTHON" 2>/dev/null || true)
    [ -n "$PYTHON" ] || die "OPENBAS_PYTHON=$OPENBAS_PYTHON was not found or is not executable."
    if ! python_usable "$PYTHON"; then
        VERSION_STR=$(python_version "$PYTHON")
        die "OPENBAS_PYTHON=$OPENBAS_PYTHON is not usable (found Python $VERSION_STR). OpenAusBAS needs Python 3.9 or newer with the venv module."
    fi
else
    list_python_candidates | awk 'NF && !seen[$0]++' > "$work/python-candidates"
    if ! PYTHON=$(pick_python native); then
        if PYTHON=$(pick_python any); then
            say "Note: only a $(python_arch "$PYTHON") Python was found on this $HOST_ARCH machine; using $PYTHON."
        else
            cat >&2 <<'EOF'
OpenAusBAS needs Python 3.9 or newer (with the venv module), and none was found.
Install python3 first, then run this installer again:
  Omarchy / Arch:  sudo pacman -S python
  Debian / Ubuntu: sudo apt install python3 python3-venv
  Fedora:          sudo dnf install python3
EOF
            exit 1
        fi
    fi
fi

PY_VERSION=$(python_version "$PYTHON")
say "Using Python $PY_VERSION ($PYTHON)."
case "$PY_VERSION" in
    3.9.*|3.10.*)
        say "Note: Python $PY_VERSION is past end of life; a newer Python 3.11+ is recommended but not required."
        ;;
esac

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
NEED_NEW_VENV=0
if [ ! -x "$VENV/bin/python" ] || ! "$VENV/bin/python" -c 'import sys' >/dev/null 2>&1; then
    NEED_NEW_VENV=1
else
    VENV_VERSION=$("$VENV/bin/python" -c 'import sys; print("%d.%d.%d" % sys.version_info[:3])' 2>/dev/null || echo "0.0.0")
    VENV_KEY=$(version_key "$VENV_VERSION")
    PY_KEY=$(version_key "$PY_VERSION")
    if [ "$VENV_KEY" -lt "$PY_KEY" ]; then
        say "Upgrading the virtual environment from Python $VENV_VERSION to $PY_VERSION ..."
        NEED_NEW_VENV=1
    elif [ "$(normalize_arch "$(python_arch "$VENV/bin/python")")" != "$(normalize_arch "$HOST_ARCH")" ]; then
        say "Recreating the virtual environment for $HOST_ARCH ..."
        NEED_NEW_VENV=1
    fi
fi

if [ "$NEED_NEW_VENV" = "1" ]; then
    say "Creating Python virtual environment in $VENV ..."
    rm -rf "$VENV"
    if ! "$PYTHON" -m venv "$VENV"; then
        die "Could not create a virtual environment with $PYTHON. On Debian/Ubuntu install python3-venv and try again."
    fi
fi

# Keep dependencies on prebuilt wheels: cryptography 49+ has no Python 3.9
# wheels (and no Intel-macOS wheels), so pip would try to compile it from
# source and fail without Rust + OpenSSL headers. 48.x ships wheels everywhere.
CONSTRAINTS="$work/pip-constraints.txt"
{
    printf 'cryptography<49\n'
    if [ -n "${PIP_CONSTRAINT:-}" ] && [ -f "${PIP_CONSTRAINT:-}" ]; then
        cat "$PIP_CONSTRAINT"
    fi
} > "$CONSTRAINTS"

say "Installing dependencies (PySide6, google-auth-oauthlib, certifi) ..."
if ! "$VENV/bin/python" -m pip install --disable-pip-version-check --quiet --upgrade pip; then
    say "Note: could not upgrade pip; continuing with the existing pip."
fi
if ! PIP_CONSTRAINT="$CONSTRAINTS" "$VENV/bin/python" -m pip install --disable-pip-version-check --quiet -r "$APP_SRC/requirements.txt"; then
    die "Installing the OpenAusBAS dependencies failed. Check your internet connection (about 500 MB is downloaded on the first run) and try again."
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

case ":$PATH:" in
    *":$BIN_DIR:"*) ;;
    *)
        say ""
        say "Note: $BIN_DIR is not on your PATH yet. Add it to ~/.bashrc or ~/.zshrc:"
        say "  export PATH=\"$BIN_DIR:\$PATH\""
        ;;
esac
