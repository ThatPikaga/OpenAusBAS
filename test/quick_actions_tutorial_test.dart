import 'dart:io';

import 'package:bas_mate/app.dart';
import 'package:bas_mate/data/app_config.dart';
import 'package:bas_mate/data/app_controller.dart';
import 'package:bas_mate/data/app_paths.dart';
import 'package:bas_mate/data/demo_data.dart';
import 'package:bas_mate/data/platform/platform_io.dart';
import 'package:bas_mate/ui/settings/settings_screen.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  late Directory tmp;
  late AppPaths paths;
  late AppController controller;

  setUpAll(() async {
    final bytes = File('assets/fonts/Manrope-Variable.ttf').readAsBytesSync();
    final loader = FontLoader('Manrope')
      ..addFont(Future.value(ByteData.view(bytes.buffer)));
    await loader.load();
  });

  setUp(() async {
    tmp = Directory.systemTemp.createTempSync('bas_mate_tutorial');
    paths = AppPaths(IoFs(root: tmp.path, scratchDir: '${tmp.path}/tmp'))
      ..ensureDirs();
    DemoData.build(paths, taxYear: 2027);
    controller = AppController(paths);
    await controller.init();
  });

  tearDown(() async {
    controller.dispose();
    tmp.deleteSync(recursive: true);
  });

  Future<void> pumpApp(WidgetTester tester, {bool seen = true}) async {
    if (seen) {
      controller.config.tutorialSeen = true;
      await controller.config.save(paths);
    }
    await tester.binding.setSurfaceSize(const Size(430, 900));
    addTearDown(() => tester.binding.setSurfaceSize(null));
    await tester.pumpWidget(BasMateApp(controller: controller));
  }

  Finder sheetText(String text) =>
      find.descendant(of: find.byType(BottomSheet), matching: find.text(text));

  testWidgets('BAS quick actions share the Records add flows', (tester) async {
    await pumpApp(tester);
    await tester.pumpAndSettle();

    // Expense opens the same scan-or-type choice as the Records add button.
    await tester.tap(find.byKey(const Key('quick-expense')));
    await tester.pumpAndSettle();
    expect(sheetText('Add an expense'), findsOneWidget);
    expect(sheetText('Scan a receipt'), findsOneWidget);
    expect(sheetText('Type it in'), findsOneWidget);

    await tester.tap(sheetText('Type it in'));
    await tester.pumpAndSettle();
    expect(find.text('Add expense'), findsWidgets);
    expect(find.text('Expense type'), findsOneWidget);
    await tester.tap(find.byIcon(Icons.close));
    await tester.pumpAndSettle();

    // Income goes straight to the editor.
    await tester.tap(find.byKey(const Key('quick-income')));
    await tester.pumpAndSettle();
    expect(find.text('Add income'), findsWidgets);
    expect(find.text('GST treatment'), findsOneWidget);
    await tester.tap(find.byIcon(Icons.close));
    await tester.pumpAndSettle();

    // Wage goes straight to the editor too.
    await tester.tap(find.byKey(const Key('quick-wages')));
    await tester.pumpAndSettle();
    expect(find.text('Add wage'), findsWidgets);
    expect(find.text('Wage'), findsWidgets);
    await tester.tap(find.byIcon(Icons.close));
    await tester.pumpAndSettle();

    // Records still offers the same expense choice from its add button.
    await tester.tap(find.byIcon(Icons.list_alt_outlined));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Expenses'));
    await tester.pumpAndSettle();
    await tester.tap(find.byType(FloatingActionButton));
    await tester.pumpAndSettle();
    expect(sheetText('Add an expense'), findsOneWidget);
    expect(sheetText('Scan a receipt'), findsOneWidget);
    expect(sheetText('Type it in'), findsOneWidget);
  });

  testWidgets(
    'first-launch tutorial has 21 steps, goes back and finishes once',
    (tester) async {
      await pumpApp(tester, seen: false);
      await tester.pumpAndSettle();

      expect(find.byKey(const Key('tutorial-overlay')), findsOneWidget);
      expect(find.text('Welcome to OpenAusBAS'), findsOneWidget);
      expect(find.text('GETTING STARTED & WORKSHEETS'), findsOneWidget);
      expect(find.text('1 / 21'), findsOneWidget);
      expect(find.byKey(const Key('tutorial-back')), findsNothing);
      expect(find.byKey(const Key('tutorial-skip')), findsOneWidget);

      await tester.tap(find.byKey(const Key('tutorial-next')));
      await tester.pumpAndSettle();
      expect(find.text('Your BAS home'), findsOneWidget);
      expect(find.text('2 / 21'), findsOneWidget);
      expect(find.text('GETTING STARTED & WORKSHEETS'), findsOneWidget);
      expect(find.byKey(const Key('tutorial-back')), findsOneWidget);

      await tester.tap(find.byKey(const Key('tutorial-back')));
      await tester.pumpAndSettle();
      expect(find.text('Welcome to OpenAusBAS'), findsOneWidget);

      // Walk through the chapters to the cloud sync, settings and finish steps.
      for (var i = 0; i < 18; i++) {
        await tester.tap(find.byKey(const Key('tutorial-next')));
        await tester.pumpAndSettle();
      }
      expect(find.text('19 / 21'), findsOneWidget);
      expect(find.textContaining('openausbas-sync.qbs'), findsOneWidget);

      await tester.tap(find.byKey(const Key('tutorial-next')));
      await tester.pumpAndSettle();
      expect(find.text('20 / 21'), findsOneWidget);
      expect(find.textContaining('System, Light or Dark'), findsOneWidget);

      await tester.tap(find.byKey(const Key('tutorial-next')));
      await tester.pumpAndSettle();
      expect(find.text('All set'), findsOneWidget);
      expect(find.text('21 / 21'), findsOneWidget);
      expect(find.text('Done'), findsOneWidget);

      await tester.tap(find.byKey(const Key('tutorial-next')));
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('tutorial-overlay')), findsNothing);
      expect(controller.tutorialSeen, isTrue);
      final persisted = await AppConfig.load(paths);
      expect(persisted.tutorialSeen, isTrue);

      // Rebuilding the shell does not auto-show it again either.
      await tester.pumpWidget(const SizedBox());
      await tester.pumpWidget(BasMateApp(controller: controller));
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('tutorial-overlay')), findsNothing);

      // The app is usable after the tour.
      await tester.tap(find.byIcon(Icons.list_alt_outlined));
      await tester.pumpAndSettle();
      expect(find.text('Records'), findsWidgets);
    },
  );

  testWidgets('tutorial body scrolls on a short phone screen', (tester) async {
    await pumpApp(tester, seen: false);
    await tester.binding.setSurfaceSize(const Size(360, 560));
    await tester.pumpAndSettle();

    expect(find.byKey(const Key('tutorial-overlay')), findsOneWidget);
    expect(find.byKey(const Key('tutorial-body-scroll')), findsOneWidget);
    expect(find.byKey(const Key('tutorial-next')), findsOneWidget);
    expect(find.byKey(const Key('tutorial-skip')), findsOneWidget);

    // Move to a long BAS-label step whose body does not fit on this screen.
    for (var i = 0; i < 9; i++) {
      await tester.tap(find.byKey(const Key('tutorial-next')));
      await tester.pumpAndSettle();
    }
    expect(find.text('10 / 21'), findsOneWidget);

    final scrollable = tester.state<ScrollableState>(
      find.descendant(
        of: find.byKey(const Key('tutorial-body-scroll')),
        matching: find.byType(Scrollable),
      ),
    );
    expect(scrollable.position.maxScrollExtent, greaterThan(0));
    expect(scrollable.position.pixels, 0);
    await tester.drag(
      find.byKey(const Key('tutorial-body-scroll')),
      const Offset(0, -160),
    );
    await tester.pumpAndSettle();
    expect(scrollable.position.pixels, greaterThan(0));

    // Controls remain reachable while the body is scrolled.
    await tester.tap(find.byKey(const Key('tutorial-next')));
    await tester.pumpAndSettle();
    expect(find.text('11 / 21'), findsOneWidget);
  });

  testWidgets('tutorial can be skipped and replayed from Settings', (
    tester,
  ) async {
    await pumpApp(tester, seen: false);
    await tester.pumpAndSettle();

    await tester.tap(find.byKey(const Key('tutorial-skip')));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('tutorial-overlay')), findsNothing);
    expect(controller.tutorialSeen, isTrue);
    expect((await AppConfig.load(paths)).tutorialSeen, isTrue);

    await tester.tap(find.byIcon(Icons.settings_outlined));
    await tester.pumpAndSettle();
    expect(find.byType(SettingsScreen), findsOneWidget);

    final scrollable = find
        .descendant(
          of: find.byType(SettingsScreen),
          matching: find.byType(Scrollable),
        )
        .first;
    final tile = find.byKey(const Key('tutorial-tile'));
    await tester.scrollUntilVisible(tile, 300, scrollable: scrollable);
    await tester.ensureVisible(tile);
    await tester.pumpAndSettle();
    expect(find.text('Tutorial'), findsOneWidget);

    await tester.tap(tile);
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('tutorial-overlay')), findsOneWidget);
    expect(find.text('Welcome to OpenAusBAS'), findsOneWidget);
    expect(find.text('1 / 21'), findsOneWidget);

    await tester.tap(find.byKey(const Key('tutorial-skip')));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('tutorial-overlay')), findsNothing);
  });
}
