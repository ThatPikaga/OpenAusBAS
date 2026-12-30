/// Handing a generated file to the person: the Android share sheet natively,
/// a normal browser download in the web app. Selected at compile time.
library;

export 'download_io.dart' if (dart.library.js_interop) 'download_web.dart';
