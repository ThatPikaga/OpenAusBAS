import 'dart:async';
import 'dart:convert';
import 'dart:math' as math;
import 'dart:typed_data';

import 'package:crypto/crypto.dart';
import 'package:flutter/services.dart' show AssetBundle, rootBundle;
import 'package:http/http.dart' as http;

import '../data/platform/fs.dart';
import 'cloud_errors.dart';
import '../data/qbs_database.dart';

export 'cloud_errors.dart' show CloudSyncException;
export 'google_drive_auth.dart' show CloudAuthSession, GoogleDriveAuth;

const String syncFileName = 'openausbas-sync.qbs';
const String defaultGoogleClientId = String.fromEnvironment(
  'GOOGLE_OAUTH_CLIENT_ID',
);
const String googleAuthAssetPath = 'assets/google_auth.json';
const bool fdroidBuild = bool.fromEnvironment('FDROID_BUILD');
const String googleDriveProvider = 'google';
const String dropboxProvider = 'dropbox';
const String nextcloudProvider = 'nextcloud';
const Map<String, String> cloudProviderLabels = {
  googleDriveProvider: 'Google Drive',
  dropboxProvider: 'Dropbox',
  nextcloudProvider: 'Nextcloud',
};
const List<String> cloudProviderOrder = [
  googleDriveProvider,
  dropboxProvider,
  nextcloudProvider,
];
List<String> get availableCloudProviders => fdroidBuild
    ? const [dropboxProvider, nextcloudProvider]
    : cloudProviderOrder;
String cloudProviderDisplayName(String provider) =>
    cloudProviderLabels[provider] ?? 'Google Drive';
const String defaultDropboxAppKey = String.fromEnvironment('DROPBOX_APP_KEY');
const String dropboxAuthAssetPath = 'assets/dropbox_auth.json';
const String dropboxRemoteFolder = '/OpenAusBAS';
const String dropboxRemotePath = '/OpenAusBAS/$syncFileName';
const String nextcloudRemoteFolder = 'OpenAusBAS';
const String nextcloudRemotePath = 'OpenAusBAS/$syncFileName';

/// App-owned Dropbox app key (PKCE: no secret is needed).
class DropboxAuthConfig {
  final String appKey;

  const DropboxAuthConfig({required this.appKey});

  bool get isConfigured => appKey.trim().isNotEmpty;

  factory DropboxAuthConfig.fromJsonString(String json) {
    try {
      final decoded = jsonDecode(json);
      if (decoded is Map) {
        final installed = decoded['installed'];
        final source = installed is Map ? installed : decoded;
        final key = (source['app_key'] ?? source['client_id'] ?? '')
            .toString()
            .trim();
        return DropboxAuthConfig(appKey: key);
      }
    } catch (_) {
      // Malformed JSON is treated as unconfigured.
    }
    return const DropboxAuthConfig(appKey: '');
  }

  static Future<DropboxAuthConfig> load({AssetBundle? bundle}) async {
    final fromEnvironment = defaultDropboxAppKey.trim();
    if (fromEnvironment.isNotEmpty) {
      return DropboxAuthConfig(appKey: fromEnvironment);
    }
    try {
      final text = await (bundle ?? rootBundle).loadString(dropboxAuthAssetPath);
      return DropboxAuthConfig.fromJsonString(text);
    } catch (_) {
      return const DropboxAuthConfig(appKey: '');
    }
  }
}

/// App-owned Google OAuth client configuration.
///
/// Resolution order: compile-time `GOOGLE_OAUTH_CLIENT_ID`, the bundled
/// `assets/google_auth.json` (`web_client_id`, then `client_id`), and finally
/// a legacy [AppConfig.googleClientId] value for existing installs.
class GoogleAuthConfig {
  final String clientId;

  const GoogleAuthConfig({required this.clientId});

  bool get isConfigured => clientId.trim().isNotEmpty;

  factory GoogleAuthConfig.fromJsonString(
    String json, {
    String legacyClientId = '',
  }) {
    return _resolve(
      assetClientId: _clientIdFromJsonString(json),
      legacyClientId: legacyClientId,
    );
  }

  static Future<GoogleAuthConfig> load({
    AssetBundle? bundle,
    String legacyClientId = '',
  }) async {
    String assetClientId = '';
    try {
      final text = await (bundle ?? rootBundle).loadString(googleAuthAssetPath);
      assetClientId = _clientIdFromJsonString(text);
    } catch (_) {
      // Missing or unreadable asset simply means no baked-in config.
    }
    return _resolve(
      assetClientId: assetClientId,
      legacyClientId: legacyClientId,
    );
  }

  static String _clientIdFromJsonString(String json) {
    try {
      final decoded = jsonDecode(json);
      if (decoded is Map) {
        final web = (decoded['web_client_id'] ?? '').toString().trim();
        if (web.isNotEmpty) return web;
        return (decoded['client_id'] ?? '').toString().trim();
      }
    } catch (_) {
      // Malformed JSON is treated as unconfigured.
    }
    return '';
  }

  static GoogleAuthConfig _resolve({
    required String assetClientId,
    required String legacyClientId,
  }) {
    final fromEnvironment = defaultGoogleClientId.trim();
    if (fromEnvironment.isNotEmpty) {
      return GoogleAuthConfig(clientId: fromEnvironment);
    }
    final fromAsset = assetClientId.trim();
    if (fromAsset.isNotEmpty) {
      return GoogleAuthConfig(clientId: fromAsset);
    }
    return GoogleAuthConfig(clientId: legacyClientId.trim());
  }
}

/// Metadata for the hidden ledger file in Google Drive's appDataFolder.
class RemoteFile {
  final String id;
  final String name;
  final DateTime? modifiedTime;
  final String? md5Checksum;
  final int? size;

