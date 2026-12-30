# AGENT D — On-device receipt capture + OCR (Android ML Kit, browser Tesseract)

Repo: `/home/gabe/Documents/GitHub/BAS Mate` (Flutter, Australian BAS app). Two other agents
and the lead are working in parallel. **You must only create the files listed below.**

## Read first

- `lib/receipts/models.dart` — `ReceiptImage`, `OcrResult`.
- `lib/receipts/receipt_parser.dart` — the text parser (you do not modify it).
- `web/` — the web shell (another agent owns it; do not edit `web/`).

`image_picker` and `google_mlkit_text_recognition` are already in `pubspec.yaml`. Do not add or
remove packages. Flutter: `$HOME/.local/share/dev/flutter/bin`.

## Files you own

```
lib/receipts/capture.dart            # camera/gallery -> ReceiptImage (downscaled JPEG)
lib/receipts/ocr/ocr.dart            # public facade + conditional export
lib/receipts/ocr/ocr_android.dart    # ML Kit Text Recognition v2
lib/receipts/ocr/ocr_web.dart        # Tesseract.js via dart:js_interop
lib/receipts/ocr/ocr_fallback.dart   # desktop/no-op: explains why it cannot read
test/receipt_ocr_test.dart           # tests that can run on the VM
```

Do not touch `lib/receipts/models.dart`, `lib/data/**`, `lib/ui/**`, `pubspec.yaml`, `web/**`,
or `android/**` (see the last section for the one exception you must report to the lead).

## 1. `capture.dart`

```dart
/// Opens the camera (default) or the photo library and returns a downscaled
/// JPEG, or null if the person cancelled.
Future<ReceiptImage?> captureReceipt({bool preferCamera = true});

/// Returns a downscaled receipt image from bytes already in hand (e.g. a
/// dropped file in the browser).
Future<ReceiptImage> prepareReceiptImage(Uint8List bytes, {String mimeType});
```

- Use `image_picker`'s `ImagePicker().pickImage(source: ..., imageQuality: 85, maxWidth: 2000)`.
  Web and Android both support this; `preferCamera` picks `ImageSource.camera`.
- Downscale to a max of 1600 px on the long edge and re-encode as JPEG q≈80 **before** storing,
  because the photo is saved into the ledger file. Use `package:flutter/painting`'s
  `instantiateImageCodec`/`ui.Image` (works on web) — **do not add a new image package** and do
  not import `dart:io`.
- Return `mimeType: 'image/jpeg'`.
- Cancellation must return null, never throw. Catch `PlatformException` (from
  `package:flutter/services.dart`) and rethrow as a clear message: camera permission denied, no
  camera on this device.
- Keep it pure Flutter/`dart:ui` so it compiles for web and Android.

## 2. OCR facade

```dart
// lib/receipts/ocr/ocr.dart
Future<bool> get receiptOcrAvailable;              // is a real engine present?
String get receiptOcrEngineName;                   // 'ML Kit (on device)' / 'Tesseract (in browser)'
Future<OcrResult> readReceiptText(ReceiptImage image);
```

Implement with a conditional export:
`export 'ocr_android.dart' if (dart.library.js_interop) 'ocr_web.dart';`
and a `kReceiptOcrSupported` const so the UI can hide the scan button when there is no engine.
Each implementation must also expose the same names so the conditional export works.

### `ocr_android.dart` — ML Kit

- `google_mlkit_text_recognition`: `TextRecognizer(script: TextRecognitionScript.latin)`,
  `InputImage.fromFilePath(...)` — which needs a file path. Write the bytes to a temp file with
  `path_provider` + `dart:io` **in this file only** (it is compiled for Android only), then delete
  it afterwards. Handle `PlatformException` and always `close()` the recogniser.
- Join `TextBlock`s in reading order, preserving line breaks; confidence: ML Kit does not expose
  one, so return `null`.
- Calling `TextRecognizer` before `WidgetsFlutterBinding.ensureInitialized()` must not crash.
- Guard against `MissingPluginException` (returns an `OcrResult` with a warning).

### `ocr_web.dart` — Tesseract.js, self-hosted

The web shell serves these files from `/tesseract/` (vendored by the other agent):
`tesseract.min.js` (UMD global `Tesseract`), `worker.min.js`, `tesseract-core-simd.wasm.js`,
`tesseract-core.wasm.js`, `eng.traineddata.gz`. Written in Dart via `dart:js_interop`:

```dart
Tesseract.recognize(blobOrDataUrl, 'eng', {
  workerPath: 'tesseract/worker.min.js',
  corePath: 'tesseract/',          // directory, so the library picks simd/plain
  langPath: 'tesseract/',
  gzip: true,
  logger: (m) => ...progress...,
})
```
- Convert the `Uint8List` to a data URL or a Blob; `awaitPromise` on the JS promise with
  `.toDart`; read `result.data.text` and `result.data.confidence`.
- Report progress through an optional `void Function(double progress)?` parameter
  (`readReceiptText(image, onProgress: ...)`) so the UI can show a bar. Progress must be optional
  and must not break the Android implementation (same optional parameter there, ignored).
- If `Tesseract` is undefined (asset missing), return an `OcrResult` warning
  "Text recognition is not available in this browser build" rather than throwing.
- No `dart:io`, no new packages (`package:web` and `dart:js_interop` are fine).

### `ocr_fallback.dart` — desktop/no-op

Returns `OcrResult(text: '', warnings: ['Reading receipts needs the Android app or the web app'])`
and `kReceiptOcrSupported = false`.

## 3. `test/receipt_ocr_test.dart`

The ML Kit and Tesseract code cannot run in a VM test, so test what is testable:

- `prepareReceiptImage` with a tiny in-memory PNG/JPEG produced by `dart:ui` (use
  `PictureRecorder`/`toImage`/`toByteData`), asserting the returned `mimeType` is `image/jpeg`,
  bytes are non-empty and smaller than or equal to the input for a large input.
- The fallback engine: `kReceiptOcrSupported == false`, `readReceiptText` returns a warning and
  empty text, never throws.
- Pure unit test of any helper you add for ordering ML Kit blocks or normalising Tesseract's
  output (extract such logic into small pure functions in each file's `_` helpers exposed with
  `@visibleForTesting`).
- `image_picker` cannot be tested headlessly; do not try.

Run `flutter test test/receipt_ocr_test.dart`, `flutter analyze lib/receipts` and
`flutter build web --release` until green (the web build must keep working — it is how we verify
that the conditional imports are right).

## 4. One thing outside your files

`android/app/src/main/AndroidManifest.xml` probably needs `<uses-permission
android:name="android.permission.CAMERA"/>` and, for ML Kit, no extra permission (it bundles the
model). **Do not edit it** — instead put the exact required change in your final report so the
lead can apply it, and note whether ML Kit needs `minSdkVersion` bumped (the app currently uses
`minSdk 23`; ML Kit text recognition needs 21+, so it should be fine — verify in the plugin's
README if you can).

Commit only your files when done, then report: files, the exact API, test results, whether the web
build still compiles, and the manifest snippet the lead must add.
