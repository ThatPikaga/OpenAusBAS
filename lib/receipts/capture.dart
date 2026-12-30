/// Camera / photo-library capture and downscaling for receipt photos.
///
/// The photo becomes a [ReceiptImage] that lives inside the `.qbs` ledger, so
/// it is downscaled (long edge at most 1600 px) and re-encoded as a baseline
/// JPEG at quality 80 before it is handed back. Everything here is pure
/// Flutter/`dart:ui` so the same code compiles for Android and for the web
/// build: no `dart:io`, no extra image package.
library;

import 'dart:math' as math;
import 'dart:typed_data';
import 'dart:ui' as ui;

import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';
import 'package:image_picker/image_picker.dart';

import 'models.dart';

/// The longest edge, in pixels, of a receipt image that gets stored.
const int kReceiptImageMaxEdge = 1600;

/// JPEG quality used when re-encoding a downscaled receipt.
const int kReceiptJpegQuality = 80;

/// Thrown when the camera or the photo library could not be opened.
///
/// The message is written for the person holding the phone, so the caller can
/// show `error.toString()` directly.
class ReceiptCaptureException implements Exception {
  final String message;

  const ReceiptCaptureException(this.message);

  @override
  String toString() => message;
}

/// Opens the camera (default) or the photo library and returns a downscaled
/// JPEG, or null if the person cancelled.
///
/// `image_picker` does the platform parts: on Android it already downscales
/// and re-encodes to JPEG (`imageQuality`), on the web it uses a canvas when
/// the browser supports it. Whatever comes back is passed through
/// [prepareReceiptImage] so the long edge and the encoding are guaranteed.
Future<ReceiptImage?> captureReceipt({bool preferCamera = true}) async {
  final picker = ImagePicker();
  final XFile? picked;
  try {
    picked = await picker.pickImage(
      source: preferCamera ? ImageSource.camera : ImageSource.gallery,
      imageQuality: 85,
      maxWidth: 2000,
    );
  } on PlatformException catch (error) {
    throw ReceiptCaptureException(_captureErrorMessage(error));
  }

  // The picker returns null when the person backs out of the camera or the
  // file chooser. That is a normal outcome, not an error.
  if (picked == null) return null;

  final Uint8List bytes;
  try {
    bytes = await picked.readAsBytes();
  } catch (error) {
    throw ReceiptCaptureException('The photo could not be read: $error');
  }
  return prepareReceiptImage(bytes, mimeType: picked.mimeType);
}

