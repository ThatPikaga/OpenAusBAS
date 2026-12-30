import 'dart:async';
import 'dart:typed_data';

import 'package:flutter/services.dart' show PlatformException;
import 'package:material_ui/material_ui.dart';

import '../core/automation.dart' as automation;
import '../core/bas.dart' as bas;
import '../core/reports.dart' as reports;
import '../core/rules.dart';
import '../receipts/categoriser.dart';
import '../receipts/decision.dart';
import '../receipts/models.dart';
import '../receipts/receipt_parser.dart';
import '../services/cloud_sync.dart';
import '../services/sound_service.dart';
import 'app_config.dart';
import 'au_categories.dart';
import 'app_paths.dart';
import 'platform/fs.dart';
import 'qbs_database.dart';
import 'rules_repository.dart';

/// How the last ATO rate table check went.
enum RulesCheckStatus { idle, checking, upToDate, updated, failed }

/// Owns the open `.qbs` file, the selected worksheet and every derived figure
/// the screens show. Widgets listen to this instead of talking to SQLite.
class AppController extends ChangeNotifier {
  final AppPaths paths;
  final RulesRepository _rulesRepository;
  final bool _autoCheckRulesOnStartup;

  AppConfig config = AppConfig();
  AtoRules rules = const AtoRules({});

  QbsDatabase? _db;
  String? _activePath;
  List<Worksheet> _worksheets = [];
  Worksheet? _worksheet;
  int _selectedQuarter = 0;
  bool _busy = false;
  Set<int> _attachedExpenseIds = {};
  bool _initialised = false;
  String? _lastError;

  final SoundService _soundService = SoundService();
  Timer? _cloudSyncTimer;
  GoogleDriveAuth? _cloudAuth;
  final GoogleAuthConfig? _googleAuthOverride;
  GoogleAuthConfig? _googleAuthConfig;
  final DropboxAuthConfig? _dropboxAuthOverride;
  DropboxAuthConfig? _dropboxAuthConfig;
  String? _dropboxVerifier;
  String? _dropboxAppKey;
  bool _cloudBusy = false;
  String? _cloudEmail;
  String? _cloudError;
  SyncConflict? _pendingCloudConflict;
  bool _disposed = false;
  RulesCheckStatus _rulesCheckStatus = RulesCheckStatus.idle;
  int _rulesReceived = 0;
  int _rulesTotal = 0;
  String? _rulesCheckError;
  DateTime? _rulesLastCheckedAt;
  Future<bool>? _rulesCheckFuture;

  List<Map<String, Object?>> _income = [];
  List<Map<String, Object?>> _expenses = [];
  List<Map<String, Object?>> _wages = [];
  List<Map<String, Object?>> _extras = [];
  List<Map<String, Object?>> _categories = [];
  Map<String, double> _basValues = {};
  Map<int, double> _quarterNet = {1: 0, 2: 0, 3: 0, 4: 0};
  List<String> _warnings = [];
  bas.AnnualCheck? _annualCheck;

  final CloudDrive? _cloudDriveOverride;

  /// Bumped when the cloud account changes, so that a sync already running
  /// cannot write its result back.
  int _cloudGeneration = 0;

  /// Bumped when a data file is deleted (its name may then be reused).
  int _deletedFiles = 0;

  /// Last deletion sequence for each path, so a sync only stops when its own
  /// ledger was deleted.
  final Map<String, int> _deletedPathSeq = {};

  /// A sync was asked for while one was running.
  bool _syncAgain = false;

  AppController(
    this.paths, {
    GoogleAuthConfig? googleAuthConfig,
    DropboxAuthConfig? dropboxAuthConfig,
    RulesRepository? rulesRepository,
    this._autoCheckRulesOnStartup = false,
    @visibleForTesting CloudDrive? cloudDrive,
  }) : _cloudDriveOverride = cloudDrive,
       _rulesRepository = rulesRepository ?? RulesRepository(paths),
       _googleAuthOverride = googleAuthConfig,
       _googleAuthConfig = googleAuthConfig,
       _dropboxAuthOverride = dropboxAuthConfig,
       _dropboxAuthConfig = dropboxAuthConfig;

  // ---- read-only state -------------------------------------------------
  QbsDatabase? get database => _db;
  String? get activePath => _activePath;
  List<Worksheet> get worksheets => _worksheets;
  Worksheet? get worksheet => _worksheet;
  int get selectedQuarter => _selectedQuarter;
  bool get isAnnual => _selectedQuarter == 0;
  bool get busy => _busy;
  bool get initialised => _initialised;
  String? get lastError => _lastError;
  AtoRules get atoRules => rules;
  RulesCheckStatus get rulesCheckStatus => _rulesCheckStatus;
  bool get rulesChecking => _rulesCheckStatus == RulesCheckStatus.checking;
  int get rulesReceivedBytes => _rulesReceived;
  int get rulesTotalBytes => _rulesTotal;
  String? get rulesCheckError => _rulesCheckError;
  DateTime? get rulesLastCheckedAt => _rulesLastCheckedAt;
  ThemeMode get themeMode => switch (config.themeMode) {
    'light' => ThemeMode.light,
    'dark' => ThemeMode.dark,
    _ => ThemeMode.system,
  };

  // ---- sound & tutorial ------------------------------------------------
  /// Whether the first-launch guided tour has been completed or skipped.
  bool get tutorialSeen => config.tutorialSeen;

  /// Remember that the tour has been seen, so it only auto-shows once.
  ///
  /// Awaits the preference save (including the web VFS flush) so callers can
  /// keep the tutorial visible until the flag is durable across reloads.
  Future<void> markTutorialSeen() async {
    if (config.tutorialSeen) return;
    config.tutorialSeen = true;
    notifyListeners();
    await config.save(paths);
  }

  bool get soundEffectsEnabled => config.soundEffects;

  void setSoundEffects(bool enabled) {
    config.soundEffects = enabled;
    unawaited(config.save(paths));
    notifyListeners();
  }

  void playSound(AppSound sound) {
    if (!config.soundEffects) return;
    unawaited(_soundService.play(sound));
  }

  // ---- cloud sync (Google Drive / Dropbox / Nextcloud) ---------------
  bool get cloudConnected => config.cloudConnected;
  bool get cloudBusy => _cloudBusy;
  bool get cloudAutoSync => config.cloudAutoSync;
  String? get cloudEmail => _cloudEmail;
  String? get cloudError => _cloudError;
  String? get cloudLastSyncAt => config.cloudLastSyncAt;
  String get cloudProvider => config.cloudProvider;
  String get cloudProviderLabel => cloudProviderDisplayName(cloudProvider);

