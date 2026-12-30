import 'dart:async';
import 'dart:io';
import 'dart:typed_data';

import 'package:bas_mate/data/app_config.dart';
import 'package:bas_mate/data/app_controller.dart';
import 'package:bas_mate/data/app_paths.dart';
import 'package:bas_mate/data/platform/fs.dart';
import 'package:bas_mate/data/platform/platform_io.dart';
import 'package:bas_mate/data/qbs_database.dart';
import 'package:bas_mate/services/cloud_sync.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;

class GatedDrive implements CloudDrive {
  RemoteFile? file;
  Uint8List? bytes;
  int uploadCalls = 0;
  int _tick = 0;

  /// Runs inside the next upload / download, before it completes.
  Future<void> Function()? duringUpload;
  Future<void> Function()? duringDownload;

  void seed(Uint8List data) {
    bytes = data;
    file = RemoteFile(
      id: 'r',
      modifiedTime: DateTime.utc(2025, 1, 1, 0, ++_tick),
      size: data.length,
    );
  }

  @override
  Future<RemoteFile?> find() async => file;

  @override
  Future<Uint8List> download(String fileId) async {
    final data = bytes!;
    final hook = duringDownload;
    duringDownload = null;
    await hook?.call();
    return data;
  }

  @override
  Future<RemoteFile> upload(Uint8List data, {RemoteFile? existing}) async {
    final hook = duringUpload;
    duringUpload = null;
    await hook?.call();
    uploadCalls++;
    seed(data);
    return file!;
  }
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  late Directory tmp;
  late AppPaths paths;
  late GatedDrive drive;

  setUp(() {
    tmp = Directory.systemTemp.createTempSync('openausbas_safety_test');
    paths = AppPaths(IoFs(root: tmp.path, scratchDir: '${tmp.path}/tmp'))
      ..ensureDirs();
    drive = GatedDrive();
  });

  tearDown(() => tmp.deleteSync(recursive: true));

  Uint8List qbs(String path, String name) {
    final db = QbsDatabase.open(
      path,
      readOnly: false,
      backupsDir: paths.backupsDir,
      fs: paths.fs,
    );
    try {
      db.createWorksheet(businessName: name, abn: '51824753556', taxYear: 2025);
    } finally {
      db.close();
    }
    return paths.fs.readBytes(path);
  }

  Uint8List otherQbs(String name) {
    final seed = paths.tempFile('$name.qbs');
    final bytes = qbs(seed, name);
    paths.fs.delete(seed);
    return bytes;
  }

  Future<AppController> start({String? lastTime, String? lastHash}) async {
    await AppConfig(
      activeFile: paths.defaultQbsPath,
      cloudProvider: nextcloudProvider,
      cloudConnected: true,
      cloudAutoSync: false,
      cloudLastRemoteTime: lastTime,
      cloudLastLocalHash: lastHash,
    ).save(paths);
    final c = AppController(paths, cloudDrive: drive);
    await c.init();
    addTearDown(c.dispose);
    return c;
  }

  Future<AppController> syncedA() async {
    qbs(paths.defaultQbsPath, 'Ledger A');
    final c = await start();
    await c.syncCloudNow();
    expect(drive.uploadCalls, 1);
    return c;
  }

  void addIncome(AppController c) => c.addTransaction('income', {
    'entry_date': '2024-08-01',
    'income_category': 'Sales',
    'income_type': 'Income with GST',
    'amount': 110.0,
  });

  group('markers belong to one ledger', () {
    test('importing B after syncing A asks instead of overwriting', () async {
      final c = await syncedA();
      final remoteA = drive.bytes!;
      c.importQbs(otherQbs('Ledger B'), 'B.qbs');
      await c.syncCloudNow();
      expect(c.hasPendingCloudConflict, isTrue);
      expect(drive.uploadCalls, 1);
      expect(drive.bytes, remoteA);
    });

    test('deleting active A does not upload the next ledger', () async {
      qbs(paths.uniqueDataPath('B.qbs'), 'Ledger B');
      final c = await syncedA();
      c.deleteDataFile(
        c.dataFiles().firstWhere((f) => f.path == paths.defaultQbsPath),
      );
      await c.syncCloudNow();
      expect(c.hasPendingCloudConflict, isTrue);
      expect(drive.uploadCalls, 1);
    });

    test('a new file reusing a deleted synced name still asks', () async {
      final c = await syncedA();
      c.deleteDataFile(c.dataFiles().single);
      c.importQbs(otherQbs('Ledger C'), 'OpenAusBAS.qbs');
      expect(c.activePath, paths.defaultQbsPath);
      await c.syncCloudNow();
      expect(c.hasPendingCloudConflict, isTrue);
      expect(drive.uploadCalls, 1);
    });

    test('upgrade: old markers bind to the active file', () async {
      final bytes = qbs(paths.defaultQbsPath, 'Ledger A');
      drive.seed(bytes);
      final first = await start(
        lastTime: drive.file!.modifiedTime!.toIso8601String(),
        lastHash: 'stale-hash-so-local-looks-changed',
      );
      // Switching before the first sync after upgrade must still be safe.
      first.importQbs(otherQbs('Ledger B'), 'B.qbs');
      await first.syncCloudNow();
      expect(first.hasPendingCloudConflict, isTrue);
      expect(drive.uploadCalls, 0);
      first.dismissCloudConflict();
      first.openFile(paths.defaultQbsPath);
      await first.syncCloudNow();
      expect(first.hasPendingCloudConflict, isFalse);
      expect(drive.uploadCalls, 1);
    });
  });

