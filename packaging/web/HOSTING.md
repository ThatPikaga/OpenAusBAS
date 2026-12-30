# OpenAusBAS web app: hosting

This zip is the browser version of the OpenAusBAS companion app (the same bookkeeping as the
Android app, in a browser). It is a static site: there is no server code, and your records stay in
the browser's own storage on the device that uses it. Serve the folder that contains `index.html`.

## Quick local check

Any static server works. With Python 3 installed:

    cd OpenAusBAS-<version>-web
    python3 -m http.server 8080

Then open http://localhost:8080/. Browsers only install the offline service worker on `localhost`
or over HTTPS, so use HTTPS on any other address.

## Hosting it

Upload the whole folder to any static host (GitHub Pages, Netlify, Cloudflare Pages, an
Apache or nginx server, or a file share on your own network behind HTTPS).

- **Root of a domain or subdomain** (e.g. `https://books.example.com/`): use the zip as it is.
- **A sub-path** (e.g. `https://example.com/books/`): the app's base href is `/`, so rebuild it
  from the source with the sub-path, e.g.
  `BASE_HREF=/books/ bash mobile/tools/build-web.sh`, then upload `mobile/build/web`.

Header samples are included: `_headers` (Netlify, Cloudflare Pages) and `.htaccess` (Apache).
Other servers should send the same headers: `application/wasm` for `.wasm`, no-cache for
`index.html`, `sw.js` and `version.json`, and long-lived caching for the rest.

## Files

| File | Purpose |
| --- | --- |
| `index.html`, `main.dart.js`, `flutter_bootstrap.js` | the app |
| `sw.js` | offline service worker (the app works without a connection once loaded) |
| `manifest.json`, `icons/` | install-to-home-screen metadata |
| `sqlite3.wasm` | SQLite for your .qbs data in the browser |
| `tesseract/` | receipt OCR, self-hosted (no third-party requests) |
| `version.json` | the build version, used by the app's update check |
| `LICENSE`, `README.md` | the project licence and readme |

## Privacy

The site makes no analytics requests. Its network calls are: `version.json` from this same site (the
update check); the ATO rate table from GitHub, only when you choose to update rates; and Google Drive,
only if you sign in and turn on sync.
