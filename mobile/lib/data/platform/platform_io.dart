/// Native (Android, Linux, Windows, macOS) platform services: real files and
/// the bundled SQLite library.
library;

import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';

import 'package:path/path.dart' as p;
import 'package:path_provider/path_provider.dart';
import 'package:sqlite3/sqlite3.dart';

import 'fs.dart';

const bool kIsWeb = false;

Sqlite3? _engine;

/// The `sqlite3` package ships a native library per platform, so there is
/// nothing to load — we only keep one handle for the whole process.
Future<Sqlite3> ensureSqlite() async => _engine ??= sqlite3;

/// The engine, for synchronous openers. Native builds can always answer.
Sqlite3 get dbEngine => _engine ?? sqlite3;

/// Wraps SQLite's `Database` type so callers never name the platform type.
typedef SqlEngine = Sqlite3;

Future<AppFs> createFs() async {
  final documents = await getApplicationDocumentsDirectory();
  final scratch = await getTemporaryDirectory();
  return IoFs(
    root: p.join(documents.path, 'BAS Mate'),
    scratchDir: scratch.path,
  );
}

class IoFs implements AppFs {
  @override
  final String root;

  @override
  final String scratchDir;

  IoFs({required this.root, required this.scratchDir});

  @override
  bool get isWeb => false;

  File _file(String path) => File(path);

  Directory _dir(String path) => Directory(path);

  String _absolute(String path) {
    if (p.isAbsolute(path)) return path;
    return p.join(root, path);
  }

  @override
  bool exists(String path) {
    try {
      return _file(path).existsSync();
    } on FileSystemException {
      return false;
    }
  }

  @override
  int size(String path) {
    try {
      return exists(path) ? _file(path).lengthSync() : 0;
    } on FileSystemException {
      return 0;
    }
  }

  @override
  Uint8List readBytes(String path) {
    try {
      return _file(path).readAsBytesSync();
    } on FileSystemException catch (error) {
      throw FsException('$path could not be read (${error.osError?.message ?? error.message})');
    }
  }

  @override
  String readString(String path) {
    try {
      return _file(path).readAsStringSync();
    } on FileSystemException catch (error) {
      throw FsException('$path could not be read (${error.osError?.message ?? error.message})');
    }
  }

  @override
  void writeBytes(String path, Uint8List bytes) {
    try {
      _replace(path, (temp) => temp.writeAsBytesSync(bytes, flush: true));
    } on FileSystemException catch (error) {
      throw FsException('$path could not be written (${error.osError?.message ?? error.message})');
    }
  }

  /// Fills a sibling temp file, then renames it over [path], so a crash or a
  /// full disk can never leave the target half written.
  void _replace(String path, void Function(File temp) fill) {
    final target = _file(path);
    if (!target.parent.existsSync()) target.parent.createSync(recursive: true);
    final temp = _file('$path.${DateTime.now().microsecondsSinceEpoch}.tmp');
    try {
      fill(temp);
      temp.renameSync(target.path);
    } finally {
      if (temp.existsSync()) temp.deleteSync();
    }
  }

  @override
  void writeString(String path, String contents) =>
      writeBytes(path, utf8.encode(contents));

  @override
  void delete(String path) {
    final file = _file(path);
    try {
      if (file.existsSync()) file.deleteSync();
    } on FileSystemException {
      // Deleting a file that is already gone is not an error worth showing.
    }
  }

  @override
  List<AppFile> list(String dir, {String? suffix}) {
    final directory = _dir(dir);
    if (!directory.existsSync()) return [];
    final out = <AppFile>[];
    for (final entity in directory.listSync(followLinks: false)) {
      if (entity is! File) continue;
      final name = p.basename(entity.path);
      if (suffix != null && !name.toLowerCase().endsWith(suffix)) continue;
      try {
        final stat = entity.statSync();
        out.add(AppFile(
          path: entity.path,
          size: stat.size,
          modified: stat.modified,
        ));
      } on FileSystemException {
        continue;
      }
    }
    out.sort((a, b) => b.modified.compareTo(a.modified));
    return out;
  }

  @override
  void copy(String from, String to) {
    try {
      _replace(to, (temp) => _file(from).copySync(temp.path));
    } on FileSystemException catch (error) {
      throw FsException('$from could not be copied (${error.osError?.message ?? error.message})');
    }
  }

  @override
  void ensureDir(String dir) {
    final directory = _dir(dir);
    if (!directory.existsSync()) directory.createSync(recursive: true);
  }

  @override
  void externalWrite(String path) {}

  @override
  Future<void> flush() async {}

  /// Absolute path for a logical path, for APIs that insist on real files.
  String resolve(String path) => _absolute(path);
}
