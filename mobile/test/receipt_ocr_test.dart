import 'dart:math' as math;
import 'dart:typed_data';
import 'dart:ui' as ui;

import 'package:bas_mate/receipts/capture.dart' as capture;
import 'package:bas_mate/receipts/models.dart';
import 'package:bas_mate/receipts/ocr/ocr_android.dart' as android;
import 'package:bas_mate/receipts/ocr/ocr_fallback.dart' as fallback;
import 'package:flutter_test/flutter_test.dart';

/// The ML Kit and Tesseract code cannot run in a VM test. What can be tested is
/// everything around them: image preparation and its JPEG encoder, the pure
/// reading-order / text-normalisation helpers, and the desktop no-op engine.
void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  group('prepareReceiptImage', () {
    test('turns a small PNG into a decodable JPEG', () async {
      final source = await _paintedPng(40, 30);

      final image = await capture.prepareReceiptImage(
        source,
        mimeType: 'image/png',
      );

      expect(image.mimeType, 'image/jpeg');
      expect(image.bytes, isNotEmpty);
      expect(image.lengthInBytes, image.bytes.length);
      // SOI ... EOI: a real baseline JPEG, not a PNG renamed.
      expect(image.bytes[0], 0xFF);
      expect(image.bytes[1], 0xD8);
      expect(image.bytes.sublist(image.bytes.length - 2), [0xFF, 0xD9]);

      final decoded = await _decode(image.bytes);
      expect(decoded.width, 40);
      expect(decoded.height, 30);
      decoded.dispose();
    });

    test('downscales a large photo to the 1600 px long edge', () async {
      // Random pixels do not compress in PNG, so the input is much larger than
      // the JPEG the encoder produces. That makes the size assertion mean
      // something.
      final source = await _noisePng(2000, 1400);

      final image = await capture.prepareReceiptImage(source);

      expect(image.mimeType, 'image/jpeg');
      expect(image.bytes, isNotEmpty);
      expect(
        image.bytes.length,
        lessThanOrEqualTo(source.length),
        reason: 'a downscaled JPEG must not be bigger than the original PNG',
      );

      final decoded = await _decode(image.bytes);
      expect(decoded.width, 1600);
      expect(decoded.height, 1120);
      expect(math.max(decoded.width, decoded.height), 1600);
      decoded.dispose();
    });

    test('re-encodes an already-small JPEG as a valid JPEG', () async {
      final rgba = Uint8List(20 * 10 * 4);
      for (var i = 0; i < rgba.length; i += 4) {
        rgba[i] = (i ~/ 4) % 256;
        rgba[i + 1] = 128;
        rgba[i + 2] = 64;
        rgba[i + 3] = 255;
      }
      final jpeg = capture.encodeJpegRgba(rgba, 20, 10);

      final image = await capture.prepareReceiptImage(
        jpeg,
        mimeType: 'image/jpeg',
      );

      expect(image.mimeType, 'image/jpeg');
      expect(image.bytes[0], 0xFF);
      expect(image.bytes[1], 0xD8);
      final decoded = await _decode(image.bytes);
      expect(decoded.width, 20);
      expect(decoded.height, 10);
      decoded.dispose();
    });

    test('rejects an empty image', () async {
      expect(
        () => capture.prepareReceiptImage(Uint8List(0)),
        throwsA(isA<capture.ReceiptCaptureException>()),
      );
    });

    test('rejects bytes that are not an image', () async {
      expect(
        () => capture.prepareReceiptImage(
          Uint8List.fromList('not an image'.codeUnits),
        ),
        throwsA(isA<capture.ReceiptCaptureException>()),
      );
    });
  });

  group('JPEG encoder', () {
    test('writes a decodable 8x8 JPEG', () async {
      final rgba = Uint8List(8 * 8 * 4);
      for (var y = 0; y < 8; y++) {
        for (var x = 0; x < 8; x++) {
          final i = (y * 8 + x) * 4;
          rgba[i] = x * 32;
          rgba[i + 1] = y * 32;
          rgba[i + 2] = 128;
          rgba[i + 3] = 255;
        }
      }

      final jpeg = capture.encodeJpegRgba(rgba, 8, 8, quality: 80);

      expect(jpeg[0], 0xFF);
      expect(jpeg[1], 0xD8);
      final decoded = await _decode(jpeg);
      expect(decoded.width, 8);
      expect(decoded.height, 8);
      decoded.dispose();
    });
  });

  group('fitWithin', () {
    test('scales the long edge down without upscaling', () {
      expect(capture.fitWithin(4000, 3000, 1600), (width: 1600, height: 1200));
      expect(capture.fitWithin(1200, 1800, 1600), (width: 1067, height: 1600));
      expect(capture.fitWithin(800, 600, 1600), (width: 800, height: 600));
      expect(capture.fitWithin(4000, 4000, 1600), (width: 1600, height: 1600));
    });
  });

  group('fallback OCR engine', () {
    test('reports that there is no engine', () async {
      expect(fallback.kReceiptOcrSupported, isFalse);
      expect(fallback.receiptOcrEngineName, isNotEmpty);
      expect(await fallback.receiptOcrAvailable, isFalse);
    });

    test('returns empty text and a warning instead of throwing', () async {
      final result = await fallback.readReceiptText(
        ReceiptImage(bytes: _emptyBytes),
      );

      expect(result.text, isEmpty);
      expect(result.isEmpty, isTrue);
      expect(result.confidence, isNull);
      expect(result.warnings, hasLength(1));
      expect(result.warnings.single, contains('Android app'));
    });

    test('accepts an optional progress callback without calling it', () async {
      final calls = <double>[];
      final result = await fallback.readReceiptText(
        ReceiptImage(bytes: _emptyBytes),
        onProgress: calls.add,
      );

      expect(result.warnings, isNotEmpty);
      expect(calls, isEmpty);
    });
  });

  group('normaliseOcrText', () {
    test('normalises line endings, form feeds and blank runs', () {
      expect(
        fallback.normaliseOcrText('TOTAL 4.50  \r\n\r\n\r\nGST 0.41\u000C'),
        'TOTAL 4.50\n\nGST 0.41',
      );
    });

    test('strips trailing whitespace and NUL characters', () {
      expect(fallback.normaliseOcrText('A\u0000B  \nC\t '), 'AB\nC');
    });

    test('returns empty text for empty or whitespace input', () {
      expect(fallback.normaliseOcrText(''), isEmpty);
      expect(fallback.normaliseOcrText('   \n\t\n'), isEmpty);
    });

    test('preserves a single blank line between blocks', () {
      expect(
        fallback.normaliseOcrText('WOOLWORTHS\n\nABN 51 824 753 556'),
        'WOOLWORTHS\n\nABN 51 824 753 556',
      );
    });
  });

  group('normaliseConfidence', () {
    test('converts Tesseract percentages to 0..1', () {
      expect(fallback.normaliseConfidence(87.5), closeTo(0.875, 1e-9));
      expect(fallback.normaliseConfidence(100), 1.0);
      expect(fallback.normaliseConfidence(0), 0.0);
    });

    test('leaves already-normalised values alone', () {
      expect(fallback.normaliseConfidence(0.42), closeTo(0.42, 1e-9));
      expect(fallback.normaliseConfidence(1), 1.0);
    });

    test('returns null for missing or impossible values', () {
      expect(fallback.normaliseConfidence(null), isNull);
      expect(fallback.normaliseConfidence(double.nan), isNull);
      expect(fallback.normaliseConfidence(double.infinity), isNull);
    });

    test('clamps out-of-range values', () {
      expect(fallback.normaliseConfidence(150), 1.0);
      expect(fallback.normaliseConfidence(-5), 0.0);
    });
  });

  group('ML Kit block ordering', () {
    test('sorts blocks into lines, top to bottom then left to right', () {
      final blocks = <android.OcrBlockBox>[
        (text: 'RIGHT', top: 10, left: 100, height: 12),
        (text: 'BOTTOM', top: 60, left: 0, height: 12),
        (text: '   ', top: 11, left: 200, height: 12),
        (text: 'LEFT', top: 12, left: 0, height: 12),
      ];

      expect(android.orderOcrBlocks(blocks), ['LEFT', 'RIGHT', 'BOTTOM']);
    });

    test('keeps line breaks inside one block', () {
      final blocks = <android.OcrBlockBox>[
        (text: 'LINE ONE\nLINE TWO ', top: 0, left: 0, height: 20),
      ];

      expect(android.orderOcrBlocks(blocks), ['LINE ONE\nLINE TWO']);
    });

    test('handles an empty page', () {
      expect(android.orderOcrBlocks(const []), isEmpty);
    });
  });

  group('native engine on a non-Android host', () {
    test(
      'reports unavailable and returns a warning instead of throwing',
      () async {
        expect(await android.receiptOcrAvailable, isFalse);

        final result = await android.readReceiptText(
          ReceiptImage(bytes: _emptyBytes),
        );

        expect(result.text, isEmpty);
        expect(result.warnings.single, contains('Android app'));
      },
    );
  });
}