  /// Details of a sync conflict awaiting the user's choice, if any.
  SyncConflict? get pendingCloudConflict => _pendingCloudConflict;
  bool get hasPendingCloudConflict => _pendingCloudConflict != null;

  bool get googleSignInConfigured => _googleAuthConfig?.isConfigured ?? false;
  bool get dropboxSignInConfigured =>
      _dropboxAuthConfig?.isConfigured ?? false;

  void setCloudProvider(String provider) {
    if (!availableCloudProviders.contains(provider) ||
        provider == config.cloudProvider) {
      return;
    }
    _cloudSyncTimer?.cancel();
    _cloudSyncTimer = null;
    _pendingCloudConflict = null;
    _cloudBusy = false;
    _cloudGeneration++;
    _syncAgain = false;
    _cloudError = null;
    _dropboxVerifier = null;
    _dropboxAppKey = null;
    config.cloudProvider = provider;
    config.cloudConnected = false;
    config.cloudAccount = '';
    _forgetSyncMarkers();
    _cloudEmail = null;
    unawaited(config.save(paths));
    notifyListeners();
  }

  Future<DropboxAuthConfig> _resolveDropboxAuthConfig() async {
    final override = _dropboxAuthOverride;
    if (override != null) {
      _dropboxAuthConfig = override;
      return override;
    }
    final resolved = await DropboxAuthConfig.load();
    _dropboxAuthConfig = resolved;
    return resolved;
  }

  /// Retained for compatibility; the UI no longer asks the user for this.
  String get googleClientId =>
      _googleAuthConfig?.clientId ??
      (config.googleClientId.isNotEmpty
          ? config.googleClientId
          : defaultGoogleClientId);

  Future<GoogleAuthConfig> _resolveGoogleAuthConfig() async {
    final override = _googleAuthOverride;
    if (override != null) {
      _googleAuthConfig = override;
      return override;
    }
    final resolved = await GoogleAuthConfig.load(
      legacyClientId: config.googleClientId,
    );
    _googleAuthConfig = resolved;
    return resolved;
  }

  Future<void> connectCloud() async {
    if (fdroidBuild) {
      _cloudError = 'Google Drive sync is not included in the F-Droid build.';
      config.cloudConnected = false;
      await config.save(paths);
      if (!_disposed) notifyListeners();
      return;
    }
    final authConfig = await _resolveGoogleAuthConfig();
    if (!authConfig.isConfigured) {
      _cloudError = 'Sign in with Google is not configured in this build.';
      config.cloudConnected = false;
      await config.save(paths);
      if (!_disposed) notifyListeners();
      return;
    }
    _cloudBusy = true;
    _cloudError = null;
    notifyListeners();
    var connected = false;
    try {
      await config.save(paths);
      final auth = GoogleDriveAuth();
      final session = await auth.connect(authConfig.clientId);
      if (session.accessToken.isEmpty) {
        throw const CloudSyncException(
          'Google sign-in did not return an access token',
        );
      }
      _cloudAuth = auth;
      _cloudEmail = session.email ?? session.displayName;
      config.cloudProvider = googleDriveProvider;
      config.cloudAccount = _cloudEmail ?? '';
      config.cloudConnected = true;
      _cloudError = null;
      await config.save(paths);
      connected = true;
    } catch (error) {
      _cloudAuth = null;
      _cloudEmail = null;
      config.cloudConnected = false;
      _cloudError = _friendlyCloudError(error);
      await config.save(paths);
    } finally {
      _cloudBusy = false;
      if (!_disposed) notifyListeners();
    }
    if (connected && !_disposed) {
      await syncCloudNow();
    }
  }

  /// Starts Dropbox PKCE OAuth: returns the browser URL and remembers the
  /// verifier until [completeDropboxConnect] receives the code.
  Future<String?> startDropboxConnect() async {
    final authConfig = await _resolveDropboxAuthConfig();
    if (!authConfig.isConfigured) {
      _cloudError = 'Dropbox sync is not configured in this build.';
      if (!_disposed) notifyListeners();
      return null;
    }
    _cloudError = null;
    final verifier = generateDropboxCodeVerifier();
    _dropboxVerifier = verifier;
    _dropboxAppKey = authConfig.appKey;
    if (!_disposed) notifyListeners();
    return dropboxAuthorizeUri(authConfig.appKey, verifier).toString();
  }

  Future<void> completeDropboxConnect(String code) async {
    final verifier = _dropboxVerifier;
    final appKey = _dropboxAppKey;
    if (verifier == null || appKey == null) {
      _cloudError = 'Start Dropbox sign-in first.';
      if (!_disposed) notifyListeners();
      return;
    }
    if (code.trim().isEmpty) {
      _cloudError = 'Dropbox sign-in was cancelled.';
      if (!_disposed) notifyListeners();
      return;
    }
    _cloudBusy = true;
    _cloudError = null;
    notifyListeners();
    var connected = false;
    try {
      final tokens = await exchangeDropboxCode(
        appKey: appKey,
        code: code,
        verifier: verifier,
      );
      config.dropboxAccessToken = tokens.accessToken;
      config.dropboxRefreshToken = tokens.refreshToken;
      config.dropboxExpiresAt = tokens.expiresAt?.toIso8601String();
      config.cloudProvider = dropboxProvider;
      config.cloudConnected = true;
      String? label = tokens.email ?? tokens.displayName;
      final client = DropboxClient(
        appKey: appKey,
        accessToken: tokens.accessToken,
        refreshToken: tokens.refreshToken,
        expiresAt: tokens.expiresAt,
        onTokensChanged: _saveDropboxTokens,
      );
      label ??= await client.getCurrentAccountLabel();
      config.cloudAccount = label ?? tokens.accountId;
      _cloudEmail = config.cloudAccount.isEmpty ? null : config.cloudAccount;
      _dropboxVerifier = null;
      _dropboxAppKey = null;
      await config.save(paths);
      connected = true;
    } catch (error) {
      _cloudEmail = null;
      config.cloudConnected = false;
      _cloudError = _friendlyCloudError(error);
      await config.save(paths);
    } finally {
      _cloudBusy = false;
      if (!_disposed) notifyListeners();
    }
    if (connected && !_disposed) await syncCloudNow();
  }

  Future<void> _saveDropboxTokens(
    String accessToken,
    String refreshToken,
    DateTime? expiresAt,
  ) async {
    config.dropboxAccessToken = accessToken;
    config.dropboxRefreshToken = refreshToken;
    config.dropboxExpiresAt = expiresAt?.toIso8601String();
    await config.save(paths);
  }

