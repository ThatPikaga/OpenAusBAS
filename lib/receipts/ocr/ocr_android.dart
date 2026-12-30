/// Android implementation of receipt OCR: Google ML Kit Text Recognition v2.
///
/// ML Kit's Dart API only takes a file path, so the receipt bytes are written
/// to a temporary file first (this file compiles for Android only, which is why
/// it may use `dart:io`). The recogniser is always closed and the file is always
/// deleted, even when recognition fails.
library;

// The two pure helpers live in ocr_fallback.dart so they can run in a VM test;
// they are deliberately shared by the real engines.
// ignore_for_file: invalid_use_of_visible_for_testing_member

import 'dart:io';
import 'dart:math' as math;

import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';
import 'package:flutter/widgets.dart';
import 'package:google_mlkit_text_recognition/google_mlkit_text_recognition.dart';
import 'package:path_provider/path_provider.dart';

import '../models.dart';
import 'ocr_fallback.dart' show normaliseOcrText;

/// ML Kit bundles the Latin model in the APK, so it works offline.
const bool kReceiptOcrSupported = true;

/// Shown next to the scan button.
const String receiptOcrEngineName = 'ML Kit (on device)';

/// True on a real Android device; false on the desktop and in tests, where the
/// facade falls back to the same honest no-op as `ocr_fallback.dart`.
Future<bool> get receiptOcrAvailable async => _isAndroid;

bool get _isAndroid {
  if (kIsWeb) return false;
  try {
    return Platform.isAndroid;
  } catch (_) {
    return false;
  }
}

/// One ML Kit text block reduced to its position on the page.
typedef OcrBlockBox = ({String text, double top, double left, double height});

/// Reads the receipt photograph, returning the recognised text in reading
/// order with the line breaks ML Kit found.
///
/// [onProgress] is accepted for signature parity with the web engine; ML Kit
/// does not report progress, so it is ignored.
Future<OcrResult> readReceiptText(
  ReceiptImage image, {
  void Function(double progress)? onProgress,
}) async {
  if (!_isAndroid) {
    return _unsupportedResult;
  }
  if (image.bytes.isEmpty) {
    return const OcrResult(text: '', warnings: ['The receipt image was empty']);
  }

  _ensureBinding();

  File? temporary;
  TextRecognizer? recognizer;
  try {
    final directory = await getTemporaryDirectory();
    temporary = File(
      '${directory.path}/bas_mate_receipt_'
      '${DateTime.now().microsecondsSinceEpoch}.jpg',
    );
    await temporary.writeAsBytes(image.bytes, flush: true);

    recognizer = TextRecognizer(script: TextRecognitionScript.latin);
    final recognised = await recognizer.processImage(
      InputImage.fromFilePath(temporary.path),
    );

    final blocks = <OcrBlockBox>[
      for (final block in recognised.blocks)
        (
          text: block.text,
          top: block.boundingBox.top,
          left: block.boundingBox.left,
          height: block.boundingBox.height,
        ),
    ];
    var text = orderOcrBlocks(blocks).join('\n');
    if (text.isEmpty) {
      // Some builds return only the flat text with no blocks; use it rather
      // than losing a readable receipt.
      text = normaliseOcrText(recognised.text);
    }
    if (text.isEmpty) {
      return const OcrResult(
        text: '',
        warnings: ['No text found — try again with more light'],
      );
    }
    onProgress?.call(1);
    return OcrResult(text: text);
  } on MissingPluginException {
    // Reached on the desktop (and on a stripped build) where the native
    // channel does not exist. A warning keeps the scan flow usable.
    return _unsupportedResult;
  } on PlatformException catch (error) {
    return OcrResult(
      text: '',
      warnings: ['Text recognition failed: ${_platformMessage(error)}'],
    );
  } catch (error) {
    return OcrResult(text: '', warnings: ['Text recognition failed: $error']);
  } finally {
    if (recognizer != null) {
      try {
        await recognizer.close();
      } catch (_) {
        // Closing is best effort; the result is already on its way out.
      }
    }
    if (temporary != null) {
      try {
        if (temporary.existsSync()) temporary.deleteSync();
      } catch (_) {
        // A leftover file in the scratch folder is harmless.
      }
    }
  }
}

const OcrResult _unsupportedResult = OcrResult(
  text: '',
  warnings: ['Reading receipts needs the Android app or the web app'],
);

String _platformMessage(PlatformException error) {
  final message = error.message?.trim();
  if (message != null && message.isNotEmpty) return message;
  return error.code;
}

/// The plugin needs the Flutter binding for its method channel. Calling it
/// before `main` has initialised the binding must not crash, so the failure is
/// swallowed and the missing-plugin path handles the rest.
void _ensureBinding() {
  try {
    WidgetsFlutterBinding.ensureInitialized();
  } catch (_) {
    // Nothing to do; processImage will report the missing plugin if needed.
  }
}

/// Puts ML Kit's blocks into human reading order and returns their text.
///
/// ML Kit usually returns blocks in reading order already, but its ordering is
/// by detection, and photos of crumpled receipts come back jumbled. Blocks are
/// sorted by vertical position, grouped into a line using the first block's
/// height as a tolerance, then sorted left-to-right within the line.
@visibleForTesting
List<String> orderOcrBlocks(List<OcrBlockBox> blocks) {
  if (blocks.isEmpty) return const [];
  final sorted = [...blocks]
    ..sort((a, b) {
      final vertical = a.top.compareTo(b.top);
      if (vertical != 0) return vertical;
      return a.left.compareTo(b.left);
    });

  final lines = <List<OcrBlockBox>>[];
  for (final block in sorted) {
    if (lines.isEmpty) {
      lines.add([block]);
      continue;
    }
    final current = lines.last;
    final reference = current.first;
    final tolerance = math.max(4.0, reference.height * 0.6);
    if ((block.top - reference.top).abs() <= tolerance) {
      current.add(block);
    } else {
      lines.add([block]);
    }
  }

  final ordered = <String>[];
  for (final line in lines) {
    line.sort((a, b) => a.left.compareTo(b.left));
    for (final block in line) {
      final text = normaliseOcrText(block.text);
      if (text.isNotEmpty) ordered.add(text);
    }
  }
  return ordered;
}