  const RemoteFile({
    required this.id,
    this.name = syncFileName,
    this.modifiedTime,
    this.md5Checksum,
    this.size,
  });
}

/// The Drive operations the sync engine needs. Kept small so tests can inject
/// an in-memory fake.
abstract class CloudDrive {
  Future<RemoteFile?> find();
  Future<Uint8List> download(String fileId);
  Future<RemoteFile> upload(Uint8List bytes, {RemoteFile? existing});
}

String _base64UrlNoPad(List<int> bytes) =>
    base64Url.encode(bytes).replaceAll('=', '');

String generateDropboxCodeVerifier() {
  const chars =
      'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~';
  final random = math.Random.secure();
  return List.generate(
    64,
    (_) => chars[random.nextInt(chars.length)],
  ).join();
}

Uri dropboxAuthorizeUri(String appKey, String verifier) {
  final challenge = _base64UrlNoPad(
    sha256.convert(utf8.encode(verifier)).bytes,
  );
  return Uri.https('www.dropbox.com', '/oauth2/authorize', {
    'client_id': appKey,
    'response_type': 'code',
    'token_access_type': 'offline',
    'code_challenge': challenge,
    'code_challenge_method': 'S256',
  });
}

String _dropboxErrorText(http.Response response) {
  try {
    final decoded = jsonDecode(utf8.decode(response.bodyBytes));
    if (decoded is Map) {
      final detail =
          decoded['error_description'] ??
          decoded['error_summary'] ??
          decoded['error'];
      if (detail is String && detail.isNotEmpty) return detail;
      if (detail != null) return detail.toString();
    }
  } catch (_) {
    // Fall through to status text.
  }
  final body = utf8.decode(response.bodyBytes, allowMalformed: true).trim();
  if (body.isNotEmpty) {
    return body.length > 300 ? body.substring(0, 300) : body;
  }
  return 'HTTP ${response.statusCode}';
}

class DropboxTokens {
  final String accessToken;
  final String refreshToken;
  final DateTime? expiresAt;
  final String accountId;
  final String? email;
  final String? displayName;

  const DropboxTokens({
    required this.accessToken,
    required this.refreshToken,
    this.expiresAt,
    this.accountId = '',
    this.email,
    this.displayName,
  });
}

Future<DropboxTokens> exchangeDropboxCode({
  required String appKey,
  required String code,
  required String verifier,
  http.Client? httpClient,
}) async {
  final client = httpClient ?? http.Client();
  final ownsClient = httpClient == null;
  try {
    final response = await client
        .post(
          Uri.parse('https://api.dropboxapi.com/oauth2/token'),
          headers: const {
            'Content-Type': 'application/x-www-form-urlencoded',
          },
          body: {
            'client_id': appKey,
            'code': code.trim(),
            'code_verifier': verifier,
            'grant_type': 'authorization_code',
          },
        )
        .timeout(const Duration(seconds: 30));
    if (response.statusCode != 200) {
      throw CloudSyncException(
        'Dropbox sign-in failed: ${_dropboxErrorText(response)}',
      );
    }
    final decoded = jsonDecode(utf8.decode(response.bodyBytes));
    if (decoded is! Map || decoded['access_token'] == null) {
      throw const CloudSyncException(
        'Dropbox sign-in did not return an access token.',
      );
    }
    final expiresIn = int.tryParse('${decoded['expires_in'] ?? ''}');
    return DropboxTokens(
      accessToken: decoded['access_token'].toString(),
      refreshToken: (decoded['refresh_token'] ?? '').toString(),
      expiresAt: expiresIn == null
          ? null
          : DateTime.now().toUtc().add(Duration(seconds: expiresIn)),
      accountId: (decoded['account_id'] ?? '').toString(),
    );
  } on TimeoutException {
    throw const CloudSyncException('Dropbox sign-in timed out.');
  } catch (error) {
    if (error is CloudSyncException) rethrow;
    throw CloudSyncException('Dropbox sign-in failed: $error');
  } finally {
    if (ownsClient) client.close();
  }
}

typedef DropboxTokenCallback =
    Future<void> Function(
      String accessToken,
      String refreshToken,
      DateTime? expiresAt,
    );

const Duration _requestTimeout = Duration(seconds: 60);
const int _uploadBytesPerSecond = 20 * 1024;

/// Send timeout for a request body: the base timeout plus time to upload the
/// body at a slow 20 KB/s uplink, so a large ledger on a slow link still works.
Duration _sendTimeout(Duration base, int? bodyBytes) {
  if (bodyBytes == null || bodyBytes <= 0) return base;
  return base +
      Duration(
        milliseconds: (bodyBytes * 1000 / _uploadBytesPerSecond).ceil(),
      );
}

/// Reads the body, giving up if the server goes quiet for [idle]. An idle
/// limit rather than a total one, so a large ledger on a slow link still works.
Future<http.Response> _readResponse(
  http.StreamedResponse streamed,
  Duration idle,
) async {
  final bytes = await http.ByteStream(streamed.stream.timeout(idle)).toBytes();
  return http.Response.bytes(
    bytes,
    streamed.statusCode,
    headers: streamed.headers,
    request: streamed.request,
  );
}

/// Dropbox API v2 client with PKCE/refresh-token support.
class DropboxClient implements CloudDrive {
  static final Uri _tokenUri = Uri.parse(
    'https://api.dropboxapi.com/oauth2/token',
  );
  static final Uri _apiBase = Uri.parse('https://api.dropboxapi.com/2');
  static final Uri _contentBase = Uri.parse(
    'https://content.dropboxapi.com/2',
  );

  final String appKey;
  final http.Client _http;
  final DropboxTokenCallback? onTokensChanged;
  final Duration timeout;
  String _accessToken;
  String _refreshToken;
  DateTime? _expiresAt;

