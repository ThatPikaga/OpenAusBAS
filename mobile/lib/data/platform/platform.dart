/// Platform services selected at compile time: native files + native SQLite,
/// or browser files (IndexedDB) + SQLite compiled to WebAssembly.
///
/// Every consumer stays platform agnostic:
/// `import '../data/platform/platform.dart';`
library;

export 'platform_io.dart' if (dart.library.js_interop) 'platform_web.dart';
