/// Read and write `.qbs` files (plain SQLite 3 databases), ported from the
/// desktop app. A `.qbs` file stores one worksheet per business per financial
/// year, each with its own `{bas_name}_income`, `_expenses`, `_wages`,
/// `_extras` and `_categories` tables.
library;

import 'dart:typed_data';

import 'package:sqlite3/common.dart';

import '../core/bas.dart' show isoDate, parseLooseDate;
import '../core/money.dart';
import '../core/rules.dart';
import '../receipts/models.dart';
import 'au_categories.dart';
import 'platform/fs.dart';
import 'platform/platform.dart';

const Map<String, String> defaultSchemas = {
  'income': 'CREATE TABLE "{name}" (id INTEGER PRIMARY KEY AUTOINCREMENT, entry_date DATE, income_category TEXT, income_type TEXT, amount REAL, nett_gst REAL, gst REAL, notes TEXT, created_date DATE, attachment BLOB)',
  'expenses': 'CREATE TABLE "{name}" (id INTEGER PRIMARY KEY AUTOINCREMENT, entry_date DATE, expense_category TEXT, expense_type TEXT, amount REAL, business_use INTEGER, business_amount REAL, nett_gst REAL, gst REAL, notes TEXT, created_date DATE, attachment BLOB)',
  'wages': 'CREATE TABLE "{name}" (id INTEGER PRIMARY KEY AUTOINCREMENT, entry_date DATE, employee TEXT, wage REAL, withheld_type TEXT, withheld REAL, superannuation REAL, notes TEXT, created_date DATE, attachment BLOB)',
  'extras': 'CREATE TABLE "{name}" (id INTEGER PRIMARY KEY, label TEXT, quarter INTEGER, amount REAL)',
  'categories': 'CREATE TABLE "{name}" (id INTEGER PRIMARY KEY AUTOINCREMENT, category TEXT, category_type TEXT, includes_gst TEXT, super_percent REAL, business_use INTEGER)',
};

const List<String> kinds = [
  'income',
  'expenses',
  'wages',
  'extras',
  'categories',
];

const String basSchema =
    'CREATE TABLE IF NOT EXISTS "bas" (id INTEGER PRIMARY KEY '
    'AUTOINCREMENT, tax_year INTEGER, business_name TEXT, abn String, bas_name '
    'TEXT, gst REAL, created_date DATE, complete TEXT, address TEXT, email '
    'TEXT, phone TEXT)';

/// Remembers which category a merchant was filed under, so the next receipt
/// from the same shop can be categorised with one tap. Stored in the `.qbs`
/// file itself, so it travels with the ledger.
const String merchantMemorySchema =
    'CREATE TABLE IF NOT EXISTS "merchant_memory" (id INTEGER PRIMARY KEY '
    'AUTOINCREMENT, merchant TEXT, category TEXT, expense_type TEXT, '
    'includes_gst INTEGER, business_use INTEGER, hits INTEGER, last_used TEXT)';

const String preferencesSchema =
    'CREATE TABLE IF NOT EXISTS "preferences" (id INTEGER PRIMARY KEY '
    'AUTOINCREMENT, name TEXT, field1 TEXT, field2 TEXT, field3 INTEGER, '
    'field4 INTEGER)';

class Worksheet {
  final int taxYear;
  final String businessName;
  final String abn;
  final String basName;
  final double gst;
  final bool complete;

  const Worksheet({
    required this.taxYear,
    required this.businessName,
    required this.abn,
    required this.basName,
    required this.gst,
    required this.complete,
  });

  String get fy => fyLabel(taxYear);
  String get label => '$fy  $businessName';

  Worksheet copyWith({
    int? taxYear,
    String? businessName,
    String? abn,
    String? basName,
    double? gst,
    bool? complete,
  }) {
    return Worksheet(
      taxYear: taxYear ?? this.taxYear,
      businessName: businessName ?? this.businessName,
      abn: abn ?? this.abn,
      basName: basName ?? this.basName,
      gst: gst ?? this.gst,
      complete: complete ?? this.complete,
    );
  }
}

/// Thrown for a file that is not a valid SQLite database.
class InvalidQbsException implements Exception {
  final String message;
  const InvalidQbsException(this.message);
  @override
  String toString() => message;
}

class QbsDatabase {
  final String path;
  final bool readOnly;
  final String backupsDir;
  final AppFs fs;
  final CommonDatabase _db;
  bool _backedUp = false;
  bool _fresh = false;
  String? _lastBackupPath;

  String? get lastBackupPath => _lastBackupPath;

