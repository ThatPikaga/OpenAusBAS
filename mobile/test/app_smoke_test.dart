import 'dart:io';

import 'package:bas_mate/app.dart';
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
    tmp = Directory.systemTemp.createTempSync('bas_mate_ui');
    final paths = AppPaths(IoFs(root: tmp.path, scratchDir: '${tmp.path}/tmp'))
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

  testWidgets('BAS, records and reports render on a phone', (tester) async {
    await pumpApp(tester, const Size(393, 851));

    expect(find.text('Payment or refund?'), findsOneWidget);
    expect(find.text('GST'), findsWidgets);

    // Records tab.
    await tester.tap(find.byIcon(Icons.list_alt_outlined));
    await tester.pumpAndSettle();
    expect(find.textContaining('Records'), findsWidgets);
    expect(find.text('Income'), findsWidgets);

    // The add sheet opens and closes.
    await tester.tap(find.byType(FloatingActionButton));
    await tester.pumpAndSettle();
    expect(find.text('Add income'), findsWidgets);
    await tester.tap(find.byIcon(Icons.close));
    await tester.pumpAndSettle();

    // Reports tab + P&L.
    await tester.tap(find.byIcon(Icons.insights_outlined));
    await tester.pumpAndSettle();
    await tester.tap(find.text('P&L'));
    await tester.pumpAndSettle();
    expect(find.textContaining('NET'), findsWidgets);

    // There is no Calculator tab any more.
    expect(find.byIcon(Icons.calculate_outlined), findsNothing);

    // Settings tab and light theme.
    await tester.tap(find.byIcon(Icons.settings_outlined));
    await tester.pumpAndSettle();
    expect(find.text('Settings'), findsWidgets);
    controller.setThemeMode(ThemeMode.light);
    await tester.pumpAndSettle();
    expect(find.text('CURRENT WORKSHEET'), findsWidgets);
  });

  testWidgets('renders on a narrow 360dp phone', (tester) async {
    await pumpApp(tester, const Size(360, 780));
    expect(find.text('Payment or refund?'), findsOneWidget);
    await tester.tap(find.byIcon(Icons.list_alt_outlined));
    await tester.pumpAndSettle();
    await tester.tap(find.byIcon(Icons.insights_outlined));
    await tester.pumpAndSettle();
    expect(find.text('Income'), findsWidgets);
  });
}
