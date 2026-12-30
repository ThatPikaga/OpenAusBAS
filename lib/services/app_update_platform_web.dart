/// Browser build: fetch `version.json` relative to the page (so a sub-path
/// deployment like `/OpenAusBAS.mobile/` works), bypassing every cache.
library;

import 'dart:js_interop';

import 'package:web/web.dart' as web;

Future<String?> fetchDeployedVersionJson() async {
  try {
    final cacheBuster = DateTime.now().microsecondsSinceEpoch;
    final response = await web.window
        .fetch(
          'version.json?t=$cacheBuster'.toJS,
          web.RequestInit(cache: 'no-store', credentials: 'same-origin'),
        )
        .toDart;
    if (!response.ok) return null;
    return (await response.text().toDart).toDart;
  } catch (_) {
    return null;
  }
}

Future<void> activateDeployedUpdate() async {
  try {
    final container = web.window.navigator.serviceWorker;
    final registration = await container.getRegistration().toDart;
    if (registration != null) {
      try {
        await registration.update().toDart;
      } catch (_) {
        // Offline or the server is briefly unavailable: still clear caches and
        // reload so the next online visit picks up the new build.
      }
      final waiting = registration.waiting;
      if (waiting != null) {
        waiting.postMessage('SKIP_WAITING'.toJS);
        await Future<void>.delayed(const Duration(milliseconds: 180));
      }
    }
    final keys = (await web.window.caches.keys().toDart).toDart;
    for (final key in keys) {
      await web.window.caches.delete(key.toDart).toDart;
    }
    await Future<void>.delayed(const Duration(milliseconds: 60));
  } catch (_) {
    // Even without service worker support, a reload still picks up the update.
  }
  web.window.location.reload();
}