  QbsDatabase._(this.path, this.readOnly, this.backupsDir, this.fs, this._db);

  static QbsDatabase open(
    String path, {
    bool readOnly = true,
    required String backupsDir,
    required AppFs fs,
  }) {
    final exists = fs.exists(path);
    if (readOnly && !exists) {
      throw InvalidQbsException('$path does not exist');
    }
    if (!exists) fs.ensureDir(parentPath(path));

    final fresh = !exists || fs.size(path) == 0;
    if (fresh && readOnly) {
      throw InvalidQbsException('$path is not a valid .qbs (SQLite) file');
    }

    CommonDatabase? db;
    try {
      db = dbEngine.open(
        path,
        mode: readOnly ? OpenMode.readOnly : OpenMode.readWriteCreate,
      );
      final check = db.select('PRAGMA quick_check');
      final verdict = check.isEmpty
          ? ''
          : (check.first.values.first ?? '').toString();
      if (verdict.toLowerCase() != 'ok') {
        throw InvalidQbsException(
          '$path failed SQLite integrity check${verdict.isEmpty ? '' : ' — $verdict'}',
        );
      }
      try {
        db.execute('PRAGMA trusted_schema=OFF');
      } catch (_) {
        // Older SQLite builds do not know this pragma.
      }
      final instance = QbsDatabase._(path, readOnly, backupsDir, fs, db);
      if (!readOnly) fs.externalWrite(path);
      if (fresh) {
        instance._fresh = true;
        instance._initSchema();
      }
      return instance;
    } on InvalidQbsException {
      db?.close();
      rethrow;
    } on SqliteException catch (e) {
      db?.close();
      throw InvalidQbsException(
        '$path is not a valid .qbs (SQLite) file${e.message.isEmpty ? '' : ' — ${e.message}'}',
      );
    } catch (e) {
      db?.close();
      throw InvalidQbsException('$path could not be opened: $e');
    }
  }

  void _initSchema() {
    _db.execute(basSchema);
    _db.execute(preferencesSchema);
    _db.execute(merchantMemorySchema);
  }

  void close() => _db.close();

  bool get isReadOnly => readOnly;

  String get fileName => path.split('/').last;

  void _ensureWritable() {
    if (readOnly) throw StateError('database opened read-only');
    if (!_backedUp) {
      if (!_fresh && fs.exists(path) && fs.size(path) > 0) {
        backup();
      }
      _backedUp = true;
      _fresh = false;
    }
  }

  /// A consistent snapshot written with SQLite's own backup mechanism.
  String backup() {
    if (backupsDir.isEmpty) throw StateError('no backup folder configured');
    fs.ensureDir(backupsDir);
    final stem = _fileStem(path);
    final stamp = _timestamp();
    var dest = joinPath(backupsDir, '$stem-$stamp.qbs');
    var n = 1;
    while (fs.exists(dest)) {
      dest = joinPath(backupsDir, '$stem-$stamp-$n.qbs');
      n++;
    }
    _db.execute('VACUUM INTO ?', [dest]);
    fs.externalWrite(dest);
    _lastBackupPath = dest;
    return dest;
  }

  static String _fileStem(String path) {
    final name = path.split('/').last;
    final dot = name.lastIndexOf('.');
    return dot > 0 ? name.substring(0, dot) : name;
  }

  static String _timestamp() {
    final now = DateTime.now();
    String two(int v) => v.toString().padLeft(2, '0');
    return '${now.year}${two(now.month)}${two(now.day)}-'
        '${two(now.hour)}${two(now.minute)}${two(now.second)}';
  }

  static String _now() {
    final now = DateTime.now();
    String two(int v) => v.toString().padLeft(2, '0');
    return '${now.year}-${two(now.month)}-${two(now.day)} '
        '${two(now.hour)}:${two(now.minute)}:${two(now.second)}';
  }

  // ---- schema helpers -------------------------------------------------
  static const _ident = r'^[A-Za-z0-9_]+$';

  static String _table(Worksheet ws, String kind) {
    final name = ws.basName;
    if (!RegExp(_ident).hasMatch(name)) {
      throw ArgumentError(
        'worksheet name "$name" is not a safe SQL identifier',
      );
    }
    return '${name}_$kind';
  }

  static double _gstRate(Worksheet ws) {
    var gst = ws.gst;
    if (gst <= 0) gst = 10;
    if (gst <= 1) gst *= 100; // legacy files storing 0.10 as a fraction
    return gst / 100;
  }

  Set<String> _cols(String table) {
    try {
      return {
        for (final row in _db.select('PRAGMA table_info("$table")'))
          row['name'].toString(),
      };
    } on SqliteException {
      return {};
    }
  }

