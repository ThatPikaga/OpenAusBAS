import 'dart:io';

import 'package:bas_mate/data/app_controller.dart';
import 'package:bas_mate/data/app_paths.dart';
import 'package:bas_mate/data/platform/platform_io.dart';
import 'package:bas_mate/data/qbs_database.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  late Directory tmp;
  late IoFs fs;
  late String backups;
  late QbsDatabase db;
  late Worksheet ws;

  setUp(() {
    tmp = Directory.systemTemp.createTempSync('bas_mate_duplicates');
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
  });

  tearDown(() {
    db.close();
    tmp.deleteSync(recursive: true);
  });

  group('findDuplicateTransaction', () {
    test('income matches same date, category and amount', () {
      final id = db.addTransaction(ws, 'income', {
        'entry_date': '2024-01-01',
        'income_category': 'Sales',
        'income_type': 'Income with GST',
        'amount': 1100.0,
      });
      final match = db.findDuplicateTransaction(ws, 'income', {
        'entry_date': ' 2024-01-01 ',
        'income_category': '  sAlEs ',
        'amount': 1100.005,
      });
      expect(match, isNotNull);
      expect(match!['id'], id);

      expect(
        db.findDuplicateTransaction(ws, 'income', {
          'entry_date': '2024-01-02',
          'income_category': 'Sales',
          'amount': 1100.0,
        }),
        isNull,
      );
      expect(
        db.findDuplicateTransaction(ws, 'income', {
          'entry_date': '2024-01-01',
          'income_category': 'Other',
          'amount': 1100.0,
        }),
        isNull,
      );
      expect(
        db.findDuplicateTransaction(ws, 'income', {
          'entry_date': '2024-01-01',
          'income_category': 'Sales',
          'amount': 1100.02,
        }),
        isNull,
      );
      expect(
        db.findDuplicateTransaction(ws, 'income', {
          'entry_date': '2024-01-01',
          'income_category': 'Sales',
          'amount': 1100.0,
        }, excludeId: id),
        isNull,
      );
    });

    test('expense matches same date, category and amount', () {
      final id = db.addTransaction(ws, 'expenses', {
        'entry_date': '2024-02-03',
        'expense_category': 'Fuel',
        'expense_type': 'Non-Capital Expense',
        'amount': 88.0,
        'business_use': 100,
      });
      final match = db.findDuplicateTransaction(ws, 'expenses', {
        'entry_date': '2024-02-03',
        'expense_category': ' fuel ',
        'amount': 88.01,
      });
      expect(match, isNotNull);
      expect(match!['id'], id);

      expect(
        db.findDuplicateTransaction(ws, 'expenses', {
          'entry_date': '2024-02-04',
          'expense_category': 'Fuel',
          'amount': 88.0,
        }),
        isNull,
      );
      expect(
        db.findDuplicateTransaction(ws, 'expenses', {
          'entry_date': '2024-02-03',
          'expense_category': 'Repairs',
          'amount': 88.0,
        }),
        isNull,
      );
      expect(
        db.findDuplicateTransaction(ws, 'expenses', {
          'entry_date': '2024-02-03',
          'expense_category': 'Fuel',
          'amount': 89.0,
        }),
        isNull,
      );
      expect(
        db.findDuplicateTransaction(ws, 'expenses', {
          'entry_date': '2024-02-03',
          'expense_category': 'Fuel',
          'amount': 88.0,
        }, excludeId: id),
        isNull,
      );
    });

    test('wage matches same date, employee and wage', () {
      final id = db.addTransaction(ws, 'wages', {
        'entry_date': '2024-03-05',
        'employee': 'Alex Smith',
        'wage': 500.0,
        'withheld_type': 'PAYG Tax Withheld',
        'withheld': 50.0,
        'superannuation': 60.0,
      });
      final match = db.findDuplicateTransaction(ws, 'wages', {
        'entry_date': '2024-03-05',
        'employee': ' alex smith ',
        'wage': 500.005,
      });
      expect(match, isNotNull);
      expect(match!['id'], id);

      expect(
        db.findDuplicateTransaction(ws, 'wages', {
          'entry_date': '2024-03-06',
          'employee': 'Alex Smith',
          'wage': 500.0,
        }),
        isNull,
      );
      expect(
        db.findDuplicateTransaction(ws, 'wages', {
          'entry_date': '2024-03-05',
          'employee': 'Someone Else',
          'wage': 500.0,
        }),
        isNull,
      );
      expect(
        db.findDuplicateTransaction(ws, 'wages', {
          'entry_date': '2024-03-05',
          'employee': 'Alex Smith',
          'wage': 500.02,
        }),
        isNull,
      );
      expect(
        db.findDuplicateTransaction(ws, 'wages', {
          'entry_date': '2024-03-05',
          'employee': 'Alex Smith',
          'wage': 500.0,
        }, excludeId: id),
        isNull,
      );
    });
  });

  group('findDuplicateCategory', () {
    test(
      'matches type and name case-insensitively, respects type and exclusion',
      () {
        final id = db.addCategory(ws, {
          'category': 'Sales',
          'category_type': 'INCOME',
        });
        final rowId = db
            .transactions(ws, 'categories')
            .firstWhere((row) => row['id'] == id)['_rowid'];

        final match = db.findDuplicateCategory(
          ws,
          name: '  sAlEs ',
          categoryType: ' income ',
        );
        expect(match, isNotNull);
        expect(match!['category'], 'Sales');

        expect(
          db.findDuplicateCategory(ws, name: 'Sales', categoryType: 'EXPENSE'),
          isNull,
        );
        expect(
          db.findDuplicateCategory(
            ws,
            name: 'Sales',
            categoryType: 'INCOME',
            excludeRowId: rowId as int,
          ),
          isNull,
        );
      },
    );
  });

  group('AppController helpers', () {
    late AppController controller;

    setUp(() async {
      controller = AppController(
        AppPaths(IoFs(root: tmp.path, scratchDir: '${tmp.path}/tmp'))
          ..ensureDirs(),
      );
      await controller.init();
      await controller.createFirstWorksheet(
        businessName: 'Test',
        abn: '51824753556',
        taxYear: 2024,
        gst: 10,
        copyCategories: false,
      );
    });

    tearDown(() {
      controller.dispose();
    });

    test('delegate to the open worksheet', () {
      controller.addTransaction('income', {
        'entry_date': '2024-01-01',
        'income_category': 'Sales',
        'income_type': 'Income with GST',
        'amount': 1100.0,
      });
      final txn = controller.findDuplicateTransaction('income', {
        'entry_date': '2024-01-01',
        'income_category': 'sales',
        'amount': 1100.0,
      });
      expect(txn, isNotNull);
      expect(txn!['income_category'], 'Sales');

      final categoryId = controller.database!.addCategory(
        controller.worksheet!,
        {'category': 'Sales', 'category_type': 'INCOME'},
      );
      final cat = controller.findDuplicateCategory(
        name: 'SALES',
        categoryType: 'INCOME',
      );
      expect(cat, isNotNull);
      expect(cat!['category'], 'Sales');
      final rowId = cat['_rowid'] as int;
      expect(
        controller.findDuplicateCategory(
          name: 'Sales',
          categoryType: 'INCOME',
          excludeRowId: rowId,
        ),
        isNull,
      );
      expect(categoryId, isPositive);
    });
  });
}
