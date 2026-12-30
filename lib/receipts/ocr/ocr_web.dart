/// Web implementation of receipt OCR: Tesseract.js running in a Web Worker.
///
/// The web shell vendors Tesseract.js under `/tesseract/` (the worker, the WASM
/// core and the English trained data) so nothing leaves the browser. This file
/// talks to the UMD global `Tesseract` through `dart:js_interop`; it contains no
/// `dart:io` and adds no package.
library;

// The two pure helpers live in ocr_fallback.dart so they can run in a VM test;
// they are deliberately shared by the real engines.
// ignore_for_file: invalid_use_of_visible_for_testing_member

import 'dart:convert';
import 'dart:js_interop';
import 'dart:js_interop_unsafe';

import '../models.dart';
import 'ocr_fallback.dart' show normaliseConfidence, normaliseOcrText;

/// Tesseract.js can recognise text in any browser that runs WebAssembly.
const bool kReceiptOcrSupported = true;

/// Shown next to the scan button.
const String receiptOcrEngineName = 'Tesseract (in browser)';

/// True when the vendored script has loaded and published its global.
Future<bool> get receiptOcrAvailable async => _tesseractGlobal != null;

@JS('Tesseract')
external JSObject? get _tesseractGlobal;

extension type _Tesseract(JSObject _) implements JSObject {
  external JSPromise<_RecognisedImage> recognize(
    JSAny image,
    JSString language,
    JSObject options,
  );
}

extension type _RecognisedImage(JSObject _) implements JSObject {
  external _RecognisedData get data;
}

extension type _RecognisedData(JSObject _) implements JSObject {
  external JSAny? get text;
  external JSAny? get confidence;
}

/// Reads the receipt photograph in the browser.
///
/// [onProgress] receives 0..1 as Tesseract's worker reports its progress, so
/// the UI can show a bar over a slow phone.
Future<OcrResult> readReceiptText(
  ReceiptImage image, {
  void Function(double progress)? onProgress,
}) async {
  final tesseract = _tesseractGlobal;
  if (tesseract == null) {
    return const OcrResult(
      text: '',
      warnings: ['Text recognition is not available in this browser build'],
    );
  }
  if (image.bytes.isEmpty) {
    return const OcrResult(text: '', warnings: ['The receipt image was empty']);
  }

  try {
    final options = JSObject()
      ..setProperty('workerPath'.toJS, 'tesseract/worker.min.js'.toJS)
      ..setProperty('corePath'.toJS, 'tesseract/'.toJS)
      ..setProperty('langPath'.toJS, 'tesseract/'.toJS)
      // Keep the worker same-origin: a blob: worker cannot importScripts the
      // core from the site root in every browser.
      ..setProperty('workerBlobURL'.toJS, false.toJS)
      ..setProperty('gzip'.toJS, true.toJS);

    if (onProgress != null) {
      // The logger is called from JS with a `{status, progress}` object.
      options.setProperty(
        'logger'.toJS,
        ((JSObject message) {
          try {
            final value = message.getProperty('progress'.toJS);
            if (value != null && value.isA<JSNumber>()) {
              final progress = (value as JSNumber).toDartDouble;
              if (progress.isFinite) {
                onProgress(progress.clamp(0.0, 1.0));
              }
            }
          } catch (_) {
            // A broken progress callback must never stop recognition.
          }
        }).toJS,
      );
    }

    // A data URL avoids creating and revoking a Blob URL for a one-shot read.
    final dataUrl =
        'data:${image.mimeType};base64,${base64Encode(image.bytes)}';
    final recognised = await _Tesseract(tesseract)
        .recognize(dataUrl.toJS, 'eng'.toJS, options)
        .toDart;

    final data = recognised.data;
    final text = normaliseOcrText(_stringValue(data.text));
    final confidence = normaliseConfidence(_numberValue(data.confidence));
    onProgress?.call(1);

    if (text.isEmpty) {
      return OcrResult(
        text: '',
        confidence: confidence,
        warnings: const ['No text found — try again with more light'],
      );
    }
    return OcrResult(text: text, confidence: confidence);
  } catch (error) {
    return OcrResult(
      text: '',
      warnings: ['Could not read the receipt in this browser: $error'],
    );
  }
}

String _stringValue(JSAny? value) {
  if (value == null) return '';
  if (value.isA<JSString>()) return (value as JSString).toDart;
  return value.toString();
}

double? _numberValue(JSAny? value) {
  if (value == null) return null;
  if (value.isA<JSNumber>()) return (value as JSNumber).toDartDouble;
  return null;
}
