#!/usr/bin/env node
/*
 * Contract tests for web/sw.js, without a browser.
 *
 *   node tools/test-sw.mjs
 *
 * Stubs the service-worker globals (self, caches, fetch, Response) just enough
 * to run the real sw.js and assert that:
 *   - install() survives 404s and network failures (precache is best effort),
 *   - activate() deletes old caches and claims clients,
 *   - navigations are network-first and fall back to the cached shell offline,
 *   - other assets are served cache-first, cross-origin/POST are untouched.
 *
 * Kept dependency free so it runs anywhere Node does.
 */

import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';

let assertionCount = 0;

function ok(...args) {
  assertionCount += 1;
  return assert.ok(...args);
}

function equal(...args) {
  assertionCount += 1;
  return assert.equal(...args);
}

function deepEqual(...args) {
  assertionCount += 1;
  return assert.deepEqual(...args);
}

const ROOT = path.resolve(import.meta.dirname, '..');
const SW_PATH = path.join(ROOT, 'web', 'sw.js');
const ORIGIN = 'https://bas-mate.test';
const SCOPE = `${ORIGIN}/`;

// --- stub Cache API ---------------------------------------------------------

const cachesByName = new Map();

function absolute(input) {
  if (typeof input === 'string') return new URL(input, SCOPE).href;
  if (input && typeof input.url === 'string') return input.url;
  return String(input);
}

function makeCache(name) {
  const store = new Map();
  const cache = {
    name,
    store,
    async put(request, response) {
      store.set(absolute(request), response);
      return undefined;
    },
    async match(request) {
      const hit = store.get(absolute(request));
      // The real Cache API hands back a fresh response each time.
      return hit ? hit.clone() : undefined;
    },
  };
  cachesByName.set(name, cache);
  return cache;
}

const caches = {
  async open(name) {
    return cachesByName.get(name) || makeCache(name);
  },
  async keys() {
    return [...cachesByName.keys()];
  },
  async delete(name) {
    return cachesByName.delete(name);
  },
  async match(request) {
    for (const cache of cachesByName.values()) {
      const hit = cache.store.get(absolute(request));
      if (hit) return hit.clone();
    }
    return undefined;
  },
};

// --- stub fetch -------------------------------------------------------------

let offline = false;
const failUrls = new Set();
const missingUrls = new Set();
let fetchCalls = 0;

globalThis.fetch = async (input) => {
  fetchCalls += 1;
  const url = absolute(input);
  if (offline) throw new TypeError('Failed to fetch');
  if (failUrls.has(url)) throw new TypeError('Failed to fetch');
  if (missingUrls.has(url)) {
    return new Response('not found', { status: 404, headers: { 'Content-Type': 'text/plain' } });
  }
  return new Response(`body of ${url}`, {
    status: 200,
    headers: { 'Content-Type': 'text/plain' },
  });
};

// --- stub service worker global --------------------------------------------

const listeners = new Map();
const claimed = [];

globalThis.self = {
  location: { origin: ORIGIN, href: `${SCOPE}sw.js` },
  registration: { scope: SCOPE },
  clients: {
    async claim() {
      claimed.push(true);
    },
  },
  skipWaiting() {
    throw new Error('install/activate must not skipWaiting()');
  },
  addEventListener(type, handler) {
    listeners.set(type, handler);
  },
};

globalThis.caches = caches;

// Load the real service worker source into this context.
vm.runInThisContext(fs.readFileSync(SW_PATH, 'utf8'), { filename: SW_PATH });

const handlerFor = (type) => {
  const handler = listeners.get(type);
  ok(handler, `sw.js must register a "${type}" listener`);
  return handler;
};

async function runLifecycleEvent(type) {
  let promise;
  handlerFor(type)({
    waitUntil(value) {
      promise = value;
    },
  });
  ok(promise, `${type} handler must call event.waitUntil()`);
  await promise;
}

// Prime the precache with a mostly-failing network: one 404, one thrown error,
// the rest working. install() must still resolve.
missingUrls.add(`${SCOPE}assets/rules.json`);
failUrls.add(`${SCOPE}sqlite3.wasm`);

await runLifecycleEvent('install');

const precache = cachesByName.get('bas-mate-v1-precache');
ok(precache, 'install must create the versioned precache cache');
ok(
  precache.store.has(`${SCOPE}index.html`),
  'install must cache index.html when it can be fetched',
);
ok(
  precache.store.has(`${SCOPE}manifest.json`),
  'install must cache manifest.json when it can be fetched',
);
ok(
  !precache.store.has(`${SCOPE}assets/rules.json`),
  'a 404 during precache must be skipped, not stored',
);
ok(
  !precache.store.has(`${SCOPE}sqlite3.wasm`),
  'a network error during precache must be skipped, not stored',
);

// A stale cache from an older version.
cachesByName.set('bas-mate-v0-precache', { store: new Map() });