final Uint8List _emptyBytes = Uint8List(0);

/// A small PNG drawn with `dart:ui` (no external fixtures, no extra packages).
Future<Uint8List> _paintedPng(int width, int height) async {
  final recorder = ui.PictureRecorder();
  final canvas = ui.Canvas(recorder);
  canvas.drawRect(
    ui.Rect.fromLTWH(0, 0, width.toDouble(), height.toDouble()),
    ui.Paint()..color = const ui.Color(0xFF336699),
  );
  canvas.drawRect(
    const ui.Rect.fromLTWH(2, 3, 10, 8),
    ui.Paint()..color = const ui.Color(0xFFFFCC00),
  );
  final picture = recorder.endRecording();
  final image = await picture.toImage(width, height);
  picture.dispose();
  try {
    final data = await image.toByteData(format: ui.ImageByteFormat.png);
    return data!.buffer.asUint8List(data.offsetInBytes, data.lengthInBytes);
  } finally {
    image.dispose();
  }
}

/// A large, incompressible PNG so the JPEG output is meaningfully smaller.
Future<Uint8List> _noisePng(int width, int height) async {
  final pixels = Uint8List(width * height * 4);
  final random = math.Random(7);
  for (var i = 0; i < pixels.length; i += 4) {
    pixels[i] = random.nextInt(256);
    pixels[i + 1] = random.nextInt(256);
    pixels[i + 2] = random.nextInt(256);
    pixels[i + 3] = 255;
  }

  final buffer = await ui.ImmutableBuffer.fromUint8List(pixels);
  final descriptor = ui.ImageDescriptor.raw(
    buffer,
    width: width,
    height: height,
    pixelFormat: ui.PixelFormat.rgba8888,
  );
  ui.Codec? codec;
  ui.Image? image;
  try {
    codec = await descriptor.instantiateCodec();
    final frame = await codec.getNextFrame();
    image = frame.image;
    final data = await image.toByteData(format: ui.ImageByteFormat.png);
    return data!.buffer.asUint8List(data.offsetInBytes, data.lengthInBytes);
  } finally {
    image?.dispose();
    codec?.dispose();
    descriptor.dispose();
    buffer.dispose();
  }
}

Future<ui.Image> _decode(Uint8List bytes) async {
  final codec = await ui.instantiateImageCodec(bytes);
  try {
    final frame = await codec.getNextFrame();
    return frame.image;
  } finally {
    codec.dispose();
  }
}
