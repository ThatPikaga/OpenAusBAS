import 'dart:io';

import 'package:bas_mate/app.dart';
import 'package:bas_mate/data/app_config.dart';
import 'package:bas_mate/data/app_controller.dart';
import 'package:bas_mate/data/app_paths.dart';
import 'package:bas_mate/data/demo_data.dart';
import 'package:bas_mate/data/platform/platform_io.dart';
import 'package:bas_mate/ui/settings/settings_screen.dart';
import 'package:bas_mate/ui/tutorial/tutorial_keys.dart';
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

  int tutorialStepNumber(WidgetTester tester) {
    final text = tester
        .widget<Text>(find.byKey(const Key('tutorial-progress')))
        .data!;
    return int.parse(text.split('/').first.trim());
  }

  Future<void> pumpStep(WidgetTester tester) async {
    await tester.pump();
    // The auto-scroll animation starts in a post-frame callback; give its
    // ticker a first tick, advance past the 240ms duration, then rebuild.
    await tester.pump(const Duration(milliseconds: 16));
    await tester.pump(const Duration(milliseconds: 300));
    await tester.pump(const Duration(milliseconds: 40));
  }

  Future<void> startFirstLaunch(WidgetTester tester) async {
    await pumpApp(tester, seen: false);
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 80));
  }

  Future<void> advanceTutorialStep(WidgetTester tester) async {
    final next = tester.widget<FilledButton>(
      find.byKey(const Key('tutorial-next')),
    );
    if (next.onPressed != null) {
      await tester.tap(find.byKey(const Key('tutorial-next')));
      await pumpStep(tester);
      return;
    }
    final step = tutorialStepNumber(tester);
    final target = switch (step) {
      2 => find.byKey(TutorialKeys.navBas),
      3 => find.byKey(TutorialKeys.basPeriodQ2),
      11 => find.byKey(TutorialKeys.navRecords),
      12 => find.byKey(TutorialKeys.recordsKindExpenses),
      13 => find.descendant(
        of: find.byKey(TutorialKeys.recordsPeriodFilter),
        matching: find.text('Q1'),
      ),
      14 => find.byKey(TutorialKeys.recordsFilterButton),
      18 => find.byKey(TutorialKeys.navReports),
      19 => find.byKey(TutorialKeys.reportsKindExpenses),
      20 => find.descendant(
        of: find.byKey(TutorialKeys.reportsPeriodSelector),
        matching: find.text('Year'),
      ),
      21 => find.descendant(
        of: find.byKey(TutorialKeys.reportsModeSelector),
        matching: find.text('Ex GST'),
      ),
      24 => find.byKey(TutorialKeys.navSettings),
      25 => find.descendant(
        of: find.byKey(TutorialKeys.settingsAppearance),
        matching: find.text('Dark'),
      ),
      _ => throw StateError('No target tap mapped for tutorial step $step'),
    };
    await tester.tap(target);
    await pumpStep(tester);
  }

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
    'first-launch tutorial walks all 30 interactive steps and finishes once',
    (tester) async {
      await startFirstLaunch(tester);

      expect(find.byKey(const Key('tutorial-overlay')), findsOneWidget);
      expect(find.text('Welcome to OpenAusBAS'), findsOneWidget);
      expect(find.text('GETTING STARTED'), findsOneWidget);
      expect(find.text('1 / 30'), findsOneWidget);
      expect(find.byKey(const Key('tutorial-back')), findsNothing);
      expect(find.byKey(const Key('tutorial-skip')), findsOneWidget);
      expect(find.byKey(const Key('tutorial-close')), findsOneWidget);
      final firstNext = tester.widget<FilledButton>(
        find.byKey(const Key('tutorial-next')),
      );
      expect(firstNext.onPressed, isNotNull);

      // Walk the whole tour: non-interactive steps use Next, interactive
      // steps tap the real highlighted control and advance automatically.
      for (var expected = 2; expected <= 30; expected++) {
        await advanceTutorialStep(tester);
        expect(tutorialStepNumber(tester), expected);
        if (expected == 12) {
          expect(
            tester
                .widget<NavigationBar>(find.byType(NavigationBar))
                .selectedIndex,
            1,
          );
        }
        if (expected == 26) {
          expect(controller.themeMode, ThemeMode.dark);
        }
      }
      expect(find.text('All set'), findsOneWidget);
      expect(find.text('30 / 30'), findsOneWidget);
      expect(find.text('Done'), findsOneWidget);
      final done = tester.widget<FilledButton>(
        find.byKey(const Key('tutorial-next')),
      );
      expect(done.onPressed, isNotNull);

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
      expect(find.textContaining('Records'), findsWidgets);
    },
  );

  testWidgets(
    'tutorial taps through to real widgets, requires target tap, ignores wrong taps and animates',
    (tester) async {
      await startFirstLaunch(tester);

      await tester.tap(find.byKey(const Key('tutorial-next')));
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 100));
      expect(tutorialStepNumber(tester), 2);
      expect(find.text('Tap the BAS tab'), findsOneWidget);

      // The fake finger and tap indicator exist and move over time.
      expect(find.byKey(const Key('tutorial-tap-indicator')), findsOneWidget);
      expect(find.byKey(const Key('tutorial-highlight')), findsOneWidget);
      expect(find.byKey(const Key('tutorial-fake-finger')), findsOneWidget);
      expect(find.byKey(const Key('tutorial-tap-ripple-1')), findsOneWidget);
      expect(find.byKey(const Key('tutorial-tap-hint')), findsOneWidget);
      final fingerStart = tester.getCenter(
        find.byKey(const Key('tutorial-fake-finger')),
      );
      await tester.pump(const Duration(milliseconds: 450));
      final fingerLater = tester.getCenter(
        find.byKey(const Key('tutorial-fake-finger')),
      );
      expect((fingerLater - fingerStart).distance, greaterThan(5));

      // Next is disabled on a tap-required step; Skip/Back/close remain.
      final next = tester.widget<FilledButton>(
        find.byKey(const Key('tutorial-next')),
      );
      expect(next.onPressed, isNull);
      expect(find.text('Tap above'), findsOneWidget);
      expect(find.byKey(const Key('tutorial-skip')), findsOneWidget);
      expect(find.byKey(const Key('tutorial-close')), findsOneWidget);

      // The card stays clear of the highlighted nav destination.
      final cardRect = tester.getRect(find.byKey(const Key('tutorial-card')));
      final targetRect = tester.getRect(find.byKey(TutorialKeys.navBas));
      expect(cardRect.overlaps(targetRect), isFalse);

      // A wrong tap still works in the real app but does not advance.
      await tester.tap(find.byKey(TutorialKeys.navRecords));
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 120));
      expect(
        tester.widget<NavigationBar>(find.byType(NavigationBar)).selectedIndex,
        1,
      );
      expect(tutorialStepNumber(tester), 2);
      expect(find.byKey(const Key('tutorial-wrong-tap-hint')), findsOneWidget);

      // Tapping the highlighted real BAS destination switches back and advances.
      await tester.tap(find.byKey(TutorialKeys.navBas));
      await pumpStep(tester);
      expect(
        tester.widget<NavigationBar>(find.byType(NavigationBar)).selectedIndex,
        0,
      );
      expect(tutorialStepNumber(tester), 3);
      expect(find.text('Tap the Q2 chip to continue'), findsOneWidget);

      // Another required real control: Q2 switches the BAS period and advances.
      await tester.tap(find.byKey(TutorialKeys.basPeriodQ2));
      await pumpStep(tester);
      expect(tutorialStepNumber(tester), 4);
      expect(controller.selectedQuarter, 2);
      final next4 = tester.widget<FilledButton>(
        find.byKey(const Key('tutorial-next')),
      );
      expect(next4.onPressed, isNotNull);
      expect(find.text('Next'), findsOneWidget);

      // The close button ends the tour and keeps tutorialSeen saved.
      await tester.tap(find.byKey(const Key('tutorial-close')));
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('tutorial-overlay')), findsNothing);
      expect(controller.tutorialSeen, isTrue);
    },
  );

  testWidgets('tutorial body scrolls on a short phone screen', (tester) async {
    await startFirstLaunch(tester);
    await tester.binding.setSurfaceSize(const Size(360, 560));
    await tester.pump();

    expect(find.byKey(const Key('tutorial-overlay')), findsOneWidget);
    expect(find.byKey(const Key('tutorial-body-scroll')), findsOneWidget);
    expect(find.byKey(const Key('tutorial-next')), findsOneWidget);
    expect(find.byKey(const Key('tutorial-skip')), findsOneWidget);

    // Move to the PAYG step, whose long body does not fit on this screen.
    for (var expected = 2; expected <= 9; expected++) {
      await advanceTutorialStep(tester);
      expect(tutorialStepNumber(tester), expected);
    }
    expect(find.text('9 / 30'), findsOneWidget);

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
    await tester.pump();
    expect(scrollable.position.pixels, greaterThan(0));

    // Controls remain reachable while the body is scrolled.
    await tester.tap(find.byKey(const Key('tutorial-next')));
    await pumpStep(tester);
    expect(find.text('10 / 30'), findsOneWidget);
  });

  testWidgets('tutorial renders in dark theme and keeps its card clear', (
    tester,
  ) async {
    controller.setThemeMode(ThemeMode.dark);
    await startFirstLaunch(tester);

    final overlay = tester.element(find.byKey(const Key('tutorial-overlay')));
    expect(Theme.of(overlay).brightness, Brightness.dark);
    expect(find.byKey(const Key('tutorial-overlay')), findsOneWidget);
    expect(find.text('Welcome to OpenAusBAS'), findsOneWidget);

    await tester.tap(find.byKey(const Key('tutorial-next')));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 100));
    expect(tutorialStepNumber(tester), 2);
    expect(find.text('Tap the BAS tab'), findsOneWidget);
    final cardRect = tester.getRect(find.byKey(const Key('tutorial-card')));
    final targetRect = tester.getRect(find.byKey(TutorialKeys.navBas));
    expect(cardRect.overlaps(targetRect), isFalse);
    expect(cardRect.top, greaterThanOrEqualTo(0));
    expect(cardRect.bottom, lessThanOrEqualTo(900));
  });

  testWidgets('tutorial can be skipped and replayed from Settings', (
    tester,
  ) async {
    await startFirstLaunch(tester);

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
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 80));
    expect(find.byKey(const Key('tutorial-overlay')), findsOneWidget);
    expect(find.text('Welcome to OpenAusBAS'), findsOneWidget);
    expect(find.text('1 / 30'), findsOneWidget);

    // Escape also dismisses the tour.
    await tester.sendKeyEvent(LogicalKeyboardKey.escape);
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('tutorial-overlay')), findsNothing);
    expect(controller.tutorialSeen, isTrue);
  });
}
