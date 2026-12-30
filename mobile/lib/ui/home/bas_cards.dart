import 'package:material_ui/material_ui.dart';

import '../../core/bas.dart' as bas;
import '../../core/money.dart';
import '../../core/reports.dart' as reports;
import '../../core/rules.dart';
import '../../data/app_controller.dart';
import '../exporters.dart';
import '../settings/worksheet_sheets.dart';
import '../theme/app_theme.dart';
import '../widgets/common.dart';
import 'bas_sheets.dart';
import 'extras_sheet.dart';


/// GST options in use for the selected view: one for a quarter, the set of
/// options across the four quarters for the annual view.
List<int> _optionsInUse(AppController c) => bas.gstOptionsUsed(
  c.extras,
  quarter: c.isAnnual ? null : c.selectedQuarter,
);

/// The option shared by all four quarters, or null when they differ.
int? _annualGstOption(AppController controller) {
  final options = bas.gstOptionsUsed(controller.extras);
  return options.length == 1 ? options.first : null;
}

/// Opens the amount editor for [label] in the selected quarter. Null in the
/// annual view, where amounts are read-only.
VoidCallback? _editAmount(BuildContext context, AppController c, String label) {
  if (c.isAnnual) return null;
  return () =>
      showAmountEditor(context, c, label: label, quarter: c.selectedQuarter);
}

/// Opens the PAYG instalment (5A) settings for the selected quarter.
VoidCallback? _editPayg(BuildContext context, AppController c) {
  if (c.isAnnual) return null;
  return () => showPaygSettings(context, c, quarter: c.selectedQuarter);
}

String _optionSummary(AppController c) {
  final quarter = c.selectedQuarter;
  final current = quarter == 0
      ? _annualGstOption(c)
      : bas.gstOptionFor(c.extras, quarter);
  return current == null ? 'Mixed option' : 'Option $current';
}

String _formSummary(AppController c) {
  final form = bas.formFor(c.extras);
  return form == bas.defaultForm ? 'All fields' : bas.formNames[form]!;
}

/// The GST reporting option and BAS form combined into one compact row.
/// Both are set-and-forget choices, so they open together in a sheet.
class BasSettingsCard extends StatelessWidget {
  final AppController controller;
  final Map<String, double> values;

  const BasSettingsCard({
    super.key,
    required this.controller,
    required this.values,
  });

  @override
  Widget build(BuildContext context) {
    final form = bas.formFor(controller.extras);
    final hidden = bas.hiddenValues(form, values);
    final quarter = controller.selectedQuarter;
    return SectionCard(
      key: const Key('bas-settings-row'),
      padding: const EdgeInsets.fromLTRB(14, 12, 12, 12),
      onTap: () => showBasSettingsSheet(context, controller, values),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            children: [
              IconBadge(
                icon: Icons.tune,
                background: context.scheme.primaryContainer,
                foreground: context.scheme.primary,
                size: 34,
              ),
              const SizedBox(width: 10),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      '${_optionSummary(controller)} · ${_formSummary(controller)}',
                      key: const Key('bas-settings-summary'),
                      style: context.text.bodyMedium!.copyWith(
                        fontSize: 13.5,
                        fontWeight: FontWeight.w700,
                      ),
                    ),
                    const SizedBox(height: 1),
                    Text(
                      quarter == 0
                          ? 'Annual view · reporting option and BAS form'
                          : 'Reporting option and BAS form · ${bas.quarterShort[quarter]}',
                      style: context.text.bodySmall!.copyWith(fontSize: 11),
                    ),
                  ],
                ),
              ),
              Icon(
                Icons.chevron_right,
                size: 19,
                color: context.scheme.onSurfaceVariant,
              ),
            ],
          ),
          if (hidden.isNotEmpty) ...[
            const SizedBox(height: 8),
            Text(
              'Hidden by this form but still counted: '
              '${hidden.map((h) => '${h.token} ${money(h.amount)}').join(', ')}',
              key: const Key('bas-form-hidden'),
              style: context.text.bodySmall!.copyWith(fontSize: 11),
            ),
          ],
        ],
      ),
    );
  }
}

