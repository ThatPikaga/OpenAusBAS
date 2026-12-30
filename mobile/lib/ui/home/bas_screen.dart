import 'package:material_ui/material_ui.dart';

import '../../core/bas.dart' as bas;
import '../../data/app_controller.dart';
import '../exporters.dart';
import '../records/add_transaction_flow.dart';
import '../settings/worksheet_sheets.dart';
import '../theme/app_theme.dart';
import '../tutorial/tutorial_keys.dart';
import '../widgets/common.dart';
import '../widgets/period_bar.dart';
import 'bas_cards.dart';
import 'bas_sheets.dart';
import 'insights.dart';

/// The BAS tab: one BAS sheet fitted to a phone. Every figure is read from
/// the worksheet through `bas.computeBas`; only the extras are written here.
class BasScreen extends StatelessWidget {
  final AppController controller;
  final VoidCallback? onOpenRecords;

  const BasScreen({super.key, required this.controller, this.onOpenRecords});

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: controller,
      builder: (context, _) {
        final ws = controller.worksheet;
        if (ws == null) {
          return const Scaffold(
            body: EmptyState(
              icon: Icons.folder_off_outlined,
              title: 'No worksheet',
              message: 'Open or create a worksheet to see the BAS.',
            ),
          );
        }
        final v = controller.basValues;
        final hasRows =
            controller.income.isNotEmpty ||
            controller.expenses.isNotEmpty ||
            controller.wages.isNotEmpty;
        return Scaffold(
          appBar: AppBar(
            toolbarHeight: 66,
            leadingWidth: 58,
            leading: Padding(
              padding: const EdgeInsets.only(left: 14, top: 10, bottom: 10),
              child: ClipRRect(
                borderRadius: BorderRadius.circular(11),
                child: Image.asset(
                  'assets/branding/icon.png',
                  fit: BoxFit.cover,
                ),
              ),
            ),
            title: KeyedSubtree(
              key: TutorialKeys.basHeader,
              child: _Header(controller: controller),
            ),
            actions: [
              KeyedSubtree(
                key: TutorialKeys.basShare,
                child: IconButton(
                  tooltip: 'Share BAS',
                  icon: const Icon(Icons.ios_share),
                  onPressed: () => showBasShareSheet(context, controller),
                ),
              ),
              const SizedBox(width: 4),
            ],
          ),
          body: ListView(
            padding: EdgeInsets.zero,
            children: [
              Center(
                child: ConstrainedBox(
                  constraints: const BoxConstraints(maxWidth: 680),
                  child: Padding(
                    padding: const EdgeInsets.fromLTRB(16, 12, 16, 26),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      children: [
                        PeriodBar(
                          selected: controller.selectedQuarter,
                          onChanged: controller.setQuarter,
                          onMonthly: () =>
                              showMonthlySummary(context, controller),
                        ),
                        if (controller.isAnnual) ...[
                          const SizedBox(height: 10),
                          Text(
                            'Annual adds the four quarters together and is '
                            'read-only. Pick Q1–Q4 to edit amounts.',
                            style: context.text.bodySmall!.copyWith(
                              fontSize: 11.5,
                            ),
                          ),
                        ],
                        const SizedBox(height: 14),
                        DeadlineCard(controller: controller),
                        if (!hasRows) ...[
                          const SizedBox(height: 12),
                          _firstRowsHint(context),
                        ],
                        if (controller.warnings.isNotEmpty) ...[
                          const SizedBox(height: 12),
                          WarningBanner(
                            title:
                                '${controller.warnings.length} row${controller.warnings.length == 1 ? '' : 's'} need a check',
                            message: 'Dates outside the year, missing categories, 0% business use or negative amounts.',
                            onTap: () =>
                                showDataHealthSheet(context, controller),
                          ),
                        ],
                        const SizedBox(height: 12),
                        _quickActions(context),
                        const SizedBox(height: 12),
                        KeyedSubtree(
                          key: TutorialKeys.basOptionCard,
                          child: BasOptionCard(controller: controller),
                        ),
                        const SizedBox(height: 12),
                        KeyedSubtree(
                          key: TutorialKeys.basFormCard,
                          child: BasFormCard(controller: controller, values: v),
                        ),
                        const SizedBox(height: 12),
                        KeyedSubtree(
                          key: TutorialKeys.basGstCard,
                          child: BasGstCard(controller: controller, values: v),
                        ),
                        const SizedBox(height: 12),
                        KeyedSubtree(
                          key: TutorialKeys.basPaygCard,
                          child: BasPaygCard(controller: controller, values: v),
                        ),
                        const SizedBox(height: 12),
                        BasOweCard(controller: controller, values: v),
                        const SizedBox(height: 12),
                        BasOwedCard(controller: controller, values: v),
                        const SizedBox(height: 12),
                        BasPaymentCard(values: v),
                        const SizedBox(height: 12),
                        BasOtherLabelsRow(controller: controller),
                        const SizedBox(height: 12),
                        SmartChecksCard(controller: controller),
                        const SizedBox(height: 12),
                        KeyedSubtree(
                          key: TutorialKeys.basQualityCard,
                          child: BasQualityCard(controller: controller),
                        ),
                        const SizedBox(height: 12),
                        BasSuperCard(controller: controller),
                        const SizedBox(height: 18),
                        KeyedSubtree(
                          key: TutorialKeys.basExportRow,
                          child: BasExportRow(controller: controller),
                        ),
                        const SizedBox(height: 18),
                        _footer(context),
                      ],
                    ),
                  ),
                ),
              ),
            ],
          ),
        );
      },
    );
  }

  Widget _quickActions(BuildContext context) {
    return Row(
      children: [
        Expanded(
          child: KeyedSubtree(
            key: TutorialKeys.basQuickIncome,
            child: _QuickAction(
              key: const Key('quick-income'),
              icon: Icons.south_west,
              label: 'Income',
              tint: context.tint.income,
              ink: context.scheme.primary,
              onTap: () =>
                  openAddTransactionFlow(context, controller, kind: 'income'),
            ),
          ),
        ),
        const SizedBox(width: 8),
        Expanded(
          child: KeyedSubtree(
            key: TutorialKeys.basQuickExpense,
            child: _QuickAction(
              key: const Key('quick-expense'),
              icon: Icons.north_east,
              label: 'Expense',
              tint: context.tint.expense,
              ink: const Color(0xFFA95F26),
              onTap: () =>
                  openAddTransactionFlow(context, controller, kind: 'expenses'),
            ),
          ),
        ),
        const SizedBox(width: 8),
        Expanded(
          child: KeyedSubtree(
            key: TutorialKeys.basQuickWages,
            child: _QuickAction(
              key: const Key('quick-wages'),
              icon: Icons.person_add_alt_1_outlined,
              label: 'Wage',
              tint: context.tint.wages,
              ink: const Color(0xFF8F710F),
              onTap: () =>
                  openAddTransactionFlow(context, controller, kind: 'wages'),
            ),
          ),
        ),
      ],
    );
  }

  Widget _firstRowsHint(BuildContext context) {
    return SectionCard(
      color: context.tint.bas,
      borderColor: context.tint.basHead,
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          IconBadge(
            icon: Icons.auto_awesome_outlined,
            background: context.scheme.surface.withValues(alpha: 0.7),
            foreground: context.scheme.primary,
          ),
          const SizedBox(width: 11),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  'Your BAS starts with one row',
                  style: context.text.titleMedium!.copyWith(fontSize: 14),
                ),
                const SizedBox(height: 3),
                Text(
                  'Add income, an expense or a wage — G1, 1A, 1B, W1 and 9 '
                  'work themselves out as you go.',
                  style: context.text.bodySmall!.copyWith(fontSize: 11.8),
                ),
                const SizedBox(height: 8),
                TextButton.icon(
                  onPressed: onOpenRecords,
                  icon: const Icon(Icons.list_alt, size: 17),
                  label: const Text('Open records'),
                  style: TextButton.styleFrom(padding: EdgeInsets.zero),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget _footer(BuildContext context) {
    final rules = controller.atoRules;
    final checked = rules.checkedOn.isEmpty
        ? 'bundled rates'
        : 'rate table checked ${_shortDate(rules.checkedOn)}';
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          'Calculated from your .qbs data and the ATO $checked. '
          'Every edit makes a timestamped backup inside the app.',
          style: context.text.bodySmall!.copyWith(fontSize: 10.8),
        ),
        const SizedBox(height: 6),
        _rulesStatus(context),
        const SizedBox(height: 6),
        Text(
          'Not tax advice. OpenAusBAS does not lodge anything — check every '
          'figure against the ATO or your accountant.',
          style: context.text.bodySmall!.copyWith(
            fontSize: 10.8,
            color: context.tint.warningFg,
          ),
        ),
      ],
    );
  }

  Widget _rulesStatus(BuildContext context) {
    final status = controller.rulesCheckStatus;
    final style = context.text.bodySmall!.copyWith(fontSize: 10.8);
    switch (status) {
      case RulesCheckStatus.idle:
        return const SizedBox.shrink();
      case RulesCheckStatus.checking:
        final total = controller.rulesTotalBytes;
        final received = controller.rulesReceivedBytes;
        final progress = total > 0 ? (received / total).clamp(0.0, 1.0) : null;
        return Column(
          key: const Key('bas-rates-status'),
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Icon(
                  Icons.sync,
                  size: 14,
                  color: context.scheme.onSurfaceVariant,
                ),
                const SizedBox(width: 5),
                Expanded(
                  child: Text(
                    progress == null
                        ? 'Checking the ATO rate table…'
                        : 'Updating ATO rates… ${(progress * 100).round()}%',
                    style: style,
                  ),
                ),
              ],
            ),
            const SizedBox(height: 4),
            LinearProgressIndicator(
              key: const Key('bas-rates-progress'),
              value: progress,
              minHeight: 3,
              borderRadius: BorderRadius.circular(3),
            ),
          ],
        );
      case RulesCheckStatus.upToDate:
      case RulesCheckStatus.updated:
        return Row(
          key: const Key('bas-rates-status'),
          children: [
            Icon(Icons.check_circle, size: 14, color: context.tint.ok),
            const SizedBox(width: 5),
            Expanded(
              child: Text(
                status == RulesCheckStatus.updated
                    ? 'ATO rates updated from the online table.'
                    : 'ATO rates are up to date.',
                style: style.copyWith(color: context.tint.ok),
              ),
            ),
          ],
        );
      case RulesCheckStatus.failed:
        return Row(
          key: const Key('bas-rates-status'),
          children: [
            Icon(Icons.error_outline, size: 14, color: context.tint.bad),
            const SizedBox(width: 5),
            Expanded(
              child: Text(
                'Rate check failed — using the saved rate table.',
                style: style.copyWith(color: context.tint.bad),
              ),
            ),
          ],
        );
    }
  }

  String _shortDate(String iso) {
    final date = DateTime.tryParse(iso);
    if (date == null) return iso;
    return '${date.day}/${date.month}/${date.year}';
  }
}

