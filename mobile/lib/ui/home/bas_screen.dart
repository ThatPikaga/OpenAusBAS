import 'package:material_ui/material_ui.dart';

import '../../core/automation.dart' as automation;
import '../../core/bas.dart' as bas;
import '../../core/money.dart';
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
                        _BasAnswerHero(controller: controller, values: v),
                        const SizedBox(height: 12),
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
                          child: KeyedSubtree(
                            key: TutorialKeys.basFormCard,
                            child: BasSettingsCard(
                              controller: controller,
                              values: v,
                            ),
                          ),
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
          'Calculated from your .qbs data and the OpenAusBAS $checked. '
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
                        ? 'Checking the OpenAusBAS rate table…'
                        : 'Updating the rate table… ${(progress * 100).round()}%',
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
                    ? 'Rate table updated from the online copy.'
                    : 'Rate table is up to date.',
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

/// The answer first: GST to pay or refund due, with the period and due date.
class _BasAnswerHero extends StatelessWidget {
  final AppController controller;
  final Map<String, double> values;

  const _BasAnswerHero({required this.controller, required this.values});

  @override
  Widget build(BuildContext context) {
    final ws = controller.worksheet!;
    final nine = values['9'] ?? 0;
    final owes = nine > 0.005;
    final refund = nine < -0.005;
    final title = owes
        ? 'Amount to pay'
        : refund
        ? 'Refund due'
        : 'Nothing owing or refundable';
    final quarter = controller.selectedQuarter;
    final period = quarter == 0
        ? 'Annual · FY ${ws.fy}'
        : bas.quarterNames[quarter]!;
    final deadlines = automation.basDeadlines(ws.taxYear);
    final deadline = quarter == 0
        ? controller.nextBasDeadline
        : (quarter >= 1 && quarter <= deadlines.length
              ? deadlines[quarter - 1]
              : null);
    final due = deadline == null
        ? ''
        : ' · ${deadline.statusAt(DateTime.now())} · due ${_dayLabel(deadline.due)}';
    final tone = refund ? context.tint.ok : context.scheme.onSurface;
    return SectionCard(
      key: const Key('bas-answer'),
      padding: const EdgeInsets.fromLTRB(16, 16, 16, 15),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            title,
            style: context.text.labelMedium!.copyWith(
              fontWeight: FontWeight.w700,
              color: context.scheme.onSurfaceVariant,
              letterSpacing: 0.2,
            ),
          ),
          const SizedBox(height: 4),
          Text(
            money(nine.abs()),
            key: const Key('bas-answer-amount'),
            style: moneyStyle(
              context,
              size: 34,
              weight: FontWeight.w800,
              color: tone,
            ),
          ),
          const SizedBox(height: 4),
          Text(
            '$period$due',
            style: context.text.bodySmall!.copyWith(fontSize: 11.5),
          ),
        ],
      ),
    );
  }
}

String _dayLabel(DateTime date) {
  const months = [
    'Jan',
    'Feb',
    'Mar',
    'Apr',
    'May',
    'Jun',
    'Jul',
    'Aug',
    'Sep',
    'Oct',
    'Nov',
    'Dec',
  ];
  return '${date.day} ${months[date.month - 1]} ${date.year}';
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
    return WorksheetTitle(
      controller,
      subtitle: 'BAS · FY ${ws.fy} · $period',
    );
  }
}

class _QuickAction extends StatelessWidget {
  final IconData icon;
  final String label;
  final VoidCallback onTap;

  const _QuickAction({
    super.key,
    required this.icon,
    required this.label,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    return Material(
      color: context.scheme.surface,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(16),
        side: BorderSide(color: context.scheme.outlineVariant),
      ),
      clipBehavior: Clip.antiAlias,
      child: InkWell(
        onTap: onTap,
        child: Container(
          padding: const EdgeInsets.symmetric(vertical: 13, horizontal: 8),
          child: Column(
            children: [
              Icon(icon, size: 19, color: context.scheme.primary),
              const SizedBox(height: 4),
              Text(
                label,
                style: context.text.labelMedium!.copyWith(
                  fontSize: 11.5,
                  fontWeight: FontWeight.w800,
                  color: context.scheme.onSurface,
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
