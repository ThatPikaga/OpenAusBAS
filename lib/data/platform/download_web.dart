/// Browser: turn bytes into a Blob and click a temporary link, which is the
/// only download mechanism a page has. No share sheet, no filesystem.
library;

import 'dart:convert';
import 'dart:js_interop';
import 'dart:typed_data';

import 'package:web/web.dart' as web;


Future<void> deliverFile({
  required String fileName,
  required Uint8List bytes,
  required String mime,
  required String scratchDir,
}) async {
  final blob = web.Blob(
    [bytes.toJS].toJS,
    web.BlobPropertyBag(type: mime),
  );
  final url = web.URL.createObjectURL(blob);
  final anchor = web.document.createElement('a') as web.HTMLAnchorElement
    ..href = url
    ..download = fileName
    ..style.display = 'none';
  web.document.body?.append(anchor);
  anchor.click();
  anchor.remove();
  // Give the browser a moment to start the download before revoking.
  await Future<void>.delayed(const Duration(seconds: 2));
  web.URL.revokeObjectURL(url);
}

/// There is no durable scratch folder in a browser; callers should keep bytes
/// in memory (or in the app's database) instead.
Future<String> saveFile({
  required String fileName,
  required Uint8List bytes,
  required String scratchDir,
}) async {
  await deliverFile(
    fileName: fileName,
    bytes: bytes,
    mime: 'application/octet-stream',
    scratchDir: scratchDir,
  );
  return fileName;
}

/// Browser: no share sheet, so put it on the clipboard when possible and also
/// offer it as a `.txt` download.
Future<void> deliverText({
  required String text,
  String? subject,
  required String scratchDir,
}) async {
  // A browser has no share sheet we can rely on; the download is the one
  // mechanism that always works. (Flutter's own Copy button covers clipboard.)
  final name = (subject ?? 'OpenAusBAS')
      .replaceAll(RegExp(r'[^A-Za-z0-9]+'), '-')
      .replaceAll(RegExp('-+'), '-');
  await deliverFile(
    fileName: '$name.txt',
    bytes: Uint8List.fromList(utf8.encode(text)),
    mime: 'text/plain',
    scratchDir: scratchDir,
  );
}
