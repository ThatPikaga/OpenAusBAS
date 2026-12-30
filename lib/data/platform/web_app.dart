/// Adds an "Install on this phone" action to the web build. Native builds
/// report that there is nothing to install, so the caller can hide the row.
library;

export 'web_app_io.dart' if (dart.library.js_interop) 'web_app_web.dart';
