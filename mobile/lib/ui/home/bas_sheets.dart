import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/bas.dart' as bas;
import '../../core/money.dart';
import '../../data/qbs_database.dart' show Worksheet;
import '../../data/app_controller.dart';
import '../exporters.dart';
import '../theme/app_theme.dart';
import '../widgets/common.dart';
import 'extras_sheet.dart';

/// Titles for the single amounts that can be edited from the BAS tab.
const Map<String, String> editTitles = {
  '1C': 'Wine equalisation tax',
  '1D': 'Wine equalisation tax refundable',
  '1E': 'Luxury car tax',
  '1F': 'Luxury car tax refundable',
  '5B': 'Credit from PAYG instalment variation',
  '6A': 'FBT instalment',
  '6B': 'Credit from FBT instalment variation',
  '7': 'Deferred company instalment',
  '7C': 'Fuel tax credit over-claim',
  '7D': 'Fuel tax credit',
  'W4': 'Withheld, no ABN quoted',
  'G21': 'GST instalment amount',
  'G23': 'Varied GST instalment amount',
};

/// Edits one amount for one quarter. Saving zero clears it.
Future<void> showAmountEditor(
  BuildContext context,
  AppController controller, {
  required String label,
  required int quarter,
}) {
  return showBasSheet<void>(
    context,
    builder: (_) =>
        _AmountEditor(controller: controller, label: label, quarter: quarter),
  );
}

/// PAYG income tax instalment (5A) settings for one quarter: T7, T8, T9 and
/// the variation reason code T4. 5A uses T9, then T8, then T7.
Future<void> showPaygSettings(
  BuildContext context,
  AppController controller, {
  required int quarter,
}) {
  return showBasSheet<void>(
    context,
    builder: (_) => _PaygSettings(controller: controller, quarter: quarter),
  );
}

/// Read-only GST and PAYG figures for each month, with a PDF share.
Future<void> showMonthlySummary(
  BuildContext context,
  AppController controller,
) {
  return showBasSheet<void>(
    context,
    builder: (_) => _MonthlySummary(controller: controller),
  );
}

class _AmountEditor extends StatefulWidget {
  final AppController controller;
  final String label;
  final int quarter;

  const _AmountEditor({
    required this.controller,
    required this.label,
    required this.quarter,
  });

  @override
  State<_AmountEditor> createState() => _AmountEditorState();
}

class _AmountEditorState extends State<_AmountEditor> {
  late final TextEditingController _text;
  String? _error;

  @override
  void initState() {
    super.initState();
    final current = widget.controller.extraValue(widget.label, widget.quarter);
    final nil = bas.extraIsNil(
      widget.controller.extras,
      widget.label,
      widget.quarter,
    );
    _text = TextEditingController(
      text: nil ? '0' : (current == 0 ? '' : decimal(current)),
    );
  }

  @override
  void dispose() {
    _text.dispose();
    super.dispose();
  }

  void _save() {
    final raw = _text.text.trim();
    final value = raw.isEmpty ? 0.0 : parseAmount(raw);
    if (value == null || value < 0) {
      setState(() => _error = 'Enter an amount of zero or more.');
      return;
    }
    final rounded = roundCents(value);
    final values = <String, double>{widget.label: rounded};
    if (bas.nilVariationLabels.contains(widget.label)) {
      values[bas.nilMarkerLabel(widget.label)] =
          raw.isNotEmpty && rounded == 0 ? 1.0 : 0.0;
    }
    try {
      widget.controller.saveExtras(widget.quarter, values);
    } catch (error) {
      setState(() => _error = error.toString());
      return;
    }
    Navigator.of(context).pop();
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Text(
          '${widget.label} saved for ${bas.quarterShort[widget.quarter]}',
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final title = editTitles[widget.label] ?? widget.label;
    return SheetBody(
      children: [
        SheetHeader(
          'Edit ${widget.label}',
          subtitle: '$title · ${bas.quarterNames[widget.quarter]}',
        ),
        TextField(
          key: const Key('amount-editor-field'),
          controller: _text,
          autofocus: true,
          keyboardType: const TextInputType.numberWithOptions(decimal: true),
          inputFormatters: [ThousandsInputFormatter()],
          decoration: const InputDecoration(
            labelText: 'Amount',
            hintText: '0.00',
            prefixText: r'$ ',
          ),
          onSubmitted: (_) => _save(),
        ),
        const SizedBox(height: 10),
        Text(
          bas.nilVariationLabels.contains(widget.label)
              ? 'Saved for this quarter only. Leave blank to clear it; '
                  'enter 0 for nil.'
              : 'Saved for this quarter only. Enter 0 to clear it.',
          style: context.text.bodySmall!.copyWith(fontSize: 11.5),
        ),
        if (_error != null) ...[
          const SizedBox(height: 10),
          Text(
            _error!,
            style: context.text.bodySmall!.copyWith(
              color: context.tint.bad,
              fontSize: 12.5,
            ),
          ),
        ],
        const SizedBox(height: 16),
        _SheetActions(onSave: _save),
      ],
    );
  }
}

class _PaygSettings extends StatefulWidget {
  final AppController controller;
  final int quarter;

