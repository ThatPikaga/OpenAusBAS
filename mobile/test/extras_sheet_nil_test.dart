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
    tmp = Directory.systemTemp.createTempSync('bas_mate_extras_nil');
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

  String textOf(WidgetTester tester, String label) =>
      tester.widget<TextField>(field(label)).controller!.text;

  Future<void> openExtras(WidgetTester tester) async {
    await tester.ensureVisible(find.text('Other ATO labels'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Other ATO labels'));
    await tester.pumpAndSettle();
    if (field('T9').evaluate().isEmpty) {
      await tester.ensureVisible(find.text('PAYG instalment method'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('PAYG instalment method'));
      await tester.pumpAndSettle();
    }
  }

  Future<void> save(WidgetTester tester) async {
    await tester.ensureVisible(find.text('Save Q1 labels'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Save Q1 labels'));
    await tester.pumpAndSettle();
  }

  testWidgets('extras sheet loads explicit nil as 0 and blank clears it', (
    tester,
  ) async {
    await pumpApp(tester);
    controller.setQuarter(1);
    controller.saveExtras(1, {
      'gst_option': 3,
      'G22': 2000,
      'G23': 0,
      bas.nilMarkerLabel('G23'): 1,
      'T8': 800,
      'T9': 0,
      bas.nilMarkerLabel('T9'): 1,
    });
    await tester.pumpAndSettle();

    await openExtras(tester);
    expect(textOf(tester, 'G23'), '0');
    expect(textOf(tester, 'T9'), '0');

    await tester.enterText(field('G23'), '');
    await tester.enterText(field('T9'), '');
    await save(tester);

    expect(bas.extraIsNil(controller.extras, 'G23', 1), isFalse);
    expect(controller.extraValue(bas.nilMarkerLabel('G23'), 1), 0);
    expect(controller.basValues['1A'], 500);
    expect(bas.extraIsNil(controller.extras, 'T9', 1), isFalse);
    expect(controller.extraValue(bas.nilMarkerLabel('T9'), 1), 0);
    expect(controller.basValues['5A'], 800);
  });

  testWidgets('extras sheet 0 saves nil and an amount removes the marker', (
    tester,
  ) async {
    await pumpApp(tester);
    controller.setQuarter(1);
    controller.saveExtras(1, {
      'gst_option': 3,
      'G22': 2000,
      'G23': 300,
      'T8': 800,
    });
    await tester.pumpAndSettle();

    await openExtras(tester);
    await tester.enterText(field('G23'), '0');
    await tester.enterText(field('T9'), '0');
    await save(tester);

    expect(bas.extraIsNil(controller.extras, 'G23', 1), isTrue);
    expect(controller.basValues['1A'], 0);
    expect(bas.extraIsNil(controller.extras, 'T9', 1), isTrue);
    expect(controller.basValues['5A'], 0);

    await openExtras(tester);
    await tester.enterText(field('G23'), '250');
    await tester.enterText(field('T9'), '900');
    await save(tester);

    expect(bas.extraIsNil(controller.extras, 'G23', 1), isFalse);
    expect(controller.extraValue('G23', 1), 250);
    expect(controller.extraValue(bas.nilMarkerLabel('G23'), 1), 0);
    expect(controller.basValues['1A'], 250);
    expect(bas.extraIsNil(controller.extras, 'T9', 1), isFalse);
    expect(controller.extraValue('T9', 1), 900);
    expect(controller.extraValue(bas.nilMarkerLabel('T9'), 1), 0);
    expect(controller.basValues['5A'], 900);
  });

  testWidgets('extras sheet typing then clearing nil removes stale marker', (
    tester,
  ) async {
    await pumpApp(tester);
    controller.setQuarter(1);
    controller.saveExtras(1, {
      'gst_option': 3,
      'G22': 2000,
      'G23': 0,
      bas.nilMarkerLabel('G23'): 1,
      'T8': 800,
      'T9': 0,
      bas.nilMarkerLabel('T9'): 1,
    });
    await tester.pumpAndSettle();

    await openExtras(tester);
    await tester.enterText(field('G23'), '300');
    await tester.enterText(field('G23'), '');
    await tester.enterText(field('T9'), '900');
    await tester.enterText(field('T9'), '');
    await save(tester);

    expect(bas.extraIsNil(controller.extras, 'G23', 1), isFalse);
    expect(controller.extraValue(bas.nilMarkerLabel('G23'), 1), 0);
    expect(controller.basValues['1A'], 500);
    expect(bas.extraIsNil(controller.extras, 'T9', 1), isFalse);
    expect(controller.extraValue(bas.nilMarkerLabel('T9'), 1), 0);
    expect(controller.basValues['5A'], 800);
  });
}
