#!/usr/bin/env bash
# Write and check SHA256SUMS.txt for a directory of release files.
#
#   packaging/checksums.sh generate DIR             write DIR/SHA256SUMS.txt for every file in DIR
#   packaging/checksums.sh verify DIR               check DIR/SHA256SUMS.txt against the files in DIR
#   packaging/checksums.sh verify DIR SUMS_FILE     check a downloaded SHA256SUMS.txt against DIR
#
# Format: one "<sha256>  <file name>" line per file (two spaces, as sha256sum prints it), sorted by
# name with LC_ALL=C so every machine writes the same bytes. Uses sha256sum (Linux, FreeBSD, Git Bash)
# or shasum -a 256 (macOS). The sums file never lists itself or its .asc signature.
set -euo pipefail
export LC_ALL=C

SUMS_NAME="SHA256SUMS.txt"

usage() {
  sed -n '2,9p' "$0" | sed 's/^# \{0,1\}//'
  exit "${1:-0}"
}

# Print the hashing command. Callers word-split it on purpose ("shasum -a 256").
hash_cmd() {
  if command -v sha256sum >/dev/null 2>&1; then
    echo sha256sum
  elif command -v shasum >/dev/null 2>&1; then
    echo "shasum -a 256"
  else
    echo "error: neither sha256sum nor shasum is installed" >&2
    exit 1
  fi
}

generate() {
  local dir="$1" hasher names count
  [[ -d "$dir" ]] || { echo "error: $dir is not a directory" >&2; exit 1; }
  hasher="$(hash_cmd)"
  names="$(cd "$dir" && find . -maxdepth 1 -type f -print | sed 's|^\./||' |
    grep -v -x -e "$SUMS_NAME" -e "$SUMS_NAME.asc" | LC_ALL=C sort)"
  if [[ -z "$names" ]]; then
    echo "error: no files to checksum in $dir" >&2
    exit 1
  fi
  (
    cd "$dir"
    while IFS= read -r name; do
      # shellcheck disable=SC2086
      $hasher "$name"
    done <<<"$names" >"$SUMS_NAME.tmp"
  )
  mv -f "$dir/$SUMS_NAME.tmp" "$dir/$SUMS_NAME"
  count="$(wc -l <"$dir/$SUMS_NAME" | tr -d ' ')"
  echo "wrote $dir/$SUMS_NAME ($count files)"
  cat "$dir/$SUMS_NAME"
}

verify() {
  local dir="$1" sums="${2:-$1/$SUMS_NAME}" hasher listed sums_abs
  [[ -d "$dir" ]] || { echo "error: $dir is not a directory" >&2; exit 1; }
  [[ -f "$sums" ]] || { echo "error: $sums not found" >&2; exit 1; }
  listed="$(grep -c . "$sums" || true)"
  [[ "$listed" -gt 0 ]] || { echo "error: $sums lists no files" >&2; exit 1; }
  hasher="$(hash_cmd)"
  sums_abs="$(cd "$(dirname "$sums")" && pwd)/$(basename "$sums")"
  (
    cd "$dir"
    if [[ "$hasher" == sha256sum ]]; then
      sha256sum --check --strict "$sums_abs"
    else
      shasum -a 256 -c "$sums_abs"
    fi
  )
  echo "verified $listed files listed in $sums"
}

case "${1:-}" in
  generate) [[ $# -eq 2 ]] || usage 2; generate "$2" ;;
  verify) [[ $# -ge 2 && $# -le 3 ]] || usage 2; verify "$2" "${3:-}" ;;
  -h | --help | help) usage 0 ;;
  *) usage 2 ;;
esac
