/// Public facade for reading the text out of a receipt photo.
///
/// The platform is chosen at compile time:
/// * web (`dart.library.js_interop`) — Tesseract.js in the browser,
/// * native (`dart.library.io`) — Google ML Kit on Android,
/// * anything else — the honest no-op in `ocr_fallback.dart`.
///
/// Every implementation exposes the same four names, so the UI only ever
/// imports this file:
///
/// ```dart
/// if (kReceiptOcrSupported) { ... show the scan button ... }
/// final result = await readReceiptText(image, onProgress: (p) => ...);
/// ```
///
/// Note: Dart cannot tell Android and a Linux desktop apart at compile time
/// (both have `dart:library.io`), so desktop builds resolve to the Android
/// implementation. It reports `receiptOcrAvailable == false` and returns a
/// warning result there; use the async getter, not the const, to decide
/// whether to offer scanning on desktop.
library;

export 'ocr_fallback.dart'
    if (dart.library.io) 'ocr_android.dart'
    if (dart.library.js_interop) 'ocr_web.dart';
