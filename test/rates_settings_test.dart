import 'dart:convert';
import 'dart:io';

import 'package:bas_mate/app.dart';
import 'package:bas_mate/data/app_controller.dart';
import 'package:bas_mate/data/app_paths.dart';
import 'package:bas_mate/data/demo_data.dart';
import 'package:bas_mate/data/platform/platform_io.dart';
import 'package:bas_mate/data/rules_repository.dart';
import 'package:bas_mate/ui/settings/settings_screen.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:material_ui/material_ui.dart';

String _rulesJson(String checkedOn) => jsonEncode({
  'schema': 1,
  'checked_on': checkedOn,
  'gst_rate': 0.10,
  'financial_years': {
    '2025-26': {'super_rate': 0.12},
  },
});

http.Client _clientFor(Stream<List<int>> stream, {int? contentLength}) {
  return MockClient.streaming((request, bodyStream) async {
    return http.StreamedResponse(stream, 200, contentLength: contentLength);
  });
}

Future<void> _waitFor(bool Function() condition) async {
  for (var i = 0; i < 200; i++) {
    if (condition()) return;
    await Future<void>.delayed(const Duration(milliseconds: 5));
  }
  fail('Timed out waiting for condition');
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  late Directory tmp;
  late AppPaths paths;

  setUpAll(() async {
    final bytes = File('assets/fonts/Manrope-Variable.ttf').readAsBytesSync();
    final loader = FontLoader('Manrope')
      ..addFont(Future.value(ByteData.view(bytes.buffer)));
    await loader.load();
  });

  setUp(() {
    tmp = Directory.systemTemp.createTempSync('bas_mate_rates');
    paths = AppPaths(IoFs(root: tmp.path, scratchDir: '${tmp.path}/tmp'))
      ..ensureDirs();
    DemoData.build(paths, taxYear: 2027);
  });

  tearDown(() {
    tmp.deleteSync(recursive: true);
  });

  Future<AppController> makeController({
    http.Client? client,
    bool auto = false,
  }) async {
    final controller = AppController(
      paths,
      rulesRepository: RulesRepository(paths, client: client),
      autoCheckRulesOnStartup: auto,
    );
    await controller.init();
    controller.config.tutorialSeen = true;
    await controller.config.save(paths);
    return controller;
  }

  Future<AppController> makeControllerInTest(
    WidgetTester tester, {
    http.Client? client,
    bool auto = false,
  }) async {
    final controller = await tester.runAsync(
      () => makeController(client: client, auto: auto),
    );
    return controller!;
  }

  Future<void> pumpApp(WidgetTester tester, AppController controller) async {
    await tester.binding.setSurfaceSize(const Size(430, 900));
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

  Future<void> openRatesCard(WidgetTester tester) async {
    await tester.tap(find.byIcon(Icons.settings_outlined));
    await tester.pumpAndSettle();
    final button = find.byKey(const Key('rates-check-update'));
    if (button.evaluate().isEmpty) {
      await tester.scrollUntilVisible(
        button,
        300,
        scrollable: settingsScrollable(),
      );
    }
    await tester.ensureVisible(button);
    await tester.pumpAndSettle();
  }

  group('automatic startup check', () {
    test('pulls a newer table in the background and applies it', () async {
      final bytes = utf8.encode(_rulesJson('2099-01-01'));
      final controller = await makeController(
        client: _clientFor(Stream.value(bytes), contentLength: bytes.length),
        auto: true,
      );
      addTearDown(controller.dispose);

      await _waitFor(
        () =>
            controller.rulesCheckStatus != RulesCheckStatus.idle &&
            !controller.rulesChecking,
      );
      expect(controller.rulesCheckStatus, RulesCheckStatus.updated);
      expect(controller.atoRules.checkedOn, '2099-01-01');
      expect(paths.fs.exists(paths.rulesOverrideFile), isTrue);
    });

    test('offline failure is non-fatal and records an error status', () async {
      var calls = 0;
      final client = MockClient.streaming((request, bodyStream) async {
        calls++;
        throw http.ClientException('offline');
      });
      final controller = await makeController(client: client, auto: true);
      addTearDown(controller.dispose);

      await _waitFor(
        () =>
            controller.rulesCheckStatus != RulesCheckStatus.idle &&
            !controller.rulesChecking,
      );
      expect(calls, 1);
      expect(controller.rulesCheckStatus, RulesCheckStatus.failed);
      expect(controller.rulesCheckError, contains('offline'));
      expect(controller.initialised, isTrue);
      expect(controller.atoRules.checkedOn, isNotEmpty);
      expect(paths.fs.exists(paths.rulesOverrideFile), isFalse);
    });
  });

  test('controller threads the progress callback', () async {
    final bytes = utf8.encode(_rulesJson('2099-01-01'));
    final controller = await makeController(
      client: _clientFor(Stream.value(bytes), contentLength: bytes.length),
    );
    addTearDown(controller.dispose);
    final progress = <(int, int)>[];

    final updated = await controller.checkRulesForUpdates(
      onProgress: (received, total) => progress.add((received, total)),
    );

    expect(updated, isTrue);
    expect(progress.first, (0, bytes.length));
    expect(progress.last, (bytes.length, bytes.length));
    expect(controller.rulesCheckStatus, RulesCheckStatus.updated);
    expect(controller.atoRules.checkedOn, '2099-01-01');
  });

  testWidgets('settings shows an error, not a green tick, when offline', (
    tester,
  ) async {
    final client = MockClient.streaming((request, bodyStream) async {
      throw http.ClientException('offline');
    });
    final controller = await makeControllerInTest(tester, client: client);
    addTearDown(controller.dispose);
    await pumpApp(tester, controller);
    await openRatesCard(tester);

    await tester.tap(find.byKey(const Key('rates-check-update')));
    await tester.pumpAndSettle();

    expect(find.byKey(const Key('rates-error')), findsOneWidget);
    expect(find.textContaining('Could not check for updates'), findsOneWidget);
    expect(find.textContaining('offline'), findsOneWidget);
    expect(find.byKey(const Key('rates-up-to-date-icon')), findsNothing);
    expect(find.text('Up to Date'), findsNothing);
    expect(controller.rulesCheckStatus, RulesCheckStatus.failed);
    final button = tester.widget<OutlinedButton>(
      find.byKey(const Key('rates-check-update')),
    );
    expect(button.onPressed, isNotNull);
  });

  testWidgets('rates status fits a narrow phone', (tester) async {
    final bytes = utf8.encode(_rulesJson('2099-01-01'));
    final controller = await makeControllerInTest(
      tester,
      client: _clientFor(Stream.value(bytes), contentLength: bytes.length),
    );
    addTearDown(controller.dispose);
    await tester.runAsync(() => controller.checkRulesForUpdates());

    await tester.binding.setSurfaceSize(const Size(320, 640));
    addTearDown(() => tester.binding.setSurfaceSize(null));
    await tester.pumpWidget(BasMateApp(controller: controller));
    await tester.pumpAndSettle();
    await openRatesCard(tester);

    expect(find.byKey(const Key('rates-status')), findsOneWidget);
    expect(find.text('Up to Date'), findsOneWidget);
    expect(find.textContaining('Newer rates were downloaded'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });
}