  Future<void> connectNextcloud(
    String serverUrl,
    String username,
    String password,
  ) async {
    _cloudBusy = true;
    _cloudError = null;
    notifyListeners();
    var connected = false;
    try {
      if (serverUrl.trim().isEmpty ||
          username.trim().isEmpty ||
          password.isEmpty) {
        throw const CloudSyncException(
          'Enter the Nextcloud server URL, username and app password.',
        );
      }
      final client = NextcloudClient(
        serverUrl: serverUrl,
        username: username.trim(),
        password: password,
      );
      await client.verify();
      config.cloudProvider = nextcloudProvider;
      config.nextcloudServer = client.serverUrl;
      config.nextcloudUsername = username.trim();
      config.nextcloudPassword = password;
      config.cloudConnected = true;
      config.cloudAccount = client.displayName;
      _cloudEmail = config.cloudAccount;
      await config.save(paths);
      connected = true;
    } catch (error) {
      _cloudEmail = null;
      config.cloudConnected = false;
      _cloudError = _friendlyCloudError(error);
      await config.save(paths);
    } finally {
      _cloudBusy = false;
      if (!_disposed) notifyListeners();
    }
    if (connected && !_disposed) await syncCloudNow();
  }

  Future<void> disconnectCloud() async {
    _cloudSyncTimer?.cancel();
    _cloudSyncTimer = null;
    _cloudGeneration++;
    final provider = cloudProvider;
    if (provider == googleDriveProvider) {
      final auth = _cloudAuth ?? GoogleDriveAuth();
      try {
        await auth.signOut();
      } catch (_) {
        // Local state is still cleared even if the plugin cannot sign out.
      }
    }
    _cloudAuth = null;
    if (provider == dropboxProvider) {
      config.dropboxAccessToken = '';
      config.dropboxRefreshToken = '';
      config.dropboxExpiresAt = null;
    } else if (provider == nextcloudProvider) {
      config.nextcloudPassword = '';
    }
    _dropboxVerifier = null;
    _dropboxAppKey = null;
    _cloudEmail = null;
    _cloudError = null;
    _pendingCloudConflict = null;
    config.cloudConnected = false;
    config.cloudAccount = '';
    // Forget the sync markers too, so reconnecting (possibly to a different
    // account) starts from the safe first-connect comparison instead of
    // assuming the old account's remote revision is still ours.
    _forgetSyncMarkers();
    // Again: a sync may have started while signing out.
    _cloudGeneration++;
    _cloudBusy = false;
    _syncAgain = false;
    await config.save(paths);
    if (!_disposed) notifyListeners();
  }

  void _forgetSyncMarkers() {
    config.cloudLastRemoteTime = null;
    config.cloudLastLocalHash = null;
    config.cloudLastSyncAt = null;
    config.cloudSyncedFile = null;
  }

  /// Captures the account and ledger a sync is working on; the returned check
  /// turns true once either has changed.
  bool Function() _staleCheck(String localPath) {
    final generation = _cloudGeneration;
    final deletedLocal = _deletedPathSeq[localPath] ?? 0;
    return () =>
        _disposed ||
        generation != _cloudGeneration ||
        (_deletedPathSeq[localPath] ?? 0) != deletedLocal ||
        (_activePath != null && _activePath != localPath);
  }

  CloudSyncEngine _createCloudEngine(
    CloudDrive drive,
    String providerName,
    String localPath,
    void Function() onClosedForReplace,
    bool Function() stale,
  ) {
    return CloudSyncEngine(
      fs: paths.fs,
      drive: drive,
      providerName: providerName,
      localPath: localPath,
      backupsDir: paths.backupsDir,
      tempDir: paths.tempDir,
      uploadSnapshot: () => _cloudSnapshotBytes(localPath),
      beforeReplace: () async {
        if (stale()) throw const CloudSyncException(_syncInterrupted);
        final db = _db;
        if (db != null) {
          try {
            final active = _activePath;
            if (active != null && paths.fs.exists(active)) {
              db.backup();
            }
          } catch (_) {
            // A safety backup is best-effort before replacing the file.
          }
          db.close();
          _db = null;
        }
        onClosedForReplace();
      },
    );
  }

  Future<CloudDrive?> _cloudDrive() async {
    final override = _cloudDriveOverride;
    if (override != null) return override;
    final generation = _cloudGeneration;
    switch (cloudProvider) {
      case dropboxProvider:
        if (config.dropboxAccessToken.isEmpty &&
            config.dropboxRefreshToken.isEmpty) {
          return null;
        }
        final authConfig = await _resolveDropboxAuthConfig();
        return DropboxClient(
          appKey: authConfig.appKey,
          accessToken: config.dropboxAccessToken,
          refreshToken: config.dropboxRefreshToken,
          expiresAt: DateTime.tryParse(config.dropboxExpiresAt ?? ''),
          onTokensChanged: (access, refresh, expires) async {
            if (generation == _cloudGeneration) {
              await _saveDropboxTokens(access, refresh, expires);
            }
          },
        );
      case nextcloudProvider:
        if (config.nextcloudServer.isEmpty ||
            config.nextcloudUsername.isEmpty ||
            config.nextcloudPassword.isEmpty) {
          return null;
        }
        return NextcloudClient(
          serverUrl: config.nextcloudServer,
          username: config.nextcloudUsername,
          password: config.nextcloudPassword,
        );
      default:
        if (fdroidBuild) return null;
        final auth = await _ensureCloudAuth();
        if (auth == null) return null;
        return GoogleDriveClient(tokenProvider: auth.accessToken);
    }
  }

  Future<void> syncCloudNow() async {
    if (_disposed) return;
    if (_cloudBusy) {
      _syncAgain = true;
      return;
    }
    // While a conflict is waiting for the user's choice, don't re-run sync
    // behind the open dialog. Dismissing clears it so the next sync asks again.
    if (_pendingCloudConflict != null) return;
    _cloudBusy = true;
    _cloudError = null;
    notifyListeners();
    var closedForPull = false;
    final generation = _cloudGeneration;
    final localPath = _activePath ?? paths.defaultQbsPath;
    final stale = _staleCheck(localPath);
    try {
      final drive = await _cloudDrive();
      if (drive == null) {
        throw CloudSyncException('$cloudProviderLabel is not connected');
      }
      if (stale()) return;
      final engine = _createCloudEngine(
        drive,
        cloudProviderLabel,
        localPath,
        () {
          closedForPull = true;
        },
        stale,
      );
      // Markers only describe the ledger they were recorded for. For any other
      // one, pass none, so that existing data on both sides raises a conflict.
      final bound = config.cloudSyncedFile == localPath;
      final result = await engine.sync(
        remoteTime: bound ? config.cloudLastRemoteTime : null,
        localHash: bound ? config.cloudLastLocalHash : null,
      );
      if (stale()) return;
      if (result.conflictPending) {
        // Leave local files, remote files and sync markers untouched.
        _pendingCloudConflict = result.conflict;
        _cloudError = null;
        return;
      }
      if (result.pulled) {
        if (_db != null) {
          _db!.close();
          _db = null;
        }
        _open(localPath);
        _lastError = null;
      } else if (closedForPull && _db == null) {
        _open(localPath);
      }
      config.cloudLastRemoteTime = result.state.remoteTime;
      config.cloudLastLocalHash = result.state.localHash;
      config.cloudLastSyncAt = DateTime.now().toIso8601String();
      config.cloudSyncedFile = localPath;
      _cloudError = null;
      await config.save(paths);
    } catch (error) {
      if (generation == _cloudGeneration) {
        _cloudError = _friendlyCloudError(error);
      }
      if (closedForPull && _db == null && !_disposed) {
        try {
          final localPath = _activePath ?? paths.defaultQbsPath;
          if (paths.fs.exists(localPath)) _open(localPath);
        } catch (_) {
          // Keep the readable cloud error; the local file remains intact.
        }
      }
    } finally {
      _finishSync(generation);
    }
  }

