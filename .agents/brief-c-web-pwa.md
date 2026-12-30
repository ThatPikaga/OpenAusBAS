# AGENT C — Web/PWA shell, self-hosting server, offline assets

You are working in `/home/gabe/Documents/GitHub/BAS Mate`, a Flutter app ("BAS Mate") for Australian
BAS/GST bookkeeping. It already ships as an Android APK. Your job: make the same app work as a
**PWA that a person hosts on their own computer** and then opens on their phone over the home
network, installs to the home screen, and keeps working offline.

**You must not touch `lib/`, `pubspec.yaml`, `android/`, or `test/`.** Own only:
`web/`, `tools/`, `docs/WEB.md`, `docs/HOSTING.md` (new), and you may replace `README.md`'s web
section (append only).

The lead is concurrently refactoring the Dart storage layer, so **`flutter build web` will fail
right now** with `dart:io`/`path_provider` errors. That is expected. Verify your work without it
(see "Verification"). Do not "fix" it by editing `lib/`.

Flutter lives at `$HOME/.local/share/dev/flutter/bin`. Node is available at
`~/.local/share/mise/installs/node/26.13.0/bin/node`.

## 1. Branding to use

- Primary brand colour `#0A5A46` (deep green), accent `#2E7D5B`, surface `#EEF5F4`, ink `#0E1F1A`.
- App name `BAS Mate`. Tagline: "Australian BAS, GST and PAYG bookkeeping that stays on your phone."
- Source icon: `assets/branding/icon.png` (and `icon_foreground.png`). Generate PWA icons from it:
  `web/icons/Icon-192.png`, `Icon-512.png`, `Icon-maskable-192.png`, `Icon-maskable-512.png`,
  `web/favicon.png`, `web/apple-touch-icon-180.png`. Use ImageMagick (`magick`) or Python Pillow if
  installed; if neither exists, say so in your final report and copy/resize with whatever is
  available. Maskable icons need ~20% safe padding on the brand green background.

## 2. `web/index.html`

Replace the Flutter template with a real shell:

- `<title>BAS Mate</title>`, meta description, `theme-color`, `apple-mobile-web-app-capable`,
  `apple-mobile-web-app-status-bar-style=black-translucent`, `apple-mobile-web-app-title`,
  `mobile-web-app-capable`, `viewport` with `viewport-fit=cover`, `user-scalable=no` is fine for an
  app shell.
- Link `manifest.json`, icons, apple-touch-icon.
- A branded loading screen (centred wordmark "BAS Mate", a thin indeterminate accent bar, brand
  colours) that Flutter replaces on first frame; include a `<noscript>` note.
- Top-level error handler that shows a friendly "BAS Mate could not start" panel if
  `flutter_bootstrap.js` fails (network error mid-update, missing wasm), with a Reload button.
- Register the service worker (`navigator.serviceWorker.register('sw.js')`) and hook
  `beforeinstallprompt` to stash the event on `window.basMateInstallPrompt`, plus expose
  `window.basMateInstallAvailable`. Also expose `window.basMateIsStandalone`.
- Load `flutter_bootstrap.js` **without** `{{flutter_js}}`-style template placeholders beyond what
  Flutter requires — keep the standard `_flutter.loader.load({...})` bootstrap with
  `onEntrypointLoaded`. Set `serviceWorker: { serviceWorkerVersion: null }` so our own `sw.js` owns
  caching (see below).
- Add `<script src="tesseract/tesseract.min.js" defer></script>` (see §5) guarded so a missing file
  never breaks the app (use `onerror`).

## 3. `web/manifest.json`

A proper installable manifest: `name`, `short_name` (`BAS Mate`), `description`, `id`, `start_url`
(`"."`), `scope` (`"."`), `display` (`standalone`), `display_override`
(`["standalone","minimal-ui"]`), `orientation` (`any`), `background_color`, `theme_color`,
`lang` (`en-AU`), `dir` (`ltr`), `categories` (`["business","finance","productivity"]`),
icons (192/512 any + maskable), and two `shortcuts` (Add expense `?screen=add-expense`,
View BAS `?screen=bas`). Must pass the Chrome installability checklist.

