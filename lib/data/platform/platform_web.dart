/// Browser platform services: SQLite compiled to WebAssembly, with its files
/// kept in IndexedDB so a phone that installs the PWA keeps its ledger.
library;

import 'dart:convert';
import 'dart:math';
import 'dart:typed_data';

import 'package:sqlite3/wasm.dart';

import 'fs.dart';

const bool kIsWeb = true;

/// Where `sqlite3.wasm` is served from. The PWA shell keeps it next to
/// `index.html`, and the service worker precaches it for offline use.
const String _wasmUrl = 'sqlite3.wasm';

/// Name of the IndexedDB store holding the virtual file system.
const String _vfsName = 'bas_mate_files';

/// Small SQLite database holding the file index (path, size, modified) so the
/// app can list `.qbs` files without a directory API.
const String _indexPath = 'bas_mate/file_index.sqlite';

typedef SqlEngine = WasmSqlite3;

SqlEngine? _engine;
WebFs? _fs;
Future<SqlEngine>? _loading;
IndexedDbFileSystem? _vfs;

/// Loads the WebAssembly module once and registers the IndexedDB file system
/// as the default so plain paths work everywhere else in the app.
Future<SqlEngine> ensureSqlite() async {
  final ready = _engine;
  if (ready != null) return ready;
  return _loading ??= _load();
}

Future<SqlEngine> _load() async {
  final sqlite = await WasmSqlite3.loadFromUrlString(_wasmUrl);
  final vfs = await IndexedDbFileSystem.open(dbName: _vfsName);
  sqlite.registerVirtualFileSystem(vfs, makeDefault: true);
  _vfs = vfs;
  _engine = sqlite;
  return sqlite;
}

/// The engine, for synchronous openers. Throws until [ensureSqlite] has run,
/// which `main()` does before anything else.
WasmSqlite3 get dbEngine {
  final engine = _engine;
  if (engine == null) {
    throw StateError('SQLite WebAssembly module is not loaded yet');
  }
  return engine;
}

Future<AppFs> createFs() async {
  final existing = _fs;
  if (existing != null) return existing;
  await ensureSqlite();
  return _fs = WebFs(_engine!, _vfs!);
}

/// A VFS backed by IndexedDB, plus an index table so the app can list files.
class WebFs implements AppFs {
  final IndexedDbFileSystem _vfs;
  final CommonDatabase _index;

  WebFs._(this._vfs, this._index);

  factory WebFs(SqlEngine sqlite, IndexedDbFileSystem vfs) {
    final index = sqlite.open(_indexPath);
    index.execute(
      'CREATE TABLE IF NOT EXISTS files ('
      'path TEXT PRIMARY KEY, '
      'size INTEGER NOT NULL DEFAULT 0, '
      'modified TEXT NOT NULL DEFAULT \'\')',
    );
    return WebFs._(vfs, index);
  }

  @override
  bool get isWeb => true;

  @override
  String get root => 'bas_mate';

  @override
  String get scratchDir => '';

  // ---- low level VFS access -------------------------------------------
  /// SQLite normalises every path it opens (`file:///` + percent encoding), so
  /// the app must use exactly the same key or it looks at a different file.
  String _key(String path) => _vfs.xFullPathName(path);

  Uint8List _read(String path) {
    if (!exists(path)) throw FsException('$path does not exist');
    final opened = _vfs.xOpen(
      Sqlite3Filename(_key(path)),
      SqlFlag.SQLITE_OPEN_READONLY,
    );
    final file = opened.file;
    try {
      final length = file.xFileSize();
      final out = Uint8List(length);
      var offset = 0;
      const chunk = 1 << 16;
      while (offset < length) {
        final end = min(offset + chunk, length);
        file.xRead(Uint8List.sublistView(out, offset, end), offset);
        offset = end;
      }
      return out;
    } finally {
      file.xClose();
    }
  }