  void _finishSync(int generation) {
    // After an account change the busy flag belongs to someone else.
    if (generation == _cloudGeneration) {
      _cloudBusy = false;
      if (_syncAgain) {
        _syncAgain = false;
        _scheduleCloudSync();
      }
    }
    if (!_disposed) notifyListeners();
  }

  /// Applies the user's choice for a pending sync conflict.
  ///
  /// [useLocalDevice] true keeps and uploads this device's books; false keeps
  /// and downloads the Google Drive copy. Either way the losing copy is saved
  /// in backups/ first and sync markers are updated only on success.
  Future<void> resolveCloudConflict(bool useLocalDevice) async {
    final pending = _pendingCloudConflict;
    if (_disposed || _cloudBusy || pending == null) return;
    _cloudBusy = true;
    _cloudError = null;
    notifyListeners();
    var closedForPull = false;
    final generation = _cloudGeneration;
    final localPath = _activePath ?? paths.defaultQbsPath;
    final stale = _staleCheck(localPath);
    try {
      final drive = await _cloudDrive();
      if (drive == null) {
        throw CloudSyncException('$cloudProviderLabel is not connected');
      }
      if (stale()) return;
      final engine = _createCloudEngine(
        drive,
        cloudProviderLabel,
        localPath,
        () {
          closedForPull = true;
        },
        stale,
      );
      final result = await engine.resolve(
        choice: useLocalDevice ? 'local' : 'remote',
      );
      if (stale()) return;
      if (result.conflictPending) {
        _pendingCloudConflict = result.conflict;
        return;
      }
      if (result.pulled) {
        if (_db != null) {
          _db!.close();
          _db = null;
        }
        _open(localPath);
        _lastError = null;
      } else if (closedForPull && _db == null) {
        _open(localPath);
      }
      config.cloudLastRemoteTime = result.state.remoteTime;
      config.cloudLastLocalHash = result.state.localHash;
      config.cloudLastSyncAt =
          result.state.lastSyncAt ?? DateTime.now().toIso8601String();
      config.cloudSyncedFile = localPath;
      _pendingCloudConflict = null;
      _cloudError = null;
      await config.save(paths);
    } catch (error) {
      if (generation == _cloudGeneration) {
        _cloudError = _friendlyCloudError(error);
      }
      if (closedForPull && _db == null && !_disposed) {
        try {
          final localPath = _activePath ?? paths.defaultQbsPath;
          if (paths.fs.exists(localPath)) _open(localPath);
        } catch (_) {
          // Keep the readable cloud error; the local file remains intact.
        }
      }
    } finally {
      _finishSync(generation);
    }
  }

  /// Hides the conflict prompt without changing either copy or sync markers.
  /// The next sync will detect the same conflict and ask again.
  void dismissCloudConflict() {
    if (_pendingCloudConflict == null) return;
    _pendingCloudConflict = null;
    _cloudError = null;
    _cloudSyncTimer?.cancel();
    _cloudSyncTimer = null;
    if (!_disposed) notifyListeners();
  }

  void setCloudAutoSync(bool enabled) {
    config.cloudAutoSync = enabled;
    if (!enabled) {
      _cloudSyncTimer?.cancel();
      _cloudSyncTimer = null;
    }
    unawaited(config.save(paths));
    notifyListeners();
    if (enabled && config.cloudConnected) {
      _scheduleCloudSync();
    }
  }

  Future<GoogleDriveAuth?> _ensureCloudAuth() async {
    final existing = _cloudAuth;
    if (existing != null) return existing;
    if (!config.cloudConnected) return null;
    final authConfig = await _resolveGoogleAuthConfig();
    if (!authConfig.isConfigured) return null;
    final auth = GoogleDriveAuth();
    final session = await auth.restoreSilently(authConfig.clientId);
    if (session == null || session.accessToken.isEmpty) return null;
    _cloudAuth = auth;
    _cloudEmail = session.email ?? session.displayName;
    return auth;
  }

  Future<void> _restoreCloudSession() async {
    try {
      if (config.cloudAccount.isNotEmpty) {
        _cloudEmail = config.cloudAccount;
      }
      if (cloudProvider == googleDriveProvider) {
        final authConfig = await _resolveGoogleAuthConfig();
        if (!authConfig.isConfigured) return;
        final auth = GoogleDriveAuth();
        final session = await auth.restoreSilently(authConfig.clientId);
        if (_disposed || session == null || session.accessToken.isEmpty) return;
        _cloudAuth = auth;
        _cloudEmail = session.email ?? session.displayName;
        notifyListeners();
      } else {
        notifyListeners();
      }
      if (config.cloudConnected && config.cloudAutoSync) {
        await syncCloudNow();
      }
    } catch (_) {
      // Startup must never fail because cloud sign-in is unavailable.
    }
  }

  static const _syncInterrupted =
      'Sync stopped because the open file or account changed.';

  Future<Uint8List> _cloudSnapshotBytes(String path) async {
    // Never upload a different ledger from the one being synced.
    if (_activePath != null && _activePath != path) {
      throw const CloudSyncException(_syncInterrupted);
    }
    final db = _db;
    if (db == null) {
      if (paths.fs.exists(path)) {
        return paths.fs.readBytes(path);
      }
      throw const CloudSyncException('No local ledger is open to upload');
    }
    final snapshot = db.backup();
    try {
      return paths.fs.readBytes(snapshot);
    } finally {
      paths.fs.delete(snapshot);
    }
  }

  void _scheduleCloudSync() {
    if (_disposed || !config.cloudConnected || !config.cloudAutoSync) return;
    _cloudSyncTimer?.cancel();
    _cloudSyncTimer = Timer(const Duration(milliseconds: 1200), () {
      _cloudSyncTimer = null;
      if (_disposed) return;
      unawaited(syncCloudNow());
    });
  }

