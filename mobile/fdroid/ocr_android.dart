/// F-Droid Android receipt OCR: Tesseract (open source) on the device.
///
/// Uses the bundled `tesseract_ocr` plugin and the packaged English trained
/// data; nothing is sent to the network. The plugin copies the trained data
/// from assets to the app's documents directory on first use.
library;

// The pure helpers live in ocr_fallback.dart so they can run in a VM test;
// they are deliberately shared by the real engines.
// ignore_for_file: invalid_use_of_visible_for_testing_member

import 'dart:io';
import 'dart:math' as math;

import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';
import 'package:flutter/widgets.dart';
import 'package:path_provider/path_provider.dart';
import 'package:tesseract_ocr/ocr_engine_config.dart';
import 'package:tesseract_ocr/tesseract_ocr.dart';

import '../models.dart';
import 'ocr_fallback.dart' show normaliseOcrText;

const bool kReceiptOcrSupported = true;
const String receiptOcrEngineName = 'Tesseract (on device)';

Future<bool> get receiptOcrAvailable async => _isAndroid;

bool get _isAndroid {
  if (kIsWeb) return false;
  try {
    return Platform.isAndroid;
  } catch (_) {
    return false;
  }
}

typedef OcrBlockBox = ({String text, double top, double left, double height});

Future<OcrResult> readReceiptText(
  ReceiptImage image, {
  void Function(double progress)? onProgress,
}) async {
  if (!_isAndroid) {
    return const OcrResult(
      text: '',
      warnings: ['Reading receipts needs the Android app or the web app'],
    );
  }
  if (image.bytes.isEmpty) {
    return const OcrResult(text: '', warnings: ['The receipt image was empty']);
  }
  _ensureBinding();
  File? temporary;
  try {
    final directory = await getTemporaryDirectory();
    temporary = File(
      '${directory.path}/openausbas_receipt_'
      '${DateTime.now().microsecondsSinceEpoch}.jpg',
    );
    await temporary.writeAsBytes(image.bytes, flush: true);
    onProgress?.call(0.2);
    final raw = await TesseractOcr.extractText(
      temporary.path,
      config: OCRConfig(language: 'eng', engine: OCREngine.tesseract),
    );
    onProgress?.call(0.9);
    final text = normaliseOcrText(raw);
    if (text.isEmpty) {
      return const OcrResult(
        text: '',
        warnings: ['No text found — try again with more light'],
      );
    }
    onProgress?.call(1);
    return OcrResult(text: text);
  } on MissingPluginException {
    return const OcrResult(
      text: '',
      warnings: ['Reading receipts needs the Android app or the web app'],
    );
  } on PlatformException catch (error) {
    final message = error.message?.trim();
    return OcrResult(
      text: '',
      warnings: [
        'Text recognition failed: '
        '${message != null && message.isNotEmpty ? message : error.code}',
      ],
    );
  } catch (error) {
    return OcrResult(text: '', warnings: ['Text recognition failed: $error']);
  } finally {
    if (temporary != null) {
      try {
        if (temporary.existsSync()) temporary.deleteSync();
      } catch (_) {
        // A leftover file in the scratch folder is harmless.
      }
    }
  }
}

void _ensureBinding() {
  try {
    WidgetsFlutterBinding.ensureInitialized();
  } catch (_) {
    // Nothing to do; recognition will report a missing plugin if needed.
  }
}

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
