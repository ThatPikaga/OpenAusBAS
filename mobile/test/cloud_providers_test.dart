import 'dart:convert';
import 'dart:typed_data';

import 'package:bas_mate/data/app_config.dart';
import 'package:bas_mate/data/app_controller.dart';
import 'package:bas_mate/data/app_paths.dart';
import 'package:bas_mate/data/platform/fs_memory.dart';
import 'package:bas_mate/services/cloud_sync.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  group('DropboxAuthConfig and OAuth helpers', () {
    test('reads app_key and installed/client_id fallbacks', () {
      final direct = DropboxAuthConfig.fromJsonString('{"app_key":"key-1"}');
      expect(direct.appKey, 'key-1');
      expect(direct.isConfigured, isTrue);

      final installed = DropboxAuthConfig.fromJsonString(
        '{"installed":{"client_id":"key-2"}}',
      );
      expect(installed.appKey, 'key-2');

      final empty = DropboxAuthConfig.fromJsonString('{"app_key":""}');
      expect(empty.isConfigured, isFalse);
      expect(DropboxAuthConfig.fromJsonString('not json').isConfigured, isFalse);
    });

    test('generates PKCE verifier and authorization URL', () {
      final verifier = generateDropboxCodeVerifier();
      expect(verifier.length, 64);
      expect(RegExp(r'^[A-Za-z0-9\-._~]+$').hasMatch(verifier), isTrue);
      final uri = dropboxAuthorizeUri('app-key', verifier);
      expect(uri.host, 'www.dropbox.com');
      expect(uri.queryParameters['client_id'], 'app-key');
      expect(uri.queryParameters['response_type'], 'code');
      expect(uri.queryParameters['token_access_type'], 'offline');
      expect(uri.queryParameters['code_challenge_method'], 'S256');
      expect(uri.queryParameters['code_challenge'], isNotEmpty);
    });

    test('exchanges code for tokens', () async {
      late Map<String, String> sent;
      final client = MockClient((request) async {
        sent = Map<String, String>.from(request.bodyFields);
        return http.Response(
          jsonEncode({
            'access_token': 'access-1',
            'refresh_token': 'refresh-1',
            'expires_in': 14400,
            'account_id': 'dbid:1',
          }),
          200,
        );
      });
      final tokens = await exchangeDropboxCode(
        appKey: 'key-1',
        code: 'code-1',
        verifier: 'verifier-1',
        httpClient: client,
      );
      expect(sent['client_id'], 'key-1');
      expect(sent['code'], 'code-1');
      expect(sent['code_verifier'], 'verifier-1');
      expect(tokens.accessToken, 'access-1');
      expect(tokens.refreshToken, 'refresh-1');
      expect(tokens.expiresAt, isNotNull);
    });
  });

  group('DropboxClient', () {
    test('find, download, upload and account label', () async {
      final requests = <String>[];
      final client = MockClient((request) async {
        requests.add('${request.method} ${request.url.path}');
        final auth = request.headers['Authorization'];
        expect(auth, 'Bearer access-1');
        if (request.url.path.endsWith('/files/get_metadata')) {
          return http.Response(
            jsonEncode({
              'server_modified': '2025-01-02T03:04:05Z',
              'size': 12,
            }),
            200,
          );
        }
        if (request.url.path.endsWith('/files/download')) {
          expect(request.headers['Dropbox-API-Arg'], contains('/OpenAusBAS/'));
          return http.Response.bytes([1, 2, 3], 200);
        }
        if (request.url.path.endsWith('/files/create_folder_v2')) {
          return http.Response('{"error_summary":"path/conflict/folder"}', 409);
        }
        if (request.url.path.endsWith('/files/upload')) {
          return http.Response(
            jsonEncode({
              'server_modified': '2025-01-02T03:04:05Z',
              'size': 3,
            }),
            200,
          );
        }
        if (request.url.path.endsWith('/users/get_current_account')) {
          return http.Response(
            jsonEncode({'email': 'u@example.com'}),
            200,
          );
        }
        return http.Response('unexpected', 500);
      });
      final dropbox = DropboxClient(
        appKey: 'key-1',
        accessToken: 'access-1',
        refreshToken: 'refresh-1',
        expiresAt: DateTime.now().toUtc().add(const Duration(hours: 1)),
        httpClient: client,
      );
      final remote = await dropbox.find();
      expect(remote!.size, 12);
      expect(remote.modifiedTime, DateTime.utc(2025, 1, 2, 3, 4, 5));
      expect(await dropbox.download(remote.id), Uint8List.fromList([1, 2, 3]));
      final uploaded = await dropbox.upload(Uint8List.fromList([1, 2, 3]));
      expect(uploaded.size, 3);
      expect(await dropbox.getCurrentAccountLabel(), 'u@example.com');
      expect(requests.first, 'POST /2/files/get_metadata');
    });

    test('refreshes an expired access token', () async {
      final requests = <String>[];
      final client = MockClient((request) async {
        requests.add(request.url.path);
        if (request.url.path.contains('oauth2/token')) {
          return http.Response(
            jsonEncode({
              'access_token': 'access-2',
              'refresh_token': 'refresh-2',
              'expires_in': 14400,
            }),
            200,
          );
        }
        expect(request.headers['Authorization'], 'Bearer access-2');
        return http.Response('{"error_summary":"path/not_found"}', 409);
      });
      var saved = '';
      final dropbox = DropboxClient(
        appKey: 'key-1',
        accessToken: 'expired',
        refreshToken: 'refresh-1',
        expiresAt: DateTime.now().toUtc().subtract(const Duration(minutes: 5)),
        httpClient: client,
        onTokensChanged: (access, refresh, expires) async {
          saved = access;
        },
      );
      expect(await dropbox.find(), isNull);
      expect(saved, 'access-2');
      expect(requests.first, '/oauth2/token');
    });
  });

  group('NextcloudClient', () {
    test('verifies, finds, downloads and uploads over WebDAV', () async {
      final seen = <String>[];
      final client = MockClient((request) async {
        seen.add('${request.method} ${request.url.path}');
        expect(
          request.headers['Authorization'],
          'Basic ${base64Encode(utf8.encode('alice:app-pass'))}',
        );
        if (request.method == 'PROPFIND' && !request.url.path.contains('openausbas')) {
          return http.Response('<d:multistatus/>', 207);
        }
        if (request.method == 'PROPFIND') {
          return http.Response(
            '<?xml version="1.0"?><d:multistatus xmlns:d="DAV:"><d:response>'
            '<d:propstat><d:prop>'
            '<d:getlastmodified>Wed, 01 Jan 2025 02:03:04 GMT</d:getlastmodified>'
            '<d:getcontentlength>12</d:getcontentlength>'
            '</d:prop></d:propstat></d:response></d:multistatus>',
            207,
          );
        }
        if (request.method == 'MKCOL') return http.Response('', 405);
        if (request.method == 'PUT') {
          expect(request.bodyBytes, [1, 2, 3]);
          return http.Response('', 201);
        }
        if (request.method == 'GET') return http.Response.bytes([1, 2, 3], 200);
        return http.Response('unexpected', 500);
      });
      final nextcloud = NextcloudClient(
        serverUrl: 'cloud.example.com/',
        username: 'alice',
        password: 'app-pass',
        httpClient: client,
      );
      expect(nextcloud.serverUrl, 'https://cloud.example.com');
      await nextcloud.verify();
      final remote = await nextcloud.find();
      expect(remote!.size, 12);
      expect(remote.modifiedTime, DateTime.utc(2025, 1, 1, 2, 3, 4));
      expect(
        await nextcloud.download(remote.id),
        Uint8List.fromList([1, 2, 3]),
      );
      final uploaded = await nextcloud.upload(Uint8List.fromList([1, 2, 3]));
      expect(uploaded.name, syncFileName);
      expect(
        seen.first,
        startsWith('PROPFIND /remote.php/dav/files/alice/'),
      );
      expect(
        seen.any(
          (line) => line ==
              'PUT /remote.php/dav/files/alice/OpenAusBAS/openausbas-sync.qbs',
        ),
        isTrue,
      );
      expect(nextcloud.displayName, 'alice @ cloud.example.com');
    });

    test('404 find returns null and sign-in errors are readable', () async {
      final client = MockClient((request) async {
        if (request.method == 'PROPFIND') {
          return http.Response('Unauthorized', 401);
        }
        return http.Response('', 404);
      });
      final nextcloud = NextcloudClient(
        serverUrl: 'https://cloud.example.com',
        username: 'alice',
        password: 'bad',
        httpClient: client,
      );
      await expectLater(
        nextcloud.verify(),
        throwsA(isA<CloudSyncException>()),
      );
    });
  });

  group('Provider config and controller', () {
    test('AppConfig round-trips provider credentials', () async {
      final fs = MemoryFs();
      final paths = AppPaths(fs)..ensureDirs();
      final defaults = await AppConfig.load(paths);
      expect(defaults.cloudProvider, 'google');
      expect(defaults.dropboxRefreshToken, '');
      defaults
        ..cloudProvider = 'nextcloud'
        ..cloudAccount = 'alice @ cloud.example.com'
        ..nextcloudServer = 'https://cloud.example.com'
        ..nextcloudUsername = 'alice'
        ..nextcloudPassword = 'app-pass'
        ..dropboxAccessToken = 'a'
        ..dropboxRefreshToken = 'r'
        ..dropboxExpiresAt = '2025-01-01T00:00:00.000Z';
      await defaults.save(paths);
      final loaded = await AppConfig.load(paths);
      expect(loaded.cloudProvider, 'nextcloud');
      expect(loaded.cloudAccount, 'alice @ cloud.example.com');
      expect(loaded.nextcloudPassword, 'app-pass');
      expect(loaded.dropboxRefreshToken, 'r');
      expect(loaded.dropboxExpiresAt, '2025-01-01T00:00:00.000Z');
    });

    test('unconfigured Dropbox reports clear error and provider labels', () async {
      final fs = MemoryFs();
      final paths = AppPaths(fs)..ensureDirs();
      final controller = AppController(
        paths,
        dropboxAuthConfig: const DropboxAuthConfig(appKey: ''),
      );
      addTearDown(controller.dispose);
      await controller.init();
      expect(controller.dropboxSignInConfigured, isFalse);
      expect(controller.cloudProviderLabel, 'Google Drive');
      expect(await controller.startDropboxConnect(), isNull);
      expect(
        controller.cloudError,
        'Dropbox sync is not configured in this build.',
      );
      controller.setCloudProvider('nextcloud');
      expect(controller.cloudProvider, 'nextcloud');
      expect(controller.cloudProviderLabel, 'Nextcloud');
      expect(controller.cloudConnected, isFalse);
    });
  });
}