  bool _has(String table) => _cols(table).isNotEmpty;

  List<Map<String, Object?>> _select(String table, List<String> wanted) {
    final cols = _cols(table);
    final present = [
      for (final c in wanted)
        if (cols.contains(c)) c,
    ];
    if (present.isEmpty) return [];
    final sql = 'SELECT ${present.map((c) => '"$c"').join(', ')} FROM "$table"';
    return [
      for (final row in _db.select(sql)) {for (final c in present) c: row[c]},
    ];
  }

  // ---- worksheets -----------------------------------------------------
  List<Worksheet> worksheets() {
    if (!_has('bas')) return [];
    final rows = _db.select(
      'SELECT tax_year, business_name, abn, bas_name, gst, complete '
      'FROM bas ORDER BY tax_year',
    );
    return [
      for (final row in rows)
        Worksheet(
          taxYear: asInt(row['tax_year']),
          businessName: (row['business_name'] ?? '').toString(),
          abn: (row['abn'] ?? '').toString(),
          basName: (row['bas_name'] ?? '').toString(),
          gst: asDouble(row['gst'], 10),
          complete: asBool(row['complete']),
        ),
    ];
  }

  Worksheet worksheet(int taxYear, {String? businessName}) {
    for (final ws in worksheets()) {
      if (ws.taxYear == taxYear &&
          (businessName == null || ws.businessName == businessName)) {
        return ws;
      }
    }
    throw StateError('no worksheet for tax year $taxYear');
  }

  // ---- transactions ---------------------------------------------------
  static const Map<String, List<String>> wanted = {
    'income': [
      'id',
      'entry_date',
      'income_category',
      'income_type',
      'amount',
      'nett_gst',
      'gst',
      'notes',
    ],
    'expenses': [
      'id',
      'entry_date',
      'expense_category',
      'expense_type',
      'amount',
      'business_use',
      'business_amount',
      'nett_gst',
      'gst',
      'notes',
    ],
    'wages': [
      'id',
      'entry_date',
      'employee',
      'wage',
      'withheld_type',
      'withheld',
      'superannuation',
      'notes',
    ],
    'categories': [
      'id',
      'category',
      'category_type',
      'includes_gst',
      'super_percent',
      'business_use',
      'capital',
      'cogs',
    ],
    'extras': ['id', 'label', 'quarter', 'amount'],
  };

  List<Map<String, Object?>> transactions(Worksheet ws, String kind) {
    final table = _table(ws, kind);
    if (!_has(table)) return [];
    if (kind == 'categories') {
      final cols = _cols(table);
      final present = [
        for (final c in wanted[kind]!)
          if (cols.contains(c)) c,
      ];
      if (present.isEmpty) return [];
      final names = present.map((c) => '"$c"').join(', ');
      final rows = _db.select('SELECT rowid AS _rowid, $names FROM "$table"');
      return [
        for (final row in rows)
          {for (final c in present) c: row[c], '_rowid': row['_rowid']},
      ];
    }
    final rows = _select(table, wanted[kind]!);
    if (const ['income', 'expenses', 'wages'].contains(kind)) {
      rows.sort((a, b) {
        final dateCompare = (a['entry_date'] ?? '').toString().compareTo(
          (b['entry_date'] ?? '').toString(),
        );
        if (dateCompare != 0) return dateCompare;
        return asInt(a['id']).compareTo(asInt(b['id']));
      });
    }
    return rows;
  }

  List<Map<String, Object?>> preferences() {
    if (!_has('preferences')) return [];
    return _select('preferences', [
      'id',
      'name',
      'field1',
      'field2',
      'field3',
      'field4',
    ]);
  }

  // ---- GST arithmetic (must match the stored values) ------------------
  static ({double nettGst, double gst}) deriveIncome(
    double amount,
    String? incomeType, {
    double gstRate = 0.10,
  }) {
    final type = (incomeType ?? '').toLowerCase();
    final noGst =
        type.contains('gst-free') ||
        type.contains('gst free') ||
        type.contains('export');
    final gst = noGst ? 0.0 : roundCents(amount * gstRate / (1 + gstRate));
    return (nettGst: roundCents(amount - gst), gst: gst);
  }