  DropboxClient({
    required this.appKey,
    required this._accessToken,
    required this._refreshToken,
    this._expiresAt,
    http.Client? httpClient,
    this.onTokensChanged,
    this.timeout = _requestTimeout,
  }) : _http = httpClient ?? http.Client();

  Future<void> _ensureToken({bool force = false}) async {
    final expires = _expiresAt;
    if (!force &&
        _accessToken.isNotEmpty &&
        (expires == null ||
            expires.isAfter(
              DateTime.now().toUtc().add(const Duration(seconds: 60)),
            ))) {
      return;
    }
    if (_refreshToken.isEmpty || appKey.isEmpty) {
      throw const CloudSyncException(
        'Dropbox session expired. Please reconnect.',
      );
    }
    final response = await _http
        .post(
          _tokenUri,
          headers: const {
            'Content-Type': 'application/x-www-form-urlencoded',
          },
          body: {
            'client_id': appKey,
            'refresh_token': _refreshToken,
            'grant_type': 'refresh_token',
          },
        )
        .timeout(const Duration(seconds: 30));
    if (response.statusCode != 200) {
      throw const CloudSyncException(
        'Dropbox session expired. Please reconnect.',
      );
    }
    final decoded = jsonDecode(utf8.decode(response.bodyBytes));
    if (decoded is! Map || decoded['access_token'] == null) {
      throw const CloudSyncException(
        'Dropbox session expired. Please reconnect.',
      );
    }
    _accessToken = decoded['access_token'].toString();
    if ((decoded['refresh_token'] ?? '').toString().isNotEmpty) {
      _refreshToken = decoded['refresh_token'].toString();
    }
    final expiresIn = int.tryParse('${decoded['expires_in'] ?? ''}');
    _expiresAt = expiresIn == null
        ? null
        : DateTime.now().toUtc().add(Duration(seconds: expiresIn));
    await onTokensChanged?.call(_accessToken, _refreshToken, _expiresAt);
  }

  Future<http.Response> _send(
    String method,
    Uri uri, {
    Map<String, String>? headers,
    List<int>? body,
    bool content = false,
    bool retry = true,
  }) async {
    await _ensureToken();
    final merged = <String, String>{
      'Authorization': 'Bearer $_accessToken',
      ...?headers,
    };
    if (!content && !merged.containsKey('Content-Type')) {
      merged['Content-Type'] = 'application/json';
    }
    http.Response response;
    try {
      final request = http.Request(method, uri)..headers.addAll(merged);
      if (body != null) request.bodyBytes = body;
      final streamed = await _http.send(request).timeout(
        _sendTimeout(timeout, body?.length),
      );
      response = await _readResponse(streamed, timeout);
    } on TimeoutException {
      throw const CloudSyncException('Dropbox request timed out.');
    } catch (error) {
      throw CloudSyncException('Dropbox request failed: $error');
    }
    if (response.statusCode == 401 && retry) {
      await _ensureToken(force: true);
      return _send(
        method,
        uri,
        headers: headers,
        body: body,
        content: content,
        retry: false,
      );
    }
    return response;
  }

  Uri _api(String path) => _apiBase.replace(path: '${_apiBase.path}$path');
  Uri _content(String path) =>
      _contentBase.replace(path: '${_contentBase.path}$path');

  @override
  Future<RemoteFile?> find() async {
    final response = await _send(
      'POST',
      _api('/files/get_metadata'),
      body: utf8.encode(jsonEncode({'path': dropboxRemotePath})),
    );
    if (response.statusCode == 409 &&
        utf8
            .decode(response.bodyBytes, allowMalformed: true)
            .contains('path/not_found')) {
      return null;
    }
    if (response.statusCode != 200) {
      throw CloudSyncException(
        'Dropbox request failed: ${_dropboxErrorText(response)}',
      );
    }
    final decoded = jsonDecode(utf8.decode(response.bodyBytes));
    if (decoded is! Map) {
      throw const CloudSyncException('Unexpected response from Dropbox.');
    }
    final rawTime = decoded['server_modified'] ?? decoded['client_modified'];
    final rawSize = decoded['size'];
    return RemoteFile(
      id: dropboxRemotePath,
      name: syncFileName,
      modifiedTime: rawTime is String
          ? DateTime.tryParse(rawTime)?.toUtc()
          : null,
      md5Checksum: decoded['content_hash']?.toString(),
      size: rawSize is num
          ? rawSize.toInt()
          : int.tryParse(rawSize?.toString() ?? ''),
    );
  }

  @override
  Future<Uint8List> download(String fileId) async {
    final path = fileId.startsWith('/') ? fileId : dropboxRemotePath;
    final arg = jsonEncode({'path': path});
    final response = await _send(
      'POST',
      _content('/files/download'),
      headers: {'Dropbox-API-Arg': arg},
      content: true,
    );
    if (response.statusCode != 200) {
      throw CloudSyncException(
        'Dropbox download failed: ${_dropboxErrorText(response)}',
      );
    }
    return response.bodyBytes;
  }