/// Returns a downscaled receipt image from bytes already in hand (e.g. a
/// dropped file in the browser).
///
/// The result is always a baseline JPEG: small images are re-encoded, large
/// ones are downscaled first, so what goes into the ledger file is predictable.
Future<ReceiptImage> prepareReceiptImage(
  Uint8List bytes, {
  String? mimeType,
}) async {
  // [mimeType] is advisory only: the bytes themselves decide the format, and
  // every result is re-encoded as JPEG regardless of what the caller claims.
  if (bytes.isEmpty) {
    throw const ReceiptCaptureException('That image was empty.');
  }

  final ui.Image decoded;
  try {
    decoded = await _decode(bytes);
  } catch (_) {
    throw const ReceiptCaptureException(
      'That file is not an image OpenAusBAS can read.',
    );
  }

  final target = fitWithin(decoded.width, decoded.height, kReceiptImageMaxEdge);
  final alreadySmall =
      target.width == decoded.width && target.height == decoded.height;

  // Everything is re-encoded, even an already-small JPEG: the photo is stored
  // in the ledger file, so it is worth one generation of quality to keep the
  // file small.
  try {
    final scaled = alreadySmall
        ? decoded
        : await _resize(decoded, target.width, target.height);
    final raw = await _rgbaBytes(scaled);
    final jpeg = encodeJpegRgba(
      raw,
      scaled.width,
      scaled.height,
      quality: kReceiptJpegQuality,
    );
    if (scaled != decoded) scaled.dispose();
    decoded.dispose();
    return ReceiptImage(bytes: jpeg, mimeType: 'image/jpeg');
  } catch (error) {
    decoded.dispose();
    throw ReceiptCaptureException(
      'That image could not be prepared for storing: $error',
    );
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

Future<ui.Image> _resize(ui.Image image, int width, int height) async {
  final recorder = ui.PictureRecorder();
  final canvas = ui.Canvas(recorder);
  canvas.drawImageRect(
    image,
    ui.Rect.fromLTWH(0, 0, image.width.toDouble(), image.height.toDouble()),
    ui.Rect.fromLTWH(0, 0, width.toDouble(), height.toDouble()),
    ui.Paint()..filterQuality = ui.FilterQuality.medium,
  );
  final picture = recorder.endRecording();
  try {
    return await picture.toImage(width, height);
  } finally {
    picture.dispose();
  }
}

Future<Uint8List> _rgbaBytes(ui.Image image) async {
  ByteData? data;
  try {
    data = await image.toByteData(format: ui.ImageByteFormat.rawStraightRgba);
  } catch (_) {
    data = null;
  }
  data ??= await image.toByteData(format: ui.ImageByteFormat.rawRgba);
  if (data == null) {
    throw StateError('The image pixels could not be read');
  }
  return data.buffer.asUint8List(data.offsetInBytes, data.lengthInBytes);
}

/// Fits [width] x [height] inside a square of [maxEdge], never upscaling.
@visibleForTesting
({int width, int height}) fitWithin(int width, int height, int maxEdge) {
  if (width <= 0 || height <= 0) return (width: 1, height: 1);
  if (maxEdge <= 0) return (width: width, height: height);
  if (width <= maxEdge && height <= maxEdge) {
    return (width: width, height: height);
  }
  if (width >= height) {
    final scaled = (height * maxEdge / width).round();
    return (width: maxEdge, height: scaled < 1 ? 1 : scaled);
  }
  final scaled = (width * maxEdge / height).round();
  return (width: scaled < 1 ? 1 : scaled, height: maxEdge);
}

String _captureErrorMessage(PlatformException error) {
  switch (error.code) {
    case 'camera_access_denied':
      return 'OpenAusBAS does not have permission to use the camera. '
          'Turn the camera permission on for OpenAusBAS in Settings and try '
          'again.';
    case 'photo_access_denied':
      return 'OpenAusBAS does not have permission to read your photos. '
          'Turn the photo permission on for OpenAusBAS in Settings and try '
          'again.';
    case 'no_available_camera':
      return 'This device does not have a camera. Pick a photo from the '
          'library instead.';
    case 'invalid_source':
      return 'This device cannot open the camera or the photo library.';
  }
  final detail = error.message?.trim();
  if (detail != null && detail.isNotEmpty) {
    return 'The camera or photo library could not be opened: $detail';
  }
  return 'The camera or photo library could not be opened.';
}

// ---------------------------------------------------------------------------
// A small baseline JPEG encoder.
//
// `dart:ui` can decode JPEG but can only *encode* PNG, and a PNG of a photo is
// larger than the JPEG it came from — the opposite of what a receipt ledger
// wants. So the downscaled pixels go through this encoder: standard Annex K
// Huffman tables, 4:2:0 chroma subsampling, YCbCr, quality scaling from the
// usual JPEG formula. It is deliberately plain (no fast integer DCT) because a
// receipt is encoded once, not in a loop.
// ---------------------------------------------------------------------------

/// Encodes [width] x [height] RGBA pixels as a baseline JPEG.
///
/// [rgba] is straight (not premultiplied) RGBA, four bytes per pixel.
@visibleForTesting
Uint8List encodeJpegRgba(
  Uint8List rgba,
  int width,
  int height, {
  int quality = kReceiptJpegQuality,
}) {
  if (width <= 0 || height <= 0) {
    throw ArgumentError('The image has no pixels');
  }
  if (rgba.length < width * height * 4) {
    throw ArgumentError('Expected ${width * height * 4} RGBA bytes');
  }

  final q = quality.clamp(1, 100);
  final luminanceQuant = _scaleQuant(_luminanceQuant, q);
  final chrominanceQuant = _scaleQuant(_chrominanceQuant, q);
  final dcLuma = _buildHuffman(_dcLumaBits, _dcLumaValues);
  final acLuma = _buildHuffman(_acLumaBits, _acLumaValues);
  final dcChroma = _buildHuffman(_dcChromaBits, _dcChromaValues);
  final acChroma = _buildHuffman(_acChromaBits, _acChromaValues);

  final out = _ByteSink();
  out.marker(0xD8); // SOI

  // JFIF APP0: version 1.1, 1:1 pixels, no thumbnail.
  out.marker(0xE0);
  out.word(16);
  out.bytes(const [
    0x4A, 0x46, 0x49, 0x46, 0x00, // 'JFIF\0'
    0x01, 0x01, // 1.1
    0x00, // density units: none
    0x00, 0x01, 0x00, 0x01, // 1 x 1
    0x00, 0x00, // no thumbnail
  ]);

  // DQT: both tables, 8-bit precision.
  out.marker(0xDB);
  out.word(2 + 2 * (1 + 64));
  out.byte(0x00);
  for (final i in _zigzag) {
    out.byte(luminanceQuant[i]);
  }
  out.byte(0x01);
  for (final i in _zigzag) {
    out.byte(chrominanceQuant[i]);
  }

  // SOF0: 4:2:0, Y at 2x2, chroma at 1x1.
  out.marker(0xC0);
  out.word(8 + 3 * 3);
  out.byte(8);
  out.word(height);
  out.word(width);
  out.byte(3);
  out.byte(1);
  out.byte(0x22);
  out.byte(0);
  out.byte(2);
  out.byte(0x11);
  out.byte(1);
  out.byte(3);
  out.byte(0x11);
  out.byte(1);

  // DHT: the four standard tables.
  final dht = <int>[];
  void addTable(int index, int tableClass, List<int> bits, List<int> values) {
    // DHT spec byte is (table class << 4) | table id.
    dht.add((tableClass << 4) | index);
    dht.addAll(bits);
    dht.addAll(values);
  }

  addTable(0, 0, _dcLumaBits, _dcLumaValues);
  addTable(0, 1, _acLumaBits, _acLumaValues);
  addTable(1, 0, _dcChromaBits, _dcChromaValues);
  addTable(1, 1, _acChromaBits, _acChromaValues);
  out.marker(0xC4);
  out.word(dht.length + 2);
  out.bytes(dht);

  // SOS: three components, 0/63, no progressive refinement.
  out.marker(0xDA);
  out.word(12);
  out.byte(3);
  out.byte(1);
  out.byte(0x00);
  out.byte(2);
  out.byte(0x11);
  out.byte(3);
  out.byte(0x11);
  out.byte(0);
  out.byte(63);
  out.byte(0);

  final bits = _BitWriter(out);
  final yBlock = List<double>.filled(64, 0);
  final cbBlock = List<double>.filled(64, 0);
  final crBlock = List<double>.filled(64, 0);
  final dct = List<double>.filled(64, 0);
  var previousY = 0;
  var previousCb = 0;
  var previousCr = 0;
  final lastX = width - 1;
  final lastY = height - 1;

  for (var mcuY = 0; mcuY < height; mcuY += 16) {
    for (var mcuX = 0; mcuX < width; mcuX += 16) {
      // Four 8x8 luminance blocks per MCU.
      for (var blockY = 0; blockY < 2; blockY++) {
        for (var blockX = 0; blockX < 2; blockX++) {
          for (var y = 0; y < 8; y++) {
            final py = math.min(mcuY + blockY * 8 + y, lastY);
            final row = py * width;
            final blockRow = y * 8;
            for (var x = 0; x < 8; x++) {
              final px = math.min(mcuX + blockX * 8 + x, lastX);
              final rgb = _blendedRgb(rgba, row + px);
              final r = (rgb >> 16) & 0xFF;
              final g = (rgb >> 8) & 0xFF;
              final b = rgb & 0xFF;
              yBlock[blockRow + x] = 0.299 * r + 0.587 * g + 0.114 * b - 128.0;
            }
          }
          _dct(yBlock, dct);
          previousY = _encodeBlock(
            bits,
            dct,
            luminanceQuant,
            dcLuma,
            acLuma,
            previousY,
          );
        }
      }

      // One 8x8 chroma block per component, averaged from 2x2 pixels.
      for (var y = 0; y < 8; y++) {
        final sampleY = math.min(mcuY + y * 2, lastY);
        for (var x = 0; x < 8; x++) {
          final sampleX = math.min(mcuX + x * 2, lastX);
          final right = math.min(sampleX + 1, lastX);
          final below = math.min(sampleY + 1, lastY);
          final rgb = _averageRgb(
            _blendedRgb(rgba, sampleY * width + sampleX),
            _blendedRgb(rgba, sampleY * width + right),
            _blendedRgb(rgba, below * width + sampleX),
            _blendedRgb(rgba, below * width + right),
          );
          final r = (rgb >> 16) & 0xFF;
          final g = (rgb >> 8) & 0xFF;
          final b = rgb & 0xFF;
          final index = y * 8 + x;
          cbBlock[index] = -0.168736 * r - 0.331264 * g + 0.5 * b;
          crBlock[index] = 0.5 * r - 0.418688 * g - 0.081312 * b;
        }
      }
      _dct(cbBlock, dct);
      previousCb = _encodeBlock(
        bits,
        dct,
        chrominanceQuant,
        dcChroma,
        acChroma,
        previousCb,
      );
      _dct(crBlock, dct);
      previousCr = _encodeBlock(
        bits,
        dct,
        chrominanceQuant,
        dcChroma,
        acChroma,
        previousCr,
      );
    }
  }

  bits.finish();
  out.marker(0xD9); // EOI
  return out.takeBytes();
}

/// Reads one straight-RGBA pixel and composites it over white, packed as
/// `0xRRGGBB`.
int _blendedRgb(Uint8List rgba, int pixel) {
  final i = pixel * 4;
  final a = rgba[i + 3];
  var r = rgba[i];
  var g = rgba[i + 1];
  var b = rgba[i + 2];
  if (a != 255) {
    r = (r * a + 255 * (255 - a)) ~/ 255;
    g = (g * a + 255 * (255 - a)) ~/ 255;
    b = (b * a + 255 * (255 - a)) ~/ 255;
  }
  return (r << 16) | (g << 8) | b;
}

int _averageRgb(int a, int b, int c, int d) {
  final r =
      (((a >> 16) & 0xFF) +
          ((b >> 16) & 0xFF) +
          ((c >> 16) & 0xFF) +
          ((d >> 16) & 0xFF)) ~/
      4;
  final g =
      (((a >> 8) & 0xFF) +
          ((b >> 8) & 0xFF) +
          ((c >> 8) & 0xFF) +
          ((d >> 8) & 0xFF)) ~/
      4;
  final bl = ((a & 0xFF) + (b & 0xFF) + (c & 0xFF) + (d & 0xFF)) ~/ 4;
  return (r << 16) | (g << 8) | bl;
}

final List<List<double>> _cosTable = List.generate(
  8,
  (u) => List.generate(8, (x) => math.cos((2 * x + 1) * u * math.pi / 16)),
  growable: false,
);

final List<double> _dctScale = List.generate(
  8,
  (u) => u == 0 ? 1 / math.sqrt2 : 1.0,
  growable: false,
);

final List<double> _dctScratch = List<double>.filled(64, 0);

/// Forward 8x8 DCT into [out], in natural (row-major) order.
void _dct(List<double> block, List<double> out) {
  final cos = _cosTable;
  for (var y = 0; y < 8; y++) {
    final row = y * 8;
    for (var u = 0; u < 8; u++) {
      final cosU = cos[u];
      var sum = 0.0;
      for (var x = 0; x < 8; x++) {
        sum += block[row + x] * cosU[x];
      }
      _dctScratch[row + u] = sum;
    }
  }
  for (var v = 0; v < 8; v++) {
    final cosV = cos[v];
    final scaleV = _dctScale[v];
    for (var u = 0; u < 8; u++) {
      var sum = 0.0;
      for (var y = 0; y < 8; y++) {
        sum += _dctScratch[y * 8 + u] * cosV[y];
      }
      out[v * 8 + u] = sum * 0.25 * _dctScale[u] * scaleV;
    }
  }
}

/// Quantises, then writes one block's DC and AC coefficients.
///
/// Returns the quantised DC value, which is the predictor for the next block of
/// the same component.
int _encodeBlock(
  _BitWriter bits,
  List<double> dct,
  List<int> quant,
  _HuffmanTable dcTable,
  _HuffmanTable acTable,
  int previousDc,
) {
  final dc = (dct[0] / quant[0]).round();
  final difference = dc - previousDc;
  final dcCategory = _category(difference);
  bits.write(dcTable.code[dcCategory], dcTable.size[dcCategory]);
  bits.write(_magnitudeBits(difference, dcCategory), dcCategory);

  var run = 0;
  for (var k = 1; k < 64; k++) {
    final index = _zigzag[k];
    final value = (dct[index] / quant[index]).round();
    if (value == 0) {
      run++;
      continue;
    }
    while (run >= 16) {
      bits.write(acTable.code[0xF0], acTable.size[0xF0]);
      run -= 16;
    }
    final category = _category(value);
    final symbol = (run << 4) | category;
    bits.write(acTable.code[symbol], acTable.size[symbol]);
    bits.write(_magnitudeBits(value, category), category);
    run = 0;
  }
  if (run > 0) {
    bits.write(acTable.code[0x00], acTable.size[0x00]);
  }
  return dc;
}

int _category(int value) {
  if (value == 0) return 0;
  return value.abs().bitLength;
}

int _magnitudeBits(int value, int category) {
  if (category == 0) return 0;
  if (value >= 0) return value;
  return value + (1 << category) - 1;
}

class _HuffmanTable {
  final List<int> code = List<int>.filled(256, 0);
  final List<int> size = List<int>.filled(256, 0);
}

_HuffmanTable _buildHuffman(List<int> bits, List<int> values) {
  final table = _HuffmanTable();
  var code = 0;
  var index = 0;
  for (var length = 1; length <= 16; length++) {
    for (var i = 0; i < bits[length - 1]; i++) {
      table.code[values[index]] = code;
      table.size[values[index]] = length;
      code++;
      index++;
    }
    code <<= 1;
  }
  return table;
}

List<int> _scaleQuant(List<int> base, int quality) {
  final scale = quality < 50 ? 5000 ~/ quality : 200 - quality * 2;
  return [
    for (final value in base) ((value * scale + 50) ~/ 100).clamp(1, 255),
  ];
}

class _BitWriter {
  final _ByteSink _out;
  int _buffer = 0;
  int _count = 0;

  _BitWriter(this._out);

  void write(int value, int length) {
    for (var i = length - 1; i >= 0; i--) {
      _buffer = (_buffer << 1) | ((value >> i) & 1);
      _count++;
      if (_count == 8) {
        _emit(_buffer & 0xFF);
        _buffer = 0;
        _count = 0;
      }
    }
  }

  void _emit(int byte) {
    _out.byte(byte);
    // Byte stuffing: 0xFF inside entropy-coded data becomes 0xFF 0x00.
    if (byte == 0xFF) _out.byte(0x00);
  }

  void finish() {
    if (_count == 0) return;
    final pad = 8 - _count;
    _emit(((_buffer << pad) | ((1 << pad) - 1)) & 0xFF);
    _buffer = 0;
    _count = 0;
  }
}

class _ByteSink {
  final BytesBuilder _builder = BytesBuilder(copy: false);

  void byte(int value) => _builder.addByte(value & 0xFF);

  void bytes(List<int> values) => _builder.add(values);

  void word(int value) {
    byte(value >> 8);
    byte(value);
  }

  void marker(int value) {
    byte(0xFF);
    byte(value);
  }

  Uint8List takeBytes() => _builder.takeBytes();
}

// Standard JPEG Annex K tables, in natural (row-major) order.
const List<int> _luminanceQuant = [
  16, 11, 10, 16, 24, 40, 51, 61, //
  12, 12, 14, 19, 26, 58, 60, 55,
  14, 13, 16, 24, 40, 57, 69, 56,
  14, 17, 22, 29, 51, 87, 80, 62,
  18, 22, 37, 56, 68, 109, 103, 77,
  24, 35, 55, 64, 81, 104, 113, 92,
  49, 64, 78, 87, 103, 121, 120, 101,
  72, 92, 95, 98, 112, 100, 103, 99,
];

const List<int> _chrominanceQuant = [
  17, 18, 24, 47, 99, 99, 99, 99, //
  18, 21, 26, 66, 99, 99, 99, 99,
  24, 26, 56, 99, 99, 99, 99, 99,
  47, 66, 99, 99, 99, 99, 99, 99,
  99, 99, 99, 99, 99, 99, 99, 99,
  99, 99, 99, 99, 99, 99, 99, 99,
  99, 99, 99, 99, 99, 99, 99, 99,
  99, 99, 99, 99, 99, 99, 99, 99,
];

const List<int> _zigzag = [
  0, 1, 8, 16, 9, 2, 3, 10, //
  17, 24, 32, 25, 18, 11, 4, 5,
  12, 19, 26, 33, 40, 48, 41, 34,
  27, 20, 13, 6, 7, 14, 21, 28,
  35, 42, 49, 56, 57, 50, 43, 36,
  29, 22, 15, 23, 30, 37, 44, 51,
  58, 59, 52, 45, 38, 31, 39, 46,
  53, 60, 61, 54, 47, 55, 62, 63,
];

const List<int> _dcLumaBits = [
  0, 1, 5, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, //
];

const List<int> _dcLumaValues = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11];

const List<int> _dcChromaBits = [
  0, 3, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0, //
];

const List<int> _dcChromaValues = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11];

