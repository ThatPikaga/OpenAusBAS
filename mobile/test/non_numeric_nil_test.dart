import 'dart:async';
import 'dart:io';

import 'package:bas_mate/app.dart';
import 'package:bas_mate/core/bas.dart' as bas;
import 'package:bas_mate/data/app_controller.dart';
import 'package:bas_mate/data/app_paths.dart';
import 'package:bas_mate/data/demo_data.dart';
import 'package:bas_mate/data/platform/platform_io.dart';
import 'package:bas_mate/ui/home/bas_sheets.dart';
import 'package:bas_mate/ui/home/extras_sheet.dart';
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
    tmp = Directory.systemTemp.createTempSync('bas_mate_non_numeric_nil');
    final paths = AppPaths(IoFs(root: tmp.path, scratchDir: '${tmp.path}/tmp'))
      ..ensureDirs();
    DemoData.build(paths, taxYear: 2027);
    controller = AppController(paths);
    await controller.init();
    controller.config.tutorialSeen = true;
    await controller.config.save(paths);
    controller.setQuarter(1);
  });

  tearDown(() async {
    controller.dispose();
    tmp.deleteSync(recursive: true);
  });

  Future<void> pumpApp(WidgetTester tester) async {
    await tester.binding.setSurfaceSize(const Size(600, 1000));
    addTearDown(() => tester.binding.setSurfaceSize(null));
    await tester.pumpWidget(BasMateApp(controller: controller));
    await tester.pumpAndSettle();
  }

  Finder field(String label) => find.byWidgetPredicate(
        (w) =>
            w is TextField &&
            (w.decoration?.labelText?.startsWith('$label  ') ?? false),
      );

  testWidgets('option 3 non-numeric G23 text does not save nil', (
    tester,
  ) async {
    controller.saveExtras(1, {'gst_option': 3, 'G22': 2000});
    await pumpApp(tester);

    for (final input in ['.', '-']) {
      await tester.ensureVisible(find.byKey(const Key('opt3-g23')));
      await tester.enterText(find.byKey(const Key('opt3-g23')), input);
      await tester.ensureVisible(find.byKey(const Key('opt3-save')));
      await tester.tap(find.byKey(const Key('opt3-save')));
      await tester.pumpAndSettle();
      expect(
        bas.extraIsNil(controller.extras, 'G23', 1),
        isFalse,
        reason: 'input "$input" is not an explicit zero',
      );
    }
  });

  testWidgets('BAS amount editor rejects non-numeric G23 text', (
    tester,
  ) async {
    controller.saveExtras(1, {'gst_option': 3, 'G22': 2000});
    await pumpApp(tester);
    final context = tester.element(find.byType(Scaffold).first);
    unawaited(
      showAmountEditor(context, controller, label: 'G23', quarter: 1),
    );
    await tester.pumpAndSettle();

    await tester.enterText(find.byKey(const Key('amount-editor-field')), '.');
    await tester.tap(find.byKey(const Key('sheet-save')));
    await tester.pumpAndSettle();

    expect(find.text('Enter an amount of zero or more.'), findsOneWidget);
    expect(bas.extraIsNil(controller.extras, 'G23', 1), isFalse);
  });

  testWidgets('PAYG settings reject non-numeric T9 text', (tester) async {
    await pumpApp(tester);
    final context = tester.element(find.byType(Scaffold).first);
    unawaited(showPaygSettings(context, controller, quarter: 1));
    await tester.pumpAndSettle();

    await tester.enterText(find.byKey(const Key('pay-t9')), '.');
    await tester.tap(find.byKey(const Key('sheet-save')));
    await tester.pumpAndSettle();

    expect(find.text('Enter amounts of zero or more.'), findsOneWidget);
    expect(bas.extraIsNil(controller.extras, 'T9', 1), isFalse);
  });

  testWidgets('extras sheet rejects non-numeric G23 and T9 text', (
    tester,
  ) async {
    controller.saveExtras(1, {'gst_option': 3, 'G22': 2000});
    await pumpApp(tester);
    final context = tester.element(find.byType(Scaffold).first);
    unawaited(
      showExtrasSheet(context, controller, initialQuarter: 1),
    );
    await tester.pumpAndSettle();

    await tester.enterText(field('G23'), '.');
    await tester.ensureVisible(find.text('Save Q1 labels'));
    await tester.tap(find.text('Save Q1 labels'));
    await tester.pumpAndSettle();

    expect(find.textContaining('enter an amount of zero or more'), findsOneWidget);
    expect(bas.extraIsNil(controller.extras, 'G23', 1), isFalse);

    await tester.ensureVisible(find.text('PAYG instalment method'));
    await tester.tap(find.text('PAYG instalment method'));
    await tester.pumpAndSettle();
    await tester.enterText(field('G23'), '');
    await tester.enterText(field('T9'), '-');
    await tester.ensureVisible(find.text('Save Q1 labels'));
    await tester.tap(find.text('Save Q1 labels'));
    await tester.pumpAndSettle();
    expect(bas.extraIsNil(controller.extras, 'T9', 1), isFalse);
  });
}