  const _PaygSettings({required this.controller, required this.quarter});

  @override
  State<_PaygSettings> createState() => _PaygSettingsState();
}

class _PaygSettingsState extends State<_PaygSettings> {
  late final TextEditingController _t7;
  late final TextEditingController _t8;
  late final TextEditingController _t9;
  late final TextEditingController _t4;
  late final double _direct5a;
  String? _error;

  @override
  void initState() {
    super.initState();
    final c = widget.controller;
    final q = widget.quarter;
    String text(String label) {
      final value = c.extraValue(label, q);
      return value == 0 ? '' : decimal(value);
    }

    _t7 = TextEditingController(text: text('T7'));
    _t8 = TextEditingController(text: text('T8'));
    _t9 = TextEditingController(
      text: bas.extraIsNil(c.extras, 'T9', q) ? '0' : text('T9'),
    );
    _t4 = TextEditingController(
      text: c.extraValue('T4', q) == 0
          ? ''
          : c.extraValue('T4', q).round().toString(),
    );
    _direct5a = c.extraValue('5A', q);
  }

  @override
  void dispose() {
    _t7.dispose();
    _t8.dispose();
    _t9.dispose();
    _t4.dispose();
    super.dispose();
  }

  double? _amount(TextEditingController field) {
    final raw = field.text.trim();
    if (raw.isEmpty) return 0;
    final value = parseAmount(raw);
    return value == null || value < 0 ? null : roundCents(value);
  }

  void _save() {
    final t7 = _amount(_t7);
    final t8 = _amount(_t8);
    final t9 = _amount(_t9);
    if (t7 == null || t8 == null || t9 == null) {
      setState(() => _error = 'Enter amounts of zero or more.');
      return;
    }
    final t4 = int.tryParse(_t4.text.trim()) ?? 0;
    final t9Text = _t9.text.trim();
    final values = <String, double>{
      'T7': t7,
      'T8': t8,
      'T9': t9,
      'T9_NIL': t9Text.isNotEmpty && t9 == 0 ? 1.0 : 0.0,
      'T4': t4.toDouble(),
      // A direct 5A amount is replaced by these settings, as on desktop.
      if (_direct5a != 0) '5A': 0,
    };
    try {
      widget.controller.saveExtras(widget.quarter, values);
    } catch (error) {
      setState(() => _error = error.toString());
      return;
    }
    Navigator.of(context).pop();
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Text(
          'PAYG instalment settings saved for ${bas.quarterShort[widget.quarter]}',
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return SheetBody(
      children: [
        SheetHeader(
          'PAYG instalment settings',
          subtitle: bas.quarterNames[widget.quarter],
        ),
        SectionCard(
          color: context.tint.warningBg,
          padding: const EdgeInsets.all(13),
          child: Text(
            'Enter the instalment the ATO supplied (T7). If you vary it, enter '
            'T8 or T9. 5A uses T9 if it is set, then T8, then T7.',
            style: context.text.bodySmall!.copyWith(
              color: context.tint.warningFg,
              fontSize: 12,
            ),
          ),
        ),
        if (_direct5a != 0) ...[
          const SizedBox(height: 10),
          Text(
            'A direct 5A amount of ${money(_direct5a)} is stored for this '
            'quarter. Saving replaces it with these settings.',
            style: context.text.bodySmall!.copyWith(
              color: context.tint.warningFg,
              fontSize: 12,
            ),
          ),
        ],
        const SizedBox(height: 14),
        _field(_t7, 'T7 · PAYG income tax instalment', 'pay-t7'),
        const SizedBox(height: 10),
        _field(_t8, 'T8 · Estimated tax for the year', 'pay-t8'),
        const SizedBox(height: 10),
        _field(_t9, 'T9 · Varied amount for the quarter', 'pay-t9'),
        const SizedBox(height: 10),
        TextField(
          key: const Key('pay-t4'),
          controller: _t4,
          keyboardType: TextInputType.number,
          inputFormatters: [FilteringTextInputFormatter.digitsOnly],
          decoration: const InputDecoration(
            labelText: 'T4 · Reason code (0 or blank for none)',
          ),
        ),
        if (_error != null) ...[
          const SizedBox(height: 10),
          Text(
            _error!,
            style: context.text.bodySmall!.copyWith(
              color: context.tint.bad,
              fontSize: 12.5,
            ),
          ),
        ],
        const SizedBox(height: 16),
        _SheetActions(onSave: _save),
      ],
    );
  }

  Widget _field(TextEditingController controller, String label, String key) {
    return TextField(
      key: Key(key),
      controller: controller,
      keyboardType: const TextInputType.numberWithOptions(decimal: true),
      inputFormatters: [ThousandsInputFormatter()],
      decoration: InputDecoration(
        labelText: label,
        hintText: '0.00',
        prefixText: r'$ ',
      ),
    );
  }
}

/// Shown above the monthly cards. These figures are not part of the BAS.
const String monthlyNote =
    "Monthly figures aren't included in your quarterly BAS. If you report "
    'monthly, use them as a guide and add them to your own BAS manually.';

class _MonthlySummary extends StatefulWidget {
  final AppController controller;