  group('changes while a sync is running', () {
    test('switching file during a download replaces nothing', () async {
      final c = await syncedA();
      final a = paths.fs.readBytes(paths.defaultQbsPath);
      final time = c.config.cloudLastRemoteTime;
      drive.seed(otherQbs('Remote'));
      late Uint8List b;
      drive.duringDownload = () async {
        c.importQbs(otherQbs('Ledger B'), 'B.qbs');
        b = paths.fs.readBytes(c.activePath!);
      };
      String bPath() => c.activePath!;
      await c.syncCloudNow();
      expect(bPath(), isNot(paths.defaultQbsPath));
      expect(paths.fs.readBytes(bPath()), b);
      expect(paths.fs.readBytes(paths.defaultQbsPath), a);
      expect(c.config.cloudLastRemoteTime, time);
    });

    test('deleting an unrelated data file during upload keeps markers', () async {
      qbs(paths.defaultQbsPath, 'Ledger A');
      final other = paths.uniqueDataPath('B.qbs');
      qbs(other, 'Ledger B');
      final c = await start();
      drive.duringUpload = () async {
        c.deleteDataFile(c.dataFiles().firstWhere((f) => f.path == other));
      };
      await c.syncCloudNow();
      expect(c.config.cloudLastRemoteTime, isNotNull);
      expect(c.config.cloudLastLocalHash, isNotNull);
      expect(c.config.cloudSyncedFile, paths.defaultQbsPath);
      await c.syncCloudNow();
      expect(c.hasPendingCloudConflict, isFalse);
      expect(drive.uploadCalls, 1);
    });

    test('deleting the uploading file during upload writes no markers', () async {
      qbs(paths.defaultQbsPath, 'Ledger A');
      final c = await start();
      drive.duringUpload = () async {
        c.deleteDataFile(c.dataFiles().single);
      };
      await c.syncCloudNow();
      expect(c.config.cloudLastRemoteTime, isNull);
      expect(c.config.cloudLastLocalHash, isNull);
    });

    test('switching file during an upload writes no markers', () async {
      qbs(paths.defaultQbsPath, 'Ledger A');
      final c = await start();
      drive.duringUpload = () async {
        c.importQbs(otherQbs('Ledger B'), 'B.qbs');
      };
      await c.syncCloudNow();
      expect(c.config.cloudLastRemoteTime, isNull);
      expect(c.activePath, isNot(paths.defaultQbsPath));
    });

    test('an edit during a download is kept and raises a conflict', () async {
      final c = await syncedA();
      drive.seed(otherQbs('Remote'));
      late Uint8List edited;
      drive.duringDownload = () async {
        addIncome(c);
        edited = paths.fs.readBytes(paths.defaultQbsPath);
      };
      await c.syncCloudNow();
      expect(paths.fs.readBytes(paths.defaultQbsPath), edited);
      expect(c.hasPendingCloudConflict, isTrue);
    });

    test('an edit during "use cloud copy" is kept', () async {
      final c = await syncedA();
      addIncome(c);
      drive.seed(otherQbs('Remote'));
      await c.syncCloudNow();
      expect(c.hasPendingCloudConflict, isTrue);
      late Uint8List edited;
      drive.duringDownload = () async {
        addIncome(c);
        edited = paths.fs.readBytes(paths.defaultQbsPath);
      };
      await c.resolveCloudConflict(false);
      expect(paths.fs.readBytes(paths.defaultQbsPath), edited);
      expect(c.hasPendingCloudConflict, isTrue);
    });

    test('a sync requested while busy runs afterwards', () async {
      qbs(paths.defaultQbsPath, 'Ledger A');
      final c = await start();
      c.config.cloudAutoSync = true;
      drive.duringUpload = () async {
        addIncome(c);
        // Let the debounce timer fire while this sync is still running.
        await Future<void>.delayed(const Duration(milliseconds: 1500));
      };
      await c.syncCloudNow();
      c.config.cloudLastSyncAt = null;
      await Future<void>.delayed(const Duration(milliseconds: 1600));
      expect(drive.uploadCalls, 2);
    });

    test('disconnect during a sync leaves no markers', () async {
      qbs(paths.defaultQbsPath, 'Ledger A');
      final c = await start();
      drive.duringUpload = () => c.disconnectCloud();
      await c.syncCloudNow();
      expect(c.config.cloudLastRemoteTime, isNull);
      expect(c.config.cloudLastLocalHash, isNull);
      expect(c.config.cloudLastSyncAt, isNull);
      expect(c.cloudBusy, isFalse);
    });

    test('provider change during a sync leaves no markers', () async {
      qbs(paths.defaultQbsPath, 'Ledger A');
      final c = await start();
      drive.duringUpload = () async => c.setCloudProvider(dropboxProvider);
      await c.syncCloudNow();
      expect(c.config.cloudLastRemoteTime, isNull);
      expect(c.config.cloudLastLocalHash, isNull);
    });
  });