  String _friendlyCloudError(Object error) {
    if (error is CloudSyncException) return error.message;
    if (error is PlatformException) {
      return error.message ?? 'Google sign-in failed (${error.code})';
    }
    final text = error.toString();
    return text.startsWith('Exception: ')
        ? text.substring('Exception: '.length)
        : text;
  }

  List<Map<String, Object?>> get income => List.unmodifiable(_income);
  List<Map<String, Object?>> get expenses => List.unmodifiable(_expenses);
  List<Map<String, Object?>> get wages => List.unmodifiable(_wages);
  List<Map<String, Object?>> get extras => List.unmodifiable(_extras);
  List<Map<String, Object?>> get categories => List.unmodifiable(_categories);
  Map<String, double> get basValues => _basValues;
  List<String> get warnings => _warnings;
  bas.AnnualCheck? get annualCheck => _annualCheck;
  Map<int, double> get quarterNet => _quarterNet;

  /// Expense rows that have a receipt photo stored with them.
  bool hasAttachment(int rowId) => _attachedExpenseIds.contains(rowId);

  // ---- compliance / automation ----------------------------------------
  /// The next BAS lodgment date for the open worksheet.
  automation.BasDeadline? get nextBasDeadline {
    final ws = _worksheet;
    if (ws == null) return null;
    return automation.nextBasDeadline(ws.taxYear);
  }

  /// Repeating bills the app noticed in the ledger.
  List<automation.RecurringExpense> get recurringExpenses =>
      automation.findRecurringExpenses(_expenses);

  /// GST mistakes worth fixing before the BAS is lodged.
  List<automation.GstAnomaly> get gstAnomalies =>
      automation.gstAnomalies(_expenses, gstRate: rules.gstRate);

  List<automation.QuarterCoverage> get quarterCoverage {
    final ws = _worksheet;
    if (ws == null) return const [];
    return automation.quarterCoverage(
      income: _income,
      expenses: _expenses,
      taxYear: ws.taxYear,
    );
  }

  /// GST rate for the open worksheet (stored per file, defaults to 10%).
  double get worksheetGstRate {
    final ws = _worksheet;
    if (ws == null) return rules.gstRate;
    final gst = ws.gst;
    if (gst <= 0) return rules.gstRate;
    return gst <= 1 ? gst : gst / 100;
  }

  /// Categories the built-in chart of accounts would add to this worksheet.
  int get missingPresetCount {
    final ws = _worksheet;
    final db = _db;
    if (ws == null || db == null) return 0;
    final existing = {
      for (final name in categoryNames(CategoryTypes.expense))
        name.toLowerCase(),
    };
    var missing = 0;
    for (final preset in presetsFor(CategoryTypes.expense)) {
      if (!existing.contains(preset.name.toLowerCase())) missing++;
    }
    return missing;
  }

  /// Adds the Australian chart of accounts to the open worksheet.
  int seedChartOfAccounts() {
    final ws = _requireWorksheet();
    final db = _requireDb();
    final added = db.seedPresetCategories(ws);
    _reloadData();
    _scheduleCloudSync();
    return added;
  }

  /// Attaches a photo to a row that already exists.
  void attachReceipt(String kind, int rowId, Uint8List bytes) {
    _guard(() {
      _requireDb().setAttachment(_requireWorksheet(), kind, rowId, bytes);
      _reloadData();
      _scheduleCloudSync();
    });
  }

  /// The photo stored with an expense row, if any.
  Uint8List? attachmentFor(String kind, int rowId) {
    final ws = _worksheet;
    final db = _db;
    if (ws == null || db == null) return null;
    return db.attachment(ws, kind, rowId);
  }

  /// Runs the parser and classifier over OCR text so the review screen has a
  /// complete proposal. Nothing is written until the person confirms.
  ReceiptReviewArgs prepareReceipt({
    required String rawText,
    required Uint8List? imageBytes,
    String imageMime = 'image/jpeg',
    OcrResult? ocr,
    DateTime? now,
  }) {
    final receipt = parseReceipt(rawText, now: now);
    final known = categoryNames(CategoryTypes.expense);
    final history = _db?.merchantHistory() ?? const <Classification>[];
    final suggestion = classifyExpense(
      merchant: receipt.merchant,
      abn: receipt.abn,
      text: rawText,
      amount: receipt.total,
      knownCategories: known,
      history: history,
    );

    final alternatives = <Classification>[];
    for (final name in suggestion.alternatives) {
      final preset = presetByName(name);
      if (preset == null) {
        alternatives.add(Classification(category: name));
      } else {
        alternatives.add(
          Classification(
            category: preset.name,
            categoryType: preset.type,
            expenseType: preset.expenseType,
            incomeType: preset.incomeType,
            includesGst: preset.includesGst,
            confidence: 0.4,
            reason: preset.note,
          ),
        );
      }
    }

    Map<String, Object?>? duplicate;
    if (_db != null &&
        _worksheet != null &&
        receipt.date != null &&
        receipt.total != null &&
        receipt.total! > 0) {
      duplicate = _db!.findDuplicateExpense(
        _worksheet!,
        date: receipt.date!,
        amount: receipt.total!,
        category: suggestion.category,
      );
    }

    final hints = automation.receiptHints(
      merchant: receipt.merchant,
      amount: receipt.total,
      category: suggestion.category,
      expenseType: suggestion.expenseType,
      hasImage: imageBytes != null,
      taxYear: _worksheet?.taxYear ?? 0,
    );

    return ReceiptReviewArgs(
      receipt: receipt,
      ocr: ocr,
      imageBytes: imageBytes,
      imageMime: imageMime,
      suggestion: suggestion,
      alternatives: alternatives,
      knownCategories: known,
      gstRate: worksheetGstRate,
      duplicate: duplicate,
      hints: hints,
    );
  }

  /// Saves a confirmed receipt as an expense and remembers the merchant.
  /// Returns the new row id, or null when it could not be added.
  int? addExpenseFromReceipt(
    ReceiptDecision decision, {
    Uint8List? image,
    String? merchant,
  }) {
    int? rowId;
    _guard(() {
      final ws = _requireWorksheet();
      final db = _requireDb();
      rowId = db.addTransaction(ws, 'expenses', {
        'entry_date': bas.isoDate(decision.date),
        'expense_category': decision.category,
        'expense_type': decision.expenseType,
        'amount': decision.amount,
        'business_use': decision.businessUse,
        'notes': decision.notes,
        if (decision.gst != null) 'gst_override': decision.gst,
      });
      if (image != null && decision.attachImage) {
        db.setAttachment(ws, 'expenses', rowId!, image);
      }
      final name = (merchant ?? '').trim();
      if (name.isNotEmpty) {
        db.rememberMerchant(
          merchant: name,
          category: decision.category,
          expenseType: decision.expenseType,
          includesGst: !ExpenseTypes.noGstCredit(decision.expenseType),
          businessUse: decision.businessUse,
        );
      }
      _reloadData();
      _scheduleCloudSync();
    });
    return rowId;
  }

