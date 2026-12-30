import 'dart:math' as math;

import 'package:material_ui/material_ui.dart';

import '../../core/money.dart';
import '../../core/reports.dart';
import '../../data/app_controller.dart';
import '../exporters.dart';
import '../settings/worksheet_sheets.dart';
import '../theme/app_theme.dart';
import '../tutorial/tutorial_keys.dart';
import '../widgets/common.dart';

class ReportsScreen extends StatefulWidget {
  final AppController controller;

  const ReportsScreen({super.key, required this.controller});

  @override
  State<ReportsScreen> createState() => _ReportsScreenState();
}

class _ReportsScreenState extends State<ReportsScreen> {
  ReportKind _kind = ReportKind.income;
  ReportPeriod _period = ReportPeriod.quarterly;
  ReportMode _mode = ReportMode.inclusive;

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: widget.controller,
      builder: (context, _) {
        final ws = widget.controller.worksheet;
        if (ws == null) {
          return const Scaffold(
            body: EmptyState(
              icon: Icons.folder_off_outlined,
              title: 'No worksheet',
              message: 'Open or create a worksheet first.',
            ),
          );
        }
        final hasAnyData =
            widget.controller.income.isNotEmpty ||
            widget.controller.expenses.isNotEmpty ||
            widget.controller.wages.isNotEmpty;
        final effectiveMode =
            (_kind == ReportKind.superannuation ||
                _kind == ReportKind.profitLoss)
            ? ReportMode.inclusive
            : _mode;
        final report = buildReport(
          kind: _kind,
          period: _period,
          mode: effectiveMode,
          fyEnd: ws.taxYear,
          income: widget.controller.income,
          expenses: widget.controller.expenses,
          wages: widget.controller.wages,
          categories: widget.controller.categories,
        );
        return Scaffold(
          appBar: AppBar(
            toolbarHeight: 64,
            title: WorksheetTitle(
              widget.controller,
              subtitle: 'Reports · FY ${ws.fy}',
            ),
            actions: [
              KeyedSubtree(
                key: TutorialKeys.reportsShare,
                child: IconButton(
                  tooltip: 'Share report',
                  icon: const Icon(Icons.ios_share),
                  onPressed: hasAnyData
                      ? () => showReportShareSheet(
                          context,
                          widget.controller,
                          report,
                        )
                      : null,
                ),
              ),
            ],
          ),
          body: ListView(
            padding: const EdgeInsets.fromLTRB(16, 8, 16, 24),
            children: [
              _kindChips(context),
              const SizedBox(height: 12),
              KeyedSubtree(
                key: TutorialKeys.reportsPeriodSelector,
                child: _periodSelector(context),
              ),
              if (_kind != ReportKind.superannuation &&
                  _kind != ReportKind.profitLoss) ...[
                const SizedBox(height: 10),
                KeyedSubtree(
                  key: TutorialKeys.reportsModeSelector,
                  child: _modeSelector(context),
                ),
              ],
              const SizedBox(height: 16),
              if (!hasAnyData)
                EmptyState(
                  icon: Icons.query_stats,
                  title: 'Nothing to report yet',
                  message: 'Add income, expenses or wages and every report fills itself in.',
                )
              else ...[
                KeyedSubtree(
                  key: TutorialKeys.reportsSummary,
                  child: _summary(context, report, effectiveMode),
                ),
                const SizedBox(height: 12),
                _modeExplainer(context, effectiveMode),
                const SizedBox(height: 14),
                if (report.headers.length > 4)
                  Padding(
                    padding: const EdgeInsets.only(left: 4, bottom: 7),
                    child: Row(
                      children: [
                        Icon(
                          Icons.swipe_left_outlined,
                          size: 14,
                          color: context.scheme.onSurfaceVariant,
                        ),
                        const SizedBox(width: 6),
                        Text(
                          'Swipe the table sideways for every period',
                          style: context.text.bodySmall!.copyWith(
                            fontSize: 10.5,
                          ),
                        ),
                      ],
                    ),
                  ),
                _table(context, report),
                const SizedBox(height: 14),
                Text(
                  _kind == ReportKind.profitLoss
                      ? 'Profit and loss uses GST-exclusive figures, like the desktop app.'
                      : 'Figures come from this worksheet only. Export the table as PDF, CSV or TSV with the share button.',
                  style: context.text.bodySmall!.copyWith(fontSize: 11.5),
                ),
              ],
            ],
          ),
        );
      },
    );
  }

  Widget _kindChips(BuildContext context) {
    return SizedBox(
      height: 38,
      child: ListView(
        scrollDirection: Axis.horizontal,
        children: [
          for (final kind in ReportKind.values)
            KeyedSubtree(
              key: kind == ReportKind.expenses
                  ? TutorialKeys.reportsKindExpenses
                  : null,
              child: Padding(
                padding: const EdgeInsets.only(right: 7),
                child: ChoiceChip(
                  label: Text(kind.label),
                  selected: _kind == kind,
                  onSelected: (_) => setState(() => _kind = kind),
                  padding: const EdgeInsets.symmetric(
                    horizontal: 8,
                    vertical: 5,
                  ),
                  labelPadding: EdgeInsets.zero,
                  labelStyle: context.text.bodySmall!.copyWith(
                    fontSize: 11.5,
                    fontWeight: _kind == kind
                        ? FontWeight.w700
                        : FontWeight.w500,
                    color: _kind == kind
                        ? context.scheme.onPrimary
                        : context.scheme.onSurface,
                  ),
                  selectedColor: context.scheme.primary,
                  backgroundColor: context.tint.sunken,
                  side: BorderSide.none,
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(10),
                  ),
                ),
              ),
            ),
        ],
      ),
    );
  }

  Widget _periodSelector(BuildContext context) {
    return SegmentedButton<ReportPeriod>(
      segments: const [
        ButtonSegment(value: ReportPeriod.monthly, label: Text('Month')),
        ButtonSegment(value: ReportPeriod.quarterly, label: Text('Quarter')),
        ButtonSegment(value: ReportPeriod.annual, label: Text('Year')),
      ],
      selected: {_period},
      showSelectedIcon: false,
      onSelectionChanged: (value) => setState(() => _period = value.first),
    );
  }

  Widget _modeSelector(BuildContext context) {
    final labels = _kind == ReportKind.wages
        ? const {
            ReportMode.inclusive: 'With tax',
            ReportMode.exclusive: 'Without tax',
            ReportMode.gstOnly: 'Tax only',
          }
        : const {
            ReportMode.inclusive: 'Inc GST',
            ReportMode.exclusive: 'Ex GST',
            ReportMode.gstOnly: 'GST only',
          };
    return SegmentedButton<ReportMode>(
      segments: [
        for (final mode in ReportMode.values)
          ButtonSegment(value: mode, label: Text(labels[mode]!)),
      ],
      selected: {_mode},
      showSelectedIcon: false,
      onSelectionChanged: (value) => setState(() => _mode = value.first),
    );
  }

  Widget _modeExplainer(BuildContext context, ReportMode mode) {
    final text = switch (_kind) {
      ReportKind.superannuation => 'Superannuation recorded on wages',
      ReportKind.profitLoss => 'Income minus expenses, GST-exclusive',
      _ => switch (mode) {
        ReportMode.inclusive => 'Amounts as charged, including GST',
        ReportMode.exclusive => 'Amounts excluding GST',
        ReportMode.gstOnly => 'Only the GST portion',
      },
    };
    return Padding(
      padding: const EdgeInsets.only(left: 4),
      child: Text(
        '$text · ${_periodWord(_period)}',
        style: context.text.bodySmall!.copyWith(fontSize: 11.5),
      ),
    );
  }

  String _periodWord(ReportPeriod period) => switch (period) {
    ReportPeriod.monthly => '12 months plus annual',
    ReportPeriod.quarterly => '4 quarters plus annual',
    ReportPeriod.annual => 'annual',
  };

  Widget _summary(BuildContext context, ReportResult report, ReportMode mode) {
    final double annual;
    String label;
    String? extra;
    if (_kind == ReportKind.profitLoss) {
      final net = report.net;
      annual = net == null || net.isEmpty ? 0 : net.last;
      label = 'Net profit / loss';
      final n = report.net?.length ?? 0;
      if (report.incomeGrid != null && report.expenseGrid != null && n > 0) {
        final income = report.incomeGrid!.values.fold(
          0.0,
          (sum, values) => sum + values.last,
        );
        final expenses = report.expenseGrid!.values.fold(
          0.0,
          (sum, values) => sum + values.last,
        );
        extra = 'Income ${money(income)}  ·  Expenses ${money(expenses)}';
      }
      if (annual < 0) label = 'Net loss';
    } else {
      final grid = report.grid ?? const <String, List<double>>{};
      annual = grid.values.fold(
        0.0,
        (sum, values) => sum + (values.isEmpty ? 0 : values.last),
      );
      label = _kind == ReportKind.superannuation
          ? 'Super for the year'
          : 'Annual total';
      final rows = report.rows.length;
      extra = '$rows ${_kind == ReportKind.wages ? 'employees' : 'categories'}';
    }
    final tint = switch (_kind) {
      ReportKind.income => context.tint.income,
      ReportKind.expenses => context.tint.expense,
      ReportKind.wages || ReportKind.superannuation => context.tint.wages,
      ReportKind.profitLoss => context.tint.reports,
    };
    return Container(
      padding: const EdgeInsets.all(17),
      decoration: BoxDecoration(
        color: tint,
        borderRadius: BorderRadius.circular(20),
        border: Border.all(
          color: context.tint.basHead.withValues(
            alpha: context.isDark ? 1 : 0.4,
          ),
        ),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.center,
        children: [
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  label.toUpperCase(),
                  style: context.text.labelSmall!.copyWith(
                    letterSpacing: 1.1,
                    color: context.scheme.onSurfaceVariant,
                  ),
                ),
                const SizedBox(height: 5),
                Text(
                  money(annual),
                  style: context.text.displayMedium!.copyWith(
                    fontSize: 30,
                    color: annual < 0 && _kind == ReportKind.profitLoss
                        ? context.scheme.error
                        : context.scheme.onSurface,
                  ),
                ),
                if (extra != null) ...[
                  const SizedBox(height: 4),
                  Text(
                    extra,
                    style: context.text.bodySmall!.copyWith(fontSize: 11),
                  ),
                ],
              ],
            ),
          ),
          IconBadge(
            icon: switch (_kind) {
              ReportKind.income => Icons.trending_up,
              ReportKind.expenses => Icons.trending_down,
              ReportKind.wages => Icons.people_outline,
              ReportKind.superannuation => Icons.savings_outlined,
              ReportKind.profitLoss => Icons.balance,
            },
            background: context.scheme.surface.withValues(alpha: 0.7),
            foreground: context.scheme.primary,
            size: 44,
          ),
        ],
      ),
    );
  }

  Widget _table(BuildContext context, ReportResult report) {
    if (report.rows.isEmpty) {
      return const SectionCard(
        child: EmptyState(
          icon: Icons.table_chart_outlined,
          title: 'No rows',
          message: 'Nothing in this worksheet falls in the chosen period.',
        ),
      );
    }
    final allHeaders = report.headers.skip(1).toList();
    int annualIndex = allHeaders.indexOf('Annual');
    final order = [
      if (annualIndex >= 0) annualIndex,
      for (var i = 0; i < allHeaders.length; i++)
        if (i != annualIndex) i,
    ];
    final headers = [for (final i in order) allHeaders[i]];
    final nameWidth = MediaQuery.sizeOf(context).width < 380 ? 118.0 : 136.0;
    var cellWidth = 90.0;
    const headerHeight = 38.0;
    const rowHeight = 42.0;

    Widget nameCell(
      String name, {
      bool header = false,
      bool bold = false,
      Color? background,
      bool first = false,
    }) {
      return Container(
        width: nameWidth,
        height: header ? headerHeight : rowHeight,
        padding: const EdgeInsets.only(left: 12, right: 8),
        alignment: Alignment.centerLeft,
        color: background,
        child: Text(
          name,
          maxLines: 2,
          overflow: TextOverflow.ellipsis,
          style: (header ? context.text.labelSmall! : context.text.bodySmall!)
              .copyWith(
                fontSize: header ? 9 : 11.5,
                fontWeight: bold
                    ? FontWeight.w800
                    : (header ? FontWeight.w700 : FontWeight.w500),
                letterSpacing: header ? 0.4 : 0,
                color: header
                    ? context.scheme.onSurfaceVariant
                    : context.scheme.onSurface,
              ),
        ),
      );
    }

    Widget valueCell(
      String value, {
      bool header = false,
      bool bold = false,
      Color? background,
      bool last = false,
    }) {
      return Container(
        width: cellWidth,
        height: header ? headerHeight : rowHeight,
        padding: const EdgeInsets.only(right: 10),
        alignment: Alignment.centerRight,
        color: background,
        child: Align(
          alignment: Alignment.centerRight,
          child: FittedBox(
            fit: BoxFit.scaleDown,
            alignment: Alignment.centerRight,
            child: Text(
              value,
              maxLines: 1,
              style:
                  (header ? context.text.labelSmall! : context.text.bodySmall!)
                      .copyWith(
                        fontSize: header ? 9 : 11.5,
                        fontWeight: bold
                            ? FontWeight.w800
                            : (header ? FontWeight.w700 : FontWeight.w500),
                        letterSpacing: header ? 0.2 : -0.1,
                        fontFeatures: const [FontFeature.tabularFigures()],
                        color: header
                            ? context.scheme.onSurfaceVariant
                            : (last
                                  ? context.scheme.onSurface
                                  : context.scheme.onSurfaceVariant),
                      ),
            ),
          ),
        ),
      );
    }

    return SectionCard(
      padding: EdgeInsets.zero,
      child: LayoutBuilder(
        builder: (context, constraints) {
          final available = math.max(0.0, constraints.maxWidth - nameWidth);
          cellWidth = math.max(
            90.0,
            available / math.max(1, headers.length),
          );
          return ClipRRect(
            borderRadius: BorderRadius.circular(20),
            child: SingleChildScrollView(
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Column(
                    children: [
                      nameCell(report.headers.first, header: true),
                      for (var i = 0; i < report.rows.length; i++)
                        if (_isBlankRow(report.rows[i]))
                          const SizedBox(height: 8)
                        else
                          nameCell(
                            report.rows[i].first,
                            bold: report.boldRows.contains(i),
                            first: i == 0,
                            background: report.boldRows.contains(i)
                                ? context.tint.sunken
                                : (i.isEven
                                      ? context.tint.sunken.withValues(
                                          alpha: 0.45,
                                        )
                                      : null),
                          ),
                    ],
                  ),
                  Expanded(
                    child: SingleChildScrollView(
                      scrollDirection: Axis.horizontal,
                      child: Column(
                        children: [
                          Row(
                            children: [
                              for (var c = 0; c < headers.length; c++)
                                valueCell(
                                  headers[c],
                                  header: true,
                                  last: c == headers.length - 1,
                                ),
                            ],
                          ),
                          for (var i = 0; i < report.rows.length; i++)
                            if (_isBlankRow(report.rows[i]))
                              const SizedBox(height: 8)
                            else
                              Row(
                                children: [
                                  for (var c = 0; c < order.length; c++)
                                    valueCell(
                                      report.rows[i][order[c] + 1],
                                      bold: report.boldRows.contains(i),
                                      last: c == 0 && annualIndex >= 0,
                                      background: report.boldRows.contains(i)
                                          ? context.tint.sunken
                                          : (i.isEven
                                                ? context.tint.sunken
                                                      .withValues(alpha: 0.45)
                                                : null),
                                    ),
                                ],
                              ),
                        ],
                      ),
                    ),
                  ),
                ],
              ),
            ),
          );
        },
      ),
    );
  }

  bool _isBlankRow(List<String> row) =>
      row.every((cell) => cell.trim().isEmpty);
}
