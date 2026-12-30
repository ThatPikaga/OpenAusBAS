import 'dart:io';

import 'package:bas_mate/app.dart';
import 'package:bas_mate/core/money.dart';
import 'package:bas_mate/core/reports.dart' as reports;
import 'package:bas_mate/data/app_controller.dart';
import 'package:bas_mate/data/app_paths.dart';
import 'package:bas_mate/data/demo_data.dart';
import 'package:bas_mate/data/platform/platform_io.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  late Directory tmp;
  late AppController controller;

  setUpAll(() async {
    final bytes = File('assets/fonts/Manrope-Variable.ttf').readAsBytesSync();
    final loader = FontLoader('Manrope')
      ..addFont(Future.value(ByteData.view(bytes.buffer)));
    await loader.load();
  });

  /// A known ledger for FY 2027 (1 Jul 2026 to 30 Jun 2027):
  /// income A Consulting Q1 1,000 "Invoice 7", B Sales Q1 500,
  /// C Consulting Q2 300 "Workshop"; one fuel expense; one wage.
  void seedLedger() {
    for (final kind in ['income', 'expenses', 'wages']) {
      final rows = switch (kind) {
        'income' => controller.income,
        'expenses' => controller.expenses,
        _ => controller.wages,
      };
      controller.deleteTransactions(kind, [
        for (final row in rows) asInt(row['id']),
      ]);
    }
    controller.addTransaction('income', {
      'entry_date': '2026-07-10',
      'notes': 'Invoice 7',
      'income_category': 'Consulting',
      'income_type': 'Income with GST',
      'amount': 1000.0,
    });
    controller.addTransaction('income', {
      'entry_date': '2026-08-15',
      'notes': '',
      'income_category': 'Sales',
      'income_type': 'Income with GST',
      'amount': 500.0,
    });
    controller.addTransaction('income', {
      'entry_date': '2026-11-01',
      'notes': 'Workshop',
      'income_category': 'Consulting',
      'income_type': 'GST-Free Income',
      'amount': 300.0,
    });
    controller.addTransaction('expenses', {
      'entry_date': '2026-09-05',
      'notes': '',
      'expense_category': 'Fuel',
      'expense_type': 'Non-Capital Expense',
      'amount': 110.0,
      'business_use': 50,
    });
    controller.addTransaction('wages', {
      'entry_date': '2026-07-31',
      'notes': '',
      'employee': 'Sam',
      'wage': 1200.0,
      'withheld_type': 'PAYG Tax Withheld',
      'withheld': 200.0,
      'superannuation': 144.0,
    });
  }

  setUp(() async {
    tmp = Directory.systemTemp.createTempSync('bas_mate_records');
    final paths = AppPaths(IoFs(root: tmp.path, scratchDir: '${tmp.path}/tmp'))
      ..ensureDirs();
    DemoData.build(paths, taxYear: 2027);
    controller = AppController(paths);
    await controller.init();
    controller.config.tutorialSeen = true;
    await controller.config.save(paths);
    seedLedger();
  });

  tearDown(() {
    controller.dispose();
    tmp.deleteSync(recursive: true);
  });

  Future<void> pumpRecords(WidgetTester tester) async {
    await tester.binding.setSurfaceSize(const Size(430, 900));
    addTearDown(() => tester.binding.setSurfaceSize(null));
    await tester.pumpWidget(BasMateApp(controller: controller));
    await tester.pumpAndSettle();
    await tester.tap(find.byIcon(Icons.list_alt_outlined));
    await tester.pumpAndSettle();
  }

  Finder inSheet(Finder finder) =>
      find.descendant(of: find.byType(BottomSheet), matching: finder);

  Future<void> pickCategory(WidgetTester tester, String name) async {
    await tester.tap(find.byType(DropdownButton<String>));
    await tester.pumpAndSettle();
    await tester.tap(find.text(name).last);
    await tester.pumpAndSettle();
  }

  testWidgets('period and category narrow the list; footer totals follow', (
    tester,
  ) async {
    await pumpRecords(tester);

    expect(find.text('TOTAL'), findsOneWidget);
    expect(find.text('ITEMS: 3'), findsOneWidget);
    expect(find.text(money(1800)), findsOneWidget);

    await tester.tap(find.text('Q1'));
    await tester.pumpAndSettle();
    expect(find.text('ITEMS: 2'), findsOneWidget);
    expect(find.text(money(1500)), findsOneWidget);
    // A period alone is still the period's total, not a filter.
    expect(find.text('FILTERED'), findsNothing);

    await tester.tap(find.text('All'));
    await tester.pumpAndSettle();
    await pickCategory(tester, 'Consulting');
    expect(find.text('FILTERED'), findsOneWidget);
    expect(find.text('ITEMS: 2'), findsOneWidget);
    expect(find.text(money(1300)), findsOneWidget);

    await pickCategory(tester, 'All categories');
    expect(find.text('TOTAL'), findsOneWidget);
    expect(find.text('ITEMS: 3'), findsOneWidget);
  });

  testWidgets('search highlights by default and filters when toggled', (
    tester,
  ) async {
    await pumpRecords(tester);

    await tester.enterText(find.byType(TextField), 'workshop');
    await tester.pumpAndSettle();
    // Highlight mode keeps every row and the full total.
    expect(find.text('TOTAL'), findsOneWidget);
    expect(find.text('ITEMS: 3'), findsOneWidget);

    await tester.tap(find.byTooltip('Show matches only'));
    await tester.pumpAndSettle();
    expect(find.text('FILTERED'), findsOneWidget);
    expect(find.text('ITEMS: 1'), findsOneWidget);
    // The row's amount and the footer total both read $300.00.
    expect(find.text(money(300)), findsNWidgets(2));

    // Cancel clears the search and leaves filter mode.
    await tester.tap(find.byTooltip('Cancel search'));
    await tester.pumpAndSettle();
    expect(find.text('TOTAL'), findsOneWidget);
    expect(find.text('ITEMS: 3'), findsOneWidget);
    expect(find.byTooltip('Show matches only'), findsOneWidget);
  });

  testWidgets('tap a row to edit; Delete This Entry removes it', (
    tester,
  ) async {
    await pumpRecords(tester);

    await tester.tap(find.text('Sales'));
    await tester.pumpAndSettle();
    expect(find.text('Edit income'), findsOneWidget);
    expect(find.text('Delete This Entry'), findsOneWidget);

    await tester.tap(find.text('Delete This Entry'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Delete'));
    await tester.pumpAndSettle();

    expect(controller.income, hasLength(2));
    expect(find.text('Sales'), findsNothing);
    expect(find.text('ITEMS: 2'), findsOneWidget);
  });

  testWidgets('long press selects, multi-select deletes N rows', (
    tester,
  ) async {
    await pumpRecords(tester);

    await tester.longPress(find.text('Invoice 7'));
    await tester.pumpAndSettle();
    expect(find.text('1 selected'), findsOneWidget);
    expect(find.text('Edit 1'), findsOneWidget);
    expect(find.text('Delete 1'), findsOneWidget);
    // The totals footer gives way to the selection bar.
    expect(find.text('TOTAL'), findsNothing);

    await tester.tap(find.text('Workshop'));
    await tester.pumpAndSettle();
    expect(find.text('2 selected'), findsOneWidget);

    await tester.tap(find.text('Delete 2'));
    await tester.pumpAndSettle();
    expect(find.text('Delete 2 rows?'), findsOneWidget);
    await tester.tap(find.text('Delete'));
    await tester.pumpAndSettle();

    expect(controller.income, hasLength(1));
    expect(find.text('ITEMS: 1'), findsOneWidget);
    expect(find.text('TOTAL'), findsOneWidget);
  });

  testWidgets('batch edit changes only filled fields on every selected row', (
    tester,
  ) async {
    await pumpRecords(tester);

    await tester.longPress(find.text('Invoice 7'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Workshop'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Edit 2'));
    await tester.pumpAndSettle();
    expect(find.text('Edit 2 entries'), findsOneWidget);

    // Only the notes are filled in; the total and the types stay blank.
    await tester.enterText(inSheet(find.byType(TextField)).last, 'Batch note');
    await tester.tap(find.text('Update 2 entries'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Update'));
    await tester.pumpAndSettle();

    final changed = controller.income
        .where((row) => row['notes'] == 'Batch note')
        .toList();
    expect(changed, hasLength(2));
    final invoice = changed.firstWhere(
      (row) => asDouble(row['amount']) == 1000,
    );
    expect(invoice['income_category'], 'Consulting');
    expect(invoice['income_type'], 'Income with GST');
    final workshop = changed.firstWhere(
      (row) => asDouble(row['amount']) == 300,
    );
    expect(workshop['income_category'], 'Consulting');
    expect(workshop['income_type'], 'GST-Free Income');

    final untouched = controller.income.firstWhere(
      (row) => asDouble(row['amount']) == 500,
    );
    expect(untouched['notes'], '');
  });

  testWidgets('wages selection offers Delete but no batch Edit', (
    tester,
  ) async {
    await pumpRecords(tester);
    await tester.tap(find.text('Wages'));
    await tester.pumpAndSettle();

    await tester.longPress(find.text('Sam'));
    await tester.pumpAndSettle();
    expect(find.text('Delete 1'), findsOneWidget);
    expect(find.text('Edit 1'), findsNothing);
  });

  test('visible rows drive exports: CSV and TSV hold exactly those rows', () {
    final visible = reports.filterRecordRows(
      kind: 'income',
      rows: controller.income,
      fyEnd: 2027,
      quarter: 2,
    );
    expect(visible, hasLength(1));

    final csv = reports
        .recordsTable('income', visible, reports.TableFormat.csv)
        .trim()
        .split('\n');
    expect(csv, hasLength(2));
    expect(csv.last, contains('Workshop'));
    expect(csv.join('\n'), isNot(contains('Invoice 7')));

    final tsv = reports
        .recordsTable('income', visible, reports.TableFormat.tsv)
        .trim()
        .split('\n');
    expect(tsv.first.split('\t'), reports.recordsHead('income'));
    expect(
      tsv.last.split('\t'),
      hasLength(reports.recordsHead('income').length),
    );
    expect(tsv.last, contains('Workshop'));
  });

  test('filter, search, category and sort helpers', () {
    final income = controller.income;
    final consulting = reports.filterRecordRows(
      kind: 'income',
      rows: income,
      fyEnd: 2027,
      category: 'Consulting',
    );
    expect(consulting, hasLength(2));

    final byAmount = reports.filterRecordRows(
      kind: 'income',
      rows: income,
      fyEnd: 2027,
      sort: reports.RecordSort.amount,
    );
    expect(byAmount.map((r) => asDouble(r['amount'])).toList(), [
      1000,
      500,
      300,
    ]);

    final byCategory = reports.sortRecordRows(
      'income',
      income,
      sort: reports.RecordSort.category,
      descending: false,
    );
    expect(byCategory.map((r) => r['income_category']).toList(), [
      'Consulting',
      'Consulting',
      'Sales',
    ]);

    expect(reports.recordTitles('income', income), ['Consulting', 'Sales']);
    expect(
      income.where((r) => reports.recordMatchesSearch('income', r, 'WORKSHOP')),
      hasLength(1),
    );
  });
}