  /// Deletes an expense and its stored photo.
  void deleteExpenseWithAttachment(int rowId) {
    _guard(() {
      final db = _requireDb();
      final ws = _requireWorksheet();
      db.setAttachment(ws, 'expenses', rowId, null);
      db.deleteTransaction(ws, 'expenses', rowId);
      _reloadData();
      _scheduleCloudSync();
    });
  }

  bool get hasWorksheet => _worksheet != null && _db != null;
  bool get needsSetup => _worksheets.isEmpty;
  String? get lastBackupPath => _db?.lastBackupPath;

  int get currentTaxYear =>
      DateTime.now().month >= 7 ? DateTime.now().year + 1 : DateTime.now().year;

  int? get currentQuarter {
    if (_worksheet == null) return null;
    return bas.quarterOf(DateTime.now(), _worksheet!.taxYear);
  }

  List<Map<String, Object?>> categoriesOf(String type) => [
    for (final category in _categories)
      if ((category['category_type'] ?? '').toString().toUpperCase() == type)
        category,
  ];

  List<String> categoryNames(String type) {
    final names = <String>[];
    for (final c in categoriesOf(type)) {
      final name = (c['category'] ?? '').toString();
      if (name.isNotEmpty && !names.contains(name)) names.add(name);
    }
    return names;
  }

  List<String> get employeeNames {
    final names = categoryNames('EMPLOYEE');
    for (final row in _wages) {
      final name = (row['employee'] ?? '').toString();
      if (name.isNotEmpty && !names.contains(name)) names.add(name);
    }
    return names;
  }

  // ---- startup ---------------------------------------------------------
  Future<void> init() async {
    config = await AppConfig.load(paths);
    if (fdroidBuild && config.cloudProvider == googleDriveProvider) {
      config.cloudProvider = dropboxProvider;
      if (config.cloudConnected) config.cloudConnected = false;
    }
    _googleAuthConfig =
        _googleAuthOverride ??
        await GoogleAuthConfig.load(legacyClientId: config.googleClientId);
    _dropboxAuthConfig =
        _dropboxAuthOverride ?? await DropboxAuthConfig.load();
    if (config.cloudAccount.isNotEmpty) {
      _cloudEmail = config.cloudAccount;
    }
    rules = await _rulesRepository.load();

    // Markers saved by older versions belong to the file that was open then.
    if (config.cloudLastRemoteTime != null ||
        config.cloudLastLocalHash != null) {
      config.cloudSyncedFile ??= config.activeFile;
    }

    final files = paths.dataFiles();
    var target = config.activeFile;
    if (target == null || !paths.fs.exists(target)) {
      target = files.isEmpty ? null : files.first.path;
    }
    if (target != null) {
      try {
        _open(target);
      } catch (error) {
        _lastError = _friendlyError(error);
      }
    }
    _initialised = true;
    notifyListeners();
    if (_autoCheckRulesOnStartup) {
      unawaited(_checkRulesOnStartup());
    }
    if (config.cloudConnected) {
      unawaited(_restoreCloudSession());
    }
  }

  Future<void> _checkRulesOnStartup() async {
    try {
      await checkRulesForUpdates();
    } catch (_) {
      // Offline or a bad response must never stop the app from opening. The
      // failure is recorded in rulesCheckStatus for Settings/BAS to show.
    }
  }

  String _friendlyError(Object error) {
    if (error is InvalidQbsException) return error.message;
    return error.toString();
  }

  void clearError() {
    _lastError = null;
    notifyListeners();
  }

  // ---- opening files ---------------------------------------------------
  void _open(String path) {
    final opened = QbsDatabase.open(
      path,
      readOnly: false,
      backupsDir: paths.backupsDir,
      fs: paths.fs,
    );
    _db?.close();
    _db = opened;
    // A conflict describes one ledger; do not apply its answer to another.
    if (_activePath != path) _pendingCloudConflict = null;
    _activePath = path;
    _worksheets = opened.worksheets();

    Worksheet? chosen;
    if (_worksheets.isNotEmpty) {
      final remembered = config.worksheetBasName;
      for (final candidate in _worksheets) {
        if (candidate.basName == remembered) chosen = candidate;
      }
      chosen ??= _worksheets.reduce((a, b) => a.taxYear >= b.taxYear ? a : b);
    }
    _worksheet = chosen;
    _selectedQuarter = _defaultQuarter(chosen);
    _reloadData(notify: false);

    config
      ..activeFile = path
      ..worksheetBasName = chosen?.basName
      ..lastQuarter = _selectedQuarter;
    config.save(paths);
  }

  int _defaultQuarter(Worksheet? ws) {
    if (ws == null) return 0;
    final nowQuarter = bas.quarterOf(DateTime.now(), ws.taxYear);
    if (nowQuarter != null) return nowQuarter;
    if (config.lastQuarter >= 1 &&
        config.lastQuarter <= 4 &&
        config.activeFile == _activePath) {
      return config.lastQuarter;
    }
    return 0;
  }

  void openFile(String path) {
    _guard(() {
      _open(path);
      _lastError = null;
      notifyListeners();
    });
  }

  void openWorksheet(Worksheet ws) {
    _worksheet = ws;
    _selectedQuarter = _defaultQuarter(ws);
    config
      ..worksheetBasName = ws.basName
      ..lastQuarter = _selectedQuarter;
    config.save(paths);
    _reloadData();
  }

  void setQuarter(int quarter) {
    if (quarter < 0 || quarter > 4) return;
    _selectedQuarter = quarter;
    config.lastQuarter = quarter;
    config.save(paths);
    _reloadData();
  }

  // ---- first run / worksheets ------------------------------------------
  Future<void> createFirstWorksheet({
    required String businessName,
    required String abn,
    required int taxYear,
    required double gst,
    bool copyCategories = true,
  }) async {
    var target = paths.defaultQbsPath;
    if (paths.fs.exists(target)) {
      target = paths.uniqueDataPath('OpenAusBAS.qbs');
    }
    final db = QbsDatabase.open(
      target,
      readOnly: false,
      backupsDir: paths.backupsDir,
      fs: paths.fs,
    );
    try {
      final first = db.createWorksheet(
        businessName: businessName,
        abn: abn,
        taxYear: taxYear,
        gst: gst,
        copyCategories: copyCategories,
      );
      // A brand new file starts with the full Australian chart of accounts;
      // categories already copied from a previous year are left alone.
      if (copyCategories) db.seedPresetCategories(first);
    } finally {
      db.close();
    }
    config.onboardingComplete = true;
    _open(target);
    _lastError = null;
    notifyListeners();
    _scheduleCloudSync();
  }