  @override
  Future<RemoteFile> upload(Uint8List bytes, {RemoteFile? existing}) async {
    final folderResponse = await _send(
      'POST',
      _api('/files/create_folder_v2'),
      body: utf8.encode(
        jsonEncode({'path': dropboxRemoteFolder, 'autorename': false}),
      ),
    );
    if (folderResponse.statusCode != 200 &&
        folderResponse.statusCode != 409) {
      throw CloudSyncException(
        'Dropbox folder creation failed: ${_dropboxErrorText(folderResponse)}',
      );
    }
    final arg = jsonEncode({
      'path': dropboxRemotePath,
      'mode': 'overwrite',
      'autorename': false,
      'mute': true,
    });
    final response = await _send(
      'POST',
      _content('/files/upload'),
      headers: {
        'Dropbox-API-Arg': arg,
        'Content-Type': 'application/octet-stream',
      },
      body: bytes,
      content: true,
    );
    if (response.statusCode != 200) {
      throw CloudSyncException(
        'Dropbox upload failed: ${_dropboxErrorText(response)}',
      );
    }
    final decoded = jsonDecode(utf8.decode(response.bodyBytes));
    final modified = decoded is Map
        ? decoded['server_modified'] ?? decoded['client_modified']
        : null;
    final size = decoded is Map ? decoded['size'] : null;
    return RemoteFile(
      id: dropboxRemotePath,
      name: syncFileName,
      modifiedTime: modified is String
          ? DateTime.tryParse(modified)?.toUtc()
          : DateTime.now().toUtc(),
      size: size is num ? size.toInt() : bytes.length,
    );
  }

  Future<String?> getCurrentAccountLabel() async {
    try {
      final response = await _send(
        'POST',
        _api('/users/get_current_account'),
        body: utf8.encode('null'),
      );
      if (response.statusCode != 200) return null;
      final decoded = jsonDecode(utf8.decode(response.bodyBytes));
      if (decoded is! Map) return null;
      final email = decoded['email']?.toString();
      final name = decoded['name'];
      final display = name is Map ? name['display_name']?.toString() : null;
      return (email != null && email.isNotEmpty)
          ? email
          : (display != null && display.isNotEmpty ? display : null);
    } catch (_) {
      return null;
    }
  }
}

/// Nextcloud WebDAV sync client using an app password.
class NextcloudClient implements CloudDrive {
  final http.Client _http;
  final String serverUrl;
  final String username;
  final String password;
  final Duration timeout;

  NextcloudClient({
    required String serverUrl,
    required this.username,
    required this.password,
    http.Client? httpClient,
    this.timeout = _requestTimeout,
  }) : serverUrl = normalizeServer(serverUrl),
       _http = httpClient ?? http.Client() {
    // Basic auth over plain HTTP would send the password in clear text.
    final scheme = Uri.tryParse(this.serverUrl)?.scheme;
    if (this.serverUrl.isNotEmpty && scheme != 'https') {
      throw const CloudSyncException(
        'Use https://... for the Nextcloud server. '
        'Other addresses would send your password unencrypted.',
      );
    }
  }

  static String normalizeServer(String value) {
    var text = value.trim();
    while (text.endsWith('/')) {
      text = text.substring(0, text.length - 1);
    }
    if (text.isNotEmpty && !text.contains('://')) text = 'https://$text';
    return text;
  }

  String get displayName {
    final host = Uri.tryParse(serverUrl)?.host ?? serverUrl;
    return '$username @ $host';
  }

  Map<String, String> _headers([Map<String, String>? extra]) => {
    'Authorization':
        'Basic ${base64Encode(utf8.encode('$username:$password'))}',
    ...?extra,
  };

  Uri _davUri(String relative) {
    final base = Uri.parse(serverUrl);
    final basePath = base.path.endsWith('/')
        ? base.path.substring(0, base.path.length - 1)
        : base.path;
    final user = Uri.encodeComponent(username);
    final rel = relative
        .split('/')
        .where((part) => part.isNotEmpty)
        .map(Uri.encodeComponent)
        .join('/');
    final path = rel.isEmpty
        ? '$basePath/remote.php/dav/files/$user/'
        : '$basePath/remote.php/dav/files/$user/$rel';
    return Uri.parse('${base.scheme}://${base.authority}$path');
  }

  Future<http.Response> _send(
    String method,
    Uri uri, {
    List<int>? body,
    Map<String, String>? headers,
  }) async {
    try {
      final request = http.Request(method, uri)
        ..headers.addAll(_headers(headers));
      if (body != null) request.bodyBytes = body;
      final streamed = await _http.send(request).timeout(
        _sendTimeout(timeout, body?.length),
      );
      return await _readResponse(streamed, timeout);
    } on TimeoutException {
      throw const CloudSyncException('Nextcloud request timed out.');
    } catch (error) {
      throw CloudSyncException('Nextcloud request failed: $error');
    }
  }

  String _bodyPreview(http.Response response) {
    final text = utf8
        .decode(response.bodyBytes, allowMalformed: true)
        .trim();
    return text.length > 300 ? text.substring(0, 300) : text;
  }

  Future<void> verify() async {
    final response = await _send(
      'PROPFIND',
      _davUri(''),
      body: utf8.encode(
        '<?xml version="1.0"?><d:propfind xmlns:d="DAV:"><d:prop>'
        '<d:resourcetype/></d:prop></d:propfind>',
      ),
      headers: const {
        'Depth': '0',
        'Content-Type': 'application/xml; charset=utf-8',
      },
    );
    if (response.statusCode != 200 && response.statusCode != 207) {
      throw CloudSyncException(
        'Nextcloud sign-in failed (${response.statusCode}): '
        '${_bodyPreview(response)}',
      );
    }
  }

  @override
  Future<RemoteFile?> find() async {
    final response = await _send(
      'PROPFIND',
      _davUri(nextcloudRemotePath),
      body: utf8.encode(
        '<?xml version="1.0"?><d:propfind xmlns:d="DAV:"><d:prop>'
        '<d:getlastmodified/><d:getcontentlength/></d:prop></d:propfind>',
      ),
      headers: const {
        'Depth': '0',
        'Content-Type': 'application/xml; charset=utf-8',
      },
    );
    if (response.statusCode == 404) return null;
    if (response.statusCode != 200 && response.statusCode != 207) {
      throw CloudSyncException(
        'Nextcloud request failed (${response.statusCode}): '
        '${_bodyPreview(response)}',
      );
    }
    final xml = utf8.decode(response.bodyBytes, allowMalformed: true);
    final modified = _xmlTag(xml, 'getlastmodified');
    final size = int.tryParse(_xmlTag(xml, 'getcontentlength'));
    return RemoteFile(
      id: nextcloudRemotePath,
      name: syncFileName,
      modifiedTime: modified.isEmpty ? null : _parseHttpDate(modified),
      size: size,
    );
  }

