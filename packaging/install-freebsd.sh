#!/bin/sh
# OpenAusBAS one-line installer for FreeBSD (amd64 and arm64). Installs the native package from
# the GitHub release, after checking its SHA-256 against SHA256SUMS.txt.
#
#   fetch -o - https://raw.githubusercontent.com/ThatPikaga/OpenAusBAS/master/packaging/install-freebsd.sh | sh
#   (run it as root: pkg needs it; e.g. su -l root -c 'sh install-freebsd.sh')
#
# Installs the ports the app needs (Python 3.12, PySide6, google-auth-oauthlib, certifi), then the
# package: the launcher is /usr/local/bin/OpenAusBAS and there is a menu entry. Running it again
# updates to the latest release. Your data stays in ~/Documents/OpenAusBAS.
#
# Optional environment:
#   OPENBAS_VERSION=v0.10.0   install a specific tag (default: the latest release)
set -eu

REPO="ThatPikaga/OpenAusBAS"
PKG_NAME=OpenAusBAS
PKG_PORT=openausbas   # the name the package is registered under in pkg
DEPS="python312 py312-pyside6 py312-google-auth-oauthlib py312-certifi"

say() { printf '%s\n' "$*"; }
die() { printf 'OpenAusBAS installer: %s\n' "$*" >&2; exit 1; }

[ "$(uname -s)" = FreeBSD ] || die "this installer is for FreeBSD (use install-linux.sh or install-macos.sh elsewhere)."
[ "$(id -u)" -eq 0 ] || die "run as root, e.g. su -l root -c 'sh install-freebsd.sh' (pkg needs root)."
command -v pkg >/dev/null 2>&1 || die "pkg was not found."

fetch_to() {
    # fetch(1) is in the FreeBSD base system; curl is the fallback.
    if command -v fetch >/dev/null 2>&1; then
        fetch -q -o "$2" "$1"
    elif command -v curl >/dev/null 2>&1; then
        curl -fsSL --retry 3 -o "$2" "$1"
    else
        die "fetch or curl is required."
    fi
}

work=$(mktemp -d /tmp/openausbas-install.XXXXXX)
trap 'rm -rf "$work"' 0 1 2 15

TAG="${OPENBAS_VERSION:-}"
if [ -z "$TAG" ]; then
    fetch_to "https://api.github.com/repos/$REPO/releases/latest" "$work/latest.json"
    TAG=$(sed -n 's/.*"tag_name": *"\([^"]*\)".*/\1/p' "$work/latest.json" | head -n 1)
    [ -n "$TAG" ] || die "could not find the latest release tag."
fi
VERSION=$(printf '%s' "$TAG" | sed 's/^v//')
case "$(uname -m)" in
    amd64 | x86_64) ARCH=x86_64 ;;
    arm64 | aarch64) ARCH=aarch64 ;;
    *) die "unsupported architecture $(uname -m)." ;;
esac
FILE="$PKG_NAME-$VERSION-freebsd-$ARCH.pkg"
BASE="https://github.com/$REPO/releases/download/$TAG"

say "Installing OpenAusBAS $VERSION for FreeBSD $ARCH ..."
fetch_to "$BASE/SHA256SUMS.txt" "$work/SHA256SUMS.txt"
fetch_to "$BASE/$FILE" "$work/$FILE"

expected=$(awk -v f="$FILE" '$2 == f { print $1 }' "$work/SHA256SUMS.txt")
[ -n "$expected" ] || die "$FILE is not listed in SHA256SUMS.txt for $TAG."
if command -v sha256 >/dev/null 2>&1; then
    actual=$(sha256 -q "$work/$FILE")
else
    actual=$(sha256sum "$work/$FILE" | cut -d' ' -f1)
fi
[ "$actual" = "$expected" ] || die "SHA-256 mismatch for $FILE; not installing."
say "Checksum ok."

say "Installing the Python and Qt ports ..."
# shellcheck disable=SC2086
pkg install -y $DEPS

if pkg info -e "$PKG_PORT" >/dev/null 2>&1; then
    say "Removing the installed OpenAusBAS before the update ..."
    pkg delete -y "$PKG_PORT"
fi
pkg add "$work/$FILE"

say ""
say "Installed OpenAusBAS $VERSION. Start it with: OpenAusBAS"
say "The menu entry comes from the desktop file in /usr/local/share/applications."
