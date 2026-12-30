import 'dart:convert';
import 'dart:typed_data';

import 'package:bas_mate/services/cloud_sync.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  const base = Duration(milliseconds: 50);
  const delay = Duration(milliseconds: 200);
  final bytes = Uint8List(100 * 1024);

  test('Google upload allows body send time beyond the request timeout', () async {
    final client = MockClient((request) async {
      if (request.bodyBytes.length >= bytes.length) {
        await Future<void>.delayed(delay);
      }
      return http.Response(
        jsonEncode({
          'id': 'file-1',
          'name': syncFileName,
          'modifiedTime': '2025-01-02T03:04:05Z',
          'size': '${bytes.length}',
        }),
        200,
      );
    });
    final google = GoogleDriveClient(
      tokenProvider: ({bool forceRefresh = false}) async => 'token',
      httpClient: client,
      timeout: base,
    );
    final uploaded = await google.upload(bytes);
    expect(uploaded.id, 'file-1');
    expect(uploaded.size, bytes.length);
  });

  test('Dropbox upload allows body send time beyond the request timeout', () async {
    final client = MockClient((request) async {
      if (request.url.path.endsWith('/files/create_folder_v2')) {
        return http.Response('{"error_summary":"path/conflict/folder"}', 409);
      }
      if (request.url.path.endsWith('/files/upload')) {
        expect(request.bodyBytes.length, bytes.length);
        await Future<void>.delayed(delay);
        return http.Response(
          jsonEncode({
            'server_modified': '2025-01-02T03:04:05Z',
            'size': bytes.length,
          }),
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
      timeout: base,
    );
    final uploaded = await dropbox.upload(bytes);
    expect(uploaded.size, bytes.length);
  });

  test('Nextcloud upload allows body send time beyond the request timeout', () async {
    final client = MockClient((request) async {
      if (request.method == 'MKCOL') return http.Response('', 405);
      if (request.method == 'PUT') {
        expect(request.bodyBytes.length, bytes.length);
        await Future<void>.delayed(delay);
        return http.Response('', 201);
      }
      if (request.method == 'PROPFIND') {
        return http.Response(
          '<?xml version="1.0"?><d:multistatus xmlns:d="DAV:"><d:response>'
          '<d:propstat><d:prop>'
          '<d:getlastmodified>Wed, 01 Jan 2025 02:03:04 GMT</d:getlastmodified>'
          '<d:getcontentlength>${bytes.length}</d:getcontentlength>'
          '</d:prop></d:propstat></d:response></d:multistatus>',
          207,
        );
      }
      return http.Response('unexpected', 500);
    });
    final nextcloud = NextcloudClient(
      serverUrl: 'https://cloud.example.test',
      username: 'alice',
      password: 'app-pass',
      httpClient: client,
      timeout: base,
    );
    final uploaded = await nextcloud.upload(bytes);
    expect(uploaded.size, bytes.length);
  });
}