  const _MonthlySummary({required this.controller});

  @override
  State<_MonthlySummary> createState() => _MonthlySummaryState();
}

class _MonthlySummaryState extends State<_MonthlySummary> {
  /// Index into [bas.monthFullNames]: 0 is July, 11 is June.
  int _month = 0;

  static const _gstRows = [
    ('G1', 'Total sales'),
    ('', 'Does G1 include GST?'),
    ('G2', 'Export sales'),
    ('G3', 'Other GST-free sales'),
    ('G10', 'Capital purchases'),
    ('G11', 'Non-capital purchases'),
    ('1A', 'GST on sales'),
    ('1B', 'GST on purchases'),
  ];

  static const _paygRows = [
    ('W1', 'Total wages and salary'),
    ('W2', 'Amount withheld from W1'),
    ('W4', 'Withheld, no ABN quoted'),
    ('W3', 'Other amounts withheld'),
    ('W5', 'Total withheld (W2+W4+W3)'),
  ];

  @override
  Widget build(BuildContext context) {
    final controller = widget.controller;
    final ws = controller.worksheet!;
    final months = bas.monthlyBas(
      income: controller.income,
      expenses: controller.expenses,
      wages: controller.wages,
      fyEnd: ws.taxYear,
    );
    final values = months[_month].values;
    final full = bas.monthFullNames[_month];

    List<(String, String, String)> rows(
      List<(String, String)> spec,
    ) => [
      for (final (code, label) in spec)
        (
          code,
          label,
          code.isEmpty ? 'No' : money(values[code] ?? 0),
        ),
    ];

    return SheetBody(
      children: [
        SheetHeader(
          'Monthly',
          subtitle: 'FY ${ws.fy} · GST and PAYG by month',
        ),
        _monthBar(context, ws),
        const SizedBox(height: 12),
        SectionCard(
          padding: const EdgeInsets.all(13),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Icon(
                Icons.info_outline,
                size: 18,
                color: context.scheme.primary,
              ),
              const SizedBox(width: 9),
              Expanded(
                child: Text(
                  monthlyNote,
                  key: const Key('monthly-note'),
                  style: context.text.bodySmall!.copyWith(fontSize: 11.5),
                ),
              ),
            ],
          ),
        ),
        const SizedBox(height: 12),
        _MonthCard(
          key: ValueKey('monthly-gst-$_month'),
          title: 'GST Summary for $full',
          rows: rows(_gstRows),
        ),
        const SizedBox(height: 10),
        _MonthCard(
          key: ValueKey('monthly-payg-$_month'),
          title: 'PAYG Withholding for $full',
          rows: rows(_paygRows),
        ),
        const SizedBox(height: 14),
        Row(
          children: [
            Expanded(
              child: OutlinedButton.icon(
                key: const Key('monthly-share-pdf'),
                onPressed: () => guardAction(
                  context,
                  () => shareMonthlyPdf(controller, _month),
                ),
                icon: const Icon(Icons.picture_as_pdf_outlined, size: 18),
                label: const Text('Export PDF'),
              ),
            ),
            const SizedBox(width: 10),
            Expanded(
              child: FilledButton(
                key: const Key('monthly-done'),
                onPressed: () => Navigator.of(context).pop(),
                child: const Text('Done'),
              ),
            ),
          ],
        ),
      ],
    );
  }

