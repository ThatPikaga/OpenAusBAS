/// Web/PWA update detection and pure version comparison.
///
/// The build script bakes the running version and build number in with
/// `--dart-define`, and publishes a tiny `version.json` next to `index.html`.
/// On the web the app checks that file on launch, when resumed, and
/// periodically; if the deployed build is newer it prompts the person to update.
library;

import 'dart:convert';

import 'app_update_platform.dart' as platform;

/// Version string baked in by `tools/build-web.sh` from pubspec.yaml.
const String runningAppVersion = String.fromEnvironment(
  'APP_VERSION',
  defaultValue: '0.0.0',
);

/// Build number baked in by `tools/build-web.sh` from pubspec.yaml.
const int runningAppBuild = int.fromEnvironment('APP_BUILD', defaultValue: 0);

/// A deployed release advertised by `version.json`.
class AppRelease {
  final String version;
  final int build;

  const AppRelease({required this.version, required this.build});

  String get key => '$version+$build';

  @override
  String toString() => key;
}

/// Parses `{"version":"0.4.0","build":4}`. Returns null for malformed input.
AppRelease? parseAppRelease(String source) {
  try {
    final data = jsonDecode(source);
    if (data is! Map) return null;
    final version = (data['version'] ?? '').toString().trim();
    final rawBuild = data['build'];
    final build = rawBuild is num
        ? rawBuild.toInt()
        : int.tryParse((rawBuild ?? '').toString().trim()) ?? 0;
    if (version.isEmpty && build <= 0) return null;
    return AppRelease(
      version: version.isEmpty ? '0.0.0' : version,
      build: build,
    );
  } catch (_) {
    return null;
  }
}

int _compareSemver(String a, String b) {
  List<int> parts(String value) {
    final pieces = value.split(RegExp(r'[.+-]'));
    return [
      for (var i = 0; i < 3; i++)
        i < pieces.length ? (int.tryParse(pieces[i]) ?? 0) : 0,
    ];
  }

  final left = parts(a);
  final right = parts(b);
  for (var i = 0; i < 3; i++) {
    if (left[i] != right[i]) return left[i].compareTo(right[i]);
  }
  return 0;
}

/// True when [remoteVersion]/[remoteBuild] is newer than the running app.
bool isNewerAppVersion({
  required String currentVersion,
  required int currentBuild,
  required String remoteVersion,
  required int remoteBuild,
}) {
  final versionCompare = _compareSemver(remoteVersion, currentVersion);
  if (versionCompare != 0) return versionCompare > 0;
  return remoteBuild > currentBuild;
}

/// Checks the deployed `version.json` and returns it only when it is newer.
Future<AppRelease?> checkForDeployedUpdate({
  String? currentVersion,
  int? currentBuild,
}) async {
  final version = currentVersion ?? runningAppVersion;
  final build = currentBuild ?? runningAppBuild;
  final hasBuildInfo =
      currentVersion != null ||
      currentBuild != null ||
      !(runningAppVersion == '0.0.0' && runningAppBuild == 0);
  if (!hasBuildInfo) return null;

  final body = await platform.fetchDeployedVersionJson();
  if (body == null) return null;
  final release = parseAppRelease(body);
  if (release == null) return null;
  if (!isNewerAppVersion(
    currentVersion: version,
    currentBuild: build,
    remoteVersion: release.version,
    remoteBuild: release.build,
  )) {
    return null;
  }
  return release;
}

/// Activates the new service worker, clears stale caches and reloads.
Future<void> applyDeployedUpdate() => platform.activateDeployedUpdate();
