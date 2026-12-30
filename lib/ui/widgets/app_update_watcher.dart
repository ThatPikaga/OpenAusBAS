import 'dart:async';

import 'package:material_ui/material_ui.dart';

import '../../data/platform/web_app.dart';
import '../../services/app_update.dart';

typedef AppUpdateCheck = Future<AppRelease?> Function();
typedef AppUpdateApply = Future<void> Function();

/// Checks for a newly deployed web build on launch, resume and periodically,
/// and asks the person whether to update. Native builds do nothing.
class AppUpdateWatcher extends StatefulWidget {
  final Widget child;
  final AppUpdateCheck? check;
  final AppUpdateApply? apply;
  final Duration? checkInterval;

  const AppUpdateWatcher({
    super.key,
    required this.child,
    this.check,
    this.apply,
    this.checkInterval = const Duration(minutes: 5),
  });

  @override
  State<AppUpdateWatcher> createState() => _AppUpdateWatcherState();
}

class _AppUpdateWatcherState extends State<AppUpdateWatcher>
    with WidgetsBindingObserver {
  Timer? _timer;
  bool _checking = false;
  bool _dialogOpen = false;
  String? _dismissedKey;

  bool get _enabled => widget.check != null || webAppHosted;

  @override
  void initState() {
    super.initState();
    if (!_enabled) return;
    WidgetsBinding.instance.addObserver(this);
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) _check();
    });
    final interval = widget.checkInterval;
    if (interval != null) {
      _timer = Timer.periodic(interval, (_) => _check());
    }
  }

  @override
  void dispose() {
    _timer?.cancel();
    if (_enabled) WidgetsBinding.instance.removeObserver(this);
    super.dispose();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed) _check();
  }

  Future<void> _check() async {
    if (!_enabled || _checking || _dialogOpen || !mounted) return;
    _checking = true;
    AppRelease? release;
    try {
      release = await (widget.check ?? checkForDeployedUpdate)();
    } catch (_) {
      release = null;
    } finally {
      _checking = false;
    }
    if (!mounted || release == null) return;
    if (_dismissedKey == release.key) return;
    await _showPrompt(release);
  }

  Future<void> _showPrompt(AppRelease release) async {
    if (_dialogOpen || !mounted) return;
    _dialogOpen = true;
    bool? update;
    try {
      update = await showDialog<bool>(
        context: context,
        barrierDismissible: false,
        builder: (ctx) => AlertDialog(
          key: const Key('app-update-dialog'),
          title: const Text('New version available'),
          content: Text(
            'OpenAusBAS ${release.version} (build ${release.build}) is ready. '
            'Update now to load the new version.',
          ),
          actions: [
            TextButton(
              key: const Key('app-update-later'),
              onPressed: () => Navigator.of(ctx).pop(false),
              child: const Text('Later'),
            ),
            FilledButton(
              key: const Key('app-update-now'),
              onPressed: () => Navigator.of(ctx).pop(true),
              child: const Text('Update'),
            ),
          ],
        ),
      );
    } finally {
      _dialogOpen = false;
    }
    if (!mounted) return;
    if (update == true) {
      try {
        await (widget.apply ?? applyDeployedUpdate)();
      } catch (_) {
        // Never let an update failure take down the app.
      }
    } else if (update == false) {
      _dismissedKey = release.key;
    }
  }

  @override
  Widget build(BuildContext context) => widget.child;
}
