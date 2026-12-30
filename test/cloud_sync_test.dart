import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:bas_mate/data/app_config.dart';
import 'package:bas_mate/data/app_controller.dart';
import 'package:bas_mate/data/app_paths.dart';
import 'package:bas_mate/data/platform/fs_memory.dart';
import 'package:bas_mate/data/platform/platform_io.dart';
import 'package:bas_mate/data/qbs_database.dart';
import 'package:bas_mate/services/cloud_sync.dart';
import 'package:crypto/crypto.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';

class FakeAssetBundle extends CachingAssetBundle {
  final Map<String, String> assets;

  FakeAssetBundle(this.assets);

  @override
  Future<ByteData> load(String key) async {
    final value = assets[key];
    if (value == null) {
      throw StateError('Missing asset: $key');
    }
    return ByteData.sublistView(Uint8List.fromList(utf8.encode(value)));
  }
}

class FakeDrive implements CloudDrive {
  RemoteFile? file;
  Uint8List? bytes;
  int findCalls = 0;
  int downloadCalls = 0;
  int uploadCalls = 0;
  DateTime nextUploadTime = DateTime.utc(2025, 2, 1);

  @override
  Future<RemoteFile?> find() async {
    findCalls++;
    return file;
  }

  @override
  Future<Uint8List> download(String fileId) async {
    downloadCalls++;
    final data = bytes;
    if (data == null) throw StateError('no remote bytes');
    return Uint8List.fromList(data);
  }

  @override
  Future<RemoteFile> upload(Uint8List data, {RemoteFile? existing}) async {
    uploadCalls++;
    bytes = Uint8List.fromList(data);
    final uploaded = RemoteFile(
      id: existing?.id ?? 'remote-1',
      name: syncFileName,
      modifiedTime: nextUploadTime,
      size: data.length,
    );
    nextUploadTime = nextUploadTime.add(const Duration(minutes: 1));
    file = uploaded;
    return uploaded;
  }
}

String _hash(Uint8List bytes) => sha256.convert(bytes).toString();

Uint8List _createQbs(AppPaths paths, String path, String businessName) {
  final db = QbsDatabase.open(
    path,
    readOnly: false,
    backupsDir: paths.backupsDir,
    fs: paths.fs,
  );
  try {
    final ws = db.createWorksheet(
      businessName: businessName,
      abn: '51824753556',
      taxYear: 2025,
    );
    db.addTransaction(ws, 'income', {
      'entry_date': '2024-08-01',
      'income_category': 'Sales',
      'income_type': 'Income with GST',
      'amount': 110.0,
    });
  } finally {
    db.close();
  }
  return paths.fs.readBytes(path);
}

/// Memory filesystem whose flush stays pending until the test releases it,
/// mirroring the browser's queued IndexedDB writes.
class _DelayedFlushFs extends MemoryFs {
  final Completer<void> gate = Completer<void>();
  int flushCalls = 0;

  @override
  Future<void> flush() {
    flushCalls++;
    return gate.future;
  }
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  late Directory tmp;
  late AppPaths paths;
  late FakeDrive drive;
  late String localPath;

  setUp(() {
    tmp = Directory.systemTemp.createTempSync('openausbas_sync_test');
    paths = AppPaths(IoFs(root: tmp.path, scratchDir: '${tmp.path}/tmp'))
      ..ensureDirs();
    drive = FakeDrive();
    localPath = paths.defaultQbsPath;
  });

  tearDown(() {
    tmp.deleteSync(recursive: true);
  });

  CloudSyncEngine engine({
    Future<Uint8List> Function()? uploadSnapshot,
    Future<void> Function()? beforeReplace,
  }) {
    return CloudSyncEngine(
      fs: paths.fs,
      drive: drive,
      localPath: localPath,
      backupsDir: paths.backupsDir,
      tempDir: paths.tempDir,
      uploadSnapshot: uploadSnapshot,
      beforeReplace: beforeReplace,
    );
  }

