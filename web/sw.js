/* OpenAusBAS service worker - offline-first, dependency free.
 *
 * We build the app with `--pwa-strategy=none`, so this file is the only service
 * worker. It is copied verbatim from web/sw.js into build/web/sw.js.
 *
 * Strategy
 *   - install : best-effort precache of the app shell. Every URL is fetched on
 *               its own and a 404 is ignored, because the hashed Flutter asset
 *               names are not known until the build has run.
 *   - navigate: network-first, falling back to the cached index.html, so a
 *               redeployed build is picked up while still working offline.
 *   - assets  : cache-first, filling the runtime cache on success. The hashed
 *               Flutter asset bundles (canvaskit/, assets/, fonts) land in the
 *               cache after the first successful run and are then local.
 *   - mutable : stale-while-revalidate for the stable-named entrypoint files
 *               (main.dart.js, sqlite3.wasm, the OCR engine), which change
 *               when the app is rebuilt / upgraded but cannot be content
 *               hashed, so they must revalidate.
 *
 * Never cached: sw.js itself, anything that is not a GET, and cross-origin
 * requests. Every cache write is guarded so a failed write never breaks the
 * network response.
 */

var VERSION = 'bas-mate-v1';
var PRECACHE_CACHE = VERSION + '-precache';
var RUNTIME_CACHE = VERSION + '-runtime';

/* App shell. Relative to the service worker scope, so a sub-path deployment
 * (--base-href=/basmate/) works unchanged. */
var PRECACHE_URLS = [
  './',
  'index.html',
  'manifest.json',
  'favicon.png',
  'apple-touch-icon-180.png',
  'icons/Icon-192.png',
  'icons/Icon-512.png',
  'icons/Icon-maskable-192.png',
  'icons/Icon-maskable-512.png',
  'flutter_bootstrap.js',
  'main.dart.js',
  'flutter.js',
  'sqlite3.wasm',
  'assets/AssetManifest.bin',
  'assets/AssetManifest.bin.json',
  'assets/FontManifest.json',
  'assets/assets/fonts/Manrope-Variable.ttf',
  'assets/assets/rules.json',
  'assets/rules.json',
  'tesseract/tesseract.min.js',
  'tesseract/worker.min.js',
  // The `-lstm` cores are what tesseract.js@6 asks for with a tessdata model.
  'tesseract/tesseract-core-simd-lstm.wasm.js',
  'tesseract/tesseract-core-lstm.wasm.js',
  'tesseract/eng.traineddata.gz'
];

/* Files that keep a stable name across builds and are large: refresh them in
 * the background instead of serving a stale copy forever. */
var MUTABLE_PATHS = [
  '/main.dart.js',
  '/main.dart.mjs',
  '/main.dart.wasm',
  '/flutter_bootstrap.js',
  '/sqlite3.wasm',
  '/tesseract/'
];

function isMutable(url) {
  var path = url.pathname;
  for (var i = 0; i < MUTABLE_PATHS.length; i++) {
    var needle = MUTABLE_PATHS[i];
    if (needle.charAt(needle.length - 1) === '/') {
      if (path.indexOf(needle) !== -1) return true;
    } else if (path.length >= needle.length &&
               path.substring(path.length - needle.length) === needle) {
      return true;
    }
  }
  return false;
}

function isServiceWorkerFile(url) {
  var path = url.pathname;
  if (path === '/sw.js') return true;
  return path.length > 6 && path.substring(path.length - 6) === '/sw.js';
}

function isCacheable(response) {
  return !!response && response.ok === true && response.type !== 'opaque';
}

function safePut(event, cacheName, request, response) {
  if (!isCacheable(response)) return;
  try {
    var copy = response.clone();
    var write = caches.open(cacheName).then(function (cache) {
      return cache.put(request, copy);
    }).catch(function () { /* quota, private mode, ... */ });
    /* Tie the write to the fetch event: an unawaited promise can be killed when
     * the event finishes, which loses the cache entry. */
    if (event && event.waitUntil) event.waitUntil(write);
  } catch (e) { /* clone on a used body */ }
}

function offlineResponse() {
  var body = '<!DOCTYPE html><html lang="en-AU"><head><meta charset="utf-8">' +
    '<meta name="viewport" content="width=device-width, initial-scale=1">' +
    '<title>OpenAusBAS - offline</title></head><body style="margin:0;padding:32px;' +
    'font:16px/1.6 -apple-system,Segoe UI,Roboto,sans-serif;background:#EEF5F4;color:#0E1F1A">' +
    '<h1 style="color:#0A5A46;font-size:22px">OpenAusBAS is offline</h1>' +
    '<p>This page has not been cached yet. Reconnect to the computer hosting OpenAusBAS ' +
    '(or the internet, if it is hosted online) and reload.</p></body></html>';
  return new Response(body, {
    status: 200,
    headers: { 'Content-Type': 'text/html; charset=utf-8' }
  });
}