## 4. `web/sw.js` — offline-first service worker

We are **not** using Flutter's generated service worker (`flutter build web --pwa-strategy=none`),
so write `web/sw.js` yourself:

- `version` constant + `install` that precaches a `PRECACHE` list: `./`, `index.html`,
  `manifest.json`, icons, `flutter_bootstrap.js`, `main.dart.js`, `flutter.js`,
  `sqlite3.wasm`, `assets/AssetManifest.bin.json`, `assets/FontManifest.json`,
  the font `assets/assets/fonts/Manrope-Variable.ttf`, `assets/rules.json`,
  and the tesseract files in §5. Missing files must not fail `install`
  (precache individually, tolerate 404s — the hashed Flutter asset paths are not known ahead of
  time).
- `fetch` handler:
  - **Network-first for navigation requests** (so a redeployed build is picked up), falling back to
    the cached `index.html` when offline.
  - **Cache-first for everything else**, filling the cache on success (runtime caching picks up all
    the hashed Flutter asset bundles automatically after the first run).
  - `stale-while-revalidate` is acceptable for `sqlite3.wasm`/tesseract.
  - Never cache `sw.js` itself, never cache non-GET, and skip cross-origin requests.
- `activate` deletes old caches and `clients.claim()`.
- Guard everything so a failed cache write never breaks a response.
- Keep it dependency-free ES5/ES2020 JS, readable, commented.

## 5. Self-hosted OCR assets — `web/tesseract/`

The app will run Tesseract.js in the browser to read receipt photos. Vendored, self-hosted files
(no CDN at runtime, must work on a LAN with no internet):

- `tesseract.min.js` (Tesseract.js v5 or v6 UMD build — get the version that ships
  `worker.min.js` and core wasm matching each other)
- `worker.min.js`
- `tesseract-core-simd.wasm.js` **and** `tesseract-core.wasm.js` (fallback for old CPUs)
- `eng.traineddata.gz` from the `tessdata_fast` repo (small, good enough for receipts). Also grab
  `eng.traineddata.gz.md5` if the CDN exposes it, else skip.
- Put a `web/tesseract/README.md` recording exact upstream URLs and versions.
- Total target size under 16 MB. Verify each file is non-empty and that the traineddata gzip
  actually decompresses (`gunzip -t`).
- Source: `https://cdn.jsdelivr.net/npm/tesseract.js@5/dist/...` and
  `https://github.com/tesseract-ocr/tessdata_fast/raw/main/eng.traineddata` (gzip it yourself),
  and `https://cdn.jsdelivr.net/npm/tesseract.js-core@5/...`.
- Because Flutter's `web/` folder copies verbatim into `build/web`, plain files here are enough.
  `web/tesseract/*` must be included in `pubspec`? No — do not touch pubspec. Files in `web/` are
  copied as-is.

## 6. `tools/serve.py` — the "host it on my computer" command

One dependency-free Python 3 script, `python3 tools/serve.py` with a clear `--help`:

- Serves `build/web` (configurable `--dir`), default port `8443` over **HTTPS**, plus `--http`
  for a plain HTTP mode on port `8080` (`--port` to override).
- **Self-signed CA + server certificate generated on first run into `certs/`** using the `openssl`
  CLI: a local CA (`certs/bas-mate-ca.crt/.key`) and a server cert signed by it with SANs for
  `localhost`, `127.0.0.1`, `*.local`, and **every current LAN IPv4 address** (re-enumerate on
  start; regenerate the leaf automatically if the LAN IP changed, keep the CA stable so the phone
  only trusts it once). 825-day validity, TLS 1.2+.
- On start, print:
  - the local URL(s) and every LAN IPv4 URL,
  - `http://`/`https://` distinction and why HTTPS matters (service worker + install prompt need a
    secure context; `localhost` is exempt but a phone on the LAN is not),
  - a **QR code** for the primary LAN URL in the terminal (use `qrcode` if importable, else
    `segno`, else print a warn-and-skip with the URL repeated; do not fail if none installed —
    optionally implement a tiny pure-python QR fallback only if it stays under ~150 lines),
  - the one-time phone steps: install `certs/bas-mate-ca.crt` as a trusted CA on Android
    (Settings → Security → Encryption & credentials → Install a certificate → CA certificate) or
    iOS (Settings → General → VPN & Device Management → install profile, then
    Settings → General → About → Certificate Trust Settings → enable full trust), then open the
    URL, then "Add to Home screen"/"Install app".
