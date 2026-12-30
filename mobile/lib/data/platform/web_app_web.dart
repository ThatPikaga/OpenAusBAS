/// Browser build: reads the install state that `web/index.html` exposes and
/// calls the saved `beforeinstallprompt` event.
library;

import 'dart:js_interop';

import 'package:web/web.dart' as web;

@JS('basMateInstallAvailable')
external bool? get _installAvailable;

@JS('basMateIsStandalone')
external bool? get _standalone;

@JS('basMatePromptInstall')
external JSPromise<JSString>? get _promptInstall;

const bool webAppHosted = true;

bool get webAppStandalone => _standalone ?? false;

bool get webAppInstallAvailable => _installAvailable ?? false;

String? get webAppOrigin {
  final origin = web.window.location.origin;
  return origin.isEmpty || origin == 'null' ? null : origin;
}

/// Resolves to 'accepted', 'dismissed' or 'unavailable'.
Future<String> promptWebInstall() async {
  final prompt = _promptInstall;
  if (prompt == null) return 'unavailable';
  try {
    final result = await prompt.toDart;
    return result.toDart;
  } on Object {
    return 'dismissed';
  }
}

/// Opens the browser's own install help when the prompt is not available
/// (iOS Safari, Firefox, or Chrome after the prompt was dismissed).
Future<void> openInstallHelp() async {
  web.window.open(
    'https://support.google.com/chrome/answer/9658361',
    '_blank',
  );
}