/* ------------------------------- install -------------------------------- */

self.addEventListener('install', function (event) {
  event.waitUntil(
    caches.open(PRECACHE_CACHE).then(function (cache) {
      return Promise.all(PRECACHE_URLS.map(function (url) {
        return fetch(url, { cache: 'no-cache' }).then(function (response) {
          if (!isCacheable(response)) return null;
          return cache.put(url, response).catch(function () { return null; });
        }).catch(function () {
          /* Missing optional file (404) or offline: precache is best effort. */
          return null;
        });
      }));
    }).catch(function () { /* no Cache API: the app still runs online */ })
  );
  /* No skipWaiting() on purpose: a running PWA keeps the version it started
   * with, and the new worker activates on the next launch. Mixing a fresh
   * worker with an old page can serve mismatched engine assets. */
});

/* ------------------------------- activate ------------------------------- */

self.addEventListener('activate', function (event) {
  event.waitUntil(
    caches.keys().then(function (keys) {
      return Promise.all(keys.map(function (key) {
        if (key !== PRECACHE_CACHE && key !== RUNTIME_CACHE) {
          return caches.delete(key);
        }
        return null;
      }));
    }).catch(function () { /* ignore */ }).then(function () {
      return self.clients.claim();
    })
  );
});

/* -------------------------------- fetch --------------------------------- */

function cacheFirst(event, request) {
  return caches.match(request).then(function (cached) {
    if (cached) return cached;
    return fetch(request).then(function (response) {
      safePut(event, RUNTIME_CACHE, request, response);
      return response;
    }).catch(function () {
      return new Response('', {
        status: 504,
        statusText: 'Offline',
        headers: { 'Content-Type': 'text/plain' }
      });
    });
  }).catch(function () {
    return fetch(request);
  });
}

function staleWhileRevalidate(event, request) {
  return caches.match(request).then(function (cached) {
    var network = fetch(request).then(function (response) {
      safePut(event, RUNTIME_CACHE, request, response);
      return response;
    }).catch(function () {
      return cached;
    });
    return cached || network;
  }).catch(function () {
    return fetch(request);
  });
}

function networkFirst(event, request) {
  return fetch(request).then(function (response) {
    safePut(event, PRECACHE_CACHE, './', response);
    safePut(event, PRECACHE_CACHE, 'index.html', response);
    return response;
  }).catch(function () {
    return caches.match(request, { ignoreSearch: true }).then(function (cached) {
      if (cached) return cached;
      return caches.match('./', { ignoreSearch: true });
    }).then(function (cached) {
      if (cached) return cached;
      return caches.match('index.html', { ignoreSearch: true });
    }).then(function (cached) {
      return cached || offlineResponse();
    });
  });
}

self.addEventListener('fetch', function (event) {
  var request = event.request;

  /* Only GET, only same-origin. POSTs, websockets, media range requests and
   * anything on another host go straight to the network. */
  if (request.method !== 'GET') return;

  var url;
  try {
    url = new URL(request.url);
  } catch (e) {
    return;
  }
  if (url.origin !== self.location.origin) return;
  if (isServiceWorkerFile(url)) return; /* always revalidate sw.js itself */

  /* Chrome quirk: "only-if-cached" with a non same-origin mode throws. */
  if (request.cache === 'only-if-cached' && request.mode !== 'same-origin') return;

  var isNavigation = request.mode === 'navigate' ||
      request.destination === 'document' ||
      (request.headers.get('accept') || '').indexOf('text/html') !== -1;

  if (isNavigation) {
    event.respondWith(networkFirst(event, request));
  } else if (isMutable(url)) {
    event.respondWith(staleWhileRevalidate(event, request));
  } else {
    event.respondWith(cacheFirst(event, request));
  }
});

/* Let the page ask a freshly installed worker to take over when the person
 * accepts a new app version (the in-app update prompt), and let it clear stale
 * caches before the reload so the next page load gets the new build. */
self.addEventListener('message', function (event) {
  var data = event.data;
  var type = data && typeof data === 'object' ? data.type : data;
  if (type === 'skip-waiting' || type === 'SKIP_WAITING') {
    self.skipWaiting();
  } else if (type === 'clear-caches' || type === 'BAS_MATE_CLEAR_CACHES') {
    var clearing = caches.keys().then(function (keys) {
      return Promise.all(keys.map(function (key) {
        return caches.delete(key);
      }));
    }).catch(function () { /* no Cache API */ });
    if (event.waitUntil) event.waitUntil(clearing);
  }
});
