import 'dart:convert';

import 'app_paths.dart';
import 'platform/fs.dart';

/// Small, human-readable preferences file next to the ledger.
///
/// It lives in the virtual file system on both platforms, so the web build
/// behaves exactly like the phone build. Older versions stored `layout` and
/// `uiStyle` keys here; they are deliberately ignored now because the app
/// always uses the classic layout and rounded style.
class AppConfig {
  String? activeFile;
  String themeMode; // system | light | dark
  String? worksheetBasName;
  int lastQuarter; // 0 = annual
  bool onboardingComplete;
  bool tutorialSeen;
  bool soundEffects;
  bool cloudAutoSync;
  String googleClientId;
  bool cloudConnected;
  String? cloudLastRemoteTime;
  String? cloudLastLocalHash;
  String? cloudLastSyncAt;

  AppConfig({
    this.activeFile,
    this.themeMode = 'system',
    this.worksheetBasName,
    this.lastQuarter = 0,
    this.onboardingComplete = false,
    this.tutorialSeen = false,
    this.soundEffects = true,
    this.cloudAutoSync = true,
    this.googleClientId = '',
    this.cloudConnected = false,
    this.cloudLastRemoteTime,
    this.cloudLastLocalHash,
    this.cloudLastSyncAt,
  });

  static Future<AppConfig> load(AppPaths paths) async {
    try {
      final path = paths.configFile;
      if (!paths.fs.exists(path)) return AppConfig();
      final data = jsonDecode(paths.fs.readString(path));
      if (data is! Map<String, dynamic>) return AppConfig();
      return AppConfig(
        activeFile: data['activeFile'] as String?,
        themeMode: (data['themeMode'] as String?) ?? 'system',
        worksheetBasName: data['worksheetBasName'] as String?,
        lastQuarter: (data['lastQuarter'] as num?)?.toInt() ?? 0,
        onboardingComplete: data['onboardingComplete'] as bool? ?? false,
        tutorialSeen: data['tutorialSeen'] as bool? ?? false,
        soundEffects: data['soundEffects'] as bool? ?? true,
        cloudAutoSync: data['cloudAutoSync'] as bool? ?? true,
        googleClientId: (data['googleClientId'] as String?) ?? '',
        cloudConnected: data['cloudConnected'] as bool? ?? false,
        cloudLastRemoteTime: data['cloudLastRemoteTime'] as String?,
        cloudLastLocalHash: data['cloudLastLocalHash'] as String?,
        cloudLastSyncAt: data['cloudLastSyncAt'] as String?,
      );
    } catch (_) {
      return AppConfig();
    }
  }

  Future<void> save(AppPaths paths) async {
    try {
      paths.fs.writeString(
        paths.configFile,
        const JsonEncoder.withIndent('  ').convert({
          'activeFile': activeFile,
          'themeMode': themeMode,
          'worksheetBasName': worksheetBasName,
          'lastQuarter': lastQuarter,
          'onboardingComplete': onboardingComplete,
          'tutorialSeen': tutorialSeen,
          'soundEffects': soundEffects,
          'cloudAutoSync': cloudAutoSync,
          'googleClientId': googleClientId,
          'cloudConnected': cloudConnected,
          'cloudLastRemoteTime': cloudLastRemoteTime,
          'cloudLastLocalHash': cloudLastLocalHash,
          'cloudLastSyncAt': cloudLastSyncAt,
        }),
      );
      // On the web the write above is only queued in IndexedDB until the VFS
      // flushes. Await it so a flag such as `tutorialSeen` survives a reload or
      // an installed PWA restart instead of being lost before it hits disk.
      await paths.fs.flush();
    } on FsException {
      // Preferences are a convenience; never let a failed write break the app.
    } catch (_) {
      // A failed flush should not crash the UI either.
    }
  }
}
