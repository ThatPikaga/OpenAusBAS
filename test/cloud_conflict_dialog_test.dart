import 'dart:io';

import 'package:bas_mate/app.dart';
import 'package:bas_mate/data/app_controller.dart';
import 'package:bas_mate/data/app_paths.dart';
import 'package:bas_mate/data/demo_data.dart';
import 'package:bas_mate/data/platform/platform_io.dart';
import 'package:bas_mate/services/cloud_sync.dart';
import 'package:bas_mate/ui/widgets/cloud_conflict_prompt.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

class _ConflictController extends AppController {
  _ConflictController(super.paths);

  SyncConflict? conflict;
  final List<bool> resolutions = [];
  bool dismissed = false;

  void showConflict([SyncConflict? details]) {
    conflict =
        details ??
        SyncConflict(
          localModified: DateTime(2025, 5, 1, 10, 30),
          localSize: 2048,
          remoteModified: DateTime(2025, 5, 2, 11, 45),
          remoteSize: 4096,
        );
    notifyListeners();
  }

  @override
  SyncConflict? get pendingCloudConflict => conflict;

  @override
  bool get hasPendingCloudConflict => conflict != null;

  @override
  Future<void> resolveCloudConflict(bool useLocalDevice) async {
    resolutions.add(useLocalDevice);
    conflict = null;
    notifyListeners();
  }

  @override
  void dismissCloudConflict() {
    dismissed = true;
    conflict = null;
    notifyListeners();
  }
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  late Directory tmp;
  late _ConflictController controller;

  setUpAll(() async {
    final bytes = File('assets/fonts/Manrope-Variable.ttf').readAsBytesSync();
    final loader = FontLoader('Manrope')
      ..addFont(Future.value(ByteData.view(bytes.buffer)));
    await loader.load();
  });

  setUp(() async {
    tmp = Directory.systemTemp.createTempSync('bas_mate_conflict_ui');
    final paths = AppPaths(IoFs(root: tmp.path, scratchDir: '${tmp.path}/tmp'))
      ..ensureDirs();
    DemoData.build(paths, taxYear: 2027);
    controller = _ConflictController(paths);
    await controller.init();
    controller.config.tutorialSeen = true;
    await controller.config.save(paths);
  });

  tearDown(() async {
    controller.dispose();
    tmp.deleteSync(recursive: true);
  });

  Future<void> pumpApp(WidgetTester tester) async {
    await tester.binding.setSurfaceSize(const Size(430, 900));
    addTearDown(() => tester.binding.setSurfaceSize(null));
    await tester.pumpWidget(BasMateApp(controller: controller));
    await tester.pumpAndSettle();
  }

  testWidgets('shows Sync conflict dialog on startup with copy details', (
    tester,
  ) async {
    controller.showConflict();
    await pumpApp(tester);

    expect(find.text('Sync conflict'), findsOneWidget);
    expect(
      find.textContaining('Both this device and Google Drive have changed'),
      findsOneWidget,
    );
    expect(find.textContaining('This device: last modified'), findsOneWidget);
    expect(find.textContaining('Google Drive: last modified'), findsOneWidget);
    expect(find.textContaining('2.0 KB'), findsOneWidget);
    expect(find.textContaining('4.0 KB'), findsOneWidget);
    expect(find.textContaining('saved in backups/ first'), findsOneWidget);
    expect(find.text('Use this device'), findsOneWidget);
    expect(find.text('Use Google Drive'), findsOneWidget);
    expect(find.text('Not now'), findsOneWidget);
  });

  testWidgets('shows dialog when a conflict appears after startup', (
    tester,
  ) async {
    await pumpApp(tester);
    expect(find.text('Sync conflict'), findsNothing);

    controller.showConflict();
    await tester.pumpAndSettle();

    expect(find.text('Sync conflict'), findsOneWidget);
  });

  testWidgets('Use this device resolves with local choice and closes', (
    tester,
  ) async {
    controller.showConflict();
    await pumpApp(tester);

    await tester.tap(find.byKey(const Key('cloud-conflict-use-device')));
    await tester.pumpAndSettle();

    expect(controller.resolutions, [true]);
    expect(find.text('Sync conflict'), findsNothing);
    expect(find.byType(CloudConflictDialog), findsNothing);
  });

  testWidgets('Use Google Drive resolves with remote choice and closes', (
    tester,
  ) async {
    controller.showConflict();
    await pumpApp(tester);

    await tester.tap(find.byKey(const Key('cloud-conflict-use-google-drive')));
    await tester.pumpAndSettle();

    expect(controller.resolutions, [false]);
    expect(find.text('Sync conflict'), findsNothing);
    expect(find.byType(CloudConflictDialog), findsNothing);
  });

  testWidgets('Not now dismisses without changing either copy', (tester) async {
    controller.showConflict();
    await pumpApp(tester);

    await tester.tap(find.byKey(const Key('cloud-conflict-not-now')));
    await tester.pumpAndSettle();

    expect(controller.dismissed, isTrue);
    expect(controller.resolutions, isEmpty);
    expect(find.text('Sync conflict'), findsNothing);
    expect(find.byType(CloudConflictDialog), findsNothing);
  });
}