  Worksheet createWorksheet({
    required String businessName,
    required String abn,
    required int taxYear,
    required double gst,
    bool copyCategories = true,
  }) {
    final db = _requireDb();
    final created = db.createWorksheet(
      businessName: businessName,
      abn: abn,
      taxYear: taxYear,
      gst: gst,
      copyCategories: copyCategories,
    );
    if (copyCategories) db.seedPresetCategories(created);
    _worksheets = db.worksheets();
    openWorksheet(created);
    _scheduleCloudSync();
    return created;
  }

  Worksheet duplicateWorksheet(Worksheet ws) {
    final db = _requireDb();
    final created = db.duplicateWorksheet(ws);
    _worksheets = db.worksheets();
    openWorksheet(created);
    _scheduleCloudSync();
    return created;
  }

  void deleteWorksheet(Worksheet ws) {
    final db = _requireDb();
    db.deleteWorksheet(ws);
    _worksheets = db.worksheets();
    if (_worksheets.isEmpty) {
      _worksheet = null;
      _income = [];
      _expenses = [];
      _wages = [];
      _extras = [];
      _categories = [];
      _basValues = {};
      _warnings = [];
      _annualCheck = null;
      notifyListeners();
      _scheduleCloudSync();
      return;
    }
    final next = _worksheets.reduce((a, b) => a.taxYear >= b.taxYear ? a : b);
    openWorksheet(next);
    _scheduleCloudSync();
  }

  // ---- importing / switching / deleting files --------------------------
  /// Returns the number of worksheets found in the imported file.
  int importQbs(Uint8List bytes, String fileName) {
    final fs = paths.fs;
    final temp = paths.tempFile(
      'import-${DateTime.now().microsecondsSinceEpoch}.qbs',
    );
    try {
      fs.writeBytes(temp, bytes);
      final found = QbsDatabase.inspect(fs, temp);
      final destination = paths.uniqueDataPath(
        fileName.isEmpty ? 'Imported.qbs' : fileName,
      );
      fs.writeBytes(destination, bytes);
      openFile(destination);
      _scheduleCloudSync();
      return found.length;
    } finally {
      fs.delete(temp);
    }
  }

  String createBackupNow() {
    final db = _requireDb();
    return db.backup();
  }

  List<AppFile> backups() => paths.backupFiles();
  List<AppFile> dataFiles() => paths.dataFiles();

  void restoreBackup(AppFile backup) {
    final db = _requireDb();
    final active = _activePath;
    if (active == null) throw StateError('No data file is open');
    final fs = paths.fs;
    // Refuse a damaged backup before anything is touched.
    QbsDatabase.inspect(fs, backup.path);
    // Keep a safety copy of what is being replaced.
    final safety = joinPath(
      paths.backupsDir,
      '${_stem(active)}-before-restore-'
      '${DateTime.now().millisecondsSinceEpoch}.qbs',
    );
    db.backup();
    db.close();
    _db = null;
    try {
      fs.copy(active, safety);
      fs.externalWrite(safety);
      fs.copy(backup.path, active);
      _open(active);
    } catch (_) {
      if (fs.exists(safety)) fs.copy(safety, active);
      _open(active);
      rethrow;
    }
    _lastError = null;
    notifyListeners();
    _scheduleCloudSync();
  }

  void deleteDataFile(AppFile file) {
    final isActive = file.path == _activePath;
    if (isActive) {
      _db?.close();
      _db = null;
      _activePath = null;
      _worksheet = null;
      _worksheets = [];
    }
    paths.fs.delete(file.path);
    _deletedFiles++;
    _deletedPathSeq[file.path] = _deletedFiles;
    if (file.path == config.cloudSyncedFile) {
      // A later file may reuse this name; it must not inherit the markers.
      _forgetSyncMarkers();
      unawaited(config.save(paths));
    }
    if (isActive) {
      final remaining = paths.dataFiles();
      if (remaining.isNotEmpty) {
        _open(remaining.first.path);
      } else {
        _income = [];
        _expenses = [];
        _wages = [];
        _extras = [];
        _categories = [];
        _basValues = {};
      }
      config.activeFile = _activePath;
      config.save(paths);
    }
    notifyListeners();
    _scheduleCloudSync();
  }

  String _stem(String path) {
    final name = path.split('/').last;
    final dot = name.lastIndexOf('.');
    return dot > 0 ? name.substring(0, dot) : name;
  }

  // ---- transactions ----------------------------------------------------
  Map<String, Object?>? findDuplicateTransaction(
    String kind,
    Map<String, Object?> data, {
    int? excludeId,
  }) {
    return _requireDb().findDuplicateTransaction(
      _requireWorksheet(),
      kind,
      data,
      excludeId: excludeId,
    );
  }

  Map<String, Object?>? findDuplicateCategory({
    required String name,
    required String categoryType,
    int? excludeRowId,
  }) {
    return _requireDb().findDuplicateCategory(
      _requireWorksheet(),
      name: name,
      categoryType: categoryType,
      excludeRowId: excludeRowId,
    );
  }

  String? addTransaction(String kind, Map<String, Object?> data) {
    _guard(() {
      _requireDb().addTransaction(_requireWorksheet(), kind, data);
      _reloadData();
    });
    _scheduleCloudSync();
    return _db?.lastBackupPath;
  }

  void updateTransaction(String kind, int rowId, Map<String, Object?> data) {
    _guard(() {
      _requireDb().updateTransaction(_requireWorksheet(), kind, rowId, data);
      _reloadData();
    });
    _scheduleCloudSync();
  }

  void deleteTransaction(String kind, int rowId) {
    _guard(() {
      _requireDb().deleteTransaction(_requireWorksheet(), kind, rowId);
      _reloadData();
    });
    _scheduleCloudSync();
  }

  /// Deletes several rows with a single backup.
  void deleteTransactions(String kind, List<int> rowIds) {
    _guard(() {
      _requireDb().deleteTransactions(_requireWorksheet(), kind, rowIds);
      _reloadData();
    });
    _scheduleCloudSync();
  }

  /// Applies the same [data] to several rows of one kind (batch edit).
  void updateTransactions(
    String kind,
    List<int> rowIds,
    Map<String, Object?> data,
  ) {
    _guard(() {
      final db = _requireDb();
      final ws = _requireWorksheet();
      for (final rowId in rowIds) {
        db.updateTransaction(ws, kind, rowId, data);
      }
      _reloadData();
    });
    _scheduleCloudSync();
  }

