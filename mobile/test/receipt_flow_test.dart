import 'dart:io';
import 'dart:typed_data';

import 'package:bas_mate/data/app_controller.dart';
import 'package:bas_mate/data/app_paths.dart';
import 'package:bas_mate/data/platform/platform_io.dart';
import 'package:bas_mate/data/qbs_database.dart';
import 'package:bas_mate/receipts/decision.dart';
import 'package:bas_mate/receipts/models.dart';
import 'package:flutter_test/flutter_test.dart';

/// End-to-end of the receipt pipeline minus the camera and OCR engines: text
/// in, category suggestion out, confirmed expense in the ledger with the photo
/// attached and the merchant remembered.
void main() {
  late Directory tmp;
  late AppController controller;

  setUp(() async {
    tmp = Directory.systemTemp.createTempSync('bas_mate_receipts');
    final paths = AppPaths(IoFs(root: tmp.path, scratchDir: '${tmp.path}/t'))
      ..ensureDirs();
    controller = AppController(paths);
    await controller.init();
    await controller.createFirstWorksheet(
      businessName: 'Test Bakery',
      abn: '51824753556',
      taxYear: 2027,
      gst: 10,
    );
  });

  tearDown(() {
    try {
      controller.dispose();
    } on Object {
      // Some tests dispose here to simulate closing the app.
    }
    if (tmp.existsSync()) tmp.deleteSync(recursive: true);
  });

  const bunnings = '''
BUNNINGS WAREHOUSE
ABN 26 008 672 179
123 HARDWARE RD, TOOWONG QLD 4066
16/08/2026  14:32
DRILL BIT SET        49.00
SCREWS                5.50
TOTAL                54.50
GST INCLUDED          4.95
EFTPOS               54.50
''';

  test('new worksheets are seeded with the Australian chart of accounts', () {
    final expenses = controller.categoryNames(CategoryTypes.expense);
    expect(expenses.length, greaterThan(100));
    expect(expenses, contains('Fuel'));
    expect(expenses, contains('Bank Fees & Charges'));
    // Income categories come from the same presets.
    expect(controller.categoryNames(CategoryTypes.income), isNotEmpty);
  });

  test('a scanned receipt is parsed, categorised and saved with its photo', () {
    final args = controller.prepareReceipt(
      rawText: bunnings,
      imageBytes: Uint8List.fromList(List.filled(64, 7)),
      now: DateTime(2026, 8, 20),
    );

    expect(args.receipt.total, 54.50);
    expect(args.receipt.gst, closeTo(4.95, 0.001));
    expect(args.receipt.date, DateTime(2026, 8, 16));
    expect(args.receipt.merchant!.toUpperCase(), contains('BUNNINGS'));
    expect(args.suggestion.category, isNotEmpty);
    expect(args.suggestion.category, isNot('Uncategorised'));
    expect(args.knownCategories, contains(args.suggestion.category));
    expect(args.gstRate, 0.10);
    expect(args.duplicate, isNull);

    final saved = controller.addExpenseFromReceipt(
      ReceiptDecision(
        category: args.suggestion.category,
        expenseType: args.suggestion.expenseType,
        date: DateTime(2026, 8, 16),
        amount: 54.50,
        businessUse: 100,
        notes: 'DRILL BIT SET',
      ),
      image: Uint8List.fromList(List.filled(64, 7)),
      merchant: args.receipt.merchant,
    );
    expect(saved, isNotNull);

    final row = controller.expenses.single;
    expect(row['amount'], 54.50);
    expect(row['gst'], closeTo(4.95, 0.02));
    expect(row['entry_date'], '2026-08-16');
    expect(row['expense_category'], args.suggestion.category);
    expect(controller.hasAttachment(row['id'] as int), isTrue);
    final stored = controller.attachmentFor('expenses', row['id'] as int);
    expect(stored, hasLength(64));
  });

  test('the same receipt twice is flagged as a duplicate', () {
    final first = controller.prepareReceipt(
      rawText: bunnings,
      imageBytes: null,
      now: DateTime(2026, 8, 20),
    );
    controller.addExpenseFromReceipt(
      ReceiptDecision(
        category: first.suggestion.category,
        expenseType: first.suggestion.expenseType,
        date: first.receipt.date!,
        amount: first.receipt.total!,
      ),
      merchant: first.receipt.merchant,
    );

    final second = controller.prepareReceipt(
      rawText: bunnings,
      imageBytes: null,
      now: DateTime(2026, 8, 21),
    );
    expect(second.duplicate, isNotNull);
    expect(second.duplicate!['amount'], 54.50);
  });

  test('a filed merchant is remembered and reused next time', () {
    controller.addExpenseFromReceipt(
      ReceiptDecision(
        category: 'Tools & Consumables',
        expenseType: ExpenseTypes.nonCapital,
        date: DateTime(2026, 8, 16),
        amount: 54.50,
      ),
      merchant: 'Bunnings Warehouse',
    );

    final again = controller.prepareReceipt(
      rawText: 'BUNNINGS WAREHOUSE\nTOTAL 12.00',
      imageBytes: null,
      now: DateTime(2026, 9, 1),
    );
    expect(again.suggestion.category, 'Tools & Consumables');
    expect(again.suggestion.reason.toLowerCase(), contains('bunnings'));
    expect(again.suggestion.confidence, greaterThan(0.7));
  });

  test('a corrected receipt GST is stored and claimed at 1B', () {
    controller.addExpenseFromReceipt(
      ReceiptDecision(
        category: 'Tools & Consumables',
        expenseType: ExpenseTypes.nonCapital,
        date: DateTime(2026, 8, 16),
        amount: 55,
        gst: 2,
      ),
      merchant: 'Mixed Receipt',
    );
    final row = controller.expenses.single;
    expect(row['gst'], 2.0);
    expect(row['nett_gst'], 53.0);
    controller.setQuarter(1);
    expect(controller.basValues['1B'], closeTo(2, 0.01));
  });

  test('input-taxed purchases claim no GST', () {
    controller.addExpenseFromReceipt(
      ReceiptDecision(
        category: 'Bank Fees & Charges',
        expenseType: ExpenseTypes.inputTaxed,
        date: DateTime(2026, 8, 2),
        amount: 25,
      ),
      merchant: 'NAB',
    );
    final row = controller.expenses.single;
    expect(row['gst'], 0.0);
    // ...and it stays out of 1B.
    expect(controller.basValues['1B'], 0.0);
  });

  test('a correctly filed ledger reports no GST anomalies', () {
    controller.addExpenseFromReceipt(
      ReceiptDecision(
        category: 'Bank Fees & Charges',
        expenseType: ExpenseTypes.inputTaxed,
        date: DateTime(2026, 8, 2),
        amount: 25,
      ),
      merchant: 'NAB',
    );
    controller.addExpenseFromReceipt(
      ReceiptDecision(
        category: 'Tools & Consumables',
        expenseType: ExpenseTypes.nonCapital,
        date: DateTime(2026, 8, 3),
        amount: 110,
      ),
      merchant: 'Bunnings',
    );
    expect(controller.gstAnomalies, isEmpty);
    expect(controller.expenses, hasLength(2));
    // August is Q1 of the 2026-27 year; the screen defaults to "now"'s quarter.
    controller.setQuarter(1);
    expect(controller.basValues['1B'], closeTo(10, 0.01));
  });

  test('the deadline points at the next BAS lodgment', () {
    final deadline = controller.nextBasDeadline;
    expect(deadline, isNotNull);
    expect(deadline!.taxYear, 2027);
    expect(deadline.due.month, anyOf(2, 4, 7, 10));
  });

  test('an empty quarter is reported as uncovered', () {
    final coverage = controller.quarterCoverage;
    expect(coverage, hasLength(4));
    expect(coverage.every((q) => q.looksEmpty), isTrue);
  });

  test('merchant memory survives closing and reopening the file', () async {
    controller.addExpenseFromReceipt(
      ReceiptDecision(
        category: 'Fuel',
        expenseType: ExpenseTypes.nonCapital,
        date: DateTime(2026, 8, 16),
        amount: 80,
      ),
      merchant: 'Ampol',
    );
    final path = controller.activePath!;
    await controller.paths.fs.flush();
    controller.dispose();

    final reopened = AppController(controller.paths);
    await reopened.init();
    reopened.openFile(path);
    expect(reopened.database!.merchantMemory(), isNotEmpty);
    final args = reopened.prepareReceipt(
      rawText: 'AMPOL\nUNLEADED 45.2L\nTOTAL 80.00',
      imageBytes: null,
    );
    expect(args.suggestion.category, 'Fuel');
    reopened.dispose();
  });

  test('seeding is idempotent', () {
    final before = controller.categoryNames(CategoryTypes.expense).length;
    expect(controller.seedChartOfAccounts(), 0);
    expect(controller.categoryNames(CategoryTypes.expense).length, before);
    expect(controller.missingPresetCount, lessThanOrEqualTo(0));
  });

  test('a fresh file really only has the presets once', () {
    final names = controller.categoryNames(CategoryTypes.expense);
    final lowered = names.map((n) => n.toLowerCase()).toList();
    expect(lowered.toSet().length, lowered.length);
    final db = QbsDatabase.open(
      controller.activePath!,
      readOnly: true,
      backupsDir: '',
      fs: controller.paths.fs,
    );
    expect(db.worksheets(), hasLength(1));
    db.close();
  });
}
