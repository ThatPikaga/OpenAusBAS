import 'dart:typed_data';

import '../data/platform/download.dart';

/// Sharing is one idea in the app ("get this to my accountant") with two
/// platform implementations: the Android share sheet, or a browser download.
Future<void> shareText(
  String text, {
  String? subject,
  String scratchDir = '',
}) async {
  await deliverText(text: text, subject: subject, scratchDir: scratchDir);
}

/// Shares a file that already exists in the app's own storage.
Future<void> shareBytes({
  required String fileName,
  required Uint8List bytes,
  required String mime,
  String scratchDir = '',
  String? subject,
}) async {
  await deliverFile(
    fileName: fileName,
    bytes: bytes,
    mime: mime,
    scratchDir: scratchDir,
  );
}

String mimeFor(String fileName) {
  final lower = fileName.toLowerCase();
  if (lower.endsWith('.csv')) return 'text/csv';
  if (lower.endsWith('.tsv')) return 'text/tab-separated-values';
  if (lower.endsWith('.txt')) return 'text/plain';
  if (lower.endsWith('.json')) return 'application/json';
  if (lower.endsWith('.qbs')) return 'application/octet-stream';
  if (lower.endsWith('.pdf')) return 'application/pdf';
  if (lower.endsWith('.png')) return 'image/png';
  if (lower.endsWith('.jpg') || lower.endsWith('.jpeg')) return 'image/jpeg';
  return 'application/octet-stream';
}
