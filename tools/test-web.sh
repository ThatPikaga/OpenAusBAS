#!/usr/bin/env bash
# Verify the web/PWA layer without needing a Dart build.
#
#   bash tools/test-web.sh
#
# Runs, in order:
#   1. node --check on sw.js and the vendored tesseract.js bundle
#   2. the service-worker contract tests (tools/test-sw.mjs)
#   3. JSON validation of web/manifest.json, icon dimensions/sizes
#   4. the tesseract assets (non-empty, gzip decompresses, size budget)
#   5. tools/serve.py --check against a fake build tree
#   6. HTTP mode: headers, SPA fallback, 404s, no-store on the shell
#   7. HTTPS mode: self-signed CA chain verifies, CA can be downloaded,
#      the CA is stable when the leaf is re-signed
#   8. bash -n on tools/build-web.sh
#
# Exits non-zero if anything fails. Needs python3, node, curl and openssl.

set -uo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
cd "$REPO_ROOT"

TMP="$(mktemp -d "${TMPDIR:-/tmp}/bas-mate-web-test.XXXXXX")"
HTTP_PORT="${HTTP_PORT:-8299}"
HTTPS_PORT="${HTTPS_PORT:-8499}"
FAILED=0
PIDS=""

cleanup() {
  for pid in $PIDS; do
    kill "$pid" 2>/dev/null || true
    kill -9 "$pid" 2>/dev/null || true
  done
  rm -rf "$TMP"
}
trap cleanup EXIT

pass() { printf '  PASS  %s\n' "$*"; }
fail() { printf '  FAIL  %s\n' "$*"; FAILED=1; }
section() { printf '\n%s\n' "$*"; }

start_server() { # start_server <logfile> <args...>
  local log="$1"
  shift
  # Not setsid: \$! must be the server itself so cleanup really stops it.
  PYTHONUNBUFFERED=1 python3 tools/serve.py "$@" >"$log" 2>&1 &
  local pid=$!
  PIDS="$PIDS $pid"
  echo "$pid"
}

wait_for_url() {
  local url="$1" i
  for i in $(seq 1 60); do
    if curl -sk -o /dev/null "$url" 2>/dev/null; then
      return 0
    fi
    sleep 0.25
  done
  return 1
}

# --- fake build tree --------------------------------------------------------

FAKE="$TMP/web"
mkdir -p "$FAKE/tesseract" "$FAKE/assets" "$FAKE/icons"
printf '// fake app\n' >"$FAKE/main.dart.js"
printf '<!doctype html><meta charset=utf-8><title>OpenAusBAS fake</title>\n' >"$FAKE/index.html"
printf '{"name":"OpenAusBAS"}\n' >"$FAKE/manifest.json"
printf '// fake service worker\n' >"$FAKE/sw.js"
printf '{"version":"0.5.0","build":5}\n' >"$FAKE/version.json"
printf 'fake wasm' >"$FAKE/sqlite3.wasm"
printf 'fake ocr\n' >"$FAKE/tesseract/tesseract.min.js"
printf '{}' >"$FAKE/assets/rules.json"

# --- 1. JavaScript syntax ---------------------------------------------------

section "JavaScript syntax"
if node --check web/sw.js; then pass "node --check web/sw.js"; else fail "node --check web/sw.js"; fi
if node --check web/tesseract/tesseract.min.js; then
  pass "node --check web/tesseract/tesseract.min.js"
else
  fail "node --check web/tesseract/tesseract.min.js"
fi
if node --check web/tesseract/worker.min.js; then
  pass "node --check web/tesseract/worker.min.js"
else
  fail "node --check web/tesseract/worker.min.js"
fi
if node --check web/flutter_bootstrap.js; then
  pass "node --check web/flutter_bootstrap.js"
else
  fail "node --check web/flutter_bootstrap.js"
fi

# --- 2. service worker contract tests ---------------------------------------

section "Service worker contract tests"
if node tools/test-sw.mjs; then pass "tools/test-sw.mjs"; else fail "tools/test-sw.mjs"; fi

# --- 3. manifest and icons --------------------------------------------------

section "Manifest and icons"
if python3 -m json.tool web/manifest.json >/dev/null; then
  pass "web/manifest.json is valid JSON"
else
  fail "web/manifest.json is valid JSON"
fi

if python3 - "$REPO_ROOT" <<'PY'
import json
import struct
import sys
from pathlib import Path