const List<int> _acLumaBits = [
  0, 2, 1, 3, 3, 2, 4, 3, 5, 5, 4, 4, 0, 0, 1, 0x7D, //
];

const List<int> _acLumaValues = [
  0x01,
  0x02,
  0x03,
  0x00,
  0x04,
  0x11,
  0x05,
  0x12,
  0x21,
  0x31,
  0x41,
  0x06,
  0x13,
  0x51,
  0x61,
  0x07,
  0x22,
  0x71,
  0x14,
  0x32,
  0x81,
  0x91,
  0xA1,
  0x08,
  0x23,
  0x42,
  0xB1,
  0xC1,
  0x15,
  0x52,
  0xD1,
  0xF0,
  0x24,
  0x33,
  0x62,
  0x72,
  0x82,
  0x09,
  0x0A,
  0x16,
  0x17,
  0x18,
  0x19,
  0x1A,
  0x25,
  0x26,
  0x27,
  0x28,
  0x29,
  0x2A,
  0x34,
  0x35,
  0x36,
  0x37,
  0x38,
  0x39,
  0x3A,
  0x43,
  0x44,
  0x45,
  0x46,
  0x47,
  0x48,
  0x49,
  0x4A,
  0x53,
  0x54,
  0x55,
  0x56,
  0x57,
  0x58,
  0x59,
  0x5A,
  0x63,
  0x64,
  0x65,
  0x66,
  0x67,
  0x68,
  0x69,
  0x6A,
  0x73,
  0x74,
  0x75,
  0x76,
  0x77,
  0x78,
  0x79,
  0x7A,
  0x83,
  0x84,
  0x85,
  0x86,
  0x87,
  0x88,
  0x89,
  0x8A,
  0x92,
  0x93,
  0x94,
  0x95,
  0x96,
  0x97,
  0x98,
  0x99,
  0x9A,
  0xA2,
  0xA3,
  0xA4,
  0xA5,
  0xA6,
  0xA7,
  0xA8,
  0xA9,
  0xAA,
  0xB2,
  0xB3,
  0xB4,
  0xB5,
  0xB6,
  0xB7,
  0xB8,
  0xB9,
  0xBA,
  0xC2,
  0xC3,
  0xC4,
  0xC5,
  0xC6,
  0xC7,
  0xC8,
  0xC9,
  0xCA,
  0xD2,
  0xD3,
  0xD4,
  0xD5,
  0xD6,
  0xD7,
  0xD8,
  0xD9,
  0xDA,
  0xE1,
  0xE2,
  0xE3,
  0xE4,
  0xE5,
  0xE6,
  0xE7,
  0xE8,
  0xE9,
  0xEA,
  0xF1,
  0xF2,
  0xF3,
  0xF4,
  0xF5,
  0xF6,
  0xF7,
  0xF8,
  0xF9,
  0xFA,
];