  static ({
    double businessUse,
    double businessAmount,
    double nettGst,
    double gst,
  })
  deriveExpense(
    double amount,
    Object? businessUse,
    String? expenseType, {
    double gstRate = 0.10,
  }) {
    final use = businessUse == null || businessUse == ''
        ? 100.0
        : asDouble(businessUse, 100);
    // GST-free and input-taxed purchases both produce no 1B credit.
    final noGst = ExpenseTypes.noGstCredit(expenseType);
    final gst = noGst ? 0.0 : roundCents(amount * gstRate / (1 + gstRate));
    return (
      businessUse: use,
      businessAmount: roundCents(amount * use / 100),
      nettGst: roundCents(amount - gst),
      gst: gst,
    );
  }

  // ---- write operations ------------------------------------------------
  int _insert(String table, Map<String, Object?> data) {
    final cols = _cols(table);
    final keys = [
      for (final k in data.keys)
        if (cols.contains(k)) k,
    ];
    if (keys.isEmpty) throw StateError('no known columns for $table');
    final names = keys.map((k) => '"$k"').join(', ');
    final placeholders = List.filled(keys.length, '?').join(', ');
    _db.execute('INSERT INTO "$table" ($names) VALUES ($placeholders)', [
      for (final k in keys) data[k],
    ]);
    return _db.lastInsertRowId;
  }

  void _update(String table, Object id, Map<String, Object?> data) {
    final cols = _cols(table);
    final keys = [
      for (final k in data.keys)
        if (cols.contains(k)) k,
    ];
    if (keys.isEmpty) throw StateError('no known columns for $table');
    final sets = keys.map((k) => '"$k" = ?').join(', ');
    _db.execute('UPDATE "$table" SET $sets WHERE id = ?', [
      for (final k in keys) data[k],
      id,
    ]);
  }

  /// Adds an income, expense or wage row, deriving GST and business-use fields.
  int addTransaction(Worksheet ws, String kind, Map<String, Object?> data) {
    _ensureWritable();
    final table = _table(ws, kind);
    final d = Map<String, Object?>.from(data);
    final override = d.remove('gst_override');
    final rate = _gstRate(ws);
    if (kind == 'income') {
      final derived = deriveIncome(
        asDouble(d['amount']),
        d['income_type']?.toString(),
        gstRate: rate,
      );
      d['nett_gst'] = derived.nettGst;
      d['gst'] = derived.gst;
      d.putIfAbsent('notes', () => '');
    } else if (kind == 'expenses') {
      final amount = asDouble(d['amount']);
      final type = d['expense_type']?.toString();
      final derived = deriveExpense(
        amount,
        d['business_use'],
        type,
        gstRate: rate,
      );
      var gst = derived.gst;
      if (override != null && !ExpenseTypes.noGstCredit(type)) {
        final maxGst = roundCents(amount * rate / (1 + rate));
        gst = roundCents(asDouble(override)).clamp(0.0, maxGst).toDouble();
      }
      d['business_use'] = derived.businessUse;
      d['business_amount'] = derived.businessAmount;
      d['nett_gst'] = roundCents(amount - gst);
      d['gst'] = gst;
      d.putIfAbsent('notes', () => '');
    } else if (kind == 'wages') {
      d.putIfAbsent('notes', () => '');
    }
    d.putIfAbsent('created_date', () => _now());
    return _insert(table, d);
  }

  void updateTransaction(
    Worksheet ws,
    String kind,
    int rowId,
    Map<String, Object?> data,
  ) {
    _ensureWritable();
    final table = _table(ws, kind);
    final rows = _db.select('SELECT * FROM "$table" WHERE id = ?', [rowId]);
    if (rows.isEmpty) throw StateError('no $kind row with id $rowId');
    final merged = <String, Object?>{};
    final row = rows.first;
    for (final name in _cols(table)) {
      merged[name] = row[name];
    }
    merged.addAll(data);

    final payload = Map<String, Object?>.from(data)..remove('gst_override');
    final rate = _gstRate(ws);
    if (kind == 'income') {
      final derived = deriveIncome(
        asDouble(merged['amount']),
        merged['income_type']?.toString(),
        gstRate: rate,
      );
      payload['nett_gst'] = derived.nettGst;
      payload['gst'] = derived.gst;
    } else if (kind == 'expenses') {
      final amount = asDouble(merged['amount']);
      final type = merged['expense_type']?.toString();
      final derived = deriveExpense(
        amount,
        merged['business_use'],
        type,
        gstRate: rate,
      );
      final changed =
          (asDouble(row['amount']) - amount).abs() > 0.000001 ||
          (row['expense_type'] ?? '').toString() != (type ?? '') ||
          (asDouble(row['business_use'], 100) - derived.businessUse).abs() >
              0.000001;
      payload['business_use'] = derived.businessUse;
      payload['business_amount'] = derived.businessAmount;
      if (changed) {
        payload['nett_gst'] = derived.nettGst;
        payload['gst'] = derived.gst;
      }
    }
    _update(table, rowId, payload);
  }