root = Path(sys.argv[1])
web = root / "web"
manifest = json.loads((web / "manifest.json").read_text())
required = ["name", "short_name", "description", "id", "start_url", "scope", "display",
            "display_override", "orientation", "background_color", "theme_color", "lang",
            "dir", "categories", "icons", "shortcuts"]
missing = [key for key in required if key not in manifest]
assert not missing, f"manifest missing keys: {missing}"
assert manifest["display"] == "standalone", "display must be standalone"
assert manifest["start_url"] == ".", "start_url must be relative (sub-path safe)"
assert manifest["scope"] == ".", "scope must be relative (sub-path safe)"
assert len(manifest["shortcuts"]) == 2, "two shortcuts expected"
assert manifest["theme_color"].lower() == "#0a5a46", "theme colour must be brand green"

# Icons referenced by the manifest must exist and have the declared size.
for icon in manifest["icons"]:
    path = web / icon["src"]
    assert path.is_file(), f"missing icon {path}"
    width, height = struct.unpack(">II", path.read_bytes()[16:24])
    declared = icon["sizes"].split("x")
    assert [str(width), str(height)] == declared, (
        f"{path} is {width}x{height}, manifest says {icon['sizes']}"
    )
    assert icon.get("purpose") in ("any", "maskable"), f"bad purpose on {path}"

for extra in ("favicon.png", "apple-touch-icon-180.png"):
    assert (web / extra).is_file(), f"missing {extra}"
width, height = struct.unpack(">II", (web / "apple-touch-icon-180.png").read_bytes()[16:24])
assert (width, height) == (180, 180), "apple-touch-icon must be 180x180"

# Installability checklist extras Chrome looks for.
assert any(i.get("purpose") == "maskable" for i in manifest["icons"]), "maskable icon required"
assert any(i["sizes"] == "512x512" for i in manifest["icons"]), "512px icon required"

html = (web / "index.html").read_text()
for needle in ("<title>OpenAusBAS</title>", 'rel="manifest"', 'name="theme-color"',
               "apple-mobile-web-app-capable", "viewport-fit=cover",
               "beforeinstallprompt", "basMateInstallPrompt", "basMateIsStandalone",
               "serviceWorker.register('sw.js')", "flutter_bootstrap.js",
               "tesseract/tesseract.min.js", "basMateShowStartError"):
    assert needle in html, f"index.html is missing {needle!r}"
print("manifest/icons/index.html checks passed")
PY
then
  pass "manifest, icons and index.html contract"
else
  fail "manifest, icons and index.html contract"
fi

BOOTSTRAP_JS="{{"
for token in "${BOOTSTRAP_JS}flutter_js}}" "${BOOTSTRAP_JS}flutter_build_config}}"; do
  count="$(grep -c -F "$token" web/flutter_bootstrap.js || true)"
  if [ "$count" = "1" ]; then
    pass "flutter_bootstrap.js contains $token exactly once"
  else
    fail "flutter_bootstrap.js must contain $token exactly once (found $count)"
  fi
done

# --- 4. tesseract assets ----------------------------------------------------

section "Tesseract assets"
TESS_BUDGET=$((16 * 1024 * 1024))
TESS_SIZE="$(du -sb web/tesseract 2>/dev/null | cut -f1)"
if [ -n "$TESS_SIZE" ] && [ "$TESS_SIZE" -lt "$TESS_BUDGET" ]; then
  pass "web/tesseract is under 16 MB ($((TESS_SIZE / 1024 / 1024)) MB)"
else
  fail "web/tesseract is missing or over the 16 MB budget"
fi
for f in tesseract.min.js worker.min.js tesseract-core-simd-lstm.wasm.js tesseract-core-lstm.wasm.js eng.traineddata.gz; do
  if [ -s "web/tesseract/$f" ]; then pass "web/tesseract/$f is non-empty"; else fail "web/tesseract/$f missing/empty"; fi
done
if gunzip -t web/tesseract/eng.traineddata.gz 2>/dev/null; then
  pass "eng.traineddata.gz decompresses"
else
  fail "eng.traineddata.gz does not decompress"
fi

# --- 5. serve.py --check ----------------------------------------------------

section "tools/serve.py --check"
if python3 tools/serve.py --dir "$FAKE" --check; then
  pass "serve.py --check passes on a complete build tree"
else
  fail "serve.py --check passes on a complete build tree"
fi