- Correct headers: `.wasm` → `application/wasm`, `.js` → `text/javascript`,
  `.json` → `application/json`, `.png/.svg`, `.gz` → `application/gzip`, `.qbs` → octet-stream.
  `Cache-Control: no-store` for `sw.js`, `index.html`, `manifest.json`; long cache for hashed
  assets. `Cross-Origin-Opener-Policy`/`Embedder-Policy` are **not** required — do not set them
  (they break some mobile Safari/PWA setups); mention this in a comment.
- Range requests are unnecessary; keep it simple and threaded (`ThreadingHTTPServer`).
- `--check` flag: validate that `build/web` exists with `main.dart.js`, `index.html`,
  `manifest.json`, `sw.js`, `sqlite3.wasm`, `tesseract/` — print a pass/fail table and exit
  non-zero on failure. This is your test harness.
- Handle `SIGINT` cleanly.

## 7. `tools/build-web.sh`

One command to produce a shareable build:

```
flutter build web --release --pwa-strategy=none --no-web-resources-cdn \
  --dart-define=BAS_MATE_WEB=true
```
then assert `build/web/sw.js`, `build/web/sqlite3.wasm` and `build/web/tesseract/` all exist
(the script copies `web/sqlite3.wasm` through automatically; if it is missing, print a short note
that the lead still has to drop the sqlite3 WASM binary in and exit 0 with a warning), then print
the total size and the next command to run. Use `set -euo pipefail`, work from the repo root
regardless of cwd, and allow `FLUTTER` env override.

## 8. `docs/WEB.md` (and short section appended to `README.md`)

For a non-technical Australian small-business owner, in plain English:

- What the web version is, and that their data stays on their own computer (browser storage).
- Mac/Windows/Linux prerequisites (Flutter SDK for building, or "use the prebuilt `build/web`").
- Build once, run the server, scan the QR code with the phone.
- Install to the home screen (Android + iOS specifics).
- Why HTTPS, and the certificate step — including that they can skip it and still use the site in
  a browser tab, they just lose offline + install.
- Backing up: export the `.qbs` file from Settings → Data, and that clearing browser data wipes the
  local database (warn loudly).
- Troubleshooting table: blank screen, "could not start", install prompt missing, phone can't
  reach the computer (firewall, same Wi-Fi, AP isolation, guest network), certificate warning,
  camera permission in the browser, OCR slow on old phones.

## Verification

Without a Dart build you can still fully test your work:

1. Create a fake build tree for the server: `mkdir -p /tmp/fakeweb/{tesseract,assets}` with dummy
   `main.dart.js`, `index.html`, `manifest.json`, `sw.js`, `sqlite3.wasm`; run
   `python3 tools/serve.py --dir /tmp/fakeweb --http --port 8099 --check` and confirm the check
   output, then `curl -sI http://127.0.0.1:8099/index.html` and confirm headers, then kill it.
   Do the same for HTTPS mode and confirm the cert chain with
   `openssl s_client -connect 127.0.0.1:8443 -CAfile certs/bas-mate-ca.crt </dev/null 2>/dev/null | grep 'Verify return code'`.
2. `node --check web/sw.js`, `node --check web/tesseract/tesseract.min.js`, and a small
   `node -e` harness that stubs `self`/`caches`/`fetch` and asserts `install` and `activate` run
   without throwing. Validate `web/manifest.json` with `python3 -m json.tool`.
3. Validate `web/index.html` loads standalone: serve it and fetch it with `curl -s | head`.
4. `bash -n tools/build-web.sh`.
5. Leave `certs/` out of git if you create any during testing (add to `.gitignore` if needed —
   `.gitignore` edits are allowed for `certs/` only).

When done, reply with: file list + sizes, the tesseract.js version you vendored, whether ImageMagick
was used for icons, the exact commands the user runs, and anything the lead must wire in Dart
(registration, cache of receipt photos, etc.).