  group('atomic writes', () {
    test('write and copy replace the file rather than truncating it', () {
      final fs = paths.fs;
      final target = '${tmp.path}/target.bin';
      final source = '${tmp.path}/source.bin';
      fs.writeString(target, 'old');
      fs.writeString(source, 'copied');
      // A handle on the old file still sees it whole if it was never
      // truncated or rewritten in place.
      var reader = File(target).openSync();
      fs.writeString(target, 'new contents');
      expect(reader.readSync(100), 'old'.codeUnits);
      reader.closeSync();
      reader = File(target).openSync();
      fs.copy(source, target);
      expect(reader.readSync(100), 'new contents'.codeUnits);
      reader.closeSync();
      expect(fs.readString(target), 'copied');
      expect(tmp.listSync().whereType<File>().length, 2);
    });

    test('a failed write or copy leaves the target intact', () {
      final fs = paths.fs;
      final target = '${tmp.path}/target.bin';
      fs.writeString(target, 'old');
      expect(
        () => fs.copy('${tmp.path}/missing', target),
        throwsA(isA<FsException>()),
      );
      expect(fs.readString(target), 'old');
    });
  });

  group('restore', () {
    test('a corrupt backup leaves the ledger intact and open', () async {
      qbs(paths.defaultQbsPath, 'Ledger A');
      final c = await start();
      final before = paths.fs.readBytes(paths.defaultQbsPath);
      paths.fs.writeString('${paths.backupsDir}/bad.qbs', 'not a database');
      final bad = c.backups().firstWhere((f) => f.path.endsWith('bad.qbs'));
      expect(() => c.restoreBackup(bad), throwsA(anything));
      expect(paths.fs.readBytes(paths.defaultQbsPath), before);
      expect(c.database, isNotNull);
    });
  });

  group('network', () {
    test('a Google request that never answers times out', () async {
      final client = GoogleDriveClient(
        tokenProvider: ({bool forceRefresh = false}) async => 't',
        httpClient: _Hanging(),
        timeout: const Duration(milliseconds: 50),
      );
      await expectLater(client.find(), throwsA(isA<CloudSyncException>()));
    }, timeout: const Timeout(Duration(seconds: 5)));

    test('a stalled response body times out', () async {
      final client = GoogleDriveClient(
        tokenProvider: ({bool forceRefresh = false}) async => 't',
        httpClient: _Stalled(),
        timeout: const Duration(milliseconds: 50),
      );
      await expectLater(client.find(), throwsA(isA<CloudSyncException>()));
      final nextcloud = NextcloudClient(
        serverUrl: 'https://example.test',
        username: 'u',
        password: 'p',
        httpClient: _Stalled(),
        timeout: const Duration(milliseconds: 50),
      );
      await expectLater(nextcloud.verify(), throwsA(isA<CloudSyncException>()));
    }, timeout: const Timeout(Duration(seconds: 5)));

    test('http:// Nextcloud servers are rejected', () async {
      expect(
        () => NextcloudClient(
          serverUrl: 'HTTP://cloud.example.test',
          username: 'u',
          password: 'p',
        ),
        throwsA(
          isA<CloudSyncException>().having(
            (e) => e.message,
            'message',
            contains('Use https://'),
          ),
        ),
      );
      expect(
        NextcloudClient.normalizeServer('cloud.example.test/'),
        'https://cloud.example.test',
      );
    });
  });
}

class _Hanging extends http.BaseClient {
  @override
  Future<http.StreamedResponse> send(http.BaseRequest request) =>
      Completer<http.StreamedResponse>().future;
}

class _Stalled extends http.BaseClient {
  @override
  Future<http.StreamedResponse> send(http.BaseRequest request) async =>
      http.StreamedResponse(StreamController<List<int>>().stream, 207);
}