  test('uploads a local-only ledger', () async {
    final localBytes = _createQbs(paths, localPath, 'Local Only');
    final result = await engine().sync();

    expect(result.action, SyncAction.upload);
    expect(result.pushed, isTrue);
    expect(result.pulled, isFalse);
    expect(drive.uploadCalls, 1);
    expect(drive.bytes, localBytes);
    expect(result.state.localHash, _hash(localBytes));
    expect(result.state.remoteTime, isNotNull);
  });

  test('downloads a remote-only ledger and validates it', () async {
    final seed = paths.tempFile('remote-seed.qbs');
    final remoteBytes = _createQbs(paths, seed, 'Remote Only');
    paths.fs.delete(seed);
    drive.file = RemoteFile(
      id: 'remote-1',
      modifiedTime: DateTime.utc(2025, 1, 2),
      size: remoteBytes.length,
    );
    drive.bytes = remoteBytes;
    var replaced = false;
    final result = await engine(
      beforeReplace: () async {
        replaced = true;
      },
    ).sync();

    expect(result.action, SyncAction.download);
    expect(result.pulled, isTrue);
    expect(result.pushed, isFalse);
    expect(replaced, isTrue);
    expect(paths.fs.exists(localPath), isTrue);
    expect(paths.fs.readBytes(localPath), remoteBytes);
    expect(result.state.localHash, _hash(remoteBytes));
  });

  test('does nothing when both copies are unchanged', () async {
    final localBytes = _createQbs(paths, localPath, 'Same');
    final remoteTime = DateTime.utc(2025, 1, 2);
    drive.file = RemoteFile(
      id: 'remote-1',
      modifiedTime: remoteTime,
      size: localBytes.length,
    );
    drive.bytes = Uint8List.fromList(localBytes);

    final result = await engine().sync(
      remoteTime: remoteTime.toIso8601String(),
      localHash: _hash(localBytes),
    );

    expect(result.action, SyncAction.noop);
    expect(result.pulled, isFalse);
    expect(result.pushed, isFalse);
    expect(drive.downloadCalls, 0);
    expect(drive.uploadCalls, 0);
    expect(paths.fs.readBytes(localPath), localBytes);
  });

  test('pushes local changes when the remote copy is unchanged', () async {
    final localBytes = _createQbs(paths, localPath, 'Local Changed');
    final remoteTime = DateTime.utc(2025, 1, 2);
    drive.file = RemoteFile(id: 'remote-1', modifiedTime: remoteTime, size: 10);
    drive.bytes = Uint8List.fromList([1, 2, 3]);

    final result = await engine().sync(
      remoteTime: remoteTime.toIso8601String(),
      localHash: 'old-local-hash',
    );

    expect(result.action, SyncAction.upload);
    expect(result.pushed, isTrue);
    expect(result.pulled, isFalse);
    expect(drive.uploadCalls, 1);
    expect(drive.bytes, localBytes);
    expect(result.state.localHash, _hash(localBytes));
  });

  test('downloads remote changes when the local copy is unchanged', () async {
    final localBytes = _createQbs(paths, localPath, 'Local Old');
    final seed = paths.tempFile('remote-new.qbs');
    final remoteBytes = _createQbs(paths, seed, 'Remote New');
    paths.fs.delete(seed);
    drive.file = RemoteFile(
      id: 'remote-1',
      modifiedTime: DateTime.utc(2025, 3, 1),
      size: remoteBytes.length,
    );
    drive.bytes = remoteBytes;

    final result = await engine().sync(
      remoteTime: DateTime.utc(2025, 1, 1).toIso8601String(),
      localHash: _hash(localBytes),
    );

    expect(result.action, SyncAction.download);
    expect(result.pulled, isTrue);
    expect(result.pushed, isFalse);
    expect(drive.downloadCalls, 1);
    expect(paths.fs.readBytes(localPath), remoteBytes);
    expect(result.state.localHash, _hash(remoteBytes));
  });