Future<void> showBasSettingsSheet(
  BuildContext context,
  AppController controller,
  Map<String, double> values,
) {
  return showBasSheet<void>(
    context,
    builder: (ctx) => AnimatedBuilder(
      animation: controller,
      builder: (ctx, _) {
        final quarter = controller.selectedQuarter;
        final current = quarter == 0
            ? _annualGstOption(controller)
            : bas.gstOptionFor(controller.extras, quarter);
        final form = bas.formFor(controller.extras);
        final hidden = bas.hiddenValues(form, values);
        return SheetBody(
          children: [
            SheetHeader(
              'Reporting option & form',
              subtitle: quarter == 0
                  ? 'Annual view · select a quarter to change the GST option'
                  : bas.quarterNames[quarter]!,
            ),
            Text(
              'GST reporting option',
              style: context.text.labelMedium!.copyWith(
                fontWeight: FontWeight.w700,
                color: context.scheme.onSurface,
                fontSize: 12.5,
              ),
            ),
            const SizedBox(height: 6),
            KeyedSubtree(
              key: ValueKey('gst-option-$quarter-$current'),
              child: DropdownButtonFormField<int>(
                key: const Key('gst-option-picker'),
                initialValue: current,
                isExpanded: true,
                hint: const Text('Mixed across quarters'),
                decoration: const InputDecoration(isDense: true),
                items: [
                  for (final value in const [1, 2, 3])
                    DropdownMenuItem(
                      value: value,
                      child: Text(
                        bas.gstOptionLabels[value]!,
                        overflow: TextOverflow.ellipsis,
                      ),
                    ),
                ],
                onChanged: quarter == 0
                    ? null
                    : (value) {
                        if (value == null) return;
                        guardAction(
                          ctx,
                          () async => controller.saveExtras(quarter, {
                            'gst_option': value.toDouble(),
                          }),
                        );
                      },
              ),
            ),
            const SizedBox(height: 14),
            Text(
              'My BAS Form',
              style: context.text.labelMedium!.copyWith(
                fontWeight: FontWeight.w700,
                color: context.scheme.onSurface,
                fontSize: 12.5,
              ),
            ),
            const SizedBox(height: 6),
            KeyedSubtree(
              key: ValueKey('bas-form-$form'),
              child: DropdownButtonFormField<String>(
                key: const Key('bas-form-picker'),
                initialValue: form,
                isExpanded: true,
                decoration: const InputDecoration(isDense: true),
                items: [
                  for (final code in bas.formCodes)
                    DropdownMenuItem(
                      value: code,
                      child: Text(bas.formNames[code]!),
                    ),
                ],
                onChanged: (code) {
                  if (code == null || code == form) return;
                  guardAction(
                    ctx,
                    () async => controller.saveExtras(0, {
                      bas.formLabel: bas.formCodes.indexOf(code).toDouble(),
                    }),
                  );
                },
              ),
            ),
            if (hidden.isNotEmpty) ...[
              const SizedBox(height: 10),
              Text(
                'Hidden by this form but still counted: '
                '${hidden.map((h) => '${h.token} ${money(h.amount)}').join(', ')}',
                key: const Key('bas-form-hidden-sheet'),
                style: context.text.bodySmall!.copyWith(fontSize: 11),
              ),
            ],
            const SizedBox(height: 16),
            FilledButton(
              key: const Key('bas-settings-done'),
              onPressed: () => Navigator.of(ctx).pop(),
              child: const Text('Done'),
            ),
          ],
        );
      },
    ),
  );
}

/// Sales and purchases. The lines depend on the GST option in use: option 1
/// lists G1 to G11, option 2 explains the annual report, option 3 shows the
/// instalment block (G21 to G24).
class BasGstCard extends StatelessWidget {
  final AppController controller;
  final Map<String, double> values;

  const BasGstCard({super.key, required this.controller, required this.values});

  @override
  Widget build(BuildContext context) {
    final c = controller;
    final used = _optionsInUse(c);
    final option3 = used.contains(3);
    return _FigureCard(
      icon: Icons.trending_up,
      title: 'GST',
      caption: 'Sales and purchases',
      note: option3
          ? 'Option 3 reports the instalment (G21, or G23 if varied) at 1A '
                'and leaves 1B blank.'
          : 'Income is stored with GST included, so G1 includes GST.',
      children: [
        if (used.contains(1)) ...[
          BasRow(
            key: const Key('row-G1'),
            label: 'Total sales',
            code: 'G1',
            value: values['G1'] ?? 0,
          ),
          _InfoRow(label: 'Does G1 include GST?', value: 'Yes'),
          BasRow(label: 'Export sales', code: 'G2', value: values['G2'] ?? 0),
          BasRow(
            label: 'Other GST-free sales',
            code: 'G3',
            value: values['G3'] ?? 0,
          ),
          BasRow(
            label: 'Capital purchases',
            code: 'G10',
            value: values['G10'] ?? 0,
          ),
          BasRow(
            label: 'Non-capital purchases',
            code: 'G11',
            value: values['G11'] ?? 0,
          ),
        ],
        if (used.contains(2)) const _Option2Notes(),
        if (option3)
          BasOption3Block(
            key: ValueKey(
              'option3-${c.selectedQuarter}-${_option3Signature(c)}',
            ),
            controller: c,
            values: values,
          ),
      ],
    );
  }
}