  void _write(String path, Uint8List bytes) {
    final opened = _vfs.xOpen(
      Sqlite3Filename(_key(path)),
      SqlFlag.SQLITE_OPEN_READWRITE | SqlFlag.SQLITE_OPEN_CREATE,
    );
    final file = opened.file;
    try {
      var offset = 0;
      const chunk = 1 << 16;
      while (offset < bytes.length) {
        final end = min(offset + chunk, bytes.length);
        file.xWrite(Uint8List.sublistView(bytes, offset, end), offset);
        offset = end;
      }
      file.xTruncate(bytes.length);
      file.xSync(0);
    } finally {
      file.xClose();
    }
    _remember(path, bytes.length);
  }

  // ---- index ----------------------------------------------------------
  void _remember(String path, int size) {
    _index.execute(
      'INSERT INTO files (path, size, modified) VALUES (?, ?, ?) '
      'ON CONFLICT(path) DO UPDATE SET size = excluded.size, modified = excluded.modified',
      [path, size, DateTime.now().toUtc().toIso8601String()],
    );
  }

  void _forget(String path) {
    _index.execute('DELETE FROM files WHERE path = ?', [path]);
  }

  List<AppFile> _indexed(String directory, {String? suffix}) {
    final prefix = directory.isEmpty ? '' : '$directory/';
    final rows = _index.select(
      'SELECT path, size, modified FROM files WHERE path LIKE ?',
      ['$prefix%'],
    );
    final out = <AppFile>[];
    for (final row in rows) {
      final path = row['path'] as String;
      final name = path.substring(prefix.length);
      if (name.contains('/')) continue; // not this directory
      if (suffix != null && !name.toLowerCase().endsWith(suffix)) continue;
      out.add(AppFile(
        path: path,
        size: (row['size'] as num?)?.toInt() ?? 0,
        modified: DateTime.tryParse(row['modified'] as String? ?? '') ??
            DateTime.fromMillisecondsSinceEpoch(0),
      ));
    }
    out.sort((a, b) => b.modified.compareTo(a.modified));
    return out;
  }

  // ---- AppFs ----------------------------------------------------------
  @override
  bool exists(String path) {
    try {
      return _vfs.xAccess(_key(path), 0) != 0;
    } on Object {
      return false;
    }
  }

  @override
  int size(String path) {
    if (!exists(path)) return 0;
    final opened = _vfs.xOpen(
      Sqlite3Filename(_key(path)),
      SqlFlag.SQLITE_OPEN_READONLY,
    );
    final file = opened.file;
    try {
      return file.xFileSize();
    } finally {
      file.xClose();
    }
  }

  @override
  Uint8List readBytes(String path) => _read(path);

  @override
  String readString(String path) => utf8.decode(_read(path));

  @override
  void writeBytes(String path, Uint8List bytes) => _write(path, bytes);

  @override
  void writeString(String path, String contents) =>
      _write(path, Uint8List.fromList(utf8.encode(contents)));

  @override
  void delete(String path) {
    if (!exists(path)) {
      _forget(path);
      return;
    }
    _vfs.xDelete(_key(path), 0);
    _forget(path);
  }

  @override
  List<AppFile> list(String dir, {String? suffix}) {
    // Drop rows whose file vanished (e.g. cleared storage) before answering.
    final stale = [
      for (final entry in _indexed(dir, suffix: suffix))
        if (!exists(entry.path)) entry.path,
    ];
    for (final path in stale) {
      _forget(path);
    }
    return [
      for (final entry in _indexed(dir, suffix: suffix))
        if (!stale.contains(entry.path)) entry,
    ];
  }

  @override
  void copy(String from, String to) => _write(to, _read(from));

  @override
  void ensureDir(String dir) {}

  @override
  void externalWrite(String path) {
    if (exists(path)) _remember(path, size(path));
  }

  @override
  Future<void> flush() => _vfs.flush();

  /// Records a file created by SQLite itself (e.g. `VACUUM INTO` backups).
  void noteCreated(String path) {
    final size = exists(path) ? this.size(path) : 0;
    _remember(path, size);
  }
}