  test(
    'both sides changed returns pending conflict without mutation',
    () async {
      final localBytes = _createQbs(paths, localPath, 'Local Conflict');
      final localModified = paths.fs
          .list(paths.dataDir)
          .firstWhere((f) => f.path == localPath)
          .modified;
      final seed = paths.tempFile('remote-newer.qbs');
      final remoteBytes = _createQbs(paths, seed, 'Remote Newer');
      paths.fs.delete(seed);
      final remoteTime = localModified.add(const Duration(hours: 1));
      drive.file = RemoteFile(
        id: 'remote-1',
        modifiedTime: remoteTime,
        size: remoteBytes.length,
      );
      drive.bytes = remoteBytes;
      final oldLocalHash = 'old-local-hash';
      final oldRemoteTime = DateTime.utc(2024, 12, 1).toIso8601String();

      final result = await engine().sync(
        remoteTime: oldRemoteTime,
        localHash: oldLocalHash,
      );

      expect(result.action, SyncAction.conflict);
      expect(result.conflictPending, isTrue);
      expect(result.conflict, isNotNull);
      expect(result.conflict!.localSize, localBytes.length);
      expect(result.conflict!.remoteSize, remoteBytes.length);
      expect(result.conflict!.localModified, isNotNull);
      expect(result.conflict!.remoteModified, remoteTime);
      expect(result.conflictPath, isNull);
      expect(result.pulled, isFalse);
      expect(result.pushed, isFalse);
      expect(result.state.remoteTime, oldRemoteTime);
      expect(result.state.localHash, oldLocalHash);
      expect(result.state.lastSyncAt, isNull);

      // Neither side, backups nor temp files were touched.
      expect(drive.uploadCalls, 0);
      expect(drive.downloadCalls, 0);
      expect(drive.bytes, remoteBytes);
      expect(paths.fs.readBytes(localPath), localBytes);
      expect(paths.fs.list(paths.backupsDir, suffix: '.qbs'), isEmpty);
      expect(paths.fs.list(paths.tempDir), isEmpty);
    },
  );

  test('resolve local uploads device copy after backing up remote', () async {
    final localBytes = _createQbs(paths, localPath, 'Local Choice');
    final seed = paths.tempFile('remote-choice.qbs');
    final remoteBytes = _createQbs(paths, seed, 'Remote Choice');
    paths.fs.delete(seed);
    drive.file = RemoteFile(
      id: 'remote-1',
      modifiedTime: DateTime.utc(2025, 5, 1),
      size: remoteBytes.length,
    );
    drive.bytes = remoteBytes;

    final pending = await engine().sync();
    expect(pending.conflictPending, isTrue);

    final result = await engine().resolve(choice: 'local');

    expect(result.action, SyncAction.conflict);
    expect(result.pushed, isTrue);
    expect(result.pulled, isFalse);
    expect(drive.uploadCalls, 1);
    expect(drive.bytes, localBytes);
    expect(paths.fs.readBytes(localPath), localBytes);
    expect(result.conflictPath, isNotNull);
    expect(result.conflictPath, contains('openausbas-conflict-remote-'));
    expect(paths.fs.exists(result.conflictPath!), isTrue);
    expect(paths.fs.readBytes(result.conflictPath!), remoteBytes);
    expect(result.state.localHash, _hash(localBytes));
    expect(result.state.remoteTime, isNotNull);
    expect(result.state.lastSyncAt, isNotNull);
  });

  test(
    'resolve remote backs up local then downloads and validates remote',
    () async {
      final localBytes = _createQbs(paths, localPath, 'Local Choice');
      final seed = paths.tempFile('remote-choice.qbs');
      final remoteBytes = _createQbs(paths, seed, 'Remote Choice');
      paths.fs.delete(seed);
      final remoteTime = DateTime.utc(2025, 5, 1);
      drive.file = RemoteFile(
        id: 'remote-1',
        modifiedTime: remoteTime,
        size: remoteBytes.length,
      );
      drive.bytes = remoteBytes;

      final pending = await engine().sync();
      expect(pending.conflictPending, isTrue);

      final result = await engine().resolve(choice: 'remote');

      expect(result.action, SyncAction.conflict);
      expect(result.pulled, isTrue);
      expect(result.pushed, isFalse);
      expect(drive.uploadCalls, 0);
      expect(drive.downloadCalls, 1);
      expect(paths.fs.readBytes(localPath), remoteBytes);
      expect(result.conflictPath, isNotNull);
      expect(result.conflictPath, contains('openausbas-conflict-'));
      expect(paths.fs.exists(result.conflictPath!), isTrue);
      expect(paths.fs.readBytes(result.conflictPath!), localBytes);
      expect(result.state.localHash, _hash(remoteBytes));
      expect(result.state.remoteTime, isNotNull);
      expect(result.state.lastSyncAt, isNotNull);
      expect(paths.fs.list(paths.tempDir), isEmpty);
    },
  );