/// The stored G21 to G24 for the selected quarter, so the option 3 fields
/// reload whenever those values change (saved here or on the labels sheet).
String _option3Signature(AppController c) {
  final q = c.selectedQuarter;
  if (q == 0) return 'annual';
  return [
    for (final label in ['G21', 'G22', 'G23', 'G24'])
      '${c.extraValue(label, q)}${bas.extraIsNil(c.extras, label, q) ? '!' : ''}',
  ].join('|');
}

/// Option 2: the annual report explanation that replaces G1 to G11.
class _Option2Notes extends StatelessWidget {
  const _Option2Notes();

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(top: 6, bottom: 4),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            bas.gstOption2Title,
            style: context.text.titleMedium!.copyWith(fontSize: 13.5),
          ),
          const SizedBox(height: 6),
          for (final note in bas.gstOption2Notes)
            Padding(
              padding: const EdgeInsets.only(bottom: 6),
              child: Text(
                note,
                style: context.text.bodySmall!.copyWith(fontSize: 11.5),
              ),
            ),
        ],
      ),
    );
  }
}

/// Option 3: G21 (instalment), OR, G22 (estimate), G23 (varied, worked out
/// from G22 when blank), G24 (reason code) and a Save for the quarter. The
/// annual view shows the four quarters read-only.
class BasOption3Block extends StatefulWidget {
  final AppController controller;
  final Map<String, double> values;

  const BasOption3Block({
    super.key,
    required this.controller,
    required this.values,
  });

  @override
  State<BasOption3Block> createState() => _BasOption3BlockState();
}

class _BasOption3BlockState extends State<BasOption3Block> {
  late final TextEditingController _g21;
  late final TextEditingController _g22;
  late final TextEditingController _g23;
  int _reason = 0;

  bool get _annual => widget.controller.isAnnual;
  int get _quarter => widget.controller.selectedQuarter;

  @override
  void initState() {
    super.initState();
    final c = widget.controller;
    final q = _quarter;
    String text(String label) {
      final value = c.extraValue(label, q);
      return value == 0 ? '' : decimal(value);
    }

    _g21 = TextEditingController(text: _annual ? '' : text('G21'));
    _g22 = TextEditingController(text: _annual ? '' : text('G22'));
    _g23 = TextEditingController(
      text: _annual
          ? ''
          : (bas.extraIsNil(c.extras, 'G23', q) ? '0' : text('G23')),
    );
    _reason = _annual ? 0 : c.extraValue('G24', q).round();
  }

  @override
  void dispose() {
    _g21.dispose();
    _g22.dispose();
    _g23.dispose();
    super.dispose();
  }

  /// G23 that the typed G22 would give for this quarter: its share of the year
  /// less the option 3 instalments paid in earlier quarters.
  double _autoFor(double g22) {
    final extras = widget.controller.extras;
    var paid = 0.0;
    for (var p = 1; p < _quarter; p++) {
      if (bas.gstOptionFor(extras, p) == 3) paid += bas.gstInstalment(extras, p);
    }
    final due = roundCents(bas.gstPct[_quarter]! * g22 - paid);
    return due < 0 ? 0 : due;
  }

  double _num(TextEditingController field) => parseAmount(field.text) ?? 0;

