import 'package:material_ui/material_ui.dart';

import '../../data/app_controller.dart';

/// Watches [AppController] and shows the conflict chooser whenever a cloud
/// sync finds that both this device and Google Drive changed.
class CloudConflictPrompt extends StatefulWidget {
  final AppController controller;
  final Widget child;

  const CloudConflictPrompt({
    super.key,
    required this.controller,
    required this.child,
  });

  @override
  State<CloudConflictPrompt> createState() => _CloudConflictPromptState();
}

class _CloudConflictPromptState extends State<CloudConflictPrompt> {
  bool _dialogOpen = false;

  @override
  void initState() {
    super.initState();
    widget.controller.addListener(_onControllerChanged);
    WidgetsBinding.instance.addPostFrameCallback((_) => _maybeShowDialog());
  }

  @override
  void didUpdateWidget(CloudConflictPrompt oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.controller != widget.controller) {
      oldWidget.controller.removeListener(_onControllerChanged);
      widget.controller.addListener(_onControllerChanged);
      _maybeShowDialog();
    }
  }

  @override
  void dispose() {
    widget.controller.removeListener(_onControllerChanged);
    super.dispose();
  }

  void _onControllerChanged() {
    _maybeShowDialog();
  }

  void _maybeShowDialog() {
    if (!mounted || _dialogOpen) return;
    if (widget.controller.pendingCloudConflict == null) return;
    _dialogOpen = true;
    WidgetsBinding.instance.addPostFrameCallback((_) async {
      if (!mounted) {
        _dialogOpen = false;
        return;
      }
      if (widget.controller.pendingCloudConflict == null) {
        _dialogOpen = false;
        return;
      }
      await showDialog<void>(
        context: context,
        barrierDismissible: false,
        builder: (dialogContext) => PopScope(
          canPop: false,
          child: CloudConflictDialog(controller: widget.controller),
        ),
      );
      _dialogOpen = false;
    });
  }

  @override
  Widget build(BuildContext context) => widget.child;
}

/// Dialog asking which copy to keep when this device and Google Drive both
/// changed since the last sync.
class CloudConflictDialog extends StatelessWidget {
  final AppController controller;

  const CloudConflictDialog({super.key, required this.controller});

  Future<void> _resolve(BuildContext context, bool useLocalDevice) async {
    await controller.resolveCloudConflict(useLocalDevice);
    if (!context.mounted) return;
    if (controller.pendingCloudConflict == null) {
      Navigator.of(context).pop();
    }
  }

  void _notNow(BuildContext context) {
    controller.dismissCloudConflict();
    Navigator.of(context).pop();
  }

  static String _modified(DateTime? time) {
    if (time == null) return 'last modified unknown';
    final local = time.toLocal();
    String two(int value) => value.toString().padLeft(2, '0');
    return 'last modified ${local.day}/${local.month}/${local.year} '
        '${two(local.hour)}:${two(local.minute)}';
  }

  static String _size(int? bytes) {
    if (bytes == null) return '';
    if (bytes < 1024) return '$bytes B';
    if (bytes < 1024 * 1024) return '${(bytes / 1024).toStringAsFixed(1)} KB';
    return '${(bytes / (1024 * 1024)).toStringAsFixed(1)} MB';
  }

  static String _detailLine(String label, DateTime? modified, int? size) {
    final sizeText = _size(size);
    return '$label: ${_modified(modified)}'
        '${sizeText.isEmpty ? '' : ' · $sizeText'}';
  }

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: controller,
      builder: (context, _) {
        final conflict = controller.pendingCloudConflict;
        if (conflict == null) return const SizedBox.shrink();
        final busy = controller.cloudBusy;
        final error = controller.cloudError;
        final provider = controller.cloudProviderLabel;
        return AlertDialog(
          key: const Key('cloud-conflict-dialog'),
          title: const Text('Sync conflict'),
          content: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  'Both this device and $provider have changed since the '
                  'last sync. Choose which copy to keep.',
                ),
                const SizedBox(height: 12),
                Text(
                  _detailLine(
                    'This device',
                    conflict.localModified,
                    conflict.localSize,
                  ),
                  style: Theme.of(context).textTheme.bodySmall,
                ),
                const SizedBox(height: 4),
                Text(
                  _detailLine(
                    provider,
                    conflict.remoteModified,
                    conflict.remoteSize,
                  ),
                  style: Theme.of(context).textTheme.bodySmall,
                ),
                const SizedBox(height: 12),
                const Text(
                  'The copy you do not keep is saved in backups/ first, with a '
                  'timestamped conflict filename.',
                ),
                if (busy) ...[
                  const SizedBox(height: 12),
                  const LinearProgressIndicator(),
                ],
                if (error != null) ...[
                  const SizedBox(height: 12),
                  Text(
                    error,
                    style: TextStyle(
                      color: Theme.of(context).colorScheme.error,
                    ),
                  ),
                ],
              ],
            ),
          ),
          actions: [
            TextButton(
              key: const Key('cloud-conflict-not-now'),
              onPressed: busy ? null : () => _notNow(context),
              child: const Text('Not now'),
            ),
            OutlinedButton(
              key: const Key('cloud-conflict-use-google-drive'),
              onPressed: busy ? null : () => _resolve(context, false),
              child: Text('Use $provider'),
            ),
            FilledButton(
              key: const Key('cloud-conflict-use-device'),
              onPressed: busy ? null : () => _resolve(context, true),
              child: const Text('Use this device'),
            ),
          ],
        );
      },
    );
  }
}