  test('resolve rejects an unknown choice', () async {
    await expectLater(
      engine().resolve(choice: 'something-else'),
      throwsA(isA<CloudSyncException>()),
    );
  });

  test(
    'resolve remote keeps local intact when remote bytes are invalid',
    () async {
      final localBytes = _createQbs(paths, localPath, 'Keep Local');
      drive.file = RemoteFile(
        id: 'remote-1',
        modifiedTime: DateTime.utc(2025, 5, 1),
        size: 16,
      );
      drive.bytes = Uint8List.fromList('not a sqlite db'.codeUnits);

      final pending = await engine().sync();
      expect(pending.conflictPending, isTrue);

      await expectLater(
        engine().resolve(choice: 'remote'),
        throwsA(isA<CloudSyncException>()),
      );

      expect(paths.fs.readBytes(localPath), localBytes);
      final backups = paths.fs.list(paths.backupsDir, suffix: '.qbs');
      expect(
        backups.any(
          (f) =>
              f.path.contains('openausbas-conflict-') &&
              _sameBytes(paths.fs.readBytes(f.path), localBytes),
        ),
        isTrue,
      );
      expect(paths.fs.list(paths.tempDir), isEmpty);
    },
  );

  test('invalid remote bytes never replace the local ledger', () async {
    final localBytes = _createQbs(paths, localPath, 'Keep Me');
    drive.file = RemoteFile(
      id: 'remote-1',
      modifiedTime: DateTime.utc(2025, 4, 1),
      size: 16,
    );
    drive.bytes = Uint8List.fromList('not a sqlite db'.codeUnits);
    var replaced = false;

    await expectLater(
      engine(
        beforeReplace: () async {
          replaced = true;
        },
      ).sync(
        remoteTime: DateTime.utc(2025, 1, 1).toIso8601String(),
        localHash: _hash(localBytes),
      ),
      throwsA(isA<CloudSyncException>()),
    );

    expect(replaced, isFalse);
    expect(paths.fs.readBytes(localPath), localBytes);
    expect(paths.fs.list(paths.tempDir), isEmpty);
  });

  test('uploads through the snapshot callback when provided', () async {
    final localBytes = _createQbs(paths, localPath, 'Snapshot');
    final snapshotBytes = Uint8List.fromList(localBytes);
    var called = false;
    final result = await engine(
      uploadSnapshot: () async {
        called = true;
        return snapshotBytes;
      },
    ).sync();

    expect(result.action, SyncAction.upload);
    expect(called, isTrue);
    expect(drive.bytes, snapshotBytes);
    expect(result.state.localHash, _hash(localBytes));
  });

