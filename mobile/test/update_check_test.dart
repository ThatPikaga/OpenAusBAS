import 'dart:async';

import 'package:bas_mate/services/app_update.dart';
import 'package:bas_mate/ui/widgets/app_update_watcher.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

void main() {
  test('parseAppRelease reads version.json', () {
    final release = parseAppRelease('{"version":"0.4.0","build":4}');
    expect(release, isNotNull);
    expect(release!.version, '0.4.0');
    expect(release.build, 4);
    expect(parseAppRelease('{"version":"0.4.0","build":"5"}')!.build, 5);
    expect(parseAppRelease('not json'), isNull);
    expect(parseAppRelease('{}'), isNull);
  });

  test('isNewerAppVersion compares version and build', () {
    expect(
      isNewerAppVersion(
        currentVersion: '0.3.0',
        currentBuild: 3,
        remoteVersion: '0.4.0',
        remoteBuild: 4,
      ),
      isTrue,
    );
    expect(
      isNewerAppVersion(
        currentVersion: '0.4.0',
        currentBuild: 4,
        remoteVersion: '0.4.0',
        remoteBuild: 5,
      ),
      isTrue,
    );
    expect(
      isNewerAppVersion(
        currentVersion: '0.4.0',
        currentBuild: 4,
        remoteVersion: '0.4.0',
        remoteBuild: 4,
      ),
      isFalse,
    );
    expect(
      isNewerAppVersion(
        currentVersion: '0.4.0',
        currentBuild: 4,
        remoteVersion: '0.3.9',
        remoteBuild: 9,
      ),
      isFalse,
    );
    expect(
      isNewerAppVersion(
        currentVersion: '1.0.0',
        currentBuild: 1,
        remoteVersion: '1.0.1',
        remoteBuild: 2,
      ),
      isTrue,
    );
  });

  testWidgets('shows update prompt, Later dismisses for this session', (
    tester,
  ) async {
    var checks = 0;
    var applied = 0;
    await tester.pumpWidget(
      MaterialApp(
        home: AppUpdateWatcher(
          checkInterval: null,
          check: () async {
            checks++;
            return const AppRelease(version: '0.4.0', build: 4);
          },
          apply: () async => applied++,
          child: const Scaffold(body: Text('Home')),
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(checks, 1);
    expect(find.byKey(const Key('app-update-dialog')), findsOneWidget);
    expect(find.text('New version available'), findsOneWidget);
    expect(find.text('Later'), findsOneWidget);
    expect(find.text('Update'), findsOneWidget);

    await tester.tap(find.byKey(const Key('app-update-later')));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('app-update-dialog')), findsNothing);
    expect(applied, 0);

    // Resuming checks again but does not nag for the same deferred release.
    tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.resumed);
    await tester.pumpAndSettle();
    expect(checks, 2);
    expect(find.byKey(const Key('app-update-dialog')), findsNothing);
  });

  testWidgets('Update applies the deployed update', (tester) async {
    var applied = 0;
    await tester.pumpWidget(
      MaterialApp(
        home: AppUpdateWatcher(
          checkInterval: null,
          check: () async => const AppRelease(version: '0.4.0', build: 4),
          apply: () async => applied++,
          child: const Scaffold(body: Text('Home')),
        ),
      ),
    );
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('app-update-now')));
    await tester.pumpAndSettle();
    expect(applied, 1);
    expect(find.byKey(const Key('app-update-dialog')), findsNothing);
  });

  testWidgets('up-to-date and failed checks do not prompt', (tester) async {
    await tester.pumpWidget(
      MaterialApp(
        home: AppUpdateWatcher(
          checkInterval: null,
          check: () async => null,
          child: const Scaffold(body: Text('Home')),
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('app-update-dialog')), findsNothing);

    await tester.pumpWidget(
      MaterialApp(
        home: AppUpdateWatcher(
          checkInterval: null,
          check: () async => throw TimeoutException('offline'),
          apply: () async {},
          child: const Scaffold(body: Text('Home')),
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('app-update-dialog')), findsNothing);
    expect(find.text('Home'), findsOneWidget);
  });
}
