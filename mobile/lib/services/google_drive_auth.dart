import 'package:flutter/foundation.dart' show kIsWeb;
import 'package:google_sign_in/google_sign_in.dart';

import 'cloud_errors.dart';

const String driveAppDataScope =
    'https://www.googleapis.com/auth/drive.appdata';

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

