import 'cloud_errors.dart';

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

/// F-Droid build: Google Sign-In and Drive are intentionally not included.
///
/// The F-Droid flavour is disconnected from Google Play Services and Google
/// Drive; use Dropbox or Nextcloud sync instead.
class GoogleDriveAuth {
  Future<CloudAuthSession> connect(String clientId) async {
    throw const CloudSyncException(
      'Google Drive sync is not included in the F-Droid build.',
    );
  }

  Future<CloudAuthSession?> restoreSilently(String clientId) async => null;

  Future<String?> accessToken({bool forceRefresh = false}) async => null;

  Future<void> signOut() async {}
}
