import 'dart:io';

import 'package:bas_mate/app.dart';
import 'package:bas_mate/data/app_config.dart';
import 'package:bas_mate/data/app_controller.dart';
import 'package:bas_mate/data/app_paths.dart';
import 'package:bas_mate/data/demo_data.dart';
import 'package:bas_mate/data/platform/fs_memory.dart';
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
    tmp = Directory.systemTemp.createTempSync('bas_mate_ui_features');
    paths = AppPaths(IoFs(root: tmp.path, scratchDir: '${tmp.path}/tmp'))
      ..ensureDirs();
    DemoData.build(paths, taxYear: 2027);
    controller = AppController(paths);
    await controller.init();
    // These tests are about the existing screens; opt out of the first-launch
    // tutorial overlay (covered by its own widget tests).
    controller.config.tutorialSeen = true;
    await controller.config.save(paths);
  });

  tearDown(() async {
    controller.dispose();
    tmp.deleteSync(recursive: true);
  });

  Future<void> pumpApp(WidgetTester tester, Size size) async {
    await tester.binding.setSurfaceSize(size);
    addTearDown(() => tester.binding.setSurfaceSize(null));
    await tester.pumpWidget(BasMateApp(controller: controller));
    await tester.pumpAndSettle();
  }

  Finder settingsScrollable() => find
      .descendant(
        of: find.byType(SettingsScreen),
        matching: find.byType(Scrollable),
      )
      .first;

  Future<void> openSettings(WidgetTester tester) async {
    await tester.tap(find.byIcon(Icons.settings_outlined));
    await tester.pumpAndSettle();
    expect(find.byType(SettingsScreen), findsOneWidget);
  }

  Future<void> scrollTo(WidgetTester tester, Finder finder) async {
    if (finder.evaluate().isEmpty) {
      await tester.scrollUntilVisible(
        finder,
        300,
        scrollable: settingsScrollable(),
      );
    }
    await tester.ensureVisible(finder);
    await tester.pumpAndSettle();
  }

  Finder inSheets(String text) =>
      find.descendant(of: find.byType(BottomSheet), matching: find.text(text));

  testWidgets('appearance only offers System, Light, Dark and sound', (
    tester,
  ) async {
    await pumpApp(tester, const Size(430, 900));
    await openSettings(tester);

    await scrollTo(tester, find.byKey(const Key('sound-effects-toggle')));
    expect(find.text('Layout'), findsNothing);
    expect(find.text('UI style'), findsNothing);
    expect(find.byKey(const Key('layout-classic')), findsNothing);
    expect(find.byKey(const Key('layout-emerald')), findsNothing);
    expect(find.byKey(const Key('style-rounded')), findsNothing);
    expect(find.byKey(const Key('style-sharp')), findsNothing);
    expect(find.text('System'), findsOneWidget);
    expect(find.text('Light'), findsOneWidget);
    expect(find.text('Dark'), findsOneWidget);
    expect(find.byKey(const Key('sound-effects-toggle')), findsOneWidget);

    await scrollTo(tester, find.text('Dark'));
    await tester.tap(find.text('Dark'));
    await tester.pumpAndSettle();
    expect(controller.themeMode, ThemeMode.dark);
    expect((await AppConfig.load(paths)).themeMode, 'dark');

    await scrollTo(tester, find.text('Light'));
    await tester.tap(find.text('Light'));
    await tester.pumpAndSettle();
    expect(controller.themeMode, ThemeMode.light);
    expect((await AppConfig.load(paths)).themeMode, 'light');

    // Classic rounded shapes are used everywhere, regardless of old settings.
    final theme = Theme.of(tester.element(find.byType(NavigationBar)));
    final shape = theme.cardTheme.shape as RoundedRectangleBorder;
    expect(shape.borderRadius, BorderRadius.circular(20));
    expect(theme.cardTheme.elevation, 0);
  });

  test(
    'legacy layout and uiStyle values are ignored and dropped on save',
    () async {
      final fs = MemoryFs();
      final legacyPaths = AppPaths(fs)..ensureDirs();
      fs.writeString(
        legacyPaths.configFile,
        '{"themeMode":"dark","layout":"sunset","uiStyle":"sharp","tutorialSeen":true}',
      );
      final loaded = await AppConfig.load(legacyPaths);
      expect(loaded.themeMode, 'dark');
      expect(loaded.tutorialSeen, isTrue);

      await loaded.save(legacyPaths);
      final raw = fs.readString(legacyPaths.configFile);
      expect(raw.contains('"layout"'), isFalse);
      expect(raw.contains('"uiStyle"'), isFalse);
      expect(raw.contains('"themeMode": "dark"'), isTrue);
    },
  );

  testWidgets('sound toggle persists in config', (tester) async {
    await pumpApp(tester, const Size(430, 900));
    await openSettings(tester);

    await scrollTo(tester, find.byKey(const Key('sound-effects-toggle')));
    expect(controller.soundEffectsEnabled, isTrue);
    await tester.tap(find.byKey(const Key('sound-effects-toggle')));
    await tester.pumpAndSettle();
    expect(controller.soundEffectsEnabled, isFalse);
    expect(controller.config.soundEffects, isFalse);
    final persisted = await AppConfig.load(paths);
    expect(persisted.soundEffects, isFalse);
  });

  testWidgets('category search in editor filters', (tester) async {
    await pumpApp(tester, const Size(430, 900));
    await tester.tap(find.byIcon(Icons.list_alt_outlined));
    await tester.pumpAndSettle();
    await tester.tap(find.byType(FloatingActionButton));
    await tester.pumpAndSettle();

    await tester.tap(find.text('Choose Category'));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('category-search')), findsOneWidget);
    expect(inSheets('Consulting Income'), findsOneWidget);
    expect(inSheets('Service Income'), findsOneWidget);

    await tester.enterText(find.byKey(const Key('category-search')), 'consult');
    await tester.pumpAndSettle();
    expect(inSheets('Consulting Income'), findsOneWidget);
    expect(inSheets('Service Income'), findsNothing);

    await tester.enterText(
      find.byKey(const Key('category-search')),
      'nothing matches this',
    );
    await tester.pumpAndSettle();
    expect(inSheets('No categories match'), findsOneWidget);
    expect(inSheets('New category'), findsOneWidget);
  });

  testWidgets('categories sheet search filters', (tester) async {
    await pumpApp(tester, const Size(430, 900));
    await tester.tap(find.byIcon(Icons.list_alt_outlined));
    await tester.pumpAndSettle();
    await tester.tap(find.byTooltip('Categories'));
    await tester.pumpAndSettle();

    expect(find.byKey(const Key('categories-search')), findsOneWidget);
    expect(inSheets('Consulting Income'), findsOneWidget);
    expect(inSheets('Service Income'), findsOneWidget);

    await tester.enterText(
      find.byKey(const Key('categories-search')),
      'consult',
    );
    await tester.pumpAndSettle();
    expect(inSheets('Consulting Income'), findsOneWidget);
    expect(inSheets('Service Income'), findsNothing);

    await tester.enterText(
      find.byKey(const Key('categories-search')),
      'nothing matches',
    );
    await tester.pumpAndSettle();
    expect(inSheets('No categories match'), findsOneWidget);
  });

  testWidgets('settings shows Cloud backup and Sign in with Google', (
    tester,
  ) async {
    await pumpApp(tester, const Size(430, 900));
    await openSettings(tester);

    await scrollTo(
      tester,
      find.textContaining('Optional Google Drive, Dropbox or Nextcloud sync'),
    );
    expect(
      find.textContaining('Optional Google Drive, Dropbox or Nextcloud sync'),
      findsOneWidget,
    );
    await scrollTo(tester, find.byKey(const Key('cloud-connect')));
    expect(find.text('Not connected'), findsOneWidget);
    expect(find.text('Sign in with Google'), findsOneWidget);
    expect(find.byKey(const Key('google-client-id')), findsNothing);
    expect(find.text('Google OAuth Client ID'), findsNothing);
    expect(
      find.widgetWithText(TextField, 'Google OAuth Client ID'),
      findsNothing,
    );
    expect(find.textContaining('Google account'), findsOneWidget);
    expect(find.textContaining('Google Drive'), findsWidgets);
  });

  testWidgets('cloud provider picker exposes Dropbox and Nextcloud', (
    tester,
  ) async {
    await pumpApp(tester, const Size(430, 900));
    await openSettings(tester);
    await scrollTo(tester, find.byKey(const Key('cloud-provider-nextcloud')));
    await tester.tap(find.byKey(const Key('cloud-provider-nextcloud')));
    await tester.pumpAndSettle();
    expect(controller.cloudProvider, 'nextcloud');
    expect(find.byKey(const Key('nextcloud-server')), findsOneWidget);
    expect(find.byKey(const Key('nextcloud-username')), findsOneWidget);
    expect(find.byKey(const Key('nextcloud-password')), findsOneWidget);
    expect(find.text('Connect Nextcloud'), findsOneWidget);

    await scrollTo(tester, find.byKey(const Key('cloud-provider-dropbox')));
    await tester.tap(find.byKey(const Key('cloud-provider-dropbox')));
    await tester.pumpAndSettle();
    expect(controller.cloudProvider, 'dropbox');
    expect(find.text('Connect Dropbox'), findsOneWidget);
    expect(find.textContaining('Dropbox is not configured'), findsNothing);
  });

  testWidgets('redundant controls removed while access remains', (
    tester,
  ) async {
    await pumpApp(tester, const Size(430, 900));
    // BAS: the app-bar heart is gone; the quality card remains at the bottom.
    expect(find.byTooltip('Data health'), findsNothing);
    expect(find.byTooltip('Share BAS'), findsOneWidget);

    // Records: the scan-receipt toolbar icon is gone; Categories and + remain.
    await tester.tap(find.byIcon(Icons.list_alt_outlined));
    await tester.pumpAndSettle();
    expect(find.byTooltip('Scan a receipt'), findsNothing);
    expect(find.byTooltip('Categories'), findsOneWidget);
    expect(find.byType(FloatingActionButton), findsOneWidget);

    // The Calculator tab is gone.
    expect(find.byIcon(Icons.calculate_outlined), findsNothing);
  });
}
