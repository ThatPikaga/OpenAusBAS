import 'platform/fs.dart';
import 'platform/platform.dart';

/// The app's private folders. Nothing here needs storage permission: native
/// builds get their own sandbox, and the web build keeps everything inside the
/// browser's IndexedDB for this site. Files leave only when the person shares
/// or downloads one.
class AppPaths {
  final AppFs fs;

  AppPaths(this.fs);

  String get root => fs.root;

  String get dataDir => joinPath(root, 'data');
  String get backupsDir => joinPath(root, 'backups');

  /// Universal, on both platforms, so a worksheet is portable.
  String get configFile => joinPath(root, 'config.json');
  String get rulesOverrideFile => joinPath(root, 'rules.json');

  /// Scratch space for shares and imports. On the web this lives in the
  /// virtual file system because the browser has no temp folder.
  String get tempDir =>
      fs.scratchDir.isEmpty ? joinPath(root, 'tmp') : fs.scratchDir;

  String get defaultQbsPath => joinPath(dataDir, 'OpenAusBAS.qbs');

  static Future<AppPaths> resolve() async {
    final fs = await createFs();
    final paths = AppPaths(fs);
    paths.ensureDirs();
    return paths;
  }

  void ensureDirs() {
    for (final dir in [root, dataDir, backupsDir]) {
      fs.ensureDir(dir);
    }
  }

  List<AppFile> dataFiles() => fs.list(dataDir, suffix: '.qbs');

  List<AppFile> backupFiles() => fs.list(backupsDir, suffix: '.qbs');

  String uniqueDataPath(String fileName) {
    final safeName = fileName
        .replaceAll(RegExp(r'[\\/:*?"<>|]'), '-')
        .replaceAll(RegExp(r'\s+'), ' ')
        .trim();
    final base = safeName.toLowerCase().endsWith('.qbs')
        ? safeName
        : '$safeName.qbs';
    var candidate = joinPath(dataDir, base);
    var n = 1;
    final stem = base.substring(0, base.length - 4);
    while (fs.exists(candidate)) {
      candidate = joinPath(dataDir, '$stem ($n).qbs');
      n++;
    }
    return candidate;
  }

  String tempFile(String name) {
    fs.ensureDir(tempDir);
    return joinPath(tempDir, name);
  }
}
