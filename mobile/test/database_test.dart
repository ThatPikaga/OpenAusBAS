import 'dart:io';

import 'package:bas_mate/core/bas.dart' as bas;
import 'package:bas_mate/core/reports.dart';
import 'package:bas_mate/data/platform/platform_io.dart';
import 'package:bas_mate/data/qbs_database.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  late Directory tmp;
  late IoFs fs;
  late String backups;
  late QbsDatabase db;
  late Worksheet ws;
  late int incomeId;

  setUp(() {
    tmp = Directory.systemTemp.createTempSync('bas_mate_test');
    fs = IoFs(root: tmp.path, scratchDir: '${tmp.path}/tmp');
    backups = '${tmp.path}/backups';
    db = QbsDatabase.open(
      '${tmp.path}/test.qbs',
      readOnly: false,
      backupsDir: backups,
      fs: fs,
    );
    ws = db.createWorksheet(
      businessName: 'Test',
      abn: '51824753556',
      taxYear: 2024,
    );
    incomeId = db.addTransaction(ws, 'income', {
      'entry_date': '2024-01-01',
      'income_category': 'Sales',
      'income_type': 'Income with GST',
      'amount': 1100.0,
      'notes': '',
    });
  });

  tearDown(() {
    db.close();
    tmp.deleteSync(recursive: true);
  });

  test('creates a worksheet and derives GST', () {
    final rows = db.transactions(ws, 'income');
    expect(rows, hasLength(1));
    expect(rows.first['gst'], 100.0);
    expect(rows.first['nett_gst'], 1000.0);
  });

  test('partial update keeps derived values', () {
    db.updateTransaction(ws, 'income', incomeId, {'notes': 'just a note'});
    final row = db.transactions(ws, 'income').first;
    expect(row['gst'], 100.0);
    expect(row['nett_gst'], 1000.0);
    expect(row['notes'], 'just a note');
  });

  test('uses the worksheet GST rate', () {
    final fifteen = db.createWorksheet(
      businessName: 'Fifteen',
      taxYear: 2025,
      gst: 15,
    );
    final id = db.addTransaction(fifteen, 'income', {
      'entry_date': '2024-08-01',
      'income_type': 'Income with GST',
      'amount': 1150.0,
    });
    final row = db
        .transactions(fifteen, 'income')
        .firstWhere((r) => r['id'] == id);
    expect(row['gst'], 150.0);
  });

  test('backup is a valid snapshot', () {
    final dest = db.backup();
    expect(fs.exists(dest), isTrue);
    final copy = QbsDatabase.open(dest, backupsDir: backups, fs: fs);
    try {
      expect(copy.worksheets(), hasLength(1));
      expect(copy.transactions(copy.worksheets().first, 'income'), hasLength(1));
    } finally {
      copy.close();
    }
  });

  test('rejects a file that is not SQLite', () {
    final bad = '${tmp.path}/bad.qbs';
    fs.writeString(bad, 'not a database');
    expect(
      () => QbsDatabase.open(bad, backupsDir: backups, fs: fs),
      throwsA(isA<InvalidQbsException>()),
    );
  });

  test('renaming a category renames its transactions', () {
    final categoryId = db.addCategory(ws, {
      'category': 'Sales',
      'category_type': 'INCOME',
      'includes_gst': 'TRUE',
      'business_use': 100,
    });
    final updated = db.updateCategory(
      ws,
      categoryId,
      {'category': 'Cafe sales', 'category_type': 'INCOME'},
    );
    expect(updated, 1);
    final renamed = db.createWorksheet(businessName: 'Rename', taxYear: 2025);
    final cat = db.addCategory(renamed, {
      'category': 'Old',
      'category_type': 'INCOME',
    });
    final id = db.addTransaction(renamed, 'income', {
      'entry_date': '2024-08-01',
      'income_category': 'Old',
      'amount': 110.0,
    });
    expect(db.updateCategory(renamed, cat, {'category': 'New'}), 1);
    final row = db
        .transactions(renamed, 'income')
        .firstWhere((r) => r['id'] == id);
    expect(row['income_category'], 'New');
  });

  test('quarter filters and annual totals', () {
    db.addTransaction(ws, 'expenses', {
      'entry_date': '2024-01-15',
      'expense_category': 'Rent',
      'expense_type': 'Non-Capital Expense',
      'amount': 220.0,
      'business_use': 100,
    });
    final values = bas.computeBas(
      income: db.transactions(ws, 'income'),
      expenses: db.transactions(ws, 'expenses'),
      fyEnd: 2024,
      quarter: 3,
    );
    expect(values['1A'], 100);
    expect(values['1B'], 20);
    expect(values['9'], 80);
  });

  test('income report aggregates by quarter', () {
    db.addTransaction(ws, 'income', {
      'entry_date': '2024-04-01',
      'income_category': 'Sales',
      'income_type': 'Income with GST',
      'amount': 550.0,
    });
    final report = buildReport(
      kind: ReportKind.income,
      period: ReportPeriod.quarterly,
      mode: ReportMode.inclusive,
      fyEnd: 2024,
      income: db.transactions(ws, 'income'),
      expenses: const [],
      wages: const [],
      categories: [
        {'category': 'Sales', 'category_type': 'INCOME'},
      ],
    );
    final salesRow = report.rows.firstWhere((r) => r.first == 'Sales');
    expect(salesRow[3], r'$1,100.00'); // Q3 Jan–Mar
    expect(salesRow[4], r'$550.00'); // Q4 Apr–Jun
    expect(salesRow[5], r'$1,650.00'); // Annual
  });

  test('CSV headers match the Records list and PDF', () {
    final csv = recordsTable('income', db.transactions(ws, 'income'), TableFormat.csv);
    expect(csv.split('\n').first, recordsHead('income').join(','));
    expect(csv, contains('Sales'));
  });

  test('deletes a worksheet and its tables', () {
    db.deleteWorksheet(ws);
    expect(db.worksheets(), isEmpty);
    expect(db.transactions(ws, 'income'), isEmpty);
  });

  test('duplicate worksheet carries categories but not rows', () {
    db.addCategory(ws, {'category': 'Sales', 'category_type': 'INCOME'});
    final copy = db.duplicateWorksheet(ws);
    expect(copy.taxYear, 2025);
    expect(db.transactions(copy, 'categories'), hasLength(1));
    expect(db.transactions(copy, 'income'), isEmpty);
  });

  test('a receipt GST override is stored and survives an unrelated edit', () {
    final id = db.addTransaction(ws, 'expenses', {
      'entry_date': '2024-01-02',
      'expense_category': 'Mixed',
      'expense_type': 'Non-Capital Expense',
      'amount': 55.0,
      'business_use': 50,
      'gst_override': 2.0,
    });
    Map<String, Object?> row() =>
        db.transactions(ws, 'expenses').firstWhere((r) => r['id'] == id);
    expect(row()['gst'], 2.0);
    expect(row()['nett_gst'], 53.0);
    expect(row()['business_use'], 50);
    expect(row()['business_amount'], 27.5);
    expect(row().containsKey('gst_override'), isFalse);

    // Editing the notes (as the editor sends every field, unchanged) keeps it.
    db.updateTransaction(ws, 'expenses', id, {
      'entry_date': '2024-01-02',
      'expense_category': 'Mixed',
      'expense_type': 'Non-Capital Expense',
      'amount': 55.0,
      'business_use': 50,
      'notes': 'edited',
    });
    expect(row()['gst'], 2.0);
    expect(row()['nett_gst'], 53.0);
    expect(row()['notes'], 'edited');

    // Batch edit sends only the changed fields.
    db.updateTransaction(ws, 'expenses', id, {'notes': 'batch'});
    expect(row()['gst'], 2.0);
    expect(row()['nett_gst'], 53.0);

    // Changing the amount or type recomputes the derived GST.
    db.updateTransaction(ws, 'expenses', id, {'amount': 110.0});
    expect(row()['gst'], 10.0);
    expect(row()['nett_gst'], 100.0);
  });

  test('a GST override is clamped and ignored without a GST credit', () {
    int add(double amount, Object? override, String type) =>
        db.addTransaction(ws, 'expenses', {
          'entry_date': '2024-01-03',
          'expense_category': 'Mixed',
          'expense_type': type,
          'amount': amount,
          'business_use': 100,
          'gst_override': override,
        });
    final over = add(55.0, 20.0, 'Non-Capital Expense');
    final negative = add(55.0, -1.0, 'Non-Capital Expense');
    final free = add(55.0, 2.0, 'GST-Free Expense');
    Map<String, Object?> row(int id) =>
        db.transactions(ws, 'expenses').firstWhere((r) => r['id'] == id);
    expect(row(over)['gst'], 5.0);
    expect(row(over)['nett_gst'], 50.0);
    expect(row(negative)['gst'], 0.0);
    expect(row(negative)['nett_gst'], 55.0);
    expect(row(free)['gst'], 0.0);
  });

  test('clearing an extra removes the row', () {
    db.setExtra(ws, 'G23', 1, 450.0);
    expect(db.extraAmount(ws, 'G23', 1), 450.0);
    db.setExtra(ws, 'G23', 1, 0.0);
    expect(db.extraAmount(ws, 'G23', 1), 0.0);
    expect(
      db.transactions(ws, 'extras').where((r) => r['label'] == 'G23'),
      isEmpty,
    );
  });

  test('rejects a SQLite file that fails the integrity check', () {
    final path = '${tmp.path}/corrupt.qbs';
    final other = QbsDatabase.open(
      path,
      readOnly: false,
      backupsDir: backups,
      fs: fs,
    );
    final w = other.createWorksheet(
      businessName: 'Corrupt',
      taxYear: 2024,
    );
    for (var i = 0; i < 100; i++) {
      other.addTransaction(w, 'income', {
        'entry_date': '2024-01-0${(i % 9) + 1}',
        'income_type': 'Income with GST',
        'amount': 100.0 + i,
      });
    }
    other.close();
    final bytes = File(path).readAsBytesSync();
    expect(bytes.length, greaterThan(8192));
    // Corrupt the first freeblock pointer of page 2: SQLite still opens the
    // file, but quick_check reports "free space corruption" instead of ok.
    final corrupt = bytes.toList();
    corrupt[4097] = 0xFF;
    File(path).writeAsBytesSync(corrupt);
    expect(
      () => QbsDatabase.open(path, backupsDir: backups, fs: fs),
      throwsA(isA<InvalidQbsException>()),
    );
  });
}