rm -f "$FAKE/sqlite3.wasm"
if python3 tools/serve.py --dir "$FAKE" --check >/dev/null 2>&1; then
  fail "serve.py --check must fail when sqlite3.wasm is missing"
else
  pass "serve.py --check fails when sqlite3.wasm is missing"
fi
printf 'fake wasm' >"$FAKE/sqlite3.wasm"

# --- 6. HTTP mode -----------------------------------------------------------

section "HTTP mode (port $HTTP_PORT)"
HTTP_LOG="$TMP/http.log"
HTTP_PID="$(start_server "$HTTP_LOG" --dir "$FAKE" --http --port "$HTTP_PORT" --cert-dir "$TMP/http-certs" --no-qr)"
if wait_for_url "http://127.0.0.1:$HTTP_PORT/index.html"; then
  pass "server listens on http://127.0.0.1:$HTTP_PORT"
else
  fail "server did not start"
  sed -n '1,40p' "$HTTP_LOG"
fi

headers_of() { curl -sI "http://127.0.0.1:$HTTP_PORT$1"; }

if headers_of /index.html | grep -qi '^Cache-Control: no-store'; then
  pass "index.html is served Cache-Control: no-store"
else
  fail "index.html must be no-store"
fi
if headers_of /sw.js | grep -qi '^Cache-Control: no-store'; then
  pass "sw.js is served Cache-Control: no-store"
else
  fail "sw.js must be no-store"
fi
if headers_of /version.json | grep -qi '^Cache-Control: no-store'; then
  pass "version.json is served Cache-Control: no-store"
else
  fail "version.json must be no-store"
fi
if headers_of /sqlite3.wasm | grep -qi '^Content-type: application/wasm'; then
  pass "sqlite3.wasm is served as application/wasm"
else
  fail "sqlite3.wasm must be application/wasm"
fi
if headers_of /sw.js | grep -qi '^Content-type: text/javascript'; then
  pass "sw.js is served as text/javascript"
else
  fail "sw.js must be text/javascript"
fi
if [ "$(curl -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:$HTTP_PORT/nope.js")" = "404" ]; then
  pass "unknown files are 404 (not the SPA fallback)"
else
  fail "unknown files must 404"
fi
if curl -s "http://127.0.0.1:$HTTP_PORT/?screen=bas" | grep -q 'OpenAusBAS fake'; then
  pass "extension-less deep link falls back to index.html"
else
  fail "deep link must serve index.html"
fi
if [ "$(curl -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:$HTTP_PORT/bas-mate-ca.crt")" = "404" ]; then
  pass "/bas-mate-ca.crt is 404 when there is no CA yet"
else
  fail "/bas-mate-ca.crt should be 404 without a CA"
fi
kill "$HTTP_PID" 2>/dev/null
sleep 0.4

# --- 7. HTTPS mode ----------------------------------------------------------

section "HTTPS mode (port $HTTPS_PORT)"
CERT_DIR="$TMP/certs"
HTTPS_LOG="$TMP/https.log"
HTTPS_PID="$(start_server "$HTTPS_LOG" --dir "$FAKE" --port "$HTTPS_PORT" --cert-dir "$CERT_DIR" --no-qr)"
if wait_for_url "https://127.0.0.1:$HTTPS_PORT/index.html"; then
  pass "server listens on https://127.0.0.1:$HTTPS_PORT"
else
  fail "HTTPS server did not start"
  sed -n '1,60p' "$HTTPS_LOG"
fi

if [ -f "$CERT_DIR/bas-mate-ca.crt" ] && [ -f "$CERT_DIR/server.crt" ] && [ -f "$CERT_DIR/server.key" ]; then
  pass "CA and server certificate generated in a temp cert dir"
else
  fail "certificates were not generated"
fi

if curl -s --cacert "$CERT_DIR/bas-mate-ca.crt" -o /dev/null \
    "https://localhost:$HTTPS_PORT/index.html"; then
  pass "curl trusts the CA for https://localhost"
else
  fail "curl does not trust the generated CA"
fi

VERIFY="$(echo | openssl s_client -connect "127.0.0.1:$HTTPS_PORT" \
          -servername localhost -CAfile "$CERT_DIR/bas-mate-ca.crt" 2>/dev/null |
          grep 'Verify return code' | head -1)"
if printf '%s' "$VERIFY" | grep -q 'Verify return code: 0 (ok)'; then
  pass "openssl verifies the chain ($VERIFY)"
