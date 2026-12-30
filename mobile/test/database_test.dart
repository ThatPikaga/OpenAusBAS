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
}