  group('AppConfig', () {
    test('defaults and round-trips sound and cloud fields', () async {
      final fs = MemoryFs();
      final configPaths = AppPaths(fs)..ensureDirs();
      final defaults = await AppConfig.load(configPaths);
      expect(defaults.soundEffects, isTrue);
      expect(defaults.tutorialSeen, isFalse);
      expect(defaults.cloudAutoSync, isTrue);
      expect(defaults.googleClientId, '');
      expect(defaults.cloudConnected, isFalse);
      expect(defaults.cloudLastRemoteTime, isNull);
      expect(defaults.cloudLastLocalHash, isNull);
      expect(defaults.cloudLastSyncAt, isNull);

      defaults
        ..soundEffects = false
        ..tutorialSeen = true
        ..cloudAutoSync = false
        ..googleClientId = 'client-id'
        ..cloudConnected = true
        ..cloudLastRemoteTime = '2025-01-02T03:04:05.000Z'
        ..cloudLastLocalHash = 'abc123'
        ..cloudLastSyncAt = '2025-01-02T03:05:00.000Z';
      await defaults.save(configPaths);
      final loaded = await AppConfig.load(configPaths);
      expect(loaded.soundEffects, isFalse);
      expect(loaded.tutorialSeen, isTrue);
      expect(loaded.cloudAutoSync, isFalse);
      expect(loaded.googleClientId, 'client-id');
      expect(loaded.cloudConnected, isTrue);
      expect(loaded.cloudLastRemoteTime, '2025-01-02T03:04:05.000Z');
      expect(loaded.cloudLastLocalHash, 'abc123');
      expect(loaded.cloudLastSyncAt, '2025-01-02T03:05:00.000Z');
    });

    test(
      'old config files load with new defaults and ignore layout keys',
      () async {
        final fs = MemoryFs();
        final configPaths = AppPaths(fs)..ensureDirs();
        fs.writeString(
          configPaths.configFile,
          '{"themeMode":"dark","lastQuarter":2,"onboardingComplete":true,'
          '"layout":"sunset","uiStyle":"sharp"}',
        );
        final loaded = await AppConfig.load(configPaths);
        expect(loaded.themeMode, 'dark');
        expect(loaded.lastQuarter, 2);
        expect(loaded.soundEffects, isTrue);
        expect(loaded.cloudAutoSync, isTrue);
        expect(loaded.cloudConnected, isFalse);
        await loaded.save(configPaths);
        final raw = fs.readString(configPaths.configFile);
        expect(raw.contains('"layout"'), isFalse);
        expect(raw.contains('"uiStyle"'), isFalse);
      },
    );

    test(
      'web-style save awaits flush and tutorialSeen survives reload',
      () async {
        final fs = _DelayedFlushFs();
        final configPaths = AppPaths(fs)..ensureDirs();
        final config = AppConfig()..tutorialSeen = true;
        var saveCompleted = false;
        final pending = config.save(configPaths).then((_) {
          saveCompleted = true;
        });

        await Future<void>.delayed(Duration.zero);
        expect(fs.flushCalls, 1);
        expect(saveCompleted, isFalse, reason: 'save must wait for fs.flush()');

        fs.gate.complete();
        await pending;
        expect(saveCompleted, isTrue);

        // Simulated full page reload / PWA restart.
        final reloaded = await AppConfig.load(AppPaths(fs));
        expect(reloaded.tutorialSeen, isTrue);
      },
    );

    test(
      'markTutorialSeen waits for flush and survives a simulated reload',
      () async {
        final fs = _DelayedFlushFs();
        final configPaths = AppPaths(fs)..ensureDirs();
        final controller = AppController(configPaths);
        await controller.init();
        addTearDown(controller.dispose);

        var marked = false;
        final pending = controller.markTutorialSeen().then((_) {
          marked = true;
        });
        await Future<void>.delayed(Duration.zero);
        expect(fs.flushCalls, 1);
        expect(marked, isFalse);

        fs.gate.complete();
        await pending;
        expect(marked, isTrue);
        expect(controller.tutorialSeen, isTrue);

        final reloadedController = AppController(AppPaths(fs));
        await reloadedController.init();
        addTearDown(reloadedController.dispose);
        expect(reloadedController.tutorialSeen, isTrue);
      },
    );
  });