else
  fail "openssl could not verify the chain (got: $VERIFY)"
fi

if openssl x509 -in "$CERT_DIR/server.crt" -noout -text | grep -q "IP Address:127.0.0.1"; then
  pass "server certificate has 127.0.0.1 as a SAN"
else
  fail "server certificate is missing the 127.0.0.1 SAN"
fi
if openssl x509 -in "$CERT_DIR/server.crt" -noout -text | grep -q "DNS:\*\.local"; then
  pass "server certificate covers *.local"
else
  fail "server certificate is missing the *.local SAN"
fi

curl -s --cacert "$CERT_DIR/bas-mate-ca.crt" -o "$TMP/ca-downloaded.crt" \
  "https://127.0.0.1:$HTTPS_PORT/bas-mate-ca.crt" || true
if cmp -s "$TMP/ca-downloaded.crt" "$CERT_DIR/bas-mate-ca.crt"; then
  pass "the CA can be downloaded from /bas-mate-ca.crt"
else
  fail "downloading /bas-mate-ca.crt did not return the CA"
fi

CA_FP="$(openssl x509 -in "$CERT_DIR/bas-mate-ca.crt" -noout -fingerprint -sha256)"
kill "$HTTPS_PID" 2>/dev/null
sleep 0.6
printf 'IP:10.9.9.9\n' >"$CERT_DIR/server.sans"   # pretend the LAN address changed
HTTPS_PID="$(start_server "$HTTPS_LOG.2" --dir "$FAKE" --port "$HTTPS_PORT" --cert-dir "$CERT_DIR" --no-qr)"
if wait_for_url "https://127.0.0.1:$HTTPS_PORT/index.html"; then
  pass "server restarts after a LAN change"
else
  fail "server did not restart"
fi
CA_FP_AFTER="$(openssl x509 -in "$CERT_DIR/bas-mate-ca.crt" -noout -fingerprint -sha256)"
if [ "$CA_FP" = "$CA_FP_AFTER" ]; then
  pass "the CA is stable when the leaf is re-signed"
else
  fail "the CA was regenerated when only the leaf needed re-signing"
fi
kill "$HTTPS_PID" 2>/dev/null
sleep 0.4

# --- 8. the shell itself, served standalone --------------------------------

section "web/ served standalone (port $((HTTP_PORT + 1)))"
SHELL_PORT=$((HTTP_PORT + 1))
SHELL_LOG="$TMP/shell.log"
SHELL_PID="$(start_server "$SHELL_LOG" --dir web --http --port "$SHELL_PORT" --cert-dir "$TMP/shell-certs" --no-qr)"
if wait_for_url "http://127.0.0.1:$SHELL_PORT/index.html"; then
  pass "web/index.html is served"
else
  fail "web/index.html is not served"
fi
SHELL_HTML="$(curl -s "http://127.0.0.1:$SHELL_PORT/index.html")"
if printf '%s' "$SHELL_HTML" | grep -q '<title>OpenAusBAS</title>'; then
  pass "the shell has the OpenAusBAS title"
else
  fail "the shell title is wrong"
fi
if printf '%s' "$SHELL_HTML" | grep -q 'id="bas-mate-loader"'; then
  pass "the branded loading screen is present"
else
  fail "the branded loading screen is missing"
fi
if printf '%s' "$SHELL_HTML" | grep -q '{{'; then
  fail "index.html must not keep unresolved {{...}} placeholders"
else
  pass "no unresolved template placeholders in index.html"
fi
for asset in manifest.json sw.js flutter_bootstrap.js icons/Icon-192.png \
             tesseract/tesseract.min.js sqlite3.wasm; do
  code="$(curl -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:$SHELL_PORT/$asset")"
  if [ "$code" = "200" ]; then pass "web/$asset is served"; else fail "web/$asset -> HTTP $code"; fi
done
kill "$SHELL_PID" 2>/dev/null
sleep 0.4

# --- 9. build script syntax -------------------------------------------------

section "Build script"
if bash -n tools/build-web.sh; then pass "bash -n tools/build-web.sh"; else fail "bash -n tools/build-web.sh"; fi

# --- summary ---------------------------------------------------------------

printf '\n'
if [ "$FAILED" -eq 0 ]; then
  printf '\033[32mAll web/PWA checks passed.\033[0m\n'
else
  printf '\033[31mSome web/PWA checks failed.\033[0m\n'
fi
exit "$FAILED"