  Future<void> _save() async {
    final g21 = roundCents(_num(_g21));
    final g22 = roundCents(_num(_g22));
    final g23Parsed = parseAmount(_g23.text);
    final g23 = roundCents(g23Parsed ?? 0);
    final g23Nil =
        g23Parsed != null && _g23.text.trim().isNotEmpty && g23 == 0;
    final q = _quarter;
    await guardAction(context, () async {
      widget.controller.saveExtras(q, {
        'G21': g21,
        'G22': g22,
        'G23': g23,
        bas.nilMarkerLabel('G23'): g23Nil ? 1.0 : 0.0,
        'G24': _reason.toDouble(),
      });
    });
    if (mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('GST instalment details saved for Q$q')),
      );
    }
  }

  Future<void> _showHelp() {
    return showDialog<void>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Varied GST instalment (G23)'),
        content: Text(bas.option3Help),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(ctx).pop(),
            child: const Text('OK'),
          ),
        ],
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final c = widget.controller;
    final muted = context.text.bodySmall!.copyWith(fontSize: 11.5);
    if (_annual) return _readOnly(context, c);

    final g21 = _num(_g21);
    final g22 = _num(_g22);
    final g23 = _num(_g23);
    final g23Nil =
        parseAmount(_g23.text) != null &&
        _g23.text.trim().isNotEmpty &&
        roundCents(g23) == 0;
    final notes = <String>[
      if (g21 != 0 && (g22 != 0 || g23 != 0 || g23Nil))
        'G21 and G22 or G23 are both set. G21 is not used when G23 or G22 '
            'is set.',
      if (!g23Nil && g23 == 0 && g22 != 0)
        'Varied amount is worked out from G22: ${money(_autoFor(g22))}',
    ];

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        TextField(
          key: const Key('opt3-g21'),
          controller: _g21,
          keyboardType: const TextInputType.numberWithOptions(decimal: true),
          inputFormatters: [ThousandsInputFormatter()],
          decoration: const InputDecoration(
            labelText: 'G21 · GST instalment',
            hintText: '0.00',
            prefixText: r'$ ',
            isDense: true,
          ),
          onChanged: (_) => setState(() {}),
        ),
        Padding(
          padding: const EdgeInsets.symmetric(vertical: 6),
          child: Text('OR', style: muted),
        ),
        TextField(
          key: const Key('opt3-g22'),
          controller: _g22,
          keyboardType: const TextInputType.numberWithOptions(decimal: true),
          inputFormatters: [ThousandsInputFormatter()],
          decoration: const InputDecoration(
            labelText: 'G22 · Est. GST for year',
            hintText: '0.00',
            prefixText: r'$ ',
            isDense: true,
          ),
          onChanged: (_) => setState(() {}),
        ),
        const SizedBox(height: 10),
        Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Expanded(
              child: TextField(
                key: const Key('opt3-g23'),
                controller: _g23,
                keyboardType: const TextInputType.numberWithOptions(
                  decimal: true,
                ),
                inputFormatters: [ThousandsInputFormatter()],
                decoration: const InputDecoration(
                  labelText: 'G23 · Varied amount',
                  hintText: '0.00',
                  prefixText: r'$ ',
                  isDense: true,
                ),
                onChanged: (_) => setState(() {}),
              ),
            ),
            IconButton(
              key: const Key('opt3-help'),
              tooltip: 'How G23 is worked out',
              icon: const Icon(Icons.help_outline, size: 20),
              onPressed: _showHelp,
            ),
          ],
        ),
        const SizedBox(height: 10),
        Tooltip(
          message: 'Choose a reason code for varying the GST amount.',
          child: DropdownButtonFormField<int>(
            key: const Key('opt3-reason'),
            initialValue: _reason,
            isExpanded: true,
            decoration: const InputDecoration(
              labelText: 'G24 · Reason code for variation',
              isDense: true,
            ),
            items: [
              const DropdownMenuItem(value: 0, child: Text('None')),
              for (final (code, text) in bas.reasonCodes)
                DropdownMenuItem(
                  value: code,
                  child: Text(text, overflow: TextOverflow.ellipsis),
                ),
            ],
            onChanged: (value) {
              if (value != null) setState(() => _reason = value);
            },
          ),
        ),
        for (final note in notes)
          Padding(
            padding: const EdgeInsets.only(top: 8),
            child: Text(
              note,
              style: context.text.bodySmall!.copyWith(
                fontSize: 11.5,
                color: context.tint.warningFg,
              ),
            ),
          ),
        const SizedBox(height: 10),
        Align(
          alignment: Alignment.centerRight,
          child: FilledButton.icon(
            key: const Key('opt3-save'),
            onPressed: _save,
            icon: const Icon(Icons.check, size: 18),
            label: const Text('Save'),
          ),
        ),
      ],
    );
  }

  Widget _readOnly(BuildContext context, AppController c) {
    final reasons = {
      for (var q = 1; q <= 4; q++) c.extraValue('G24', q).round(),
    }..remove(0);
    final reason = reasons.length == 1 ? reasons.first : 0;
    final reasonText = [
      for (final (code, text) in bas.reasonCodes)
        if (code == reason) text,
    ];
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        BasRow(
          label: 'GST instalment',
          code: 'G21',
          value: widget.values['G21'] ?? 0,
        ),
        BasRow(
          label: 'Est. GST for year',
          code: 'G22',
          value: widget.values['G22'] ?? 0,
        ),
        BasRow(
          label: 'Varied amount',
          code: 'G23',
          value: widget.values['G23'] ?? 0,
        ),
        _InfoRow(
          label: 'Reason code for variation (G24)',
          value: reasonText.isEmpty ? 'None' : reasonText.first,
        ),
        Padding(
          padding: const EdgeInsets.only(top: 6),
          child: Text(
            'The annual view is read-only. Pick a quarter to edit G21 to G24.',
            style: context.text.bodySmall!.copyWith(fontSize: 11.5),
          ),
        ),
      ],
    );
  }
}

