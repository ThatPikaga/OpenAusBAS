/// An in-memory [AppFs] used by tests and by the demo workspace.
///
/// It behaves like the real thing (paths, sizes, timestamps, listing) but never
/// touches a disk, so widget tests and `flutter test` stay hermetic.
library;

import 'dart:convert';
import 'dart:typed_data';

import 'fs.dart';

class MemoryFs implements AppFs {
  final Map<String, Uint8List> _files = {};
  final Map<String, DateTime> _modified = {};
  final List<String> _dirs = [];

  @override
  final String root;

  @override
  String get scratchDir => joinPath(root, 'tmp');

  MemoryFs({this.root = 'app'});

  @override
  bool get isWeb => false;

  @override
  bool exists(String path) => _files.containsKey(path);

  @override
  int size(String path) => _files[path]?.length ?? 0;

  @override
  Uint8List readBytes(String path) {
    final bytes = _files[path];
    if (bytes == null) throw FsException('$path does not exist');
    return bytes;
  }

  @override
  String readString(String path) => utf8.decode(readBytes(path));

  @override
  void writeBytes(String path, Uint8List bytes) {
    _files[path] = bytes;
    _modified[path] = DateTime.now();
    ensureDir(parentPath(path));
  }

  @override
  void writeString(String path, String contents) =>
      writeBytes(path, Uint8List.fromList(utf8.encode(contents)));

  @override
  void delete(String path) {
    _files.remove(path);
    _modified.remove(path);
  }

  @override
  List<AppFile> list(String dir, {String? suffix}) {
    final prefix = dir.isEmpty ? '' : '$dir/';
    final out = <AppFile>[];
    for (final path in _files.keys) {
      if (!path.startsWith(prefix)) continue;
      final name = path.substring(prefix.length);
      if (name.contains('/')) continue;
      if (suffix != null && !name.toLowerCase().endsWith(suffix)) continue;
      out.add(AppFile(
        path: path,
        size: _files[path]!.length,
        modified: _modified[path] ?? DateTime.now(),
      ));
    }
    out.sort((a, b) => b.modified.compareTo(a.modified));
    return out;
  }

  @override
  void copy(String from, String to) {
    final bytes = readBytes(from);
    writeBytes(to, Uint8List.fromList(bytes));
  }

  @override
  void ensureDir(String dir) {
    if (dir.isEmpty) return;
    if (!_dirs.contains(dir)) _dirs.add(dir);
  }

  @override
  void externalWrite(String path) {
    if (_files.containsKey(path)) _modified[path] = DateTime.now();
  }

  @override
  Future<void> flush() async {}

  /// Every path currently held, for assertions in tests.
  Iterable<String> get paths => _files.keys;
}