  group('GoogleAuthConfig', () {
    test('reads web_client_id and falls back to client_id', () {
      final web = GoogleAuthConfig.fromJsonString('{"web_client_id":"web-id"}');
      expect(web.clientId, 'web-id');
      expect(web.isConfigured, isTrue);

      final client = GoogleAuthConfig.fromJsonString(
        '{"client_id":"client-id"}',
      );
      expect(client.clientId, 'client-id');
      expect(client.isConfigured, isTrue);

      final both = GoogleAuthConfig.fromJsonString(
        '{"web_client_id":"web-id","client_id":"client-id"}',
      );
      expect(both.clientId, 'web-id');
    });

    test('empty or invalid JSON falls back to legacy then unconfigured', () {
      final empty = GoogleAuthConfig.fromJsonString(
        '{"web_client_id":""}',
        legacyClientId: 'legacy-id',
      );
      expect(empty.clientId, 'legacy-id');
      expect(empty.isConfigured, isTrue);

      final invalid = GoogleAuthConfig.fromJsonString(
        'not json',
        legacyClientId: 'legacy-id',
      );
      expect(invalid.clientId, 'legacy-id');

      final unconfigured = GoogleAuthConfig.fromJsonString(
        '{"web_client_id":""}',
      );
      expect(unconfigured.isConfigured, isFalse);
      expect(unconfigured.clientId, isEmpty);
    });

    test('bundled asset beats legacy fallback', () {
      final configured = GoogleAuthConfig.fromJsonString(
        '{"web_client_id":"asset-id"}',
        legacyClientId: 'legacy-id',
      );
      expect(configured.clientId, 'asset-id');
    });

    test('exported compile-time default exists', () {
      expect(defaultGoogleClientId, isA<String>());
    });

    test('loads from an AssetBundle', () async {
      final bundle = FakeAssetBundle({
        googleAuthAssetPath: '{"web_client_id":"bundled-id"}',
      });
      final config = await GoogleAuthConfig.load(
        bundle: bundle,
        legacyClientId: 'legacy-id',
      );
      expect(config.clientId, 'bundled-id');
      expect(config.isConfigured, isTrue);
    });

    test('loads client_id fallback key from an AssetBundle', () async {
      final bundle = FakeAssetBundle({
        googleAuthAssetPath: '{"client_id":"bundled-client-id"}',
      });
      final config = await GoogleAuthConfig.load(bundle: bundle);
      expect(config.clientId, 'bundled-client-id');
    });

    test('missing asset falls back to legacy', () async {
      final config = await GoogleAuthConfig.load(
        bundle: FakeAssetBundle({}),
        legacyClientId: 'legacy-id',
      );
      expect(config.clientId, 'legacy-id');
      expect(config.isConfigured, isTrue);
    });

    test('malformed or empty asset is unconfigured', () async {
      final malformed = await GoogleAuthConfig.load(
        bundle: FakeAssetBundle({googleAuthAssetPath: 'not json'}),
      );
      expect(malformed.isConfigured, isFalse);

      final empty = await GoogleAuthConfig.load(
        bundle: FakeAssetBundle({googleAuthAssetPath: '{"web_client_id":""}'}),
      );
      expect(empty.isConfigured, isFalse);
    });
  });

  group('AppController Google sign-in', () {
    test('connectCloud without config reports not configured', () async {
      final fs = MemoryFs();
      final configPaths = AppPaths(fs)..ensureDirs();
      final controller = AppController(
        configPaths,
        googleAuthConfig: const GoogleAuthConfig(clientId: ''),
      );
      addTearDown(controller.dispose);

      expect(controller.googleSignInConfigured, isFalse);
      await controller.connectCloud();
      expect(controller.cloudConnected, isFalse);
      expect(controller.cloudBusy, isFalse);
      expect(
        controller.cloudError,
        'Sign in with Google is not configured in this build.',
      );
    });

    test('explicit configured override is reported configured', () {
      final fs = MemoryFs();
      final configPaths = AppPaths(fs)..ensureDirs();
      final controller = AppController(
        configPaths,
        googleAuthConfig: const GoogleAuthConfig(clientId: 'test-id'),
      );
      addTearDown(controller.dispose);

      expect(controller.googleSignInConfigured, isTrue);
      expect(controller.googleClientId, 'test-id');
    });
  });
}

bool _sameBytes(Uint8List a, Uint8List b) {
  if (a.length != b.length) return false;
  for (var i = 0; i < a.length; i++) {
    if (a[i] != b[i]) return false;
  }
  return true;
}