/// PAYG withholding: W1, W2, W4, W3 and the total W5, filtered by the form.
/// The 5A line is always shown here, as on the desktop, and opens the PAYG
/// instalment settings for the quarter.
class BasPaygCard extends StatelessWidget {
  final AppController controller;
  final Map<String, double> values;

  const BasPaygCard({
    super.key,
    required this.controller,
    required this.values,
  });

  @override
  Widget build(BuildContext context) {
    final c = controller;
    final form = bas.formFor(c.extras);
    final paygSet = c.isAnnual
        ? true
        : bas.paygOptionSet(c.extras, c.selectedQuarter);
    final payg5aLabel = c.isAnnual
        ? 'Annual PAYG income tax'
        : paygSet
        ? 'PAYG income tax instalment'
        : 'No PAYG instalment set';
    return _FigureCard(
      icon: Icons.people_outline,
      title: 'PAYG withholding',
      caption: 'Wages and amounts withheld',
      note: 'W2 comes from Withheld PAYG rows, W4 from Withheld No ABN rows '
          'and W3 from Withheld Other rows. W4 can also be entered for the '
          'quarter.',
      children: [
        BasRow(
          label: payg5aLabel,
          code: '5A',
          value: values['5A'] ?? 0,
          onTap: _editPayg(context, c),
        ),
        if (bas.formShows(form, 'W1'))
          BasRow(
            label: 'Total wages and salary',
            code: 'W1',
            value: values['W1'] ?? 0,
          ),
        if (bas.formShows(form, 'W2'))
          BasRow(
            label: 'Amount withheld from W1',
            code: 'W2',
            value: values['W2'] ?? 0,
          ),
        if (bas.formShows(form, 'W4'))
          BasRow(
            label: 'Withheld, no ABN quoted',
            code: 'W4',
            value: values['W4'] ?? 0,
            onTap: _editAmount(context, c, 'W4'),
          ),
        if (bas.formShows(form, 'W3'))
          BasRow(
            label: 'Other amounts withheld',
            code: 'W3',
            value: values['W3'] ?? 0,
          ),
        if (bas.formShows(form, 'W5')) ...[
          const DividerLine(),
          BasRow(
            label: 'Total withheld (W2+W4+W3)',
            code: 'W5',
            value: values['W5'] ?? 0,
            emphasis: true,
          ),
        ],
      ],
    );
  }
}

/// Amounts you owe the ATO: 1A, 1C, 1E, 4 (W5), 5A, 6A, 7 and 7C.
class BasOweCard extends StatelessWidget {
  final AppController controller;
  final Map<String, double> values;

  const BasOweCard({super.key, required this.controller, required this.values});

  @override
  Widget build(BuildContext context) {
    final c = controller;
    final form = bas.formFor(c.extras);
    final option3 = _optionsInUse(c).contains(3);
    return _FigureCard(
      icon: Icons.north_east,
      title: 'Amounts you owe the ATO',
      caption: 'Added into 8A',
      note: c.isAnnual
          ? 'The annual view adds the four quarters. Pick a quarter to edit.'
          : 'Tap a row with the pencil to change it for this quarter.',
      children: [
        BasRow(
          label: option3 ? 'GST instalment' : 'GST on sales',
          code: '1A',
          value: values['1A'] ?? 0,
        ),
        if (bas.formShows(form, '1C'))
          BasRow(
            label: 'Wine equalisation tax',
            code: '1C',
            value: values['1C'] ?? 0,
            onTap: _editAmount(context, c, '1C'),
          ),
        if (bas.formShows(form, '1E'))
          BasRow(
            label: 'Luxury car tax',
            code: '1E',
            value: values['1E'] ?? 0,
            onTap: _editAmount(context, c, '1E'),
          ),
        if (bas.formShows(form, '4'))
          BasRow(
            label: 'PAYG tax withheld',
            code: '4',
            value: values['W5'] ?? 0,
          ),
        if (bas.formShows(form, '5A'))
          BasRow(
            label: 'PAYG income tax instalment',
            code: '5A',
            value: values['5A'] ?? 0,
            onTap: _editPayg(context, c),
          ),
        if (bas.formShows(form, '6A'))
          BasRow(
            label: 'FBT instalment',
            code: '6A',
            value: values['6A'] ?? 0,
            onTap: _editAmount(context, c, '6A'),
          ),
        if (bas.formShows(form, '7'))
          BasRow(
            label: 'Deferred company instalment',
            code: '7',
            value: values['7'] ?? 0,
            onTap: _editAmount(context, c, '7'),
          ),
        if (bas.formShows(form, '7C'))
          BasRow(
            label: 'Fuel tax credit over-claim',
            code: '7C',
            value: values['7C'] ?? 0,
            onTap: _editAmount(context, c, '7C'),
          ),
        const DividerLine(),
        BasRow(
          label: 'Total amounts you owe',
          code: '8A',
          value: values['8A'] ?? 0,
          emphasis: true,
        ),
      ],
    );
  }
}