  void deleteTransaction(Worksheet ws, String kind, int rowId) {
    deleteTransactions(ws, kind, [rowId]);
  }

  /// Deletes several rows after one backup of the file.
  void deleteTransactions(Worksheet ws, String kind, List<int> rowIds) {
    _ensureWritable();
    final table = _table(ws, kind);
    if (rowIds.isEmpty) return;
    backup();
    for (final rowId in rowIds) {
      _db.execute('DELETE FROM "$table" WHERE id = ?', [rowId]);
    }
  }

  int addCategory(Worksheet ws, Map<String, Object?> data) {
    _ensureWritable();
    final table = _table(ws, 'categories');
    final d = Map<String, Object?>.from(data);
    d.putIfAbsent('category_type', () => 'EXPENSE');
    return _insert(table, d);
  }

  void deleteCategory(Worksheet ws, int rowId) {
    _ensureWritable();
    final table = _table(ws, 'categories');
    _db.execute('DELETE FROM "$table" WHERE rowid = ?', [rowId]);
  }

  /// Renames a category on every transaction in this worksheet too.
  int updateCategory(Worksheet ws, int rowId, Map<String, Object?> data) {
    _ensureWritable();
    final table = _table(ws, 'categories');
    final old = _db.select(
      'SELECT category, category_type FROM "$table" WHERE rowid = ?',
      [rowId],
    );
    final oldCategory = old.isEmpty ? null : old.first['category']?.toString();
    final oldType = old.isEmpty
        ? null
        : old.first['category_type']?.toString().toUpperCase();

    final cols = _cols(table);
    final keys = [
      for (final k in data.keys)
        if (cols.contains(k)) k,
    ];
    if (keys.isNotEmpty) {
      final sets = keys.map((k) => '"$k" = ?').join(', ');
      _db.execute('UPDATE "$table" SET $sets WHERE rowid = ?', [
        for (final k in keys) data[k],
        rowId,
      ]);
    }

    final newName = data['category']?.toString();
    var updated = 0;
    if (oldCategory != null && newName != null && oldCategory != newName) {
      final mapping = {
        'INCOME': ('income', 'income_category'),
        'EXPENSE': ('expenses', 'expense_category'),
        'EMPLOYEE': ('wages', 'employee'),
      }[oldType ?? data['category_type']?.toString().toUpperCase()];
      if (mapping != null) {
        final target = _table(ws, mapping.$1);
        if (_has(target)) {
          _db.execute(
            'UPDATE "$target" SET "${mapping.$2}" = ? WHERE "${mapping.$2}" = ?',
            [newName, oldCategory],
          );
          updated = _db.updatedRows;
        }
      }
    }
    return updated;
  }

  /// Stores an extra amount. Zero clears the row rather than saving a 0 row,
  /// so a blank field stays absent from the file.
  void setExtra(Worksheet ws, String label, int quarter, double amount) {
    _ensureWritable();
    final table = _table(ws, 'extras');
    final existing = _db.select(
      'SELECT id FROM "$table" WHERE label = ? AND quarter = ?',
      [label, quarter],
    );
    if (amount == 0) {
      if (existing.isNotEmpty) {
        _db.execute(
          'DELETE FROM "$table" WHERE label = ? AND quarter = ?',
          [label, quarter],
        );
      }
      return;
    }
    if (existing.isNotEmpty) {
      _db.execute('UPDATE "$table" SET amount = ? WHERE id = ?', [
        amount,
        existing.first['id'],
      ]);
    } else {
      _db.execute(
        'INSERT INTO "$table" (label, quarter, amount) VALUES (?, ?, ?)',
        [label, quarter, amount],
      );
    }
  }

  double extraAmount(Worksheet ws, String label, int quarter) {
    final table = _table(ws, 'extras');
    if (!_has(table)) return 0;
    final rows = _db.select(
      'SELECT amount FROM "$table" WHERE label = ? AND quarter = ?',
      [label, quarter],
    );
    return rows.isEmpty ? 0 : asDouble(rows.first['amount']);
  }

  // ---- worksheets ------------------------------------------------------
  Map<String, int> worksheetCounts(Worksheet ws) => {
    for (final kind in kinds) kind: transactions(ws, kind).length,
  };

