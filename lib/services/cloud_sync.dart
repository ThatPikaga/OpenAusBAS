import 'dart:convert';
import 'dart:typed_data';

import 'package:crypto/crypto.dart';
import 'package:flutter/foundation.dart' show kIsWeb;
import 'package:flutter/services.dart' show AssetBundle, rootBundle;
import 'package:google_sign_in/google_sign_in.dart';
import 'package:http/http.dart' as http;

import '../data/platform/fs.dart';
import '../data/qbs_database.dart';

const String driveAppDataScope =
    'https://www.googleapis.com/auth/drive.appdata';
const String syncFileName = 'openausbas-sync.qbs';
const String defaultGoogleClientId = String.fromEnvironment(
  'GOOGLE_OAUTH_CLIENT_ID',
);
const String googleAuthAssetPath = 'assets/google_auth.json';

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

/// A readable failure from cloud sync or Google authentication.
class CloudSyncException implements Exception {
  final String message;
  const CloudSyncException(this.message);

  @override
  String toString() => message;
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
        message: 'Uploaded local ledger to Google Drive',
      );
    }

    // Remote only: restore it onto this device.
    if (localBytes == null) {
      final downloaded = await _downloadAndReplace(remote);
      return SyncResult(
        action: SyncAction.download,
        message: 'Downloaded ledger from Google Drive',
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
      final downloaded = await _downloadAndReplace(remote);
      return SyncResult(
        action: SyncAction.download,
        message: 'Downloaded changes from Google Drive',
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
        message: 'Uploaded local changes to Google Drive',
      );
    }

    // Both changed, or this is the first connection with data on both sides.
    // Do not pick a side or touch files/config yet: the user chooses via
    // [resolve], which saves the losing copy to backups/ first.
    return SyncResult(
      action: SyncAction.conflict,
      message: 'Both this device and Google Drive changed; choose which copy to keep',
      conflict: SyncConflict(
        localModified: _localModifiedTime(),
        localSize: localBytes.length,
        remoteModified: remote.modifiedTime,
        remoteSize: remote.size,
      ),
      state: SyncState(
        remoteTime: _normalizeTime(remoteTime),
        localHash: localHash,
      ),
    );
  }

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
          throw const CloudSyncException(
            'The Google Drive copy is empty and could not be backed up',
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
            'Kept this device copy and uploaded it to Google Drive; '
            'the previous Google Drive copy was saved to backups',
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
      throw const CloudSyncException(
        'The Google Drive copy is no longer available; local data was left untouched',
      );
    }
    // Losing local copy is saved before downloading/replacing local.
    final localBackup = _writeBackup(localBytes, 'openausbas-conflict');
    final downloaded = await _downloadAndReplace(remote);
    return SyncResult(
      action: SyncAction.conflict,
      message:
          'Kept the Google Drive copy and replaced this device copy; '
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

  Future<Uint8List> _downloadAndReplace(RemoteFile remote) async {
    final bytes = await drive.download(remote.id);
    if (bytes.isEmpty) {
      throw const CloudSyncException(
        'The Google Drive copy is empty; local data was left untouched',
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
          'The Google Drive copy is not a valid OpenAusBAS ledger; '
          'local data was left untouched',
        );
      }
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

/// Result of a Google sign-in attempt.
class CloudAuthSession {
  final String accessToken;
  final String? email;
  final String? displayName;

  const CloudAuthSession({
    required this.accessToken,
    this.email,
    this.displayName,
  });
}

/// Thin wrapper around google_sign_in v6 so the rest of the app never touches
/// the plugin directly.
class GoogleDriveAuth {
  GoogleSignIn? _signIn;
  GoogleSignInAccount? _account;
  String? _accessToken;
  String? _email;

  String? get email => _email;
  String? get displayName => _account?.displayName;

  GoogleSignIn _configure(String clientId) {
    return GoogleSignIn(
      clientId: kIsWeb ? clientId : null,
      serverClientId: !kIsWeb ? clientId : null,
      scopes: const [driveAppDataScope],
    );
  }

  Future<CloudAuthSession> connect(String clientId) async {
    final trimmed = clientId.trim();
    if (trimmed.isEmpty) {
      throw const CloudSyncException(
        'Sign in with Google is not configured in this build.',
      );
    }
    final signIn = _configure(trimmed);
    _signIn = signIn;
    final account = await signIn.signIn();
    if (account == null) {
      throw const CloudSyncException('Google sign-in was cancelled');
    }
    if (kIsWeb) {
      // Google Identity Services on the web separates sign-in from OAuth
      // scope grants, so explicitly ask for Drive appdata access from this
      // user-initiated button press before reading the access token.
      try {
        final allowed = await signIn.canAccessScopes(const [driveAppDataScope]);
        if (!allowed) {
          final granted = await signIn.requestScopes(const [driveAppDataScope]);
          if (!granted) {
            throw const CloudSyncException(
              'Google Drive permission was not granted',
            );
          }
        }
      } on CloudSyncException {
        rethrow;
      } catch (_) {
        // Older/custom web builds may grant the scope during sign-in.
      }
    }
    return _completeSignIn(account);
  }

  Future<CloudAuthSession?> restoreSilently(String clientId) async {
    final trimmed = clientId.trim();
    if (trimmed.isEmpty) return null;
    final signIn = _configure(trimmed);
    _signIn = signIn;
    final account = await signIn.signInSilently();
    if (account == null) {
      _account = null;
      _accessToken = null;
      return null;
    }
    return _completeSignIn(account);
  }

  Future<CloudAuthSession> _completeSignIn(GoogleSignInAccount account) async {
    _account = account;
    final authentication = await account.authentication;
    final token = authentication.accessToken;
    if (token == null || token.isEmpty) {
      _accessToken = null;
      throw const CloudSyncException(
        'Google sign-in did not return an access token',
      );
    }
    _accessToken = token;
    final email = account.email.trim();
    _email = email.isNotEmpty ? email : account.displayName;
    return CloudAuthSession(
      accessToken: token,
      email: _email,
      displayName: account.displayName,
    );
  }

  /// Returns a cached token unless [forceRefresh] is needed after a 401.
  Future<String?> accessToken({bool forceRefresh = false}) async {
    if (!forceRefresh && _accessToken != null && _accessToken!.isNotEmpty) {
      return _accessToken;
    }
    final signIn = _signIn;
    var account = _account;
    if (signIn == null || account == null) return _accessToken;
    try {
      if (forceRefresh) {
        try {
          await account.clearAuthCache();
        } catch (_) {
          // Continue and reacquire a fresh account token below.
        }
        final refreshed = await signIn.signInSilently();
        if (refreshed != null) {
          _account = refreshed;
          account = refreshed;
        }
      }
      final authentication = await account.authentication;
      final token = authentication.accessToken;
      if (token == null || token.isEmpty) {
        if (forceRefresh) _accessToken = null;
        return null;
      }
      _accessToken = token;
      return token;
    } catch (_) {
      if (forceRefresh) _accessToken = null;
      return forceRefresh ? null : _accessToken;
    }
  }

  Future<void> signOut() async {
    try {
      await _signIn?.signOut();
    } catch (_) {
      // Signing out locally is still safe even if the plugin is unavailable.
    }
    _account = null;
    _accessToken = null;
    _email = null;
  }
}

typedef AccessTokenProvider = Future<String?> Function({bool forceRefresh});

/// Google Drive REST client for the hidden appDataFolder ledger file.
class GoogleDriveClient implements CloudDrive {
  static const String _apiBase = 'https://www.googleapis.com/drive/v3/files';
  static const String _uploadBase =
      'https://www.googleapis.com/upload/drive/v3/files';

  final AccessTokenProvider tokenProvider;
  final http.Client _http;

  GoogleDriveClient({required this.tokenProvider, http.Client? httpClient})
    : _http = httpClient ?? http.Client();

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
      final streamed = await _http.send(request);
      return http.Response.fromStream(streamed);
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
