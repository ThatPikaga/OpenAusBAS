/// Android/desktop: write the file to the app's scratch folder and open the
/// system share sheet so it can go to email, Drive, WhatsApp, an accountant.
library;

import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';

import 'package:share_plus/share_plus.dart';

import '../platform/fs.dart';

/// Saves [bytes] as [fileName] in [scratchDir] and lets the person share it.
Future<void> deliverFile({
  required String fileName,
  required Uint8List bytes,
  required String mime,
  required String scratchDir,
}) async {
  final directory = Directory(scratchDir);
  if (!directory.existsSync()) directory.createSync(recursive: true);
  final file = File(joinPath(directory.path, fileName));
  file.writeAsBytesSync(bytes, flush: true);
  await SharePlus.instance.share(
    ShareParams(
      files: [XFile(file.path, mimeType: mime)],
      fileNameOverrides: [fileName],
    ),
  );
}

/// Saves [bytes] and returns the absolute path, for callers that only want the
/// file on disk (no share sheet).
Future<String> saveFile({
  required String fileName,
  required Uint8List bytes,
  required String scratchDir,
}) async {
  final directory = Directory(scratchDir);
  if (!directory.existsSync()) directory.createSync(recursive: true);
  final file = File(joinPath(directory.path, fileName));
  file.writeAsBytesSync(bytes, flush: true);
  return file.path;
}

/// Opens the share sheet with plain text, or writes a `.txt` when it is long
/// enough that a share sheet would mangle it.
Future<void> deliverText({
  required String text,
  String? subject,
  required String scratchDir,
}) async {
  if (text.length < 1500) {
    await SharePlus.instance.share(
      ShareParams(text: text, subject: subject),
    );
    return;
  }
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