/// Amounts the ATO owes you: 1B, 1D, 1F, 5B, 6B and 7D.
class BasOwedCard extends StatelessWidget {
  final AppController controller;
  final Map<String, double> values;

  const BasOwedCard({
    super.key,
    required this.controller,
    required this.values,
  });

  @override
  Widget build(BuildContext context) {
    final c = controller;
    final form = bas.formFor(c.extras);
    return _FigureCard(
      icon: Icons.south_west,
      title: 'Amounts the ATO owes you',
      caption: 'Added into 8B',
      note: '1B is the business share of GST on G10 and G11.',
      children: [
        BasRow(label: 'GST on purchases', code: '1B', value: values['1B'] ?? 0),
        if (bas.formShows(form, '1D'))
          BasRow(
            label: 'Wine equalisation tax refundable',
            code: '1D',
            value: values['1D'] ?? 0,
            onTap: _editAmount(context, c, '1D'),
          ),
        if (bas.formShows(form, '1F'))
          BasRow(
            label: 'Luxury car tax refundable',
            code: '1F',
            value: values['1F'] ?? 0,
            onTap: _editAmount(context, c, '1F'),
          ),
        if (bas.formShows(form, '5B'))
          BasRow(
            label: 'Credit from PAYG instalment variation',
            code: '5B',
            value: values['5B'] ?? 0,
            onTap: _editAmount(context, c, '5B'),
          ),
        if (bas.formShows(form, '6B'))
          BasRow(
            label: 'Credit from FBT instalment variation',
            code: '6B',
            value: values['6B'] ?? 0,
            onTap: _editAmount(context, c, '6B'),
          ),
        if (bas.formShows(form, '7D'))
          BasRow(
            label: 'Fuel tax credit',
            code: '7D',
            value: values['7D'] ?? 0,
            onTap: _editAmount(context, c, '7D'),
          ),
        const DividerLine(),
        BasRow(
          label: 'Total amounts the ATO owes you',
          code: '8B',
          value: values['8B'] ?? 0,
          emphasis: true,
        ),
      ],
    );
  }
}

/// Is 8A more than 8B, the payment or refund at 9, and the workings.
class BasPaymentCard extends StatelessWidget {
  final Map<String, double> values;

  const BasPaymentCard({super.key, required this.values});

  @override
  Widget build(BuildContext context) {
    final tint = context.tint;
    final scheme = context.scheme;
    final nine = values['9'] ?? 0;
    final owes = nine > 0.005;
    final refund = nine < -0.005;
    final tone = owes
        ? tint.bad
        : refund
        ? tint.ok
        : scheme.onSurface;
    final muted = scheme.onSurfaceVariant;
    final a = values['8A'] ?? 0;
    final b = values['8B'] ?? 0;

    return SectionCard(
      padding: const EdgeInsets.fromLTRB(15, 14, 15, 14),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text(
            'Payment or refund?',
            style: context.text.titleMedium!.copyWith(fontSize: 14.5),
          ),
          const SizedBox(height: 10),
          Row(
            crossAxisAlignment: CrossAxisAlignment.end,
            children: [
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      'Is 8A more than 8B?',
                      style: context.text.labelMedium!.copyWith(
                        fontWeight: FontWeight.w700,
                      ),
                    ),
                    const SizedBox(height: 6),
                    Text(
                      'Yes. 8A - 8B is shown at 9 and is payable to the ATO.',
                      style: context.text.bodySmall!.copyWith(
                        fontSize: 11.5,
                        color: owes ? tone : muted,
                        fontWeight: owes ? FontWeight.w700 : FontWeight.w400,
                      ),
                    ),
                    const SizedBox(height: 3),
                    Text(
                      'No. 8B - 8A is shown at 9 and is refundable to you.',
                      style: context.text.bodySmall!.copyWith(
                        fontSize: 11.5,
                        color: refund ? tone : muted,
                        fontWeight: refund ? FontWeight.w700 : FontWeight.w400,
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(width: 12),
              Column(
                crossAxisAlignment: CrossAxisAlignment.end,
                children: [
                  Text(
                    owes
                        ? 'Amount owing to ATO'
                        : refund
                        ? 'Refund due to you'
                        : 'Nothing owing or refundable',
                    style: context.text.labelSmall!.copyWith(
                      fontSize: 10,
                      color: muted,
                    ),
                  ),
                  const SizedBox(height: 2),
                  Text(
                    money(nine.abs()),
                    key: const Key('payment-9'),
                    style: moneyStyle(
                      context,
                      size: 26,
                      weight: FontWeight.w800,
                      color: tone,
                    ),
                  ),
                ],
              ),
            ],
          ),
          const DividerLine(),
          Text(
            '9 = 8A - 8B = ${money(a)} - ${money(b)} = ${money(nine)}\n'
            '8A = 1A + 4 + 5A + 6A + 7 + 1C + 1E + 7C = ${money(a)}\n'
            '8B = 1B + 5B + 6B + 1D + 1F + 7D = ${money(b)}',
            style: context.text.bodySmall!.copyWith(
              fontSize: 11,
              height: 1.5,
              fontFeatures: const [FontFeature.tabularFigures()],
            ),
          ),
        ],
      ),
    );
  }
}