/// Business name (tap to switch worksheet), then FY and the selected period.
class _Header extends StatelessWidget {
  final AppController controller;

  const _Header({required this.controller});

  @override
  Widget build(BuildContext context) {
    final ws = controller.worksheet!;
    final quarter = controller.selectedQuarter;
    final period = quarter == 0 ? 'Annual' : bas.quarterNames[quarter]!;
    return InkWell(
      borderRadius: BorderRadius.circular(10),
      onTap: () => showWorksheetPicker(context, controller),
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: 4),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Flexible(
                  child: Text(
                    ws.businessName,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: context.text.titleMedium!.copyWith(
                      fontSize: 15.5,
                      fontWeight: FontWeight.w800,
                    ),
                  ),
                ),
                const Padding(
                  padding: EdgeInsets.only(left: 2),
                  child: Icon(Icons.expand_more, size: 17),
                ),
              ],
            ),
            const SizedBox(height: 1),
            Text(
              'Business Activity Statement · FY ${ws.fy} · $period',
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              style: context.text.bodySmall!.copyWith(fontSize: 10.8),
            ),
          ],
        ),
      ),
    );
  }
}

class _QuickAction extends StatelessWidget {
  final IconData icon;
  final String label;
  final Color tint;
  final Color ink;
  final VoidCallback onTap;

  const _QuickAction({
    super.key,
    required this.icon,
    required this.label,
    required this.tint,
    required this.ink,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    return Material(
      color: Colors.transparent,
      child: InkWell(
        onTap: onTap,
        borderRadius: BorderRadius.circular(16),
        child: Container(
          padding: const EdgeInsets.symmetric(vertical: 13, horizontal: 8),
          decoration: BoxDecoration(
            color: tint,
            borderRadius: BorderRadius.circular(16),
            border: Border.all(
              color: context.tint.basHead.withValues(
                alpha: context.isDark ? 1 : 0.35,
              ),
            ),
          ),
          child: Column(
            children: [
              Icon(icon, size: 19, color: ink),
              const SizedBox(height: 4),
              Text(
                label,
                style: context.text.labelMedium!.copyWith(
                  fontSize: 11.5,
                  fontWeight: FontWeight.w800,
                  color: ink,
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