  void addCategory(Map<String, Object?> data) {
    _guard(() {
      _requireDb().addCategory(_requireWorksheet(), data);
      _reloadData();
    });
    _scheduleCloudSync();
  }

  int updateCategory(int rowId, Map<String, Object?> data) {
    var updated = 0;
    _guard(() {
      updated = _requireDb().updateCategory(_requireWorksheet(), rowId, data);
      _reloadData();
    });
    _scheduleCloudSync();
    return updated;
  }

  void deleteCategory(int rowId) {
    _guard(() {
      _requireDb().deleteCategory(_requireWorksheet(), rowId);
      _reloadData();
    });
    _scheduleCloudSync();
  }

  double extraValue(String label, int quarter) {
    if (_db == null || _worksheet == null) return 0;
    return _db!.extraAmount(_worksheet!, label, quarter);
  }

  void saveExtras(int quarter, Map<String, double> values) {
    _guard(() {
      final db = _requireDb();
      final ws = _requireWorksheet();
      values.forEach((label, amount) {
        db.setExtra(ws, label, quarter, amount);
      });
      _reloadData();
    });
    _scheduleCloudSync();
  }

  // ---- derived data ----------------------------------------------------
  void _reloadData({bool notify = true}) {
    final ws = _worksheet;
    final db = _db;
    if (ws == null || db == null) {
      _income = [];
      _expenses = [];
      _wages = [];
      _extras = [];
      _categories = [];
      _basValues = {};
      _warnings = [];
      _annualCheck = null;
      _quarterNet = {1: 0, 2: 0, 3: 0, 4: 0};
      _attachedExpenseIds = {};
      if (notify) notifyListeners();
      return;
    }

    _income = db.transactions(ws, 'income');
    _expenses = db.transactions(ws, 'expenses');
    _attachedExpenseIds = db.rowsWithAttachments(ws, 'expenses');
    _wages = db.transactions(ws, 'wages');
    _extras = db.transactions(ws, 'extras');
    _categories = db.transactions(ws, 'categories');

    _basValues = bas.computeBas(
      income: _income,
      expenses: _expenses,
      wages: _wages,
      extras: _extras,
      fyEnd: ws.taxYear,
      quarter: _selectedQuarter == 0 ? null : _selectedQuarter,
    );
    _quarterNet = {
      for (final q in [1, 2, 3, 4])
        q: bas.computeBas(
          income: _income,
          expenses: _expenses,
          wages: _wages,
          extras: _extras,
          fyEnd: ws.taxYear,
          quarter: q,
        )['9']!,
    };
    _annualCheck = bas.annualCheck(
      income: _income,
      expenses: _expenses,
      wages: _wages,
      extras: _extras,
      fyEnd: ws.taxYear,
    );

    final warnings = bas.dataWarnings(
      income: _income,
      expenses: _expenses,
      wages: _wages,
      fyEnd: ws.taxYear,
    );
    _annualCheck!.differences.forEach((key, difference) {
      warnings.add(
        'annual vs quarters: $key differs by ${difference.toStringAsFixed(2)}',
      );
    });
    _warnings = warnings;

    if (notify) notifyListeners();
  }

  ({double amount, double rate})? get superEstimate {
    if (_worksheet == null) return null;
    return bas.superEstimate(
      wages: _wages,
      fyEnd: _worksheet!.taxYear,
      rules: rules,
    );
  }

  String basSummary() {
    final ws = _requireWorksheet();
    return reports.basSummaryText(
      businessName: ws.businessName,
      abn: ws.abn,
      fyEnd: ws.taxYear,
      quarter: _selectedQuarter == 0 ? null : _selectedQuarter,
      values: _basValues,
    );
  }

  // ---- rates / theme ---------------------------------------------------
  Future<bool> checkRulesForUpdates({
    void Function(int received, int total)? onProgress,
  }) async {
    final existing = _rulesCheckFuture;
    if (existing != null) return existing;
    final future = _runRulesCheck(onProgress);
    _rulesCheckFuture = future;
    try {
      return await future;
    } finally {
      _rulesCheckFuture = null;
    }
  }

  Future<bool> _runRulesCheck(
    void Function(int received, int total)? onProgress,
  ) async {
    _busy = true;
    _rulesCheckStatus = RulesCheckStatus.checking;
    _rulesReceived = 0;
    _rulesTotal = 0;
    _rulesCheckError = null;
    notifyListeners();
    try {
      final updated = await _rulesRepository.checkForUpdate(
        onProgress: (received, total) {
          _rulesReceived = received;
          _rulesTotal = total;
          if (!_disposed) notifyListeners();
          onProgress?.call(received, total);
        },
      );
      rules = await _rulesRepository.load();
      _rulesCheckStatus = updated
          ? RulesCheckStatus.updated
          : RulesCheckStatus.upToDate;
      _rulesLastCheckedAt = DateTime.now();
      return updated;
    } catch (error) {
      _rulesCheckStatus = RulesCheckStatus.failed;
      _rulesCheckError = _friendlyRulesError(error);
      rethrow;
    } finally {
      _busy = false;
      if (!_disposed) notifyListeners();
    }
  }

  String _friendlyRulesError(Object error) {
    if (error is TimeoutException) {
      return 'Timed out contacting the rates server. Check your connection and try again.';
    }
    if (error is FormatException) return error.message;
    var text = error.toString();
    for (final prefix in [
      'Exception: ',
      'SocketException: ',
      'HttpException: ',
      'ClientException: ',
    ]) {
      if (text.startsWith(prefix)) text = text.substring(prefix.length);
    }
    return text.isEmpty ? 'Unknown error' : text;
  }

  void setThemeMode(ThemeMode mode) {
    config.themeMode = switch (mode) {
      ThemeMode.light => 'light',
      ThemeMode.dark => 'dark',
      ThemeMode.system => 'system',
    };
    config.save(paths);
    notifyListeners();
  }

  // ---- helpers ---------------------------------------------------------
  QbsDatabase _requireDb() {
    final db = _db;
    if (db == null) throw StateError('No .qbs file is open');
    return db;
  }

  Worksheet _requireWorksheet() {
    final ws = _worksheet;
    if (ws == null) throw StateError('No worksheet is open');
    return ws;
  }

  void _guard(void Function() action) {
    try {
      action();
      _lastError = null;
    } catch (error) {
      _lastError = _friendlyError(error);
      notifyListeners();
      rethrow;
    }
  }

  @override
  void dispose() {
    _disposed = true;
    _cloudSyncTimer?.cancel();
    _cloudSyncTimer = null;
    _soundService.dispose();
    _db?.close();
    super.dispose();
  }
}