  @override
  Future<Uint8List> download(String fileId) async {
    final response = await _send('GET', _davUri(nextcloudRemotePath));
    if (response.statusCode != 200) {
      throw CloudSyncException(
        'Nextcloud download failed (${response.statusCode}): '
        '${_bodyPreview(response)}',
      );
    }
    return response.bodyBytes;
  }

  @override
  Future<RemoteFile> upload(Uint8List bytes, {RemoteFile? existing}) async {
    final folder = await _send('MKCOL', _davUri(nextcloudRemoteFolder));
    if (![200, 201, 204, 405, 409].contains(folder.statusCode)) {
      throw CloudSyncException(
        'Nextcloud folder creation failed (${folder.statusCode}): '
        '${_bodyPreview(folder)}',
      );
    }
    final response = await _send(
      'PUT',
      _davUri(nextcloudRemotePath),
      body: bytes,
      headers: const {'Content-Type': 'application/octet-stream'},
    );
    if (![200, 201, 204].contains(response.statusCode)) {
      throw CloudSyncException(
        'Nextcloud upload failed (${response.statusCode}): '
        '${_bodyPreview(response)}',
      );
    }
    return await find() ??
        RemoteFile(
          id: nextcloudRemotePath,
          name: syncFileName,
          modifiedTime: DateTime.now().toUtc(),
          size: bytes.length,
        );
  }
}

String _xmlTag(String xml, String tag) {
  final pattern = RegExp(
    '<(?:[A-Za-z0-9_-]+:)?$tag[^>]*>([^<]+)</(?:[A-Za-z0-9_-]+:)?$tag>',
    caseSensitive: false,
  );
  final match = pattern.firstMatch(xml);
  return match?.group(1)?.trim() ?? '';
}

DateTime? _parseHttpDate(String value) {
  const months = {
    'jan': 1,
    'feb': 2,
    'mar': 3,
    'apr': 4,
    'may': 5,
    'jun': 6,
    'jul': 7,
    'aug': 8,
    'sep': 9,
    'oct': 10,
    'nov': 11,
    'dec': 12,
  };
  final rfc = RegExp(
    r'^[A-Za-z]{3},\s+(\d{1,2})\s+([A-Za-z]{3})\s+(\d{4})\s+'
    r'(\d{2}):(\d{2}):(\d{2})\s+GMT$',
  ).firstMatch(value.trim());
  if (rfc != null) {
    final month = months[rfc.group(2)!.toLowerCase()];
    if (month != null) {
      return DateTime.utc(
        int.parse(rfc.group(3)!),
        month,
        int.parse(rfc.group(1)!),
        int.parse(rfc.group(4)!),
        int.parse(rfc.group(5)!),
        int.parse(rfc.group(6)!),
      );
    }
  }
  return DateTime.tryParse(value.trim())?.toUtc();
}

/// Last-known sync markers stored in config.json.
class SyncState {
  final String? remoteTime;
  final String? localHash;
  final String? lastSyncAt;

  const SyncState({this.remoteTime, this.localHash, this.lastSyncAt});

  SyncState copyWith({
    String? remoteTime,
    String? localHash,
    String? lastSyncAt,
  }) {
    return SyncState(
      remoteTime: remoteTime ?? this.remoteTime,
      localHash: localHash ?? this.localHash,
      lastSyncAt: lastSyncAt ?? this.lastSyncAt,
    );
  }
}

enum SyncAction { noop, upload, download, conflict }

/// Details about a pending conflict shown to the user before choosing a copy.
class SyncConflict {
  final DateTime? localModified;
  final int? localSize;
  final DateTime? remoteModified;
  final int? remoteSize;

  const SyncConflict({
    this.localModified,
    this.localSize,
    this.remoteModified,
    this.remoteSize,
  });
}

class SyncResult {
  final SyncAction action;
  final String message;
  final bool pulled;
  final bool pushed;
  final String? conflictPath;
  final SyncConflict? conflict;
  final SyncState state;

  const SyncResult({
    required this.action,
    required this.message,
    required this.state,
    this.pulled = false,
    this.pushed = false,
    this.conflictPath,
    this.conflict,
  });

  /// True when both sides changed and the user still needs to choose.
  bool get conflictPending => conflict != null;
}

/// Pure, testable sync engine. It never calls Google directly; all cloud and
/// file operations go through [CloudDrive] and [AppFs].
class CloudSyncEngine {
  final AppFs fs;
  final CloudDrive drive;
  final String localPath;
  final String backupsDir;
  final String tempDir;
  final String providerName;

  /// A hook used by AppController to obtain a consistent SQLite snapshot for
  /// uploads (VACUUM INTO). Falls back to the live file bytes in tests.
  final Future<Uint8List> Function()? uploadSnapshot;

  /// Called after a downloaded copy has been validated, just before the local
  /// file is replaced. The controller closes its open database here.
  final Future<void> Function()? beforeReplace;

  final DateTime Function() now;

  CloudSyncEngine({
    required this.fs,
    required this.drive,
    required this.localPath,
    required this.backupsDir,
    required this.tempDir,
    this.uploadSnapshot,
    this.beforeReplace,
    DateTime Function()? now,
    this.providerName = 'Google Drive',
  }) : now = now ?? DateTime.now;