  bool _cloneSchema(String templateTable, String newTable) {
    final row = _db.select(
      "SELECT sql FROM sqlite_master WHERE type='table' AND name=?",
      [templateTable],
    );
    if (row.isEmpty) return false;
    final sql = row.first['sql']?.toString() ?? '';
    if (sql.isEmpty) return false;
    _db.execute(sql.replaceFirst(templateTable, newTable));
    return true;
  }

  Worksheet createWorksheet({
    required String businessName,
    String abn = '',
    required int taxYear,
    double gst = 10.0,
    bool copyCategories = true,
  }) {
    _ensureWritable();
    final name = businessName.trim();
    if (name.isEmpty) throw ArgumentError('business name is required');
    final existing = worksheets();
    if (existing.any(
      (w) =>
          w.taxYear == taxYear &&
          w.businessName.toLowerCase() == name.toLowerCase(),
    )) {
      throw ArgumentError(
        'a worksheet already exists for $name in ${fyLabel(taxYear)}',
      );
    }

    final prefix = name.toLowerCase().replaceAll(RegExp('[^a-z0-9]'), '');
    final base = '${prefix.isEmpty ? 'business' : prefix}$taxYear';
    var basName = base;
    var n = 1;
    while (existing.any((w) => w.basName == basName) ||
        _has('${basName}_income')) {
      n++;
      basName = '${base}_$n';
    }

    final same = existing
        .where((w) => w.businessName.toLowerCase() == name.toLowerCase())
        .toList();
    Worksheet? template;
    if (same.isNotEmpty) {
      template = same.reduce((a, b) => a.taxYear >= b.taxYear ? a : b);
    } else if (existing.isNotEmpty) {
      template = existing.reduce((a, b) => a.taxYear >= b.taxYear ? a : b);
    }

    _db.execute('BEGIN');
    try {
      for (final kind in kinds) {
        final newTable = '${basName}_$kind';
        var cloned = false;
        if (template != null && _has('${template.basName}_$kind')) {
          cloned = _cloneSchema('${template.basName}_$kind', newTable);
        }
        if (!cloned) {
          _db.execute(defaultSchemas[kind]!.replaceFirst('{name}', newTable));
        }
      }

      _insert('bas', {
        'tax_year': taxYear,
        'business_name': name,
        'abn': abn,
        'bas_name': basName,
        'gst': gst,
        'created_date': _now(),
        'complete': 'FALSE',
      });

      if (copyCategories && template != null) {
        final src = '${template.basName}_categories';
        final dst = '${basName}_categories';
        final sourceCols = _cols(src);
        final destCols = _cols(dst);
        final keep = [
          'category',
          'category_type',
          'includes_gst',
          'super_percent',
          'business_use',
          'cogs',
          'capital',
        ].where((c) => sourceCols.contains(c) && destCols.contains(c)).toList();
        if (keep.isNotEmpty) {
          final names = keep.map((c) => '"$c"').join(', ');
          final rows = _db.select('SELECT $names FROM "$src"');
          final placeholders = List.filled(keep.length, '?').join(', ');
          for (final row in rows) {
            _db.execute('INSERT INTO "$dst" ($names) VALUES ($placeholders)', [
              for (final c in keep) row[c],
            ]);
          }
        }
      }
      _db.execute('COMMIT');
    } catch (_) {
      _db.execute('ROLLBACK');
      rethrow;
    }

    return worksheets().firstWhere((w) => w.basName == basName);
  }

  void deleteWorksheet(Worksheet ws) {
    _ensureWritable();
    backup();
    _db.execute('BEGIN');
    try {
      for (final kind in kinds) {
        _db.execute('DROP TABLE IF EXISTS "${_table(ws, kind)}"');
      }
      _db.execute('DELETE FROM bas WHERE bas_name = ?', [ws.basName]);
      _db.execute('COMMIT');
    } catch (_) {
      _db.execute('ROLLBACK');
      rethrow;
    }
  }

  Worksheet duplicateWorksheet(Worksheet ws, {int? taxYear}) {
    return createWorksheet(
      businessName: ws.businessName,
      abn: ws.abn,
      taxYear: taxYear ?? ws.taxYear + 1,
      gst: ws.gst,
    );
  }