/// PDF, CSV and TSV of the period on screen.
class BasExportRow extends StatelessWidget {
  final AppController controller;

  const BasExportRow({super.key, required this.controller});

  @override
  Widget build(BuildContext context) {
    final c = controller;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Text(
          'EXPORT THIS BAS',
          style: context.text.labelSmall!.copyWith(
            letterSpacing: 1.1,
            color: context.scheme.primary,
            fontWeight: FontWeight.w800,
          ),
        ),
        const SizedBox(height: 8),
        Row(
          children: [
            Expanded(
              child: OutlinedButton.icon(
                key: const Key('export-pdf'),
                onPressed: () => guardAction(context, () => shareBasPdfFile(c)),
                icon: const Icon(Icons.picture_as_pdf_outlined, size: 18),
                label: const Text('PDF'),
              ),
            ),
            const SizedBox(width: 8),
            Expanded(
              child: OutlinedButton.icon(
                key: const Key('export-csv'),
                onPressed: () => guardAction(
                  context,
                  () => shareBasTable(c, reports.TableFormat.csv),
                ),
                icon: const Icon(Icons.table_chart_outlined, size: 18),
                label: const Text('CSV'),
              ),
            ),
            const SizedBox(width: 8),
            Expanded(
              child: OutlinedButton.icon(
                key: const Key('export-tsv'),
                onPressed: () => guardAction(
                  context,
                  () => shareBasTable(c, reports.TableFormat.tsv),
                ),
                icon: const Icon(Icons.table_rows_outlined, size: 18),
                label: const Text('TSV'),
              ),
            ),
          ],
        ),
        const SizedBox(height: 6),
        Text(
          'Copy the summary or share the .qbs file from the share icon.',
          style: context.text.bodySmall!.copyWith(fontSize: 11),
        ),
      ],
    );
  }
}

/// Link to the Other ATO labels sheet (all labels, GST option 3, PAYG method).
class BasOtherLabelsRow extends StatelessWidget {
  final AppController controller;

  const BasOtherLabelsRow({super.key, required this.controller});

  @override
  Widget build(BuildContext context) {
    return SectionCard(
      padding: EdgeInsets.zero,
      onTap: () => showExtrasSheet(
        context,
        controller,
        initialQuarter: controller.selectedQuarter > 0
            ? controller.selectedQuarter
            : (controller.currentQuarter ?? 1),
      ),
      child: Padding(
        padding: const EdgeInsets.fromLTRB(15, 12, 10, 12),
        child: Row(
          children: [
            Icon(Icons.tune, size: 18, color: context.scheme.primary),
            const SizedBox(width: 10),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    'Other ATO labels',
                    style: context.text.titleMedium!.copyWith(fontSize: 13.5),
                  ),
                  const SizedBox(height: 1),
                  Text(
                    'PAYG method T1-T11, GST instalments and every label',
                    style: context.text.bodySmall!.copyWith(fontSize: 11),
                  ),
                ],
              ),
            ),
            Icon(
              Icons.chevron_right,
              size: 19,
              color: context.scheme.onSurfaceVariant,
            ),
          ],
        ),
      ),
    );
  }
}

/// Data health summary: annual against quarters and row warnings.
class BasQualityCard extends StatelessWidget {
  final AppController controller;

  const BasQualityCard({super.key, required this.controller});

