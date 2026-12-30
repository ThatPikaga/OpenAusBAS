// OpenAusBAS web bootstrap.
//
// This file is a template: `flutter build web` substitutes the two placeholder
// lines below before copying it to build/web/flutter_bootstrap.js - the first
// becomes the Flutter web loader (flutter.js), the second becomes the
// engine/renderer build configuration JSON. Do not repeat those placeholder
// tokens anywhere else in this file: every occurrence is substituted.
//
// We build with --pwa-strategy=none, so Flutter does not generate its own
// service worker. Caching is owned by web/sw.js (registered from index.html),
// which is why the loader is told not to register one: in the current loader
// API that is `serviceWorkerSettings: null`; it is the modern spelling of the
// older `serviceWorker: { serviceWorkerVersion: null }`.
{{flutter_js}}
{{flutter_build_config}}

(function () {
  'use strict';

  if (!window._flutter || !window._flutter.loader) {
    if (window.basMateShowStartError) {
      window.basMateShowStartError('The Flutter loader was not injected into flutter_bootstrap.js.');
    }
    return;
  }

  function fail(error) {
    if (window.console && console.error) {
      console.error('OpenAusBAS: engine failed to start', error);
    }
    if (window.basMateShowStartError) {
      window.basMateShowStartError(error && (error.message || String(error)) || '');
    }
  }

  window._flutter.loader.load({
    // No service worker from Flutter in either loader spelling: Flutter 3.50
    // reads serviceWorkerSettings, older releases read serviceWorker. Both
    // null means "do not register a worker" (web/sw.js is registered by
    // index.html instead).
    serviceWorkerSettings: null,
    serviceWorker: null,
    onEntrypointLoaded: async function (engineInitializer) {
      try {
        var appRunner = await engineInitializer.initializeEngine();
        await appRunner.runApp();
        // Flutter dispatches 'flutter-first-frame' when the first frame paints;
        // index.html fades out the branded loading screen on that event. This
        // timer is a safety net in case the event was missed.
        if (window.basMateFirstFrameReady) {
          window.setTimeout(window.basMateFirstFrameReady, 1200);
        }
      } catch (error) {
        fail(error);
      }
    }
  });
})();