  // ---- built-in chart of accounts --------------------------------------
  /// Fills a worksheet with the Australian chart of accounts, keeping anything
  /// the person already has. Returns how many categories were added.
  int seedPresetCategories(
    Worksheet ws, {
    List<PresetCategory> presets = auPresetCategories,
  }) {
    _ensureWritable();
    final table = _table(ws, 'categories');
    final existing = {
      for (final row in _select(table, ['category']))
        _norm((row['category'] ?? '').toString()),
    };
    var added = 0;
    for (final preset in presets) {
      final key = _norm(preset.name);
      if (existing.contains(key)) continue;
      existing.add(key);
      _insert(table, {
        'category': preset.name,
        'category_type': preset.type,
        'includes_gst': preset.includesGst ? 'TRUE' : 'FALSE',
        'super_percent': preset.isEmployee ? 12 : null,
        'business_use': preset.businessUse,
        'capital': preset.capital ? 1 : 0,
        'cogs': preset.cogs ? 1 : 0,
      });
      added++;
    }
    return added;
  }

  /// True when the worksheet has no expense categories at all.
  bool needsPresetCategories(Worksheet ws) => _expenseCategoryCount(ws) == 0;

  int _expenseCategoryCount(Worksheet ws) {
    final table = _table(ws, 'categories');
    if (!_has(table)) return 0;
    var count = 0;
    for (final row in _select(table, ['category_type'])) {
      if ((row['category_type'] ?? '').toString().toUpperCase() == 'EXPENSE') {
        count++;
      }
    }
    return count;
  }

  // ---- receipt attachments ---------------------------------------------
  /// Stores the receipt photo (or PDF bytes) against a row.
  void setAttachment(Worksheet ws, String kind, int rowId, Uint8List? bytes) {
    _ensureWritable();
    final table = _table(ws, kind);
    if (!_cols(table).contains('attachment')) return;
    _db.execute('UPDATE "$table" SET attachment = ? WHERE id = ?', [
      bytes,
      rowId,
    ]);
  }

  /// The stored receipt photo for a row, or null.
  Uint8List? attachment(Worksheet ws, String kind, int rowId) {
    final table = _table(ws, kind);
    if (!_has(table) || !_cols(table).contains('attachment')) return null;
    final rows = _db.select('SELECT attachment FROM "$table" WHERE id = ?', [
      rowId,
    ]);
    if (rows.isEmpty) return null;
    final value = rows.first['attachment'];
    if (value is Uint8List) return value;
    return null;
  }

  /// Row ids that have a photo attached, without loading the images.
  Set<int> rowsWithAttachments(Worksheet ws, String kind) {
    final table = _table(ws, kind);
    if (!_has(table) || !_cols(table).contains('attachment')) return {};
    final rows = _db.select(
      'SELECT id FROM "$table" '
      'WHERE attachment IS NOT NULL AND length(attachment) > 0',
    );
    return {for (final row in rows) asInt(row['id'])};
  }

  /// Estimates the stored size of one attachment without returning it.
  int attachmentSize(Worksheet ws, String kind, int rowId) {
    final bytes = attachment(ws, kind, rowId);
    return bytes?.length ?? 0;
  }

  // ---- learning from what the person files ------------------------------
  void _ensureMerchantTable() {
    if (_has('merchant_memory')) return;
    _db.execute(merchantMemorySchema);
  }

  /// Remembers the category chosen for a merchant, incrementing its hit count.
  void rememberMerchant({
    required String merchant,
    required String category,
    String expenseType = ExpenseTypes.nonCapital,
    bool includesGst = true,
    int businessUse = 100,
  }) {
    final key = _merchantKey(merchant);
    if (key.isEmpty || category.isEmpty) return;
    _ensureWritable();
    _ensureMerchantTable();
    final existing = _db.select(
      'SELECT id, hits FROM "merchant_memory" WHERE merchant = ?',
      [key],
    );
    if (existing.isEmpty) {
      _db.execute(
        'INSERT INTO "merchant_memory" '
        '(merchant, category, expense_type, includes_gst, business_use, hits, last_used) '
        'VALUES (?, ?, ?, ?, ?, 1, ?)',
        [key, category, expenseType, includesGst ? 1 : 0, businessUse, _now()],
      );
    } else {
      final hits = asInt(existing.first['hits'], 0);
      _db.execute(
        'UPDATE "merchant_memory" SET category = ?, expense_type = ?, '
        'includes_gst = ?, business_use = ?, hits = ?, last_used = ? '
        'WHERE merchant = ?',
        [
          category,
          expenseType,
          includesGst ? 1 : 0,
          businessUse,
          hits + 1,
          _now(),
          key,
        ],
      );
    }
  }

  /// Everything remembered about merchants, most used first.
  List<Map<String, Object?>> merchantMemory() {
    if (!_has('merchant_memory')) return [];
    return _db
        .select(
          'SELECT merchant, category, expense_type, includes_gst, business_use, '
          'hits, last_used FROM "merchant_memory" ORDER BY hits DESC, last_used DESC',
        )
        .map(
          (row) => <String, Object?>{for (final key in row.keys) key: row[key]},
        )
        .toList();
  }

