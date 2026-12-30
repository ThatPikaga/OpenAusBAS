# Hosting OpenAusBAS yourself (technical notes)

> **Monorepo note:** these commands and paths are relative to `mobile/` in the
> [OpenAusBAS repository](https://github.com/ThatPikaga/OpenAusBAS). From the
> repository root, run `cd mobile` first, or prefix paths with `mobile/`.

This is the companion to `docs/WEB.md`. It is for whoever runs the computer
that hosts the app: servers, ports, certificates, caching and updates.

Everything here is implemented by two files you can read:

- `tools/serve.py` - the dependency-free HTTPS/HTTP static server.
- `tools/build-web.sh` - the one-command Flutter web build.

---

## 1. Layout

```
web/                      source files, copied verbatim into build/web/
  index.html              branded shell: loader, error panel, SW registration
  flutter_bootstrap.js    Flutter loader template ({{flutter_js}}, {{flutter_build_config}})
  manifest.json           installable manifest (standalone, icons, shortcuts)
  version.json            current build version (written from pubspec.yaml by build-web.sh)
  sw.js                   our offline-first service worker
  sqlite3.wasm            SQLite for the web (from sqlite3.dart releases)
  favicon.png
  apple-touch-icon-180.png
  icons/                  Icon-192/512 + maskable variants
  tesseract/              self-hosted Tesseract.js + eng.traineddata.gz
build/web/                `bash tools/build-web.sh` output (git-ignored)
certs/                    generated local CA + server cert (git-ignored)
tools/serve.py            serve build/web to the LAN
tools/build-web.sh        produce build/web
tools/test-web.sh         the whole verification suite
tools/test-sw.mjs         service worker contract tests (node)
```

The app is a normal Flutter web build with two deliberate changes:

- `--pwa-strategy=none` - Flutter's generated `flutter_service_worker.js` is not
  created. `web/sw.js` owns caching instead.
- `--no-web-resources-cdn` - canvaskit and engine files are bundled locally, so
  the app runs on a network with no internet access.

`flutter_bootstrap.js` passes `serviceWorkerSettings: null` to the loader, so
Flutter never registers its own worker either. (Older Flutter releases spell
this `serviceWorker: { serviceWorkerVersion: null }`; both mean "do not register
Flutter's worker".)

---

## 2. Quick start

```bash
bash tools/build-web.sh        # once per change, or use a prebuilt build/web
python3 tools/serve.py --check # PASS/FAIL table, exits non-zero if incomplete
python3 tools/serve.py         # HTTPS on :8443, QR code + certificate help
```

`--help` prints every flag. The summary:

| Flag | Meaning |
| --- | --- |
| `--dir PATH` | Folder to serve (default `build/web`). |
| `--http` | Plain HTTP instead of HTTPS. Default port 8080. No service worker / install on a phone. |
| `--port N` | Override the port (default 8443 HTTPS, 8080 HTTP). |
| `--bind ADDR` | Default `0.0.0.0` (all interfaces). `127.0.0.1` restricts to this computer. |
| `--cert-dir PATH` | Where the CA and server certificate live (default `certs/`). |
| `--check` | Only validate the build folder, then exit. |
| `--no-qr` | Do not print the QR code. |

Ctrl+C stops it cleanly; SIGTERM does the same (it is safe to use in a service
unit).

---

## 3. TLS: the local certificate authority

The first HTTPS run creates, using the `openssl` CLI:

```
certs/bas-mate-ca.crt     local CA certificate  (install this on the phone once)
certs/bas-mate-ca.key     CA private key        (0600, never leaves the machine)
                          (file names kept as bas-mate-* for compatibility; the CA
                          certificate itself is issued to "OpenAusBAS Local CA")
certs/server.crt          leaf certificate      (signed by the CA)
certs/server.key          leaf key              (0600, RSA 2048)
certs/server.sans         the SAN set the leaf was signed for
```

- Validity is **825 days** for both the CA and the leaf (the maximum Apple
  accepts without an enterprise break; keeps iOS happy).
- The leaf has SANs for `localhost`, `*.local`, `127.0.0.1` and **every current
  LAN IPv4 address** at the time it was signed (all interfaces are enumerated,
  not just the default route).
- TLS 1.2 is the minimum; TLS 1.3 is used when the browser supports it.
- On every start the LAN address set is re-enumerated. The CA is **never**
  regenerated while it is valid, so the phone only trusts it once. If the leaf's
  SAN list changed, or the leaf is missing or within 7 days of expiry, only the
  leaf is re-signed.
- If the CA itself is within 30 days of expiry or missing, the CA is recreated
  (the phone will have to trust the new one).

Deleting `certs/` is the "recover from a mess" option: it forces a new CA and a
new trust step on every device.

The CA is also downloadable from the running server at
`/bas-mate-ca.crt` (both HTTP and HTTPS modes), which avoids copying files to the
phone by cable.

### Trusting it on the phone

Android (10+): Settings → Security → Encryption & credentials → Install a
certificate → **CA certificate** → Install anyway. Samsung has this under
Security and privacy → More security settings. Android shows the standard
"your data cannot be monitored" warning; that is what a user-installed CA means,
and it is expected for a private one.

iOS/iPadOS: install the profile (Settings → General → VPN & Device Management),
then enable full trust in Settings → General → About → **Certificate Trust
Settings**. Installing the profile alone is not enough: iOS requires the
explicit trust switch.

If you skip this, everything still works in a browser tab. The phone simply
treats the page as insecure, so no service worker, no offline, no install
prompt.

---

## 4. Ports, firewall, and network scope

- Default HTTPS port **8443** (nothing else uses it), HTTP **8080**.
- Open the port for the LAN only. Do **not** port-forward it on your router: this
  server is designed for a home network, has no authentication, and serves a
  bookkeeping app whose data lives in the browser. Exposing it to the internet
  would hand the app to anyone who finds the port.
- Firewall examples:
  - `ufw`: `sudo ufw allow 8443/tcp`
  - `firewalld`: `sudo firewall-cmd --add-port=8443/tcp --permanent && sudo firewall-cmd --reload`
  - Windows Defender Firewall: allow Python (or add an inbound TCP rule for
    8443) on the **Private** profile.
  - macOS: allow the incoming-connection prompt the first time.
- Routers' "AP isolation"/"client isolation" blocks phone→computer traffic even
  on the same SSID. Disable it on the main network (leave the guest network
  isolated - do not host from it).
- `--bind 127.0.0.1` is useful for a build check on the desktop, and guarantees
  nothing on the LAN can reach it.

---

## 5. Headers and caching

`serve.py` sets these (see `end_headers` / `cache_control_for`):

| Path | `Cache-Control` | Notes |
| --- | --- | --- |
| `sw.js`, `index.html`, `manifest.json`, `flutter_bootstrap.js`, `version.json` | `no-store` | Always revalidate: these point at the current build. `version.json` drives the in-app **New version available** prompt on the hosted PWA. |
| `flutter.js` | `no-cache` | Revalidate. |
| `main.dart.<hash>.js`, `assets/<name>.<hash>.*` | `public, max-age=31536000, immutable` | Only for Flutter `--web-content-hash` names (8+ hex chars). |
| everything else (`sqlite3.wasm`, `tesseract/*`, canvaskit, icons) | `public, max-age=3600` | Canvaskit is *not* hashed with `--no-web-resources-cdn`, so it must not be immutable. |

All responses also get `X-Content-Type-Options: nosniff` and
`Referrer-Policy: no-referrer`.

Explicit content types: `.wasm` → `application/wasm` (required for
`WebAssembly.instantiateStreaming`), `.js` → `text/javascript`, `.json` →
`application/json`, `.webmanifest` → `application/manifest+json`, `.gz` →
`application/gzip`, `.qbs` and `.data` → `application/octet-stream`, fonts, PNG,
SVG.

**No `Cross-Origin-Opener-Policy` / `Cross-Origin-Embedder-Policy`.** This app
does not need `SharedArrayBuffer`, and COEP has a long history of breaking mobile
Safari standalone/PWA and camera flows. Apache/nginx deployments should follow
the same rule: do not add those headers just because a WebAssembly tutorial
suggests them.

The server does no range requests, no directory listings of anything outside the
served folder (path traversal is handled by `SimpleHTTPRequestHandler`), and no
compression. `sqlite3.wasm` is already compressed internally, and the shell is
tiny.

---

## 6. The service worker (`web/sw.js`)

Version constant at the top (`VERSION = 'bas-mate-v1'`). Cache names are derived
from it.

- **install** - fetches the `PRECACHE_URLS` list one by one. Every miss (404) and
  every network error is ignored: install never fails because the hashed asset
  names or `main.dart.js` are not present in a particular build. There is no
  `skipWaiting()`: a running PWA keeps the version it started with, and the new
  worker takes over on the next launch, so a page and its engine never mismatch.
- **activate** - deletes caches whose names are not the current version, then
  `clients.claim()`.
- **fetch**:
  - `GET` and same-origin only. `sw.js` itself is never cached or intercepted.
    Cross-origin requests are left to the network.
  - navigations (`request.mode === 'navigate'`, a document destination, or an
    HTML accept header): **network-first**, caching the response under the shell
    keys, falling back to the cached shell and finally to a small built-in
    "OpenAusBAS is offline" page.
  - stable-named, changeable files (`main.dart.js`, `main.mjs`, `main.wasm`,
    `flutter_bootstrap.js`, `sqlite3.wasm`, `tesseract/*`):
    **stale-while-revalidate** so an upgrade is picked up on the next launch.
  - everything else: **cache-first**, filling the runtime cache on success. That
    is how the hashed Flutter asset bundles, canvaskit and the fonts become
    local after the first run.

Cache writes are attached to `event.waitUntil()` and every failure is swallowed,
so a quota error or a private-mode cache never breaks a response.

**Updating the app**

1. `bash tools/build-web.sh`
2. Reload on the phone (twice, or close and reopen the installed app).

The shell is `no-store`, so the new `index.html`/bootstrap are picked up on the
next navigation; the new `main.dart.js` follows via
stale-while-revalidate. If you ever need to force a hard reset of caches, bump
`VERSION` in `web/sw.js`, rebuild, and reload twice - old caches are deleted in
`activate`.

**Debugging on a phone** is easiest on desktop Chrome with remote debugging:
DevTools → Application → Service Workers (tick "Update on reload"),
Application → Cache Storage, and Application → Storage → Clear site data to
start fresh.

---

## 7. Data, storage limits, and backups

- The database is SQLite compiled to WebAssembly (`sqlite3.wasm`) and persisted
  by the browser (IndexedDB/OPFS, depending on the storage layer's web
  implementation). It lives **on the device that opens the app**.
- Browsers may evict site storage under disk pressure. Installing the PWA and
  using it regularly makes that much less likely, but it is not a guarantee.
- Clearing browsing data, "clear storage", uninstalling the browser, or using a
  private window deletes the database. There is no server-side copy: `serve.py`
  is a static file server.
- Backups are the `.qbs` file: Settings → Data → "Share a copy of this file"
  (download on the web build) or "Back up now" for an in-app snapshot. The same
  `.qbs` imports into the Android app.
- Preferences such as the saved theme, worksheet and `tutorialSeen` flag live in
  `config.json` in the same virtual file system. Saves await `fs.flush()`, so the
  tutorial does not reappear after a reload or installed-PWA restart; clearing
  site data also clears that preference and the books.
- Storage quotas: typically hundreds of MB per origin; a `.qbs` for a small
  business is a few MB at most, but receipt photos are the thing that grows.
  Keep those out of the database if you can (the volume/permission differences
  on the web mean the lead's receipt-photo cache has to use browser storage, not
  a filesystem path).

---

## 8. Running it on an always-on machine

Any always-on Linux box will do (Raspberry Pi, NAS with Python, old laptop).
Example systemd user unit, `~/.config/systemd/user/bas-mate.service` (the unit
file name is unchanged for compatibility with existing installs):

```ini
[Unit]
Description=OpenAusBAS web server (LAN only)
After=network-online.target

[Service]
WorkingDirectory=/home/you/BAS Mate
ExecStart=/usr/bin/python3 tools/serve.py --no-qr
Restart=on-failure
RestartSec=3

[Install]
WantedBy=default.target
```

Then:

```bash
systemctl --user daemon-reload
systemctl --user enable --now bas-mate
journalctl --user -u bas-mate -f     # the startup text, URLs, requests
```

Notes:

- Quote paths with spaces in the unit file (`WorkingDirectory="/home/you/BAS Mate"`),
  or keep the repo in a path without spaces.
- The unit runs as the user, so `certs/` and the build are the user's files.
- `--no-qr` keeps the journal readable; open the URL from `journalctl` once.
- A headless box still prints the LAN URL in its log; use that on the phone.

A phone on the same Wi-Fi can only reach it while the machine is on. That is the
whole hosting model: no internet exposure, no accounts, no vendor.

---

## 9. Verification

`bash tools/test-web.sh` runs the whole suite without a Dart build, on a fake
`build/web` tree, using ports 8299/8499:

1. `node --check` on `sw.js`, `flutter_bootstrap.js` and the vendored OCR
   bundles.
2. `tools/test-sw.mjs` - stubs `self`/`caches`/`fetch` and asserts install,
   activate, navigation fallback, cache-first assets, stale-while-revalidate
   bookkeeping and that cross-origin/POST/`sw.js` requests are left alone.
3. `manifest.json` JSON + installability fields, icon files actually match their
   declared sizes, and `index.html` contains the required meta tags, SW
   registration and install-prompt hooks.
4. The tesseract assets exist, the traineddata gzip decompresses, and the total
   is under 16 MB.
5. `serve.py --check` passes on a complete tree and fails when `sqlite3.wasm` is
   missing.
6. HTTP mode: `Cache-Control: no-store` on the shell and worker,
   `application/wasm`, `text/javascript`, SPA fallback for extension-less deep
   links, 404s for unknown files, and no CA file when none exists.
7. HTTPS mode: CA + leaf generated, curl and `openssl s_client` both verify the
   chain, SANs present, `/bas-mate-ca.crt` downloadable, and the CA fingerprint
   is unchanged when only the leaf is re-signed after a simulated LAN change.
8. `bash -n tools/build-web.sh`.

`python3 tools/serve.py --check` alone is the quick "is this build shareable?"
check, and is what you would run before handing `build/web` to someone.

---

## 10. Failure modes and their fixes

| Symptom | Cause | Fix |
| --- | --- | --- |
| `Address already in use` | Another serve.py (or another server) on that port | Stop it, or `--port 8444`. |
| `openssl was not found` | No OpenSSL CLI | Install OpenSSL, or run `--http` (losing PWA install/offline on the phone). |
| Browser: `NET::ERR_CERT_AUTHORITY_INVALID` | CA not installed/trusted on that device | Install `certs/bas-mate-ca.crt`; on iOS enable full trust. |
| Trust shows "BAS Mate Local CA" after upgrading | Existing `certs/` was created by an older build | Either trust the existing CA as-is, or delete `certs/` (forcing a new CA and a fresh trust step on each device) to see the new OpenAusBAS name. |
| Browser: `NET::ERR_CERT_COMMON_NAME_INVALID` | Phone used an address the leaf does not cover (different IP after a DHCP change, or a hostname) | Restart the server - it re-signs for the current LAN IPs. |
| Service worker missing in DevTools | Page is not a secure context (plain HTTP, non-localhost) | Use HTTPS mode. |
| App updates do not appear | Old worker/caches | Reload twice, close and reopen the installed app; bump `VERSION` in `web/sw.js` if needed. |
| `sqlite3.wasm` missing in `--check` | Binary not dropped into `web/` before building | `curl -L -o web/sqlite3.wasm https://github.com/simolus3/sqlite3.dart/releases/download/sqlite3-3.9.4/sqlite3.wasm` (match `pubspec.lock`), then rebuild. |
| OCR 404s in DevTools | `build/web/tesseract/` missing | Rebuild; the build script fails loudly if `web/tesseract/` is absent. |
| Build fails with `dart:io` / `path_provider` errors | Storage layer still uses native-only APIs | That is a Dart-side task (web storage backend), not a web-shell problem. |