await runLifecycleEvent('activate');
ok(!cachesByName.has('bas-mate-v0-precache'), 'activate must delete old caches');
equal(claimed.length, 1, 'activate must call clients.claim()');
ok(cachesByName.has('bas-mate-v1-precache'), 'activate must keep the current precache');
deepEqual(
  [...cachesByName.keys()].filter((name) => name !== 'bas-mate-v1-precache'),
  [],
  'activate must leave only caches belonging to the current version',
);

// --- fetch: navigations -----------------------------------------------------

function fetchEvent(request) {
  let responded;
  let respondWithCalled = false;
  const pending = [];
  handlerFor('fetch')({
    request,
    respondWith(value) {
      respondWithCalled = true;
      responded = value;
    },
    waitUntil(value) {
      pending.push(Promise.resolve(value));
    },
  });
  return {
    get respondWithCalled() {
      return respondWithCalled;
    },
    response: responded,
    async settled() {
      await responded;
      await Promise.all(pending);
    },
  };
}

const navRequest = {
  url: `${SCOPE}?screen=bas`,
  method: 'GET',
  mode: 'navigate',
  destination: 'document',
  headers: new Headers({ accept: 'text/html' }),
};

offline = false;
const onlineNav = fetchEvent(navRequest);
ok(onlineNav.respondWithCalled, 'navigations must be handled by the worker');
const onlineResponse = await onlineNav.response;
equal(onlineResponse.status, 200, 'online navigation returns the network response');

// The navigation response is stored for offline use.
offline = true;
const offlineNav = fetchEvent(navRequest);
const offlineResponse = await offlineNav.response;
equal(offlineResponse.status, 200, 'offline navigation must return a cached page');
ok(
  (await offlineResponse.text()).includes('bas-mate.test'),
  'offline navigation must fall back to a cached copy of the app shell',
);

// --- fetch: cache-first assets ---------------------------------------------

const assetRequest = {
  url: `${SCOPE}canvaskit/canvaskit.wasm`,
  method: 'GET',
  mode: 'cors',
  destination: 'text',
  headers: new Headers(),
};

offline = false;
const firstAsset = fetchEvent(assetRequest);
const firstAssetResponse = await firstAsset.response;
equal(await firstAssetResponse.text(), `body of ${assetRequest.url}`);
await firstAsset.settled();
ok(
  cachesByName.get('bas-mate-v1-runtime').store.has(assetRequest.url),
  'a successful asset fetch must fill the runtime cache',
);

offline = true;
const secondAsset = await fetchEvent(assetRequest).response;
equal(await secondAsset.text(), `body of ${assetRequest.url}`, 'assets are cache-first');

// Stable-named entrypoints (main.dart.js) are stale-while-revalidate: cached
// copy served immediately, refreshed in the background when online.
const mutableRequest = { ...assetRequest, url: `${SCOPE}main.dart.js` };
offline = false;
const mutableFirst = fetchEvent(mutableRequest);
equal(await (await mutableFirst.response).text(), `body of ${mutableRequest.url}`);
await mutableFirst.settled();

offline = true;
equal(
  await (await fetchEvent(mutableRequest).response).text(),
  `body of ${mutableRequest.url}`,
  'main.dart.js is served from the cache when offline',
);

// A failed first-time asset fetch becomes a 504 instead of a rejection.
const coldRequest = { ...assetRequest, url: `${SCOPE}canvaskit/skwasm.wasm` };
const coldResponse = await fetchEvent(coldRequest).response;
equal(coldResponse.status, 504, 'uncached asset + offline gives a 504, not a crash');

// Precached files (from install) are available even before any fetch happened.
offline = true;
const precached = fetchEvent({
  ...assetRequest,
  url: `${SCOPE}assets/AssetManifest.bin.json`,
});
const precachedResponse = await precached.response;
equal(precachedResponse.status, 200, 'precached assets are available offline');

// --- fetch: things the worker must leave alone ------------------------------

offline = false;

const crossOrigin = fetchEvent({
  url: 'https://example.com/analytics.js',
  method: 'GET',
  mode: 'cors',
  destination: 'script',
  headers: new Headers(),
});
equal(crossOrigin.respondWithCalled, false, 'cross-origin requests are not intercepted');

const post = fetchEvent({
  url: `${SCOPE}upload`,
  method: 'POST',
  mode: 'cors',
  destination: '',
  headers: new Headers(),
});
equal(post.respondWithCalled, false, 'non-GET requests are not intercepted');

const swRequest = fetchEvent({
  url: `${SCOPE}sw.js`,
  method: 'GET',
  mode: 'same-origin',
  destination: 'serviceworker',
  headers: new Headers(),
});
equal(swRequest.respondWithCalled, false, 'sw.js itself is never cached or served');

// --- done -------------------------------------------------------------------

console.log(`sw.js: ${assertionCount} assertions passed`);
