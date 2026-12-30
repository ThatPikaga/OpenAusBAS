import 'package:material_ui/material_ui.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../core/abn.dart';
import '../../core/app_version.dart';
import '../../data/app_controller.dart';
import '../../data/au_categories.dart';
import '../../data/platform/web_app.dart';
import '../../data/qbs_database.dart';
import '../../receipts/models.dart';
import '../../services/cloud_sync.dart';
import '../../services/sound_service.dart';
import '../exporters.dart';
import '../theme/app_theme.dart';
import '../tutorial/tutorial_keys.dart';
import '../widgets/common.dart';
import 'worksheet_sheets.dart';

class SettingsScreen extends StatefulWidget {
  final AppController controller;
  final VoidCallback? onReplayTutorial;

  const SettingsScreen({
    super.key,
    required this.controller,
    this.onReplayTutorial,
  });

  @override
  State<SettingsScreen> createState() => _SettingsScreenState();
}

class _SettingsScreenState extends State<SettingsScreen> {
  AppController get controller => widget.controller;
  late final TextEditingController _nextcloudServer;
  late final TextEditingController _nextcloudUser;
  late final TextEditingController _nextcloudPass;

  @override
  void initState() {
    super.initState();
    _nextcloudServer = TextEditingController(
      text: controller.config.nextcloudServer,
    );
    _nextcloudUser = TextEditingController(
      text: controller.config.nextcloudUsername,
    );
    _nextcloudPass = TextEditingController();
  }