  Future<SyncResult> sync({String? remoteTime, String? localHash}) async {
    final localExists = fs.exists(localPath) && fs.size(localPath) > 0;
    final localBytes = localExists ? fs.readBytes(localPath) : null;
    final currentHash = localBytes == null ? null : _hash(localBytes);
    final remote = await drive.find();

    // Neither side has a ledger yet.
    if (localBytes == null && remote == null) {
      return SyncResult(
        action: SyncAction.noop,
        message: 'Nothing to sync yet',
        state: SyncState(
          remoteTime: _normalizeTime(remoteTime),
          localHash: localHash,
          lastSyncAt: now().toIso8601String(),
        ),
      );
    }

    // Local only: create the hidden Drive file.
    if (remote == null) {
      return _upload(
        localBytes: localBytes!,
        localHash: currentHash!,
        existing: null,
        action: SyncAction.upload,
        message: 'Uploaded local ledger to $providerName',
      );
    }

    // Remote only: restore it onto this device.
    if (localBytes == null) {
      final downloaded = await _downloadAndReplace(remote, null);
      if (downloaded == null) {
        return _changedDuringSync(remote, remoteTime, localHash);
      }
      return SyncResult(
        action: SyncAction.download,
        message: 'Downloaded ledger from $providerName',
        pulled: true,
        state: SyncState(
          remoteTime: _normalizeTime(remote.modifiedTime?.toIso8601String()),
          localHash: _hash(downloaded),
          lastSyncAt: now().toIso8601String(),
        ),
      );
    }

    final currentLocalHash = currentHash!;
    final remoteChanged = !_sameRemoteTime(remoteTime, remote.modifiedTime);
    final localChanged = localHash != currentLocalHash;

    // Both unchanged.
    if (!remoteChanged && !localChanged) {
      return SyncResult(
        action: SyncAction.noop,
        message: 'Already up to date',
        state: SyncState(
          remoteTime: _normalizeTime(remote.modifiedTime?.toIso8601String()),
          localHash: currentLocalHash,
          lastSyncAt: now().toIso8601String(),
        ),
      );
    }

    // Only the cloud copy changed.
    if (remoteChanged && !localChanged) {
      final downloaded = await _downloadAndReplace(remote, currentLocalHash);
      if (downloaded == null) {
        return _changedDuringSync(remote, remoteTime, localHash);
      }
      return SyncResult(
        action: SyncAction.download,
        message: 'Downloaded changes from $providerName',
        pulled: true,
        state: SyncState(
          remoteTime: _normalizeTime(remote.modifiedTime?.toIso8601String()),
          localHash: _hash(downloaded),
          lastSyncAt: now().toIso8601String(),
        ),
      );
    }

    // Only the local copy changed.
    if (!remoteChanged && localChanged) {
      return _upload(
        localBytes: localBytes,
        localHash: currentLocalHash,
        existing: remote,
        action: SyncAction.upload,
        message: 'Uploaded local changes to $providerName',
      );
    }

    // Both changed, or this is the first connection with data on both sides.
    // Do not pick a side or touch files/config yet: the user chooses via
    // [resolve], which saves the losing copy to backups/ first.
    return _conflict(remote, remoteTime, localHash, localBytes.length);
  }

  SyncResult _conflict(
    RemoteFile remote,
    String? remoteTime,
    String? localHash,
    int localSize,
  ) {
    return SyncResult(
      action: SyncAction.conflict,
      message:
          'Both this device and $providerName changed; choose which copy to keep',
      conflict: SyncConflict(
        localModified: _localModifiedTime(),
        localSize: localSize,
        remoteModified: remote.modifiedTime,
        remoteSize: remote.size,
      ),
      state: SyncState(
        remoteTime: _normalizeTime(remoteTime),
        localHash: localHash,
      ),
    );
  }

  /// The local ledger was edited while the remote copy was downloading, so it
  /// was not replaced.
  SyncResult _changedDuringSync(
    RemoteFile remote,
    String? remoteTime,
    String? localHash,
  ) => _conflict(remote, remoteTime, localHash, fs.size(localPath));

  /// Applies the user's choice for a pending conflict.
  ///
  /// [choice] is `'local'` to keep and upload this device's copy, or
  /// `'remote'` to keep and download Google Drive's copy. The losing copy is
  /// always written to the backups folder with a timestamped conflict name
  /// before the winning copy replaces anything.
  Future<SyncResult> resolve({required String choice}) async {
    final normalized = choice.trim().toLowerCase();
    if (normalized != 'local' && normalized != 'remote') {
      throw const CloudSyncException(
        "Conflict choice must be 'local' or 'remote'",
      );
    }

    final localExists = fs.exists(localPath) && fs.size(localPath) > 0;
    final localBytes = localExists ? fs.readBytes(localPath) : null;
    final remote = await drive.find();

    if (normalized == 'local') {
      if (localBytes == null) {
        throw const CloudSyncException(
          'No local ledger is available to keep; local data was left untouched',
        );
      }
      String? remoteBackup;
      if (remote != null) {
        final remoteBytes = await drive.download(remote.id);
        if (remoteBytes.isEmpty) {
          throw CloudSyncException(
            'The $providerName copy is empty and could not be backed up',
          );
        }
        // Losing remote copy is saved before uploading local.
        remoteBackup = _writeBackup(remoteBytes, 'openausbas-conflict-remote');
      }
      final localHash = _hash(localBytes);
      final result = await _upload(
        localBytes: localBytes,
        localHash: localHash,
        existing: remote,
        action: SyncAction.conflict,
        message:
            'Kept this device copy and uploaded it to $providerName; '
            'the previous $providerName copy was saved to backups',
      );
      return SyncResult(
        action: result.action,
        message: result.message,
        pulled: result.pulled,
        pushed: result.pushed,
        conflictPath: remoteBackup,
        state: result.state,
      );
    }

    if (localBytes == null) {
      throw const CloudSyncException(
        'No local ledger is available to back up; local data was left untouched',
      );
    }
    if (remote == null) {
      throw CloudSyncException(
        'The $providerName copy is no longer available; local data was left untouched',
      );
    }
    // Losing local copy is saved before downloading/replacing local.
    final localBackup = _writeBackup(localBytes, 'openausbas-conflict');
    final downloaded = await _downloadAndReplace(remote, _hash(localBytes));
    if (downloaded == null) return _changedDuringSync(remote, null, null);
    return SyncResult(
      action: SyncAction.conflict,
      message:
          'Kept the $providerName copy and replaced this device copy; '
          'the previous local copy was saved to backups',
      pulled: true,
      conflictPath: localBackup,
      state: SyncState(
        remoteTime: _normalizeTime(remote.modifiedTime?.toIso8601String()),
        localHash: _hash(downloaded),
        lastSyncAt: now().toIso8601String(),
      ),
    );
  }