  /// July to June. The first six months sit under the earlier calendar year.
  Widget _monthBar(BuildContext context, Worksheet ws) {
    final firstYear = ws.taxYear - 1;
    Widget month(int i) {
      final year = i < 6 ? firstYear : ws.taxYear;
      return Padding(
        padding: const EdgeInsets.only(right: 5),
        child: Tooltip(
          message: '${bas.monthFullNames[i]} $year',
          child: ChoiceChip(
            key: Key('monthly-month-$i'),
            label: Text(bas.monthNames[i]),
            selected: _month == i,
            onSelected: (_) => setState(() => _month = i),
            labelStyle: context.text.bodySmall!.copyWith(
              fontSize: 12,
              fontWeight: _month == i ? FontWeight.w800 : FontWeight.w500,
              color: _month == i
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
      );
    }

    final yearStyle = context.text.labelMedium!.copyWith(
      fontWeight: FontWeight.w800,
      color: context.scheme.onSurfaceVariant,
    );
    return SingleChildScrollView(
      scrollDirection: Axis.horizontal,
      child: Row(
        children: [
          Text('$firstYear', style: yearStyle),
          const SizedBox(width: 8),
          for (var i = 0; i < 6; i++) month(i),
          const SizedBox(width: 6),
          for (var i = 6; i < 12; i++) month(i),
          const SizedBox(width: 8),
          Text('${ws.taxYear}', style: yearStyle),
        ],
      ),
    );
  }
}

/// A read-only card of monthly figures: label, ATO code and value.
class _MonthCard extends StatelessWidget {
  final String title;
  final List<(String, String, String)> rows;

  const _MonthCard({
    super.key,
    required this.title,
    required this.rows,
  });

  @override
  Widget build(BuildContext context) {
    return SectionCard(
      padding: const EdgeInsets.fromLTRB(14, 12, 14, 10),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text(
            title,
            style: context.text.titleMedium!.copyWith(fontSize: 14),
          ),
          const SizedBox(height: 6),
          for (final (code, label, value) in rows)
            Padding(
              padding: const EdgeInsets.symmetric(vertical: 5),
              child: Row(
                children: [
                  Expanded(
                    child: Text(
                      label,
                      style: context.text.bodySmall!.copyWith(fontSize: 12),
                    ),
                  ),
                  SizedBox(
                    width: 34,
                    child: Text(
                      code,
                      style: context.text.labelSmall!.copyWith(
                        fontWeight: FontWeight.w800,
                      ),
                    ),
                  ),
                  SizedBox(
                    width: 104,
                    child: Text(
                      value,
                      textAlign: TextAlign.right,
                      style: context.text.bodyMedium!.copyWith(
                        fontWeight: FontWeight.w700,
                        fontFeatures: const [FontFeature.tabularFigures()],
                      ),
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

class _SheetActions extends StatelessWidget {
  final VoidCallback onSave;

  const _SheetActions({required this.onSave});

  @override
  Widget build(BuildContext context) {
    return Row(
      children: [
        Expanded(
          child: OutlinedButton(
            onPressed: () => Navigator.of(context).pop(),
            child: const Text('Cancel'),
          ),
        ),
        const SizedBox(width: 10),
        Expanded(
          child: FilledButton.icon(
            key: const Key('sheet-save'),
            onPressed: onSave,
            icon: const Icon(Icons.check, size: 18),
            label: const Text('Save'),
          ),
        ),
      ],
    );
  }
}
