import 'dart:io';

import 'package:bas_mate/app.dart';
import 'package:bas_mate/core/bas.dart' as bas;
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

  setUp(() async {
    tmp = Directory.systemTemp.createTempSync('bas_mate_mobile_bas');
    final paths = AppPaths(IoFs(root: tmp.path, scratchDir: '${tmp.path}/tmp'))
      ..ensureDirs();
    DemoData.build(paths, taxYear: 2027);
    controller = AppController(paths);
    await controller.init();
    controller.config.tutorialSeen = true;
    await controller.config.save(paths);
  });

  tearDown(() async {
    controller.dispose();
    tmp.deleteSync(recursive: true);
  });

  Future<void> pumpApp(WidgetTester tester) async {
    await tester.binding.setSurfaceSize(const Size(393, 851));
    addTearDown(() => tester.binding.setSurfaceSize(null));
    await tester.pumpWidget(BasMateApp(controller: controller));
    await tester.pumpAndSettle();
  }

  testWidgets('the Calculator tab is gone', (tester) async {
    await pumpApp(tester);
    expect(find.byIcon(Icons.calculate_outlined), findsNothing);
    expect(find.byIcon(Icons.calculate), findsNothing);
    expect(find.text('Calc'), findsNothing);
    expect(find.text('BAS'), findsWidgets);
  });

  testWidgets('period chips switch the BAS period', (tester) async {
    await pumpApp(tester);
    controller.setQuarter(1);
    await tester.pumpAndSettle();

    await tester.tap(find.text('Q2'));
    await tester.pumpAndSettle();
    expect(controller.selectedQuarter, 2);

    await tester.tap(find.text('Annual'));
    await tester.pumpAndSettle();
    expect(controller.isAnnual, isTrue);
  });

  testWidgets('the Monthly chip opens July to June tabs and two cards', (
    tester,
  ) async {
    await pumpApp(tester);

    await tester.tap(find.text('Monthly'));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('monthly-note')), findsOneWidget);
    expect(find.text('GST Summary for July'), findsOneWidget);
    expect(find.text('PAYG Withholding for July'), findsOneWidget);
    expect(find.byKey(const Key('monthly-share-pdf')), findsOneWidget);
    for (var i = 0; i < 12; i++) {
      expect(find.byKey(Key('monthly-month-$i')), findsOneWidget);
    }

    await tester.tap(find.byKey(const Key('monthly-month-1')));
    await tester.pumpAndSettle();
    expect(find.text('GST Summary for August'), findsOneWidget);
    expect(find.text('PAYG Withholding for August'), findsOneWidget);

    await tester.ensureVisible(find.byKey(const Key('monthly-done')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('monthly-done')));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('monthly-done')), findsNothing);
  });

  testWidgets(
    'My BAS Form saves to the worksheet and hides unused fields',
    (tester) async {
    await pumpApp(tester);
    controller.setQuarter(1);
    await tester.pumpAndSettle();
    expect(bas.formFor(controller.extras), bas.defaultForm);
    expect(find.text('Total wages and salary'), findsOneWidget);

    await tester.ensureVisible(find.byKey(const Key('bas-settings-row')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('bas-settings-row')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('bas-form-picker')));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Simpler BAS').last);
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('bas-settings-done')));
    await tester.pumpAndSettle();

    expect(bas.formFor(controller.extras), 'simpler');
    expect(controller.extraValue(bas.formLabel, 0), 1);
    expect(find.text('Total wages and salary'), findsNothing);
    expect(find.text('Withheld, no ABN quoted'), findsNothing);
    expect(find.text('Wine equalisation tax'), findsNothing);
    expect(find.text('GST on sales'), findsOneWidget);

    // The choice lives in the worksheet's extras, so the saved file keeps it.
    expect(
      controller.database!.extraAmount(controller.worksheet!, bas.formLabel, 0),
      1,
    );
  });

  testWidgets('hidden amounts still count, and a note lists them', (
    tester,
  ) async {
    await pumpApp(tester);
    controller.setQuarter(1);
    controller.saveExtras(1, {'1C': 30.0});
    controller.saveExtras(0, {bas.formLabel: 1.0});
    await tester.pumpAndSettle();

    expect(controller.basValues['8A'], greaterThan(0));
    expect(find.byKey(const Key('bas-form-hidden')), findsOneWidget);
    expect(find.textContaining('1C \$30.00'), findsOneWidget);
  });

  testWidgets('the GST option labels match the desktop', (tester) async {
    await pumpApp(tester);
    controller.setQuarter(1);
    await tester.pumpAndSettle();

    await tester.ensureVisible(find.byKey(const Key('bas-settings-row')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('bas-settings-row')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('gst-option-picker')));
    await tester.pumpAndSettle();
    expect(
      find.text('Option 1: Calculate GST and report quarterly'),
      findsWidgets,
    );
    expect(
      find.text('Option 2: Calculate GST quarterly, report annually'),
      findsWidgets,
    );
    expect(
      find.text('Option 3: Pay GST instalment amount quarterly'),
      findsWidgets,
    );
    await tester.tap(
      find.text('Option 2: Calculate GST quarterly, report annually').last,
    );
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('bas-settings-done')));
    await tester.pumpAndSettle();

    expect(controller.extraValue('gst_option', 1), 2);
    expect(find.text('Total sales'), findsNothing);
    expect(
      find.text('Calculate GST quarterly and report annually'),
      findsOneWidget,
    );
    expect(find.textContaining('annual GST report'), findsOneWidget);
  });

  testWidgets('option 3 saves G21 to G24 for the quarter and drives 1A', (
    tester,
  ) async {
    await pumpApp(tester);
    controller.setQuarter(1);
    await tester.pumpAndSettle();

    await tester.ensureVisible(find.byKey(const Key('bas-settings-row')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('bas-settings-row')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('gst-option-picker')));
    await tester.pumpAndSettle();
    await tester.tap(
      find.text('Option 3: Pay GST instalment amount quarterly').last,
    );
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('bas-settings-done')));
    await tester.pumpAndSettle();
    expect(controller.extraValue('gst_option', 1), 3);

    await tester.ensureVisible(find.byKey(const Key('opt3-g22')));
    await tester.enterText(find.byKey(const Key('opt3-g22')), '2000');
    await tester.pumpAndSettle();
    // Q1 is 25% of the estimated year, and nothing was paid earlier.
    expect(
      find.text('Varied amount is worked out from G22: \$500.00'),
      findsOneWidget,
    );

    await tester.ensureVisible(find.byKey(const Key('opt3-reason')));
    await tester.tap(find.byKey(const Key('opt3-reason')));
    await tester.pumpAndSettle();
    await tester.tap(
      find.text('23 - Significant changes in trading conditions').last,
    );
    await tester.pumpAndSettle();

    await tester.ensureVisible(find.byKey(const Key('opt3-save')));
    await tester.tap(find.byKey(const Key('opt3-save')));
    await tester.pumpAndSettle();

    expect(controller.extraValue('G22', 1), 2000);
    expect(controller.extraValue('G23', 1), 0);
    expect(controller.extraValue('G24', 1), 23);
    expect(controller.basValues['G23'], 500);
    expect(controller.basValues['1A'], 500);
    expect(controller.basValues['1B'], 0);
    expect(find.text('GST instalment'), findsOneWidget);
  });

  testWidgets('option 3 help explains G23', (tester) async {
    await pumpApp(tester);
    controller.saveExtras(1, {'gst_option': 3});
    controller.setQuarter(1);
    await tester.pumpAndSettle();

    await tester.ensureVisible(find.byKey(const Key('opt3-help')));
    await tester.tap(find.byKey(const Key('opt3-help')));
    await tester.pumpAndSettle();
    expect(find.text('Varied GST instalment (G23)'), findsOneWidget);
    expect(find.textContaining('For Q4: G23 is 100%'), findsOneWidget);
    await tester.tap(find.text('OK'));
    await tester.pumpAndSettle();
  });

  testWidgets('the BAS data health card uses the vaccine icon', (tester) async {
    await pumpApp(tester);
    expect(find.byIcon(Icons.vaccines_outlined), findsWidgets);
    expect(find.byIcon(Icons.monitor_heart_outlined), findsNothing);
  });

  testWidgets('PDF, CSV and TSV export buttons are on the BAS screen', (
    tester,
  ) async {
    await pumpApp(tester);
    expect(find.byKey(const Key('export-pdf')), findsOneWidget);
    expect(find.byKey(const Key('export-csv')), findsOneWidget);
    expect(find.byKey(const Key('export-tsv')), findsOneWidget);
  });

  testWidgets('an amount edited on the BAS tab persists for its quarter', (
    tester,
  ) async {
    await pumpApp(tester);
    controller.setQuarter(1);
    await tester.pumpAndSettle();

    await tester.ensureVisible(find.text('Wine equalisation tax'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Wine equalisation tax'));
    await tester.pumpAndSettle();
    await tester.enterText(
      find.byKey(const Key('amount-editor-field')),
      '12.5',
    );
    await tester.tap(find.byKey(const Key('sheet-save')));
    await tester.pumpAndSettle();

    expect(controller.extraValue('1C', 1), 12.5);
    expect(controller.extraValue('1C', 2), 0);
    expect(controller.basValues['1C'], 12.5);
  });

  testWidgets('5A uses T8 over T7 when both are set', (tester) async {
    await pumpApp(tester);
    controller.setQuarter(1);
    await tester.pumpAndSettle();

    await tester.ensureVisible(find.text('PAYG income tax instalment'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('PAYG income tax instalment'));
    await tester.pumpAndSettle();
    await tester.enterText(find.byKey(const Key('pay-t7')), '1000');
    await tester.enterText(find.byKey(const Key('pay-t8')), '800');
    await tester.tap(find.byKey(const Key('sheet-save')));
    await tester.pumpAndSettle();

    expect(controller.extraValue('T7', 1), 1000);
    expect(controller.extraValue('T8', 1), 800);
    expect(controller.basValues['5A'], 800);
  });

  testWidgets('option 3 G23 of 0 is a nil variation, blank clears it', (
    tester,
  ) async {
    await pumpApp(tester);
    controller.setQuarter(1);
    controller.saveExtras(1, {'gst_option': 3, 'G22': 2000});
    await tester.pumpAndSettle();

    await tester.ensureVisible(find.byKey(const Key('opt3-g23')));
    await tester.enterText(find.byKey(const Key('opt3-g23')), '0');
    await tester.ensureVisible(find.byKey(const Key('opt3-save')));
    await tester.tap(find.byKey(const Key('opt3-save')));
    await tester.pumpAndSettle();

    expect(bas.extraIsNil(controller.extras, 'G23', 1), isTrue);
    expect(controller.basValues['1A'], 0);
    expect(controller.basValues['G23'], 0);

    await tester.ensureVisible(find.byKey(const Key('opt3-g23')));
    expect(
      tester.widget<TextField>(find.byKey(const Key('opt3-g23'))).controller!.text,
      '0',
    );
    await tester.enterText(find.byKey(const Key('opt3-g23')), '');
    await tester.ensureVisible(find.byKey(const Key('opt3-save')));
    await tester.tap(find.byKey(const Key('opt3-save')));
    await tester.pumpAndSettle();

    expect(bas.extraIsNil(controller.extras, 'G23', 1), isFalse);
    expect(controller.basValues['1A'], 500);
  });

  testWidgets('PAYG T9 of 0 is a nil variation, blank clears it', (
    tester,
  ) async {
    await pumpApp(tester);
    controller.setQuarter(1);
    await tester.pumpAndSettle();

    await tester.ensureVisible(find.text('PAYG income tax instalment'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('PAYG income tax instalment'));
    await tester.pumpAndSettle();
    await tester.enterText(find.byKey(const Key('pay-t7')), '1000');
    await tester.enterText(find.byKey(const Key('pay-t8')), '800');
    await tester.enterText(find.byKey(const Key('pay-t9')), '0');
    await tester.tap(find.byKey(const Key('sheet-save')));
    await tester.pumpAndSettle();

    expect(bas.extraIsNil(controller.extras, 'T9', 1), isTrue);
    expect(controller.basValues['5A'], 0);

    await tester.ensureVisible(find.text('PAYG income tax instalment').first);
    await tester.pumpAndSettle();
    await tester.tap(find.text('PAYG income tax instalment').first);
    await tester.pumpAndSettle();
    expect(
      tester.widget<TextField>(find.byKey(const Key('pay-t9'))).controller!.text,
      '0',
    );
    await tester.enterText(find.byKey(const Key('pay-t9')), '');
    await tester.tap(find.byKey(const Key('sheet-save')));
    await tester.pumpAndSettle();

    expect(bas.extraIsNil(controller.extras, 'T9', 1), isFalse);
    expect(controller.extraValue('T9', 1), 0);
    expect(controller.basValues['5A'], 800);
  });
}