  /// The classification history the categoriser expects, newest first.
  List<Classification> merchantHistory() {
    return [
      for (final row in merchantMemory())
        Classification(
          category: (row['category'] ?? '').toString(),
          expenseType: (row['expense_type'] ?? ExpenseTypes.nonCapital)
              .toString(),
          includesGst: row['includes_gst'] == null
              ? true
              : asBool(row['includes_gst']),
          confidence: 0.9,
          reason: 'Known merchant: ${(row['merchant'] ?? '').toString()}',
        ),
    ];
  }

  static String _merchantKey(String merchant) => _norm(merchant);

  /// Case/space/punctuation-insensitive key, so "Bank Fees" and "bank fees"
  /// are the same category.
  static String _norm(String value) => value
      .toLowerCase()
      .replaceAll(RegExp(r'[^a-z0-9 ]'), ' ')
      .replaceAll(RegExp(r'\s+'), ' ')
      .trim();

  // ---- duplicate detection ---------------------------------------------
  /// Existing row that looks like the same transaction, or null.
  Map<String, Object?>? findDuplicateTransaction(
    Worksheet ws,
    String kind,
    Map<String, Object?> data, {
    int? excludeId,
  }) {
    if (!const ['income', 'expenses', 'wages'].contains(kind)) return null;
    final table = _table(ws, kind);
    if (!_has(table)) return null;
    final date = (data['entry_date'] ?? '').toString().trim();
    final nameKey = kind == 'wages'
        ? 'employee'
        : kind == 'income'
        ? 'income_category'
        : 'expense_category';
    final amountKey = kind == 'wages' ? 'wage' : 'amount';
    final name = (data[nameKey] ?? '').toString().trim().toLowerCase();
    final amount = asDouble(data[amountKey]);
    for (final row in transactions(ws, kind)) {
      if (excludeId != null && asInt(row['id']) == excludeId) continue;
      final rowDate = (row['entry_date'] ?? '').toString().trim();
      if (rowDate != date) continue;
      final rowName = (row[nameKey] ?? '').toString().trim().toLowerCase();
      if (rowName != name) continue;
      final rowAmount = asDouble(row[amountKey]);
      if ((rowAmount - amount).abs() > 0.011) continue;
      return row;
    }
    return null;
  }

  /// Existing category with the same normalised name + category_type, or null.
  Map<String, Object?>? findDuplicateCategory(
    Worksheet ws, {
    required String name,
    required String categoryType,
    int? excludeRowId,
  }) {
    final table = _table(ws, 'categories');
    if (!_has(table)) return null;
    final targetName = name.trim().toLowerCase();
    final targetType = categoryType.trim().toUpperCase();
    for (final row in transactions(ws, 'categories')) {
      if (excludeRowId != null && asInt(row['_rowid']) == excludeRowId) {
        continue;
      }
      final rowType = (row['category_type'] ?? '')
          .toString()
          .trim()
          .toUpperCase();
      if (rowType != targetType) continue;
      final rowName = (row['category'] ?? '').toString().trim().toLowerCase();
      if (rowName != targetName) continue;
      return row;
    }
    return null;
  }

  /// Looks for an existing expense that is probably the same purchase, so a
  /// receipt photographed twice does not double-count the GST.
  Map<String, Object?>? findDuplicateExpense(
    Worksheet ws, {
    required DateTime date,
    required double amount,
    String? category,
    int withinDays = 3,
  }) {
    final table = _table(ws, 'expenses');
    if (!_has(table)) return null;
    for (final row in transactions(ws, 'expenses')) {
      final otherAmount = asDouble(row['amount']);
      if ((otherAmount - amount).abs() > 0.011) continue;
      final otherDate = parseLooseDate(row['entry_date']);
      if (otherDate == null) continue;
      if (otherDate.difference(date).inDays.abs() > withinDays) continue;
      if (category != null && category.isNotEmpty) {
        final otherCategory = (row['expense_category'] ?? '').toString();
        if (_norm(otherCategory) != _norm(category)) {
          continue;
        }
      }
      return row;
    }
    return null;
  }

  /// Validates that a file looks like a `.qbs` worth opening, without keeping
  /// it open. Returns its worksheets.
  static List<Worksheet> inspect(AppFs fs, String path) {
    final db = open(path, readOnly: true, backupsDir: '', fs: fs);
    try {
      return db.worksheets();
    } finally {
      db.close();
    }
  }

  static String todayIso() => isoDate(DateTime.now());
}