  @override
  void dispose() {
    _nextcloudServer.dispose();
    _nextcloudUser.dispose();
    _nextcloudPass.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: controller,
      builder: (context, _) {
        final ws = controller.worksheet;
        return Scaffold(
          appBar: AppBar(title: const Text('Settings')),
          body: SingleChildScrollView(
            padding: const EdgeInsets.fromLTRB(16, 8, 16, 30),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                if (ws != null) ...[
                  const SectionHeading(
                    'Current worksheet',
                    caption: 'Details for the open worksheet',
                  ),
                  _worksheetCard(context, ws),
                ],
                const SectionHeading(
                  'Data',
                  caption: 'Everything stays on this phone',
                ),
                _settingsCard(
                  context,
                  children: [
                    _tile(
                      context,
                      icon: Icons.folder_outlined,
                      title: 'Data files',
                      subtitle:
                          '${controller.dataFiles().length} .qbs file${controller.dataFiles().length == 1 ? '' : 's'} in the app',
                      onTap: () => showDataFilesSheet(context, controller),
                    ),
                    _tile(
                      context,
                      icon: Icons.history,
                      title: 'Backups',
                      subtitle: 'Made automatically before the first change',
                      trailing: Text(
                        '${controller.backups().length}',
                        style: context.text.bodySmall,
                      ),
                      onTap: () => showBackupsSheet(context, controller),
                    ),
                    _tile(
                      context,
                      icon: Icons.ios_share,
                      title: 'Share a copy of this file',
                      subtitle: 'For your accountant, or another device',
                      onTap: () => shareQbsCopy(controller),
                    ),
                    KeyedSubtree(
                      key: TutorialKeys.settingsDataHealth,
                      child: _tile(
                        context,
                        icon: Icons.vaccines_outlined,
                        title: 'Data health',
                        subtitle: controller.warnings.isEmpty
                            ? 'No problems found'
                            : '${controller.warnings.length} note${controller.warnings.length == 1 ? '' : 's'} to check',
                        trailing: Icon(
                          controller.warnings.isEmpty
                              ? Icons.check_circle_outline
                              : Icons.warning_amber_rounded,
                          size: 20,
                          color: controller.warnings.isEmpty
                              ? context.tint.ok
                              : context.tint.warningFg,
                        ),
                        onTap: () => showDataHealthSheet(context, controller),
                      ),
                    ),
                  ],
                ),
                const SectionHeading(
                  'Cloud backup',
                  caption:
                      'Optional Google Drive, Dropbox or Nextcloud sync between your phone and desktop',
                ),
                _cloudCard(context),
                if (ws != null) ...[
                  const SectionHeading(
                    'Categories',
                    caption: 'The Australian chart of accounts',
                  ),
                  _chartOfAccountsCard(context, ws),
                ],
                const SectionHeading(
                  'Appearance',
                  caption: 'System, light or dark, and sound effects',
                ),
                KeyedSubtree(
                  key: TutorialKeys.settingsAppearance,
                  child: SectionCard(
                    padding: const EdgeInsets.all(12),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      children: [
                        SegmentedButton<ThemeMode>(
                          segments: const [
                            ButtonSegment(
                              value: ThemeMode.system,
                              label: Text('System'),
                              icon: Icon(
                                Icons.brightness_auto_outlined,
                                size: 17,
                              ),
                            ),
                            ButtonSegment(
                              value: ThemeMode.light,
                              label: Text('Light'),
                              icon: Icon(Icons.light_mode_outlined, size: 17),
                            ),
                            ButtonSegment(
                              value: ThemeMode.dark,
                              label: Text('Dark'),
                              icon: Icon(Icons.dark_mode_outlined, size: 17),
                            ),
                          ],
                          selected: {controller.themeMode},
                          showSelectedIcon: false,
                          onSelectionChanged: (value) =>
                              controller.setThemeMode(value.first),
                        ),
                        const SizedBox(height: 14),
                        Divider(
                          height: 1,
                          color: context.scheme.outlineVariant,
                        ),
                        SwitchListTile.adaptive(
                          key: const Key('sound-effects-toggle'),
                          value: controller.soundEffectsEnabled,
                          onChanged: (value) {
                            controller.setSoundEffects(value);
                            if (value) controller.playSound(AppSound.success);
                          },
                          contentPadding: EdgeInsets.zero,
                          title: Text(
                            'Sound effects',
                            style: context.text.bodyMedium!.copyWith(
                              fontWeight: FontWeight.w600,
                              fontSize: 13.5,
                            ),
                          ),
                          subtitle: Text(
                            'Subtle taps and chimes when you save or delete',
                            style: context.text.bodySmall!.copyWith(
                              fontSize: 11.2,
                            ),
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
                const SectionHeading(
                  'Rates',
                  caption: 'Checked against the OpenAusBAS rules.json table',
                ),
                _ratesCard(context),
                if (webAppHosted) ...[
                  const SectionHeading(
                    'This browser',
                    caption: 'Where your books are kept on the web',
                  ),
                  _webCard(context),
                ],
                const SectionHeading('About'),
                _settingsCard(
                  context,
                  children: [
                    KeyedSubtree(
                      key: TutorialKeys.settingsTutorialTile,
                      child: KeyedSubtree(
                        key: const Key('tutorial-tile'),
                        child: _tile(
                          context,
                          icon: Icons.school_outlined,
                          title: 'Tutorial',
                          subtitle: 'Replay the full in-depth guided tour',
                          onTap: widget.onReplayTutorial ?? () {},
                        ),
                      ),
                    ),
                    _tile(
                      context,
                      icon: Icons.offline_bolt_outlined,
                      title: 'OpenAusBAS ${appVersionText()}',
                      subtitle: 'Only rate checks and optional cloud backup use the network',
                    ),
                    _tile(
                      context,
                      icon: Icons.code,
                      title: 'Open source',
                      subtitle:
                          'MIT licensed · github.com/ThatPikaga/OpenAusBAS',
                      onTap: () => launchUrl(
                        Uri.parse('https://github.com/ThatPikaga/OpenAusBAS'),
                        mode: LaunchMode.externalApplication,
                      ),
                    ),
                    _tile(
                      context,
                      icon: Icons.local_cafe_outlined,
                      title: 'Buy me a coffee',
                      subtitle: 'Support OpenAusBAS · buymeacoffee.com/pikaga',
                      onTap: () => launchUrl(
                        Uri.parse('https://www.buymeacoffee.com/pikaga'),
                        mode: LaunchMode.externalApplication,
                      ),
                    ),
                    _tile(
                      context,
                      icon: Icons.gavel_outlined,
                      title: 'Not tax advice, does not lodge',
                      subtitle:
                          'Check every figure with the ATO or your accountant',
                      onTap: () => _showLegal(context),
                    ),
                    _tile(
                      context,
                      icon: Icons.menu_book_outlined,
                      title: 'ATO BAS guidance',
                      subtitle: 'ato.gov.au · what each label means',
                      onTap: () => launchUrl(
                        Uri.parse(
                          'https://www.ato.gov.au/businesses-and-organisations/preparing-lodging-and-paying/business-activity-statements-bas',
                        ),
                        mode: LaunchMode.externalApplication,
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 18),
                Center(
                  child: Text(
                    'Made for Australian businesses · data stays on your device',
                    style: context.text.bodySmall!.copyWith(fontSize: 10.5),
                  ),
                ),
              ],
            ),
          ),
        );
      },
    );
  }

  Widget _worksheetCard(BuildContext context, dynamic ws) {
    return SectionCard(
      padding: const EdgeInsets.all(14),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              IconBadge(
                icon: Icons.storefront_outlined,
                background: context.tint.sunken,
                foreground: context.scheme.primary,
                size: 34,
              ),
              const SizedBox(width: 10),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      ws.businessName,
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: context.text.bodyMedium!.copyWith(
                        fontSize: 13.5,
                        fontWeight: FontWeight.w700,
                      ),
                    ),
                    const SizedBox(height: 2),
                    Row(
                      children: [
                        if (validAbn(ws.abn)) ...[
                          Icon(
                            Icons.verified_outlined,
                            size: 13,
                            color: context.tint.ok,
                          ),
                          const SizedBox(width: 4),
                        ],
                        Text(
                          abnLine(ws),
                          style: context.text.bodySmall!.copyWith(fontSize: 11),
                        ),
                      ],
                    ),
                  ],
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
          Row(
            children: [
              _headerStat(context, 'Financial year', 'FY ${ws.fy}'),
              _headerStat(
                context,
                'GST rate',
                '${(ws.gst <= 1 ? ws.gst * 100 : ws.gst).toStringAsFixed(ws.gst % 1 == 0 ? 0 : 1)}%',
              ),
              _headerStat(
                context,
                'Rows',
                '${controller.income.length + controller.expenses.length + controller.wages.length}',
              ),
            ],
          ),
        ],
      ),
    );
  }

  Widget _headerStat(BuildContext context, String label, String value) {
    return Expanded(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            label.toUpperCase(),
            style: context.text.labelSmall!.copyWith(
              fontSize: 8.5,
              letterSpacing: 0.6,
            ),
          ),
          const SizedBox(height: 2),
          Text(
            value,
            style: context.text.bodyMedium!.copyWith(
              fontSize: 12.5,
              fontWeight: FontWeight.w700,
            ),
          ),
        ],
      ),
    );
  }

  Widget _webCard(BuildContext context) {
    final origin = webAppOrigin;
    return _settingsCard(
      context,
      children: [
        _tile(
          context,
          icon: webAppStandalone
              ? Icons.check_circle_outline
              : Icons.add_to_home_screen_outlined,
          title: webAppStandalone
              ? 'Running as an installed app'
              : 'Install on this phone',
          subtitle: webAppStandalone
              ? 'Open it from your home screen, works offline'
              : webAppInstallAvailable
              ? 'Add OpenAusBAS to your home screen'
              : 'Use your browser menu → Add to Home screen',
          onTap: () async {
            if (webAppInstallAvailable) {
              final result = await promptWebInstall();
              if (!context.mounted) return;
              ScaffoldMessenger.of(context).showSnackBar(
                SnackBar(
                  content: Text(
                    result == 'accepted'
                        ? 'Installing — look for OpenAusBAS on your home screen'
                        : 'Install dismissed',
                  ),
                ),
              );
            } else {
              await openInstallHelp();
            }
          },
        ),
        _tile(
          context,
          icon: Icons.storage_outlined,
          title: 'Stored in this browser',
          subtitle: origin == null
              ? 'Your .qbs files live in this site\'s storage'
              : '$origin — clearing site data deletes your books',
          onTap: () => showDataFilesSheet(context, controller),
        ),
      ],
    );
  }

  Widget _chartOfAccountsCard(BuildContext context, Worksheet ws) {
    final missing = controller.missingPresetCount;
    final total = presetsFor(CategoryTypes.expense).length;
    return SectionCard(
      padding: const EdgeInsets.fromLTRB(15, 13, 15, 13),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            children: [
              Icon(Icons.playlist_add_check, size: 19, color: context.tint.bas),
              const SizedBox(width: 10),
              Expanded(
                child: Text(
                  missing == 0
                      ? 'All $total expense categories are in this file'
                      : 'Add more Australian categories ($missing available)',
                  style: context.text.bodySmall!.copyWith(
                    fontSize: 12.5,
                    fontWeight: FontWeight.w700,
                    color: context.scheme.onSurface,
                  ),
                ),
              ),
            ],
          ),
          const SizedBox(height: 6),
          Text(
            'Fuel, tools, tolls, bank fees, insurance, home office and the rest — '
            'each with the right GST treatment for the BAS.',
            style: context.text.bodySmall!.copyWith(
              fontSize: 11.5,
              height: 1.35,
            ),
          ),
          if (missing > 0) ...[
            const SizedBox(height: 10),
            FilledButton.tonalIcon(
              onPressed: () {
                final added = controller.seedChartOfAccounts();
                ScaffoldMessenger.of(context).showSnackBar(
                  SnackBar(
                    content: Text(
                      added == 0
                          ? 'Nothing to add — the file is already up to date'
                          : 'Added $added categor${added == 1 ? 'y' : 'ies'}',
                    ),
                  ),
                );
              },
              icon: const Icon(Icons.add, size: 18),
              label: Text(
                'Add $missing categor${missing == 1 ? 'y' : 'ies'}',
              ),
            ),
          ],
        ],
      ),
    );
  }

  Widget _ratesCard(BuildContext context) {
    final rules = controller.atoRules;
    final ws = controller.worksheet;
    final superRate = ws == null ? null : rules.superRate(ws.taxYear);
    final days = rules.daysSinceChecked;
    final stale = days != null && days > 365;
    final checking = controller.rulesChecking;
    final status = controller.rulesCheckStatus;
    final total = controller.rulesTotalBytes;
    final received = controller.rulesReceivedBytes;
    final progress = total > 0 ? (received / total).clamp(0.0, 1.0) : null;
    final error = controller.rulesCheckError;
    return SectionCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            children: [
              IconBadge(
                icon: Icons.percent,
                background: stale
                    ? context.tint.warningBg
                    : context.tint.income,
                foreground: stale ? context.tint.warningFg : context.tint.ok,
                size: 38,
              ),
              const SizedBox(width: 11),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      'Rate table',
                      style: context.text.titleMedium!.copyWith(fontSize: 14),
                    ),
                    Text(
                      rules.checkedOn.isEmpty
                          ? 'Bundled rates'
                          : 'Checked ${_niceDate(rules.checkedOn)}'
                                '${days == null ? '' : ' · ${days}d ago'}',
                      style: context.text.bodySmall!.copyWith(fontSize: 11),
                    ),
                  ],
                ),
              ),
              if (stale)
                Container(
                  padding: const EdgeInsets.symmetric(
                    horizontal: 8,
                    vertical: 4,
                  ),
                  decoration: BoxDecoration(
                    color: context.tint.warningBg,
                    borderRadius: BorderRadius.circular(8),
                  ),
                  child: Text(
                    'check ATO',
                    style: context.text.labelSmall!.copyWith(
                      fontSize: 9,
                      color: context.tint.warningFg,
                      letterSpacing: 0.2,
                    ),
                  ),
                ),
            ],
          ),
          const SizedBox(height: 12),
          Row(
            children: [
              _ratePill(
                context,
                'GST',
                '${(rules.gstRate * 100).toStringAsFixed(0)}%',
              ),
              const SizedBox(width: 8),
              _ratePill(
                context,
                'Super${ws == null ? '' : ' FY ${ws.fy}'}',
                superRate == null
                    ? '—'
                    : '${(superRate * 100).toStringAsFixed(1)}%',
              ),
            ],
          ),
          const SizedBox(height: 12),
          KeyedSubtree(
            key: TutorialKeys.settingsRatesButton,
            child: OutlinedButton.icon(
              key: const Key('rates-check-update'),
              onPressed: checking ? null : _checkRates,
              icon: checking
                  ? const SizedBox(
                      width: 16,
                      height: 16,
                      child: CircularProgressIndicator(strokeWidth: 2),
                    )
                  : const Icon(Icons.refresh, size: 18),
              label: Text(checking ? 'Checking…' : 'Check for updates'),
            ),
          ),
          if (checking) ...[
            const SizedBox(height: 10),
            LinearProgressIndicator(
              key: const Key('rates-progress'),
              value: progress,
              minHeight: 4,
              borderRadius: BorderRadius.circular(4),
            ),
            const SizedBox(height: 6),
            Text(
              progress == null
                  ? 'Checking for a newer rate table…'
                  : 'Downloading rate table… ${(progress * 100).round()}%',
              key: const Key('rates-progress-label'),
              style: context.text.bodySmall!.copyWith(fontSize: 11.2),
            ),
          ],
          if (status == RulesCheckStatus.upToDate ||
              status == RulesCheckStatus.updated) ...[
            const SizedBox(height: 10),
            Row(
              key: const Key('rates-status'),
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Icon(
                  Icons.check_circle,
                  key: const Key('rates-up-to-date-icon'),
                  size: 19,
                  color: context.tint.ok,
                ),
                const SizedBox(width: 7),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        'Up to Date',
                        style: context.text.bodyMedium!.copyWith(
                          fontSize: 12.5,
                          fontWeight: FontWeight.w700,
                          color: context.tint.ok,
                        ),
                      ),
                      const SizedBox(height: 1),
                      Text(
                        status == RulesCheckStatus.updated
                            ? 'Newer rates were downloaded and are now in use.'
                            : 'Already using the latest published rate table.',
                        style: context.text.bodySmall!.copyWith(
                          fontSize: 11.2,
                          height: 1.3,
                        ),
                      ),
                    ],
                  ),
                ),
              ],
            ),
          ],
          if (status == RulesCheckStatus.failed) ...[
            const SizedBox(height: 10),
            Container(
              key: const Key('rates-error'),
              padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 9),
              decoration: BoxDecoration(
                color: context.tint.bad.withValues(alpha: 0.10),
                borderRadius: BorderRadius.circular(10),
              ),
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Icon(Icons.error_outline, size: 18, color: context.tint.bad),
                  const SizedBox(width: 7),
                  Expanded(
                    child: Text(
                      'Could not check for updates: ${error ?? 'Unknown error'}',
                      style: context.text.bodySmall!.copyWith(
                        fontSize: 11.5,
                        height: 1.3,
                        color: context.tint.bad,
                      ),
                    ),
                  ),
                ],
              ),
            ),
          ],
          const SizedBox(height: 8),
          Text(
            'Rates come from the OpenAusBAS rules.json table published on '
            'GitHub (raw.githubusercontent.com/ThatPikaga/OpenAusBAS), which is '
            'kept up to date from ATO sources — not a live ato.gov.au API. '
            'OpenAusBAS checks it on launch and when you ask, never uploads '
            'anything, and keeps the bundled copy as a fallback.',
            style: context.text.bodySmall!.copyWith(
              fontSize: 10.8,
              height: 1.3,
            ),
          ),
        ],
      ),
    );
  }

  Widget _ratePill(BuildContext context, String label, String value) {
    return Expanded(
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
        decoration: BoxDecoration(
          color: context.tint.sunken,
          borderRadius: BorderRadius.circular(12),
        ),
        child: Row(
          children: [
            Expanded(
              child: Text(
                label,
                style: context.text.bodySmall!.copyWith(fontSize: 11),
              ),
            ),
            Text(
              value,
              style: moneyStyle(context, size: 14, weight: FontWeight.w800),
            ),
          ],
        ),
      ),
    );
  }

  String _niceDate(String iso) {
    final d = DateTime.tryParse(iso);
    if (d == null) return iso;
    return '${d.day}/${d.month}/${d.year}';
  }

  Future<void> _checkRates() async {
    try {
      await controller.checkRulesForUpdates();
    } catch (_) {
      // The controller records the failure and the card shows it.
    }
  }

  Widget _settingsCard(BuildContext context, {required List<Widget> children}) {
    return SectionCard(
      padding: const EdgeInsets.symmetric(vertical: 4),
      child: Column(
        children: [
          for (var i = 0; i < children.length; i++) ...[
            children[i],
            if (i < children.length - 1)
              Divider(
                height: 1,
                indent: 52,
                color: context.scheme.outlineVariant,
              ),
          ],
        ],
      ),
    );
  }

  Widget _tile(
    BuildContext context, {
    required IconData icon,
    required String title,
    String? subtitle,
    Widget? trailing,
    VoidCallback? onTap,
  }) {
    return ListTile(
      leading: Icon(icon, size: 21),
      title: Text(
        title,
        style: context.text.bodyMedium!.copyWith(
          fontWeight: FontWeight.w600,
          fontSize: 13.5,
        ),
      ),
      subtitle: subtitle == null
          ? null
          : Text(
              subtitle,
              style: context.text.bodySmall!.copyWith(fontSize: 11.2),
            ),
      trailing:
          trailing ??
          (onTap == null
              ? null
              : Icon(
                  Icons.chevron_right,
                  size: 19,
                  color: context.scheme.onSurfaceVariant,
                )),
      onTap: onTap,
      dense: true,
    );
  }

  String _friendlySync(String? raw) {
    if (raw == null || raw.trim().isEmpty) return 'Never';
    final dt = DateTime.tryParse(raw)?.toLocal();
    if (dt == null) return raw;
    String two(int value) => value.toString().padLeft(2, '0');
    return '${dt.day}/${dt.month}/${dt.year} ${two(dt.hour)}:${two(dt.minute)}';
  }

  Widget _cloudCard(BuildContext context) {
    final connected = controller.cloudConnected;
    final busy = controller.cloudBusy;
    final email = controller.cloudEmail;
    final provider = controller.cloudProvider;
    final label = controller.cloudProviderLabel;
    final lastSync = _friendlySync(controller.cloudLastSyncAt);
    final error = controller.cloudError;
    final scheme = context.scheme;
    return SectionCard(
      padding: const EdgeInsets.fromLTRB(15, 14, 15, 15),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              IconBadge(
                icon: connected
                    ? Icons.cloud_done_outlined
                    : Icons.cloud_off_outlined,
                background: connected
                    ? context.tint.income
                    : context.tint.sunken,
                foreground: connected
                    ? context.tint.ok
                    : scheme.onSurfaceVariant,
                size: 38,
              ),
              const SizedBox(width: 11),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      connected
                          ? (email != null && email.isNotEmpty
                                ? email
                                : 'Connected to $label')
                          : 'Not connected',
                      style: context.text.titleMedium!.copyWith(fontSize: 14),
                    ),
                    const SizedBox(height: 2),
                    Text(
                      connected
                          ? 'Last sync: $lastSync\nSynced through your own $label.'
                          : 'Your .qbs file is backed up to your own $label and auto-pulled/pushed between devices.',
                      style: context.text.bodySmall!.copyWith(
                        fontSize: 11.2,
                        height: 1.35,
                      ),
                    ),
                  ],
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
          Text(
            'Sync provider',
            style: context.text.labelSmall!.copyWith(fontSize: 9.5),
          ),
          const SizedBox(height: 6),
          Wrap(
            spacing: 6,
            runSpacing: 6,
            children: [
              for (final key in availableCloudProviders)
                ChoiceChip(
                  key: Key('cloud-provider-$key'),
                  label: Text(cloudProviderDisplayName(key)),
                  selected: provider == key,
                  onSelected: busy
                      ? null
                      : (_) => controller.setCloudProvider(key),
                  labelStyle: context.text.bodySmall!.copyWith(
                    fontSize: 11.5,
                    fontWeight: provider == key
                        ? FontWeight.w700
                        : FontWeight.w500,
                  ),
                ),
            ],
          ),
          const SizedBox(height: 10),
          if (fdroidBuild && provider != googleDriveProvider) ...[
            Text(
              'F-Droid build: Google Drive sign-in is not included; Dropbox and Nextcloud work offline-first in your own storage.',
              style: context.text.bodySmall!.copyWith(
                fontSize: 10.5,
                color: scheme.onSurfaceVariant,
              ),
            ),
            const SizedBox(height: 6),
          ],
          if (provider == googleDriveProvider) ...[
            Text(
              'Tap Sign in with Google, pick your Google account and allow '
              'Drive app-data access. Your .qbs file syncs through your own '
              'Google Drive — no OpenAusBAS server or account.',
              style: context.text.bodySmall!.copyWith(
                fontSize: 10.8,
                height: 1.35,
              ),
            ),
            if (!controller.googleSignInConfigured) ...[
              const SizedBox(height: 6),
              Text(
                'Google Sign-In is not configured in this build.',
                style: context.text.bodySmall!.copyWith(
                  fontSize: 10.8,
                  color: scheme.onSurfaceVariant,
                ),
              ),
            ],
          ] else if (provider == dropboxProvider) ...[
            Text(
              'Connect Dropbox, approve OpenAusBAS in your browser, then paste '
              'the code Dropbox shows. Files sync to '
              '/OpenAusBAS/openausbas-sync.qbs in your own Dropbox.',
              style: context.text.bodySmall!.copyWith(
                fontSize: 10.8,
                height: 1.35,
              ),
            ),
            if (!controller.dropboxSignInConfigured) ...[
              const SizedBox(height: 6),
              Text(
                'Dropbox is not configured in this build.',
                style: context.text.bodySmall!.copyWith(
                  fontSize: 10.8,
                  color: scheme.onSurfaceVariant,
                ),
              ),
            ],
          ] else ...[
            Text(
              'Sync to OpenAusBAS/openausbas-sync.qbs in your Nextcloud using '
              'your server URL and a Nextcloud app password.',
              style: context.text.bodySmall!.copyWith(
                fontSize: 10.8,
                height: 1.35,
              ),
            ),
            if (!connected) ...[
              const SizedBox(height: 8),
              TextField(
                key: const Key('nextcloud-server'),
                controller: _nextcloudServer,
                keyboardType: TextInputType.url,
                decoration: const InputDecoration(
                  labelText: 'Nextcloud server URL',
                  hintText: 'https://cloud.example.com',
                  isDense: true,
                ),
              ),
              const SizedBox(height: 8),
              TextField(
                key: const Key('nextcloud-username'),
                controller: _nextcloudUser,
                decoration: const InputDecoration(
                  labelText: 'Username',
                  isDense: true,
                ),
              ),
              const SizedBox(height: 8),
              TextField(
                key: const Key('nextcloud-password'),
                controller: _nextcloudPass,
                obscureText: true,
                decoration: const InputDecoration(
                  labelText: 'App password',
                  isDense: true,
                ),
              ),
            ],
          ],
          if (busy) ...[
            const SizedBox(height: 12),
            const LinearProgressIndicator(minHeight: 3),
          ],
          if (error != null) ...[
            const SizedBox(height: 10),
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 8),
              decoration: BoxDecoration(
                color: scheme.error.withValues(alpha: 0.10),
                borderRadius: BorderRadius.circular(10),
              ),
              child: Text(
                error,
                style: context.text.bodySmall!.copyWith(
                  color: context.tint.bad,
                  fontSize: 11.5,
                ),
              ),
            ),
          ],
          const SizedBox(height: 12),
          if (!connected) ...[
            KeyedSubtree(
              key: TutorialKeys.settingsCloudConnect,
              child: FilledButton.icon(
                key: const Key('cloud-connect'),
                onPressed: busy ? null : _connectCloud,
                icon: const Icon(Icons.login, size: 19),
                label: Text(
                  provider == googleDriveProvider
                      ? 'Sign in with Google'
                      : 'Connect $label',
                ),
              ),
            ),
          ] else ...[
            SwitchListTile.adaptive(
              key: const Key('cloud-auto-sync'),
              value: controller.cloudAutoSync,
              onChanged: controller.setCloudAutoSync,
              contentPadding: EdgeInsets.zero,
              title: Text(
                'Auto sync',
                style: context.text.bodyMedium!.copyWith(
                  fontWeight: FontWeight.w600,
                  fontSize: 13.5,
                ),
              ),
              subtitle: Text(
                'Push edits after changes and pull updates when the app opens',
                style: context.text.bodySmall!.copyWith(fontSize: 11.2),
              ),
            ),
            const SizedBox(height: 8),
            FilledButton.icon(
              key: const Key('cloud-sync-now'),
              onPressed: busy ? null : _syncCloud,
              icon: const Icon(Icons.sync, size: 19),
              label: const Text('Sync now'),
            ),
            const SizedBox(height: 8),
            OutlinedButton.icon(
              key: const Key('cloud-disconnect'),
              onPressed: busy ? null : _disconnectCloud,
              icon: const Icon(Icons.link_off, size: 19),
              label: const Text('Disconnect'),
            ),
          ],
        ],
      ),
    );
  }

  void _cloudSnack(String? error, String success) {
    if (!mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Text(error ?? success),
        backgroundColor: error != null ? context.scheme.error : null,
      ),
    );
  }

  Future<void> _connectCloud() async {
    final provider = controller.cloudProvider;
    if (provider == dropboxProvider) {
      final url = await controller.startDropboxConnect();
      if (!mounted) return;
      if (url == null) {
        _cloudSnack(
          controller.cloudError ?? 'Dropbox sync is not configured.',
          '',
        );
        return;
      }
      await launchUrl(Uri.parse(url), mode: LaunchMode.externalApplication);
      if (!mounted) return;
      final codeController = TextEditingController();
      final code = await showDialog<String>(
        context: context,
        builder: (ctx) => AlertDialog(
          title: const Text('Connect Dropbox'),
          content: TextField(
            key: const Key('dropbox-code'),
            controller: codeController,
            autofocus: true,
            decoration: const InputDecoration(
              labelText: 'Authorisation code',
              hintText: 'Paste the code Dropbox shows',
            ),
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.of(ctx).pop(),
              child: const Text('Cancel'),
            ),
            FilledButton(
              key: const Key('dropbox-code-submit'),
              onPressed: () =>
                  Navigator.of(ctx).pop(codeController.text.trim()),
              child: const Text('Connect'),
            ),
          ],
        ),
      );
      codeController.dispose();
      if (code == null || code.isEmpty) return;
      await controller.completeDropboxConnect(code);
      _cloudSnack(
        controller.cloudError,
        'Connected to ${controller.cloudProviderLabel}',
      );
      return;
    }
    if (provider == nextcloudProvider) {
      await controller.connectNextcloud(
        _nextcloudServer.text,
        _nextcloudUser.text,
        _nextcloudPass.text,
      );
      _cloudSnack(
        controller.cloudError,
        'Connected to ${controller.cloudProviderLabel}',
      );
      return;
    }
    await controller.connectCloud();
    _cloudSnack(controller.cloudError, 'Signed in with Google');
  }

  Future<void> _syncCloud() async {
    try {
      await controller.syncCloudNow();
    } catch (error) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(error.toString()),
          backgroundColor: context.scheme.error,
        ),
      );
      return;
    }
    if (!mounted) return;
    final error = controller.cloudError;
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Text(
          error ?? 'Synced with ${controller.cloudProviderLabel}',
        ),
        backgroundColor: error != null ? context.scheme.error : null,
      ),
    );
  }

  Future<void> _disconnectCloud() async {
    try {
      await controller.disconnectCloud();
    } catch (error) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(error.toString()),
          backgroundColor: context.scheme.error,
        ),
      );
      return;
    }
    if (!mounted) return;
    final error = controller.cloudError;
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Text(
          error ?? 'Disconnected from ${controller.cloudProviderLabel}',
        ),
        backgroundColor: error != null ? context.scheme.error : null,
      ),
    );
  }

  Future<void> _showLegal(BuildContext context) async {
    await showBasSheet<void>(
      context,
      builder: (ctx) => SheetBody(
        children: [
          SheetHeader('Legal', subtitle: 'The short version, in plain English'),
          Text(
            'OpenAusBAS reads and edits your own .qbs file and applies the ATO\'s '
            'published BAS rules to the rows inside it. It does not lodge a BAS, '
            'give tax advice, or send your data anywhere.\n\n'
            'A stale rate table, a wrong GST treatment or a transaction filed in '
            'the wrong quarter can mean an amended BAS and penalties. Check every '
            'figure against the ATO or your accountant before you submit.\n\n'
            'The app is MIT licensed. It is not affiliated with the ATO or with '
            'any BAS software vendor.',
            style: ctx.text.bodyMedium!.copyWith(fontSize: 13, height: 1.55),
          ),
          const SizedBox(height: 18),
          FilledButton(
            onPressed: () => Navigator.of(ctx).pop(),
            child: const Text('Understood'),
          ),
        ],
      ),
    );
  }
}