  Future<SyncResult> _upload({
    required Uint8List localBytes,
    required String localHash,
    required RemoteFile? existing,
    required SyncAction action,
    required String message,
  }) async {
    final payload = uploadSnapshot == null
        ? localBytes
        : await uploadSnapshot!();
    final uploaded = await drive.upload(payload, existing: existing);
    return SyncResult(
      action: action,
      message: message,
      pushed: true,
      state: SyncState(
        remoteTime: _normalizeTime(
          (uploaded.modifiedTime ?? now()).toIso8601String(),
        ),
        localHash: localHash,
        lastSyncAt: now().toIso8601String(),
      ),
    );
  }

  /// Replaces the local ledger with [remote] and returns the new bytes, or
  /// null (touching nothing) if the local file no longer matches
  /// [expectedHash] (null: there was no local ledger).
  Future<Uint8List?> _downloadAndReplace(
    RemoteFile remote,
    String? expectedHash,
  ) async {
    final bytes = await drive.download(remote.id);
    if (bytes.isEmpty) {
      throw CloudSyncException(
        'The $providerName copy is empty; local data was left untouched',
      );
    }

    fs.ensureDir(tempDir);
    var temp = joinPath(
      tempDir,
      'openausbas-sync-download-${now().microsecondsSinceEpoch}.qbs',
    );
    var n = 1;
    while (fs.exists(temp)) {
      temp = joinPath(
        tempDir,
        'openausbas-sync-download-${now().microsecondsSinceEpoch}-$n.qbs',
      );
      n++;
    }

    try {
      fs.writeBytes(temp, bytes);
      try {
        QbsDatabase.inspect(fs, temp);
      } catch (error) {
        throw CloudSyncException(
          'The $providerName copy is not a valid OpenAusBAS ledger; '
          'local data was left untouched',
        );
      }
      final current = fs.exists(localPath) && fs.size(localPath) > 0
          ? _hash(fs.readBytes(localPath))
          : null;
      if (current != expectedHash) return null;
      await beforeReplace?.call();
      fs.copy(temp, localPath);
      fs.externalWrite(localPath);
      await fs.flush();
    } finally {
      if (fs.exists(temp)) fs.delete(temp);
    }
    return bytes;
  }

  String _writeBackup(Uint8List bytes, String prefix) {
    fs.ensureDir(backupsDir);
    final stamp = _timestamp(now());
    var path = joinPath(backupsDir, '$prefix-$stamp.qbs');
    var n = 1;
    while (fs.exists(path)) {
      path = joinPath(backupsDir, '$prefix-$stamp-$n.qbs');
      n++;
    }
    fs.writeBytes(path, Uint8List.fromList(bytes));
    fs.externalWrite(path);
    return path;
  }

  DateTime? _localModifiedTime() {
    try {
      final dir = parentPath(localPath);
      for (final file in fs.list(dir)) {
        if (file.path == localPath) return file.modified;
      }
    } catch (_) {
      // Missing timestamp is shown as unknown in the conflict details.
    }
    return null;
  }

  static String _hash(Uint8List bytes) => sha256.convert(bytes).toString();

  static String _timestamp(DateTime time) {
    String two(int v) => v.toString().padLeft(2, '0');
    return '${time.year}${two(time.month)}${two(time.day)}-'
        '${two(time.hour)}${two(time.minute)}${two(time.second)}';
  }

  static String? _normalizeTime(String? value) {
    if (value == null || value.isEmpty) return null;
    final parsed = DateTime.tryParse(value);
    if (parsed == null) return value;
    return parsed.toUtc().toIso8601String();
  }

  static bool _sameRemoteTime(String? known, DateTime? remote) {
    final knownTime = _normalizeTime(known);
    final remoteTime = _normalizeTime(remote?.toIso8601String());
    if (knownTime == null || remoteTime == null) return false;
    return knownTime == remoteTime;
  }
}

/// Alias for callers that refer to the engine as [SyncEngine].
typedef SyncEngine = CloudSyncEngine;

typedef AccessTokenProvider = Future<String?> Function({bool forceRefresh});

/// Google Drive REST client for the hidden appDataFolder ledger file.
class GoogleDriveClient implements CloudDrive {
  static const String _apiBase = 'https://www.googleapis.com/drive/v3/files';
  static const String _uploadBase =
      'https://www.googleapis.com/upload/drive/v3/files';

  final AccessTokenProvider tokenProvider;
  final http.Client _http;

  final Duration timeout;

  GoogleDriveClient({
    required this.tokenProvider,
    http.Client? httpClient,
    this.timeout = _requestTimeout,
  }) : _http = httpClient ?? http.Client();

