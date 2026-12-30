/// Desktop / no-engine implementation of the receipt OCR facade.
///
/// Android and the web build pick a real engine through the conditional export
/// in `ocr.dart`. Everywhere else (Linux desktop, or a test VM) there is no text
/// recogniser, so this module reports that honestly instead of throwing.
///
/// It also holds the two small, platform-free text helpers that both engines
/// share (`normaliseOcrText`, `normaliseConfidence`). Keeping them here means
/// they can be unit tested on the VM, which neither native engine file can be.
library;

import 'package:flutter/foundation.dart';

import '../models.dart';

/// There is no on-device OCR engine on this platform.
const bool kReceiptOcrSupported = false;

/// Name shown in the UI when there is no engine.
const String receiptOcrEngineName = 'Not available on this device';

/// Always false: nothing can read a receipt here.
Future<bool> get receiptOcrAvailable async => false;

/// Returns an empty result with a warning; it never throws.
///
/// [onProgress] is accepted for signature parity with the real engines and is
/// ignored.
Future<OcrResult> readReceiptText(
  ReceiptImage image, {
  void Function(double progress)? onProgress,
}) async {
  return const OcrResult(
    text: '',
    warnings: ['Reading receipts needs the Android app or the web app'],
  );
}

// ---------------------------------------------------------------------------
// Shared pure helpers
// ---------------------------------------------------------------------------

/// Tidies raw engine output into the shape the receipt parser expects.
///
/// Both engines are noisy in different ways, so this is intentionally
/// mechanical: unify line endings, turn form feeds and NULs into breaks, strip
/// trailing whitespace on each line, collapse runs of blank lines to one, and
/// trim the whole thing. It never throws and never changes the reading order.
@visibleForTesting
String normaliseOcrText(String raw) {
  if (raw.isEmpty) return '';
  var text = raw.replaceAll('\r\n', '\n').replaceAll('\r', '\n');
  text = text.replaceAll('\u000C', '\n');
  text = text.replaceAll('\u0000', '');
  final lines = <String>[];
  var previousBlank = false;
  for (final line in text.split('\n')) {
    final trimmed = line.replaceAll(RegExp(r'[ \t]+$'), '');
    final blank = trimmed.trim().isEmpty;
    if (blank) {
      if (previousBlank) continue;
      previousBlank = true;
      lines.add('');
    } else {
      previousBlank = false;
      lines.add(trimmed);
    }
  }
  return lines.join('\n').trim();
}

/// Converts an engine confidence to the 0..1 range [OcrResult] uses.
///
/// Tesseract reports 0..100; anything at or below 1 is assumed to be already
/// normalised. Missing, NaN and infinite values become null (unknown).
@visibleForTesting
double? normaliseConfidence(num? value) {
  if (value == null) return null;
  final confidence = value.toDouble();
  if (confidence.isNaN || confidence.isInfinite) return null;
  final scaled = confidence > 1 ? confidence / 100 : confidence;
  if (scaled < 0) return 0;
  if (scaled > 1) return 1;
  return scaled;
}
