import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/automation.dart' as automation;
import '../../core/money.dart';
import '../../data/app_controller.dart';
import '../records/transaction_editor.dart';
import '../theme/app_theme.dart';
import '../widgets/common.dart';

/// "Q2 BAS is due in 23 days" — the one date that matters on the home screen.
class DeadlineCard extends StatelessWidget {
  final AppController controller;

  const DeadlineCard({super.key, required this.controller});

  @override
  Widget build(BuildContext context) {
    final deadline = controller.nextBasDeadline;
    if (deadline == null) return const SizedBox.shrink();
    final days = deadline.daysLeftFrom(DateTime.now());
    final overdue = days < 0;
    final soon = days >= 0 && days <= 14;
    final color = overdue
        ? context.tint.bad
        : soon
            ? context.tint.warningFg
            : context.tint.ok;
    final background = overdue
        ? context.tint.bad.withValues(alpha: context.isDark ? 0.18 : 0.09)
        : soon
            ? context.tint.warningBg
            : context.tint.ok.withValues(alpha: context.isDark ? 0.16 : 0.07);

    return SectionCard(
      color: background,
      padding: const EdgeInsets.fromLTRB(15, 13, 15, 13),
      child: Row(
        children: [
          Icon(
            overdue ? Icons.error_outline : Icons.event_available_outlined,
            size: 22,
            color: color,
          ),
          const SizedBox(width: 12),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  '${deadline.label} ${deadline.period}',
                  style: context.text.bodyMedium!.copyWith(
                    fontSize: 13.5,
                    fontWeight: FontWeight.w800,
                    color: context.scheme.onSurface,
                  ),
                ),
                const SizedBox(height: 2),
                Text(
                  '${deadline.statusAt(DateTime.now())}  ·  '
                  'due ${_day(deadline.due)}',
                  style: context.text.bodySmall!.copyWith(
                    fontSize: 12,
                    color: context.scheme.onSurfaceVariant,
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

/// GST problems, repeating bills and how complete each quarter looks.
class SmartChecksCard extends StatelessWidget {
  final AppController controller;

  const SmartChecksCard({super.key, required this.controller});

  @override
  Widget build(BuildContext context) {
    final anomalies = controller.gstAnomalies;
    final recurring = controller.recurringExpenses;
    final missing = controller.missingPresetCount;
    final emptyQuarters =
        controller.quarterCoverage.where((q) => q.looksEmpty).length;

    final items =
        <({IconData icon, String title, String detail, Color color, automation.GstAnomaly? fix})>[];
    for (final anomaly in anomalies) {
      items.add((
        icon: anomaly.severity == 'error'
            ? Icons.error_outline
            : Icons.warning_amber_outlined,
        title: anomaly.category.isEmpty ? 'Uncategorised expense' : anomaly.category,
        detail: anomaly.message,
        color: anomaly.severity == 'error' ? context.tint.bad : context.tint.warningFg,
        fix: anomaly,
      ));
    }
    if (missing > 0) {
      items.add((
        icon: Icons.playlist_add,
        title: 'Add more Australian categories ($missing available)',
        detail: 'Optional — add the ones you use from Settings',
        color: context.scheme.primary,
        fix: null,
      ));
    }
    for (final bill in recurring) {
      final next = bill.expectedNext;
      items.add((
        icon: Icons.event_repeat,
        title: 'Repeats ${bill.cadence}',
        detail: '${bill.label} · about ${money(bill.typicalAmount)}'
            '${next == null ? '' : ' · next around ${_day(next)}'}',
        color: context.tint.reports,
        fix: null,
      ));
    }
    if (items.isEmpty) return const SizedBox.shrink();

    final shown = items.take(3).toList();
    return SectionCard(
      padding: const EdgeInsets.fromLTRB(15, 13, 15, 10),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          SectionHeading(
            'Checks',
            caption: anomalies.isEmpty
                ? 'Nothing wrong with the GST figures'
                : '${anomalies.length} GST issue${anomalies.length == 1 ? '' : 's'}',
            trailing: emptyQuarters > 0
                ? Text(
                    '$emptyQuarters empty Q',
                    style: context.text.bodySmall!.copyWith(fontSize: 11),
                  )
                : null,
          ),
          const SizedBox(height: 4),
          for (final item in shown)
            InkWell(
              onTap: item.fix == null
                  ? null
                  : () => openAnomalyRow(context, controller, item.fix!),
              borderRadius: BorderRadius.circular(10),
              child: Padding(
              padding: const EdgeInsets.only(bottom: 9),
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Icon(item.icon, size: 17, color: item.color),
                  const SizedBox(width: 9),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          item.title,
                          style: context.text.bodySmall!.copyWith(
                            fontSize: 12.5,
                            fontWeight: FontWeight.w700,
                            color: context.scheme.onSurface,
                          ),
                        ),
                        Text(
                          item.detail,
                          style: context.text.bodySmall!.copyWith(
                            fontSize: 11.5,
                            height: 1.35,
                          ),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
            ),
            ),
          if (items.length > 3)
            Align(
              alignment: Alignment.centerLeft,
              child: Text(
                '+ ${items.length - 3} more',
                style: context.text.bodySmall!.copyWith(fontSize: 11.5),
              ),
            ),
        ],
      ),
    );
  }
}

String _day(DateTime date) => DateFormat('d MMM yyyy').format(date);

/// Opens the editor for one of the rows a check complained about.
Future<void> openAnomalyRow(
  BuildContext context,
  AppController controller,
  automation.GstAnomaly anomaly,
) async {
  final row = controller.expenses
      .where((r) => asInt(r['id']) == anomaly.rowId)
      .toList();
  if (row.isEmpty) return;
  await showTxnEditor(context, controller, kind: 'expenses', row: row.first);
}