  @override
  Widget build(BuildContext context) {
    final check = controller.annualCheck;
    final ok = check?.ok ?? true;
    final warnings = controller.warnings.length;
    return SectionCard(
      padding: const EdgeInsets.symmetric(horizontal: 15, vertical: 12),
      onTap: () => showDataHealthSheet(context, controller),
      child: Row(
        children: [
          IconBadge(
            icon: Icons.vaccines_outlined,
            background: ok ? context.tint.income : context.tint.warningBg,
            foreground: ok ? context.tint.ok : context.tint.warningFg,
            size: 34,
          ),
          const SizedBox(width: 11),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  ok
                      ? 'Annual matches the four quarters'
                      : 'Annual does not match the quarters',
                  style: context.text.bodyMedium!.copyWith(
                    fontSize: 13,
                    fontWeight: FontWeight.w700,
                  ),
                ),
                const SizedBox(height: 2),
                Text(
                  warnings == 0
                      ? 'No data problems found'
                      : '$warnings row${warnings == 1 ? '' : 's'} or label${warnings == 1 ? '' : 's'} need a check',
                  style: context.text.bodySmall!.copyWith(fontSize: 11),
                ),
              ],
            ),
          ),
          Icon(
            Icons.chevron_right,
            size: 19,
            color: context.scheme.onSurfaceVariant,
          ),
        ],
      ),
    );
  }
}

/// Superannuation estimate on this year's wages.
class BasSuperCard extends StatelessWidget {
  final AppController controller;

  const BasSuperCard({super.key, required this.controller});

  @override
  Widget build(BuildContext context) {
    final estimate = controller.superEstimate;
    final ws = controller.worksheet!;
    if (estimate == null) {
      return Padding(
        padding: const EdgeInsets.only(top: 4),
        child: Text(
          'No superannuation rate in the table for FY ${fyLabel(ws.taxYear)}, '
          'or no wages recorded.',
          style: context.text.bodySmall!.copyWith(fontSize: 10.8),
        ),
      );
    }
    return SectionCard(
      padding: const EdgeInsets.fromLTRB(15, 12, 15, 12),
      child: Row(
        children: [
          IconBadge(
            icon: Icons.savings_outlined,
            background: context.tint.sunken,
            foreground: context.scheme.primary,
            size: 34,
          ),
          const SizedBox(width: 11),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  'Super estimate',
                  style: context.text.bodyMedium!.copyWith(
                    fontSize: 13,
                    fontWeight: FontWeight.w700,
                  ),
                ),
                const SizedBox(height: 2),
                Text(
                  '${(estimate.rate * 100).toStringAsFixed(1)}% of total wages '
                  '(W1) for FY ${ws.fy}',
                  style: context.text.bodySmall!.copyWith(fontSize: 10.8),
                ),
              ],
            ),
          ),
          MoneyText(estimate.amount, size: 16),
        ],
      ),
    );
  }
}

/// A white card with a title row, figure rows and an optional note.
class _FigureCard extends StatelessWidget {
  final IconData icon;
  final String title;
  final String caption;
  final String? note;
  final List<Widget> children;

  const _FigureCard({
    required this.icon,
    required this.title,
    required this.caption,
    required this.children,
    this.note,
  });

  @override
  Widget build(BuildContext context) {
    return SectionCard(
      padding: const EdgeInsets.fromLTRB(15, 14, 15, 12),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          _CardTitle(
            icon: icon,
            title: title,
            caption: caption,
            background: context.scheme.primaryContainer,
            foreground: context.scheme.primary,
          ),
          const SizedBox(height: 8),
          ...children,
          if (note != null) ...[
            const DividerLine(),
            Padding(
              padding: const EdgeInsets.only(top: 7),
              child: Text(
                note!,
                style: context.text.bodySmall!.copyWith(fontSize: 10.5),
              ),
            ),
          ],
        ],
      ),
    );
  }
}

class _CardTitle extends StatelessWidget {
  final IconData icon;
  final String title;
  final String caption;
  final Color background;
  final Color foreground;

  const _CardTitle({
    required this.icon,
    required this.title,
    required this.caption,
    required this.background,
    required this.foreground,
  });

  @override
  Widget build(BuildContext context) {
    return Row(
      children: [
        IconBadge(
          icon: icon,
          background: background,
          foreground: foreground,
          size: 34,
        ),
        const SizedBox(width: 10),
        Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                title,
                style: context.text.titleMedium!.copyWith(fontSize: 14.5),
              ),
              const SizedBox(height: 1),
              Text(
                caption,
                style: context.text.bodySmall!.copyWith(fontSize: 10.8),
              ),
            ],
          ),
        ),
      ],
    );
  }
}

/// A read-only figure row such as "Does G1 include GST? Yes".
class _InfoRow extends StatelessWidget {
  final String label;
  final String value;

  const _InfoRow({required this.label, required this.value});

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 10, horizontal: 2),
      child: Row(
        children: [
          Expanded(
            child: Text(
              label,
              style: context.text.bodyMedium!.copyWith(
                color: context.scheme.onSurface,
                fontWeight: FontWeight.w500,
              ),
            ),
          ),
          Text(
            value,
            style: context.text.bodyMedium!.copyWith(
              fontWeight: FontWeight.w700,
            ),
          ),
        ],
      ),
    );
  }
}
