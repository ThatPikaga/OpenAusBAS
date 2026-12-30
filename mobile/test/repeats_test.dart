import 'dart:io';

import 'package:bas_mate/app.dart';
import 'package:bas_mate/core/bas.dart' as bas;
import 'package:bas_mate/core/repeats.dart' as repeats;
import 'package:bas_mate/data/app_controller.dart';
import 'package:bas_mate/data/app_paths.dart';
import 'package:bas_mate/data/demo_data.dart';
import 'package:bas_mate/data/platform/platform_io.dart';
import 'package:bas_mate/ui/records/transaction_editor.dart';
import 'package:bas_mate/ui/shell.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

DateTime d(int y, int m, int day) => DateTime(y, m, day);

String iso(List<DateTime> dates) => dates.map(bas.isoDate).join(' ');

/// Every widget test here has a hard limit, so a hung sheet fails fast.
void testWidgetsTimed(
  String description,
  WidgetTesterCallback body,
) {
  testWidgets(
    description,
    body,
    timeout: const Timeout(Duration(seconds: 90)),
  );
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  group('repeat choices', () {
    test('Repeats choices and default', () {
      expect(repeats.repeatChoices, ['Never', 'Daily', 'Weekly', 'Monthly']);
    });

    test('Repeats Every lists match the desktop exactly', () {
      expect(repeats.repeatEveryOptions['Daily'], [
        '1 Day',
        '2 Days',
        '3 Days',
        '4 Days',
        '5 Days',
        '6 Days',
        '7 Days',
      ]);
      expect(repeats.repeatEveryOptions['Weekly'], [
        'Week',
        '2 Weeks',
        '3 Weeks',
        '4 Weeks',
        '5 Weeks',
        '6 Weeks',
      ]);
      expect(repeats.repeatEveryOptions['Monthly'], [
        'Month',
        '2 Months',
        '3 Months',
        '4 Months',
        '5 Months',
        '6 Months',
      ]);
      expect(repeats.repeatEveryOptions.containsKey('Never'), isFalse);
    });

    test('the interval is read from the choice text', () {
      expect(repeats.repeatInterval('1 Day'), 1);
      expect(repeats.repeatInterval('7 Days'), 7);
      expect(repeats.repeatInterval('Week'), 1);
      expect(repeats.repeatInterval('6 Months'), 6);
      expect(repeats.repeatInterval('Month'), 1);
      expect(repeats.repeatInterval(''), 1);
    });
  });

  group('repeat dates', () {
    test('Never adds the start date once, whatever Until says', () {
      final dates = repeats.repeatDates(
        start: d(2026, 9, 1),
        mode: 'Never',
        every: '',
        until: d(2027, 1, 1),
      );
      expect(iso(dates), '2026-09-01');
    });

    test('a missing or earlier Until gives the start date alone', () {
      expect(
        iso(
          repeats.repeatDates(
            start: d(2026, 9, 1),
            mode: 'Daily',
            every: '1 Day',
            until: null,
          ),
        ),
        '2026-09-01',
      );
      expect(
        iso(
          repeats.repeatDates(
            start: d(2026, 9, 1),
            mode: 'Weekly',
            every: 'Week',
            until: d(2026, 8, 1),
          ),
        ),
        '2026-09-01',
      );
    });

    test('daily steps by the chosen number of days, Until inclusive', () {
      final dates = repeats.repeatDates(
        start: d(2026, 9, 1),
        mode: 'Daily',
        every: '3 Days',
        until: d(2026, 9, 10),
      );
      expect(iso(dates), '2026-09-01 2026-09-04 2026-09-07 2026-09-10');
    });

    test('weekly steps by weeks (Week is one week, 2 Weeks is two)', () {
      expect(
        iso(
          repeats.repeatDates(
            start: d(2026, 9, 1),
            mode: 'Weekly',
            every: 'Week',
            until: d(2026, 9, 22),
          ),
        ),
        '2026-09-01 2026-09-08 2026-09-15 2026-09-22',
      );
      expect(
        iso(
          repeats.repeatDates(
            start: d(2026, 9, 1),
            mode: 'Weekly',
            every: '2 Weeks',
            until: d(2026, 9, 22),
          ),
        ),
        '2026-09-01 2026-09-15',
      );
    });

    test('monthly steps by calendar months and clamps to a short month', () {
      expect(
        iso(
          repeats.repeatDates(
            start: d(2026, 10, 15),
            mode: 'Monthly',
            every: 'Month',
            until: d(2027, 1, 31),
          ),
        ),
        '2026-10-15 2026-11-15 2026-12-15 2027-01-15',
      );
      // 31 January clamps to 28 February, then keeps stepping from there, as
      // the desktop does.
      expect(
        iso(
          repeats.repeatDates(
            start: d(2027, 1, 31),
            mode: 'Monthly',
            every: 'Month',
            until: d(2027, 3, 31),
          ),
        ),
        '2027-01-31 2027-02-28 2027-03-28',
      );
      expect(
        iso(
          repeats.repeatDates(
            start: d(2026, 8, 31),
            mode: 'Monthly',
            every: '2 Months',
            until: d(2027, 2, 28),
          ),
        ),
        '2026-08-31 2026-10-31 2026-12-31 2027-02-28',
      );
    });

    test('monthly across a year end', () {
      expect(
        iso(
          repeats.repeatDates(
            start: d(2026, 11, 1),
            mode: 'Monthly',
            every: 'Month',
            until: d(2027, 2, 1),
          ),
        ),
        '2026-11-01 2026-12-01 2027-01-01 2027-02-01',
      );
    });

    test('at most 500 entries, however far Until is', () {
      final dates = repeats.repeatDates(
        start: d(2026, 1, 1),
        mode: 'Daily',
        every: '1 Day',
        until: d(2100, 1, 1),
      );
      expect(dates.length, repeats.maxRepeatOccurrences);
      expect(dates.length, 500);
    });

    test('a time of day in the input does not change the dates', () {
      final dates = repeats.repeatDates(
        start: DateTime(2026, 9, 1, 15, 30),
        mode: 'Daily',
        every: '1 Day',
        until: DateTime(2026, 9, 3, 8),
      );
      expect(iso(dates), '2026-09-01 2026-09-02 2026-09-03');
    });
  });

  group('entry editor', () {
    late Directory tmp;
    late AppController controller;

    setUpAll(() async {
      final bytes = File('assets/fonts/Manrope-Variable.ttf').readAsBytesSync();
      final loader = FontLoader('Manrope')
        ..addFont(Future.value(ByteData.view(bytes.buffer)));
      await loader.load();
    });

    setUp(() async {
      tmp = Directory.systemTemp.createTempSync('bas_mate_repeats');
      final paths = AppPaths(IoFs(root: tmp.path, scratchDir: '${tmp.path}/tmp'))
        ..ensureDirs();
      DemoData.build(paths, taxYear: 2027);
      controller = AppController(paths);
      await controller.init();
      controller.config.tutorialSeen = true;
      await controller.config.save(paths);
    });

    tearDown(() {
      controller.dispose();
      tmp.deleteSync(recursive: true);
    });

    Future<void> pumpApp(WidgetTester tester) async {
      await tester.binding.setSurfaceSize(const Size(393, 851));
      addTearDown(() => tester.binding.setSurfaceSize(null));
      await tester.pumpWidget(BasMateApp(controller: controller));
      await tester.pumpAndSettle();
    }

    Finder chip(String label) => find.widgetWithText(ChoiceChip, label);

    /// Scrolls the sheet until [target] is on screen, then taps it.
    Future<void> press(WidgetTester tester, Finder target) async {
      await tester.ensureVisible(target);
      await tester.pump(const Duration(milliseconds: 100));
      await tester.tap(target);
      await tester.pump(const Duration(milliseconds: 400));
    }

    /// Opens the Every dropdown (when it is enabled) and returns the choices
    /// on its menu. Blank state: tapping does nothing and no choice is listed.
    Future<List<String>> everyChoices(WidgetTester tester, String mode) async {
      await press(tester, find.byKey(ValueKey('repeat-every-$mode')));
      final shown = repeats.repeatEveryOptions[mode] ?? const <String>[];
      final listed = [
        for (final choice in shown)
          if (find.text(choice).evaluate().isNotEmpty) choice,
      ];
      if (listed.isNotEmpty) {
        // Close the menu again by tapping the first choice.
        await tester.tap(find.text(listed.first).last);
        await tester.pump(const Duration(milliseconds: 500));
      }
      return listed;
    }

    InkWell untilField(WidgetTester tester) {
      return tester.widget<InkWell>(find.byKey(const Key('repeat-until')));
    }

    Future<void> openIncome(WidgetTester tester) async {
      await pumpApp(tester);
      await tester.tap(find.byKey(const Key('quick-income')));
      await tester.pumpAndSettle();
    }

    testWidgetsTimed('Repeats defaults to Never, with Every and Until blank', (
      tester,
    ) async {
      await openIncome(tester);
      expect(find.text('Repeats'), findsOneWidget);
      expect(find.text('Repeats Every'), findsOneWidget);
      expect(find.text('Repeats Until'), findsOneWidget);
      expect(await everyChoices(tester, 'Never'), isEmpty);
      expect(untilField(tester).onTap, isNull);
      expect(find.text('Choose a date'), findsNothing);
      expect(find.widgetWithText(FilledButton, 'Add income'), findsOneWidget);
    });

    testWidgetsTimed('choosing Daily fills Every with 1 Day and enables Until', (
      tester,
    ) async {
      await openIncome(tester);
      await press(tester, chip('Daily'));

      expect(await everyChoices(tester, 'Daily'), [
        '1 Day',
        '2 Days',
        '3 Days',
        '4 Days',
        '5 Days',
        '6 Days',
        '7 Days',
      ]);
      expect(untilField(tester).onTap, isNotNull);
    });

    testWidgetsTimed('Weekly and Monthly switch the Every choices', (tester) async {
      await openIncome(tester);
      await press(tester, chip('Weekly'));
      expect(await everyChoices(tester, 'Weekly'), [
        'Week',
        '2 Weeks',
        '3 Weeks',
        '4 Weeks',
        '5 Weeks',
        '6 Weeks',
      ]);

      await press(tester, chip('Monthly'));
      expect(await everyChoices(tester, 'Monthly'), [
        'Month',
        '2 Months',
        '3 Months',
        '4 Months',
        '5 Months',
        '6 Months',
      ]);
    });

    testWidgetsTimed('Repeats Until opens a calendar date picker', (tester) async {
      await openIncome(tester);
      await press(tester, chip('Monthly'));
      await press(tester, find.byKey(const Key('repeat-until')));
      expect(find.byType(DatePickerDialog), findsOneWidget);
      await tester.tap(find.text('OK'));
      await tester.pump(const Duration(milliseconds: 500));
      expect(find.byType(DatePickerDialog), findsNothing);
    });

    testWidgetsTimed('Never again clears Every and Until', (tester) async {
      await openIncome(tester);
      await press(tester, chip('Monthly'));
      await press(tester, chip('Never'));
      expect(await everyChoices(tester, 'Never'), isEmpty);
      expect(untilField(tester).onTap, isNull);
    });

    testWidgetsTimed('a repeating add creates one row per date, with a count', (
      tester,
    ) async {
      await openIncome(tester);
      final before = controller.income.length;

      await tester.tap(find.text('Choose Category'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Service Income').first);
      await tester.pumpAndSettle();
      await tester.enterText(find.byKey(const Key('txn-amount')), '123.45');
      await tester.pumpAndSettle();

      await press(tester, chip('Monthly'));

      // The start is the default entry date, and Until defaults to a month
      // from today; the count follows from the same rule the editor uses.
      final today = DateTime.now();
      final start = bas.parseLooseDate(defaultEntryDate(controller, 'income'))!;
      final expected = repeats
          .repeatDates(
            start: start,
            mode: 'Monthly',
            every: 'Month',
            until: repeats.addMonthsClamped(today, 1),
          )
          .length;
      expect(expected, greaterThan(1));
      expect(find.text('Add $expected entries'), findsOneWidget);

      await tester.tap(find.text('Add $expected entries'));
      await tester.pumpAndSettle();

      final added = controller.income
          .where((r) => (r['amount'] as num?) == 123.45)
          .toList();
      expect(added.length, expected);
      expect(controller.income.length, before + expected);
      expect(
        added.map((r) => r['entry_date']).toSet().length,
        expected,
        reason: 'each repeat lands on its own date',
      );
      expect(find.byKey(const Key('txn-amount')), findsNothing);
    });

    testWidgetsTimed('a duplicate asks first, and Cancel skips only that entry', (
      tester,
    ) async {
      await pumpApp(tester);
      final start = bas.parseLooseDate(defaultEntryDate(controller, 'income'))!;
      controller.addTransaction('income', {
        'entry_date': bas.isoDate(start),
        'income_category': 'Service Income',
        'income_type': 'Income with GST',
        'amount': 77.0,
        'gst': 7.0,
        'nett_gst': 70.0,
        'notes': '',
      });
      await tester.pumpAndSettle();
      final before = controller.income.length;

      await tester.tap(find.byKey(const Key('quick-income')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Choose Category'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Service Income').first);
      await tester.pumpAndSettle();
      await tester.enterText(find.byKey(const Key('txn-amount')), '77');
      await tester.pumpAndSettle();

      await tester.tap(find.widgetWithText(FilledButton, 'Add income'));
      await tester.pump(const Duration(milliseconds: 500));
      expect(find.byKey(const Key('duplicate-dialog')), findsOneWidget);
      await tester.tap(find.byKey(const Key('duplicate-cancel')));
      await tester.pump(const Duration(milliseconds: 500));
      expect(controller.income.length, before);
      expect(find.text('No entries added (duplicates skipped)'), findsOneWidget);
    });

    testWidgetsTimed('editing an existing income never shows Repeats', (
      tester,
    ) async {
      await pumpApp(tester);
      final row = controller.income.first;
      final context = tester.element(find.byType(AppShell));
      showTxnEditor(context, controller, kind: 'income', row: row);
      await tester.pumpAndSettle();
      expect(find.text('Save changes'), findsOneWidget);
      expect(find.text('Repeats'), findsNothing);
      expect(find.byKey(const Key('repeat-until')), findsNothing);
    });

    testWidgetsTimed('wage withheld types are the three desktop choices', (
      tester,
    ) async {
      await pumpApp(tester);
      await tester.tap(find.byKey(const Key('quick-wages')));
      await tester.pumpAndSettle();
      expect(find.text('Withheld type'), findsOneWidget);
      expect(find.text('PAYG Tax Withheld'), findsOneWidget);
      expect(find.text('Withheld No ABN'), findsOneWidget);
      expect(find.text('Withheld Other'), findsOneWidget);
      expect(find.text('Other Amounts Withheld'), findsNothing);
      expect(find.text('No withholding'), findsNothing);
    });
  });
}
