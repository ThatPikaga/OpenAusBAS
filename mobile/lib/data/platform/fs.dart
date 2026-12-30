/// A minimal file API so the whole app runs on Android (real files) and in a
/// browser (SQLite's WebAssembly virtual file system over IndexedDB).
///
/// Everything below is deliberately synchronous: the ledger code that uses it
/// is synchronous too, and both backends can satisfy that. On the web the
/// writes are queued and flushed to IndexedDB in the background; call
/// [AppFs.flush] when a durable point matters (before a share, on pause).
library;

import 'dart:typed_data';

/// One file in a directory listing.
class AppFile {
  final String path;
  final int size;
  final DateTime modified;

  const AppFile({
    required this.path,
    this.size = 0,
    required this.modified,
  });

  /// `BAS Mate.qbs` for `…/data/BAS Mate.qbs`.
  String get name => path.split('/').last;

  /// File name without its extension.
  String get stem {
    final n = name;
    final dot = n.lastIndexOf('.');
    return dot > 0 ? n.substring(0, dot) : n;
  }

  /// Lower-case extension without the dot.
  String get extension {
    final n = name;
    final dot = n.lastIndexOf('.');
    return dot >= 0 ? n.substring(dot + 1).toLowerCase() : '';
  }
}

/// Thrown when a file operation cannot complete. Kept platform neutral so the
/// UI can show one message on every platform.
class FsException implements Exception {
  final String message;
  const FsException(this.message);
  @override
  String toString() => message;
}

/// Paths are always `/` separated, on every platform, because the web backend
/// gives them to SQLite as opaque keys.
String joinPath(String dir, String name) {
  if (dir.isEmpty) return name;
  if (name.isEmpty) return dir;
  return '${dir.endsWith('/') ? dir.substring(0, dir.length - 1) : dir}/$name';
}

String parentPath(String path) {
  final i = path.lastIndexOf('/');
  return i <= 0 ? '' : path.substring(0, i);
}

abstract class AppFs {
  /// True when running in a browser.
  bool get isWeb;

  /// Root of the app's private area, or '' when the backend has no paths.
  String get root;

  /// A writable folder for throwaway files (shares, imports), or '' on web.
  String get scratchDir;

  bool exists(String path);
  int size(String path);
  Uint8List readBytes(String path);
  String readString(String path);
  void writeBytes(String path, Uint8List bytes);
  void writeString(String path, String contents);
  void delete(String path);

  /// Non-recursive listing of [dir]. [suffix] filters by extension, e.g. `.qbs`.
  List<AppFile> list(String dir, {String? suffix});

  /// Copies [from] to [to], replacing [to] if it exists.
  void copy(String from, String to);

  /// Creates [dir] and any parents. A no-op where directories do not exist.
  void ensureDir(String dir);

  /// Registers a file that SQLite (or another tool) created directly, so
  /// listings and the web index stay accurate.
  void externalWrite(String path);

  /// Ensures every queued write has reached durable storage. A no-op on native.
  Future<void> flush();
}