const List<int> _acChromaBits = [
  0, 2, 1, 2, 4, 4, 3, 4, 7, 5, 4, 4, 0, 1, 2, 0x77, //
];

const List<int> _acChromaValues = [
  0x01,
  0x02,
  0x03,
  0x00,
  0x11,
  0x04,
  0x05,
  0x21,
  0x31,
  0x06,
  0x12,
  0x41,
  0x51,
  0x07,
  0x61,
  0x71,
  0x13,
  0x22,
  0x32,
  0x81,
  0x08,
  0x14,
  0x42,
  0x91,
  0xA1,
  0xB1,
  0xC1,
  0x09,
  0x23,
  0x33,
  0x52,
  0xF0,
  0x15,
  0x62,
  0x72,
  0xD1,
  0x0A,
  0x16,
  0x24,
  0x34,
  0xE1,
  0x25,
  0xF1,
  0x17,
  0x18,
  0x19,
  0x1A,
  0x26,
  0x27,
  0x28,
  0x29,
  0x2A,
  0x35,
  0x36,
  0x37,
  0x38,
  0x39,
  0x3A,
  0x43,
  0x44,
  0x45,
  0x46,
  0x47,
  0x48,
  0x49,
  0x4A,
  0x53,
  0x54,
  0x55,
  0x56,
  0x57,
  0x58,
  0x59,
  0x5A,
  0x63,
  0x64,
  0x65,
  0x66,
  0x67,
  0x68,
  0x69,
  0x6A,
  0x73,
  0x74,
  0x75,
  0x76,
  0x77,
  0x78,
  0x79,
  0x7A,
  0x82,
  0x83,
  0x84,
  0x85,
  0x86,
  0x87,
  0x88,
  0x89,
  0x8A,
  0x92,
  0x93,
  0x94,
  0x95,
  0x96,
  0x97,
  0x98,
  0x99,
  0x9A,
  0xA2,
  0xA3,
  0xA4,
  0xA5,
  0xA6,
  0xA7,
  0xA8,
  0xA9,
  0xAA,
  0xB2,
  0xB3,
  0xB4,
  0xB5,
  0xB6,
  0xB7,
  0xB8,
  0xB9,
  0xBA,
  0xC2,
  0xC3,
  0xC4,
  0xC5,
  0xC6,
  0xC7,
  0xC8,
  0xC9,
  0xCA,
  0xD2,
  0xD3,
  0xD4,
  0xD5,
  0xD6,
  0xD7,
  0xD8,
  0xD9,
  0xDA,
  0xE2,
  0xE3,
  0xE4,
  0xE5,
  0xE6,
  0xE7,
  0xE8,
  0xE9,
  0xEA,
  0xF2,
  0xF3,
  0xF4,
  0xF5,
  0xF6,
  0xF7,
  0xF8,
  0xF9,
  0xFA,
];
