import 'package:material_ui/material_ui.dart';

import '../../data/app_controller.dart';
import '../../data/platform/fs.dart';
import '../../data/demo_data.dart';
import '../import_export.dart';
import '../theme/app_theme.dart';
import '../widgets/common.dart';
import 'worksheet_setup_page.dart';

/// First run: introduce the app, then create a new `.qbs` or import one.
class OnboardingScreen extends StatefulWidget {
  final AppController controller;

  const OnboardingScreen({super.key, required this.controller});

  @override
  State<OnboardingScreen> createState() => _OnboardingScreenState();
}

class _OnboardingScreenState extends State<OnboardingScreen> {
  bool _busy = false;

  @override
  Widget build(BuildContext context) {
    final tint = context.tint;
    final scheme = context.scheme;
    return Scaffold(
      body: Stack(
        children: [
          Positioned.fill(
            child: DecoratedBox(
              decoration: BoxDecoration(
                gradient: LinearGradient(
                  begin: Alignment.topCenter,
                  end: Alignment.bottomCenter,
                  colors: [
                    context.isDark ? const Color(0xFF18242A) : const Color(0xFFF5EFE4),
                    Theme.of(context).scaffoldBackgroundColor,
                  ],
                ),
              ),
            ),
          ),
          Positioned(
            top: -110,
            right: -90,
            child: Container(
              width: 300,
              height: 300,
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                gradient: RadialGradient(colors: [
                  scheme.primary.withValues(alpha: context.isDark ? 0.22 : 0.18),
                  scheme.primary.withValues(alpha: 0),
                ]),
              ),
            ),
          ),
          SafeArea(
            child: Center(
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 540),
                child: ListView(
                  padding: const EdgeInsets.fromLTRB(24, 28, 24, 20),
                  children: [
                    Row(
                      children: [
                        Container(
                          width: 58,
                          height: 58,
                          decoration: BoxDecoration(
                            borderRadius: BorderRadius.circular(17),
                            border: Border.all(
                              color: context.isDark
                                  ? tint.basHead
                                  : const Color(0xFFFFFFFF),
                              width: 2,
                            ),
                            boxShadow: [
                              BoxShadow(
                                color: Colors.black.withValues(alpha: 0.13),
                                blurRadius: 18,
                                offset: const Offset(0, 7),
                              ),
                            ],
                          ),
                          child: ClipRRect(
                            borderRadius: BorderRadius.circular(15),
                            child: Image.asset(
                              'assets/branding/icon.png',
                              fit: BoxFit.cover,
                            ),
                          ),
                        ),
                        const SizedBox(width: 12),
                        Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              'OPENAUSBAS',
                              style: context.text.labelSmall!.copyWith(
                                letterSpacing: 2.4,
                                color: scheme.primary,
                                fontWeight: FontWeight.w800,
                              ),
                            ),
                            const SizedBox(height: 3),
                            Text('Australian BAS, on your phone',
                                style: context.text.bodySmall),
                          ],
                        ),
                      ],
                    ),
                    if (widget.controller.lastError != null) ...[
                      const SizedBox(height: 18),
                      WarningBanner(
                        title: 'The last file could not be opened',
                        message: widget.controller.lastError,
                      ),
                    ],
                    const SizedBox(height: 40),
                    Text(
                      'Your BAS,\nin your pocket.',
                      style: context.text.displayMedium!.copyWith(
                        fontSize: 44,
                        height: 1.02,
                        letterSpacing: -1.6,
                      ),
                    ),
                    const SizedBox(height: 16),
                    Text(
                      'Read, edit and check an Australian Business Activity '
                      'Statement straight from your own .qbs file. Local and '
                      'offline by default — no account, no telemetry.',
                      style: context.text.bodyLarge!.copyWith(
                        color: scheme.onSurfaceVariant,
                        height: 1.5,
                      ),
                    ),
                    const SizedBox(height: 30),
                    const _Feature(
                      icon: Icons.folder_outlined,
                      title: 'Your file stays yours',
                      message:
                          'Opens the SQLite .qbs file your BAS software already writes.',
                    ),
                    const _Feature(
                      icon: Icons.calculate_outlined,
                      title: 'ATO rules, worked out',
                      message:
                          'G1, 1A, 1B, W1–W5, 5A, 8A, 8B and 9 from your transactions.',
                    ),
                    const _Feature(
                      icon: Icons.wifi_off_rounded,
                      title: 'Works offline',
                      message:
                          'Nothing leaves the device unless you connect optional '
                          'cloud sync (Google Drive, Dropbox or Nextcloud). '
                          'Backups are made before the first edit.',
                    ),
                    const SizedBox(height: 22),
                    Container(
                      padding: const EdgeInsets.all(13),
                      decoration: BoxDecoration(
                        color: tint.warningBg.withValues(alpha: context.isDark ? 0.75 : 0.55),
                        borderRadius: BorderRadius.circular(14),
                      ),
                      child: Row(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Icon(Icons.gavel_outlined,
                              size: 18, color: tint.warningFg),
                          const SizedBox(width: 10),
                          Expanded(
                            child: Text(
                              'OpenAusBAS does not lodge anything and is not tax advice. '
                              'Check every figure against the ATO or your accountant.',
                              style: context.text.bodySmall!.copyWith(
                                color: tint.warningFg,
                                fontSize: 11.5,
                              ),
                            ),
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(height: 28),
                    FilledButton.icon(
                      onPressed: _busy ? null : _startNew,
                      icon: const Icon(Icons.add_circle_outline, size: 20),
                      label: const Text('Start a new BAS file'),
                    ),
                    const SizedBox(height: 10),
                    OutlinedButton.icon(
                      onPressed: _busy ? null : _import,
                      icon: const Icon(Icons.file_open_outlined, size: 20),
                      label: const Text('Import a .qbs file'),
                    ),
                    const SizedBox(height: 6),
                    TextButton.icon(
                      onPressed: _busy ? null : _demo,
                      icon: _busy
                          ? const SizedBox(
                              width: 16,
                              height: 16,
                              child: CircularProgressIndicator(strokeWidth: 2),
                            )
                          : const Icon(Icons.auto_awesome_outlined, size: 18),
                      label: const Text('See it with demo data'),
                    ),
                    const SizedBox(height: 12),
                    Center(
                      child: Text(
                        'Offline only  ·  No lodging  ·  MIT licensed',
                        style: context.text.labelSmall!.copyWith(
                          letterSpacing: 0.6,
                          color: scheme.onSurfaceVariant,
                          fontSize: 9.5,
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }

  Future<void> _startNew() async {
    await Navigator.of(context).push(
      MaterialPageRoute(
        builder: (_) => WorksheetSetupPage(
          controller: widget.controller,
          firstRun: true,
        ),
      ),
    );
  }

  Future<void> _import() async {
    setState(() => _busy = true);
    try {
      final count = await pickAndImportQbs(context, widget.controller);
      if (!mounted) return;
      if (count != null) {
        _toast('Imported $count worksheet${count == 1 ? '' : 's'}');
      }
    } on FsException catch (error) {
      if (mounted) _toast(error.message, isError: true);
    } catch (error) {
      if (mounted) {
        _toast(
          error
              .toString()
              .replaceFirst('InvalidQbsException: ', '')
              .replaceFirst('Exception: ', ''),
          isError: true,
        );
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _demo() async {
    setState(() => _busy = true);
    try {
      await Future<void>.delayed(const Duration(milliseconds: 120));
      final path = DemoData.build(
        widget.controller.paths,
        taxYear: widget.controller.currentTaxYear,
      );
      widget.controller.openFile(path);
      if (!mounted) return;
      _toast('Demo file created — nothing here is real');
    } catch (error) {
      if (mounted) _toast(error.toString(), isError: true);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  void _toast(String message, {bool isError = false}) {
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Text(message),
        backgroundColor:
            isError ? Theme.of(context).colorScheme.error : null,
      ),
    );
  }
}

class _Feature extends StatelessWidget {
  final IconData icon;
  final String title;
  final String message;

  const _Feature({
    required this.icon,
    required this.title,
    required this.message,
  });

  @override
  Widget build(BuildContext context) {
    final scheme = context.scheme;
    return Padding(
      padding: const EdgeInsets.only(bottom: 16),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          IconBadge(
            icon: icon,
            background: scheme.primary.withValues(alpha: context.isDark ? 0.2 : 0.12),
            foreground: scheme.primary,
            size: 40,
          ),
          const SizedBox(width: 13),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(title,
                    style: context.text.titleMedium!.copyWith(fontSize: 14.5)),
                const SizedBox(height: 2),
                Text(message, style: context.text.bodySmall),
              ],
            ),
          ),
        ],
      ),
    );
  }
}
