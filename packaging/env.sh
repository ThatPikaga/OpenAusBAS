# shellcheck shell=bash
# Shared setup for the packaging scripts. Source it: `. "$(dirname "$0")/../env.sh"`.
#
# Exports:
#   ROOT             repository root
#   VERSION          desktop version, e.g. 0.10.0 (OPENAUSBAS_VERSION, else pyproject.toml)
#   MOBILE_VERSION   mobile app version, e.g. 0.8.0 (from mobile/pubspec.yaml)
#   DIST             output directory for release files (default: $ROOT/dist/release)
#   PYINSTALLER_DIST where packaging/build.py leaves the PyInstaller output (dist/pyinstaller)
#   APP_NAME         OpenAusBAS (display name and executable name)
#   APP_ID           org.openausbas.OpenAusBAS (desktop/AppStream/Flatpak id, bundle id stem)

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export ROOT

if [[ -z "${OPENAUSBAS_VERSION:-}" ]]; then
  OPENAUSBAS_VERSION="$(python3 "$ROOT/packaging/version.py")"
fi
# A tag such as v0.10.0 is accepted too; the artifact names never carry the leading v.
VERSION="${OPENAUSBAS_VERSION#v}"
export VERSION
MOBILE_VERSION="$(python3 "$ROOT/packaging/version.py" --mobile)"
export MOBILE_VERSION

DIST="${DIST:-$ROOT/dist/release}"
mkdir -p "$DIST"
export DIST
export PYINSTALLER_DIST="$ROOT/dist/pyinstaller"

APP_NAME=OpenAusBAS
APP_ID=org.openausbas.OpenAusBAS
export APP_NAME APP_ID

# Emit a GitHub Actions warning (plain stderr outside Actions).
warn() {
  if [[ -n "${GITHUB_ACTIONS:-}" ]]; then echo "::warning::$*"; else echo "warning: $*" >&2; fi
  return 0
}

# Print the SHA-256 of a file (just the hash), portable across Linux, FreeBSD and macOS.
sha256() {
  local file="$1"
  if command -v sha256sum >/dev/null 2>&1; then sha256sum "$file" | cut -d' ' -f1; else shasum -a 256 "$file" | cut -d' ' -f1; fi
  return 0
}

# Copy the licence and readme into a package's doc directory.
copy_docs() {
  local dest="$1" f
  mkdir -p "$dest"
  for f in README.md LICENSE; do
    if [[ -f "$ROOT/$f" ]]; then cp "$ROOT/$f" "$dest/"; fi
  done
  return 0
}

# Fail unless the PyInstaller output is there (run packaging/build.py first).
require_pyinstaller_output() {
  local path="$1"
  if [[ ! -e "$path" ]]; then
    echo "error: $path is missing; run python3 packaging/build.py first" >&2
    exit 1
  fi
}