  @override
  Future<RemoteFile?> find() async {
    final uri = Uri.parse(_apiBase).replace(
      queryParameters: {
        'spaces': 'appDataFolder',
        'q': "name='$syncFileName'",
        'fields': 'files(id,name,modifiedTime,md5Checksum,size)',
        'pageSize': '10',
      },
    );
    final response = await _send('GET', uri);
    final decoded = _decodeJson(response);
    final files = decoded['files'];
    if (files is! List || files.isEmpty) return null;
    final parsed = <RemoteFile>[];
    for (final item in files) {
      if (item is Map<String, dynamic>) {
        final file = _parseFile(item);
        if (file.id.isNotEmpty) parsed.add(file);
      } else if (item is Map) {
        final file = _parseFile(Map<String, dynamic>.from(item));
        if (file.id.isNotEmpty) parsed.add(file);
      }
    }
    if (parsed.isEmpty) return null;
    parsed.sort((a, b) {
      final aTime = a.modifiedTime ?? DateTime.fromMillisecondsSinceEpoch(0);
      final bTime = b.modifiedTime ?? DateTime.fromMillisecondsSinceEpoch(0);
      return bTime.compareTo(aTime);
    });
    return parsed.first;
  }

  @override
  Future<Uint8List> download(String fileId) async {
    final uri = Uri.parse('$_apiBase/$fileId')
        .replace(queryParameters: {'alt': 'media'});
    final response = await _send('GET', uri, expectBytes: true);
    return response.bodyBytes;
  }

  @override
  Future<RemoteFile> upload(Uint8List bytes, {RemoteFile? existing}) async {
    if (existing != null && existing.id.isNotEmpty) {
      final uri = Uri.parse('$_uploadBase/${existing.id}').replace(
        queryParameters: {
          'uploadType': 'media',
          'fields': 'id,name,modifiedTime,md5Checksum',
        },
      );
      final response = await _send(
        'PATCH',
        uri,
        body: bytes,
        contentType: 'application/octet-stream',
      );
      return _parseFile(_decodeJson(response));
    }

    final boundary = 'openausbas_sync_${DateTime.now().microsecondsSinceEpoch}';
    final metadata = jsonEncode({
      'name': syncFileName,
      'parents': ['appDataFolder'],
    });
    final builder = BytesBuilder(copy: false)
      ..add(
        utf8.encode(
          '--$boundary\r\n'
          'Content-Type: application/json; charset=UTF-8\r\n\r\n'
          '$metadata\r\n'
          '--$boundary\r\n'
          'Content-Type: application/octet-stream\r\n\r\n',
        ),
      )
      ..add(bytes)
      ..add(utf8.encode('\r\n--$boundary--\r\n'));
    final uri = Uri.parse(_uploadBase).replace(
      queryParameters: {
        'uploadType': 'multipart',
        'fields': 'id,name,modifiedTime,md5Checksum',
      },
    );
    final response = await _send(
      'POST',
      uri,
      body: builder.takeBytes(),
      contentType: 'multipart/related; boundary=$boundary',
    );
    return _parseFile(_decodeJson(response));
  }

  Future<http.Response> _send(
    String method,
    Uri uri, {
    Uint8List? body,
    String? contentType,
    bool expectBytes = false,
  }) async {
    Future<http.Response> attempt(String token) async {
      final request = http.Request(method, uri)
        ..headers['Authorization'] = 'Bearer $token';
      if (contentType != null) request.headers['Content-Type'] = contentType;
      if (body != null) request.bodyBytes = body;
      try {
        final streamed = await _http.send(request).timeout(
          _sendTimeout(timeout, body?.length),
        );
        return await _readResponse(streamed, timeout);
      } on TimeoutException {
        throw const CloudSyncException('Google Drive request timed out.');
      }
    }

    var token = await tokenProvider(forceRefresh: false);
    if (token == null || token.isEmpty) {
      throw const CloudSyncException('Google Drive access token is missing');
    }
    var response = await attempt(token);
    if (response.statusCode == 401) {
      token = await tokenProvider(forceRefresh: true);
      if (token == null || token.isEmpty) {
        throw const CloudSyncException(
          'Google Drive sign-in expired; please reconnect',
        );
      }
      response = await attempt(token);
    }
    if (response.statusCode < 200 || response.statusCode >= 300) {
      throw CloudSyncException(_errorMessage(response));
    }
    return response;
  }

  Map<String, dynamic> _decodeJson(http.Response response) {
    try {
      final decoded = jsonDecode(utf8.decode(response.bodyBytes));
      if (decoded is Map<String, dynamic>) return decoded;
      if (decoded is Map) return Map<String, dynamic>.from(decoded);
    } catch (_) {
      // Fall through to a readable error.
    }
    throw const CloudSyncException('Google Drive returned an unexpected reply');
  }

  RemoteFile _parseFile(Map<String, dynamic> json) {
    final rawTime = json['modifiedTime'];
    final rawSize = json['size'];
    return RemoteFile(
      id: (json['id'] ?? '').toString(),
      name: (json['name'] ?? syncFileName).toString(),
      modifiedTime: rawTime is String
          ? DateTime.tryParse(rawTime)?.toUtc()
          : null,
      md5Checksum: json['md5Checksum']?.toString(),
      size: rawSize is num
          ? rawSize.toInt()
          : int.tryParse(rawSize?.toString() ?? ''),
    );
  }

  String _errorMessage(http.Response response) {
    try {
      final decoded = jsonDecode(utf8.decode(response.bodyBytes));
      if (decoded is Map) {
        final error = decoded['error'];
        if (error is Map && error['message'] != null) {
          return 'Google Drive: ${error['message']}';
        }
        if (error is String) return 'Google Drive: $error';
      }
    } catch (_) {
      // Use the generic status message below.
    }
    return 'Google Drive request failed (${response.statusCode})';
  }
}
