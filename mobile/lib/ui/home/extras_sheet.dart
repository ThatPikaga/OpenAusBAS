import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/bas.dart';
import '../../core/money.dart';
import '../../data/app_controller.dart';
import '../theme/app_theme.dart';
import '../widgets/common.dart';

const List<String> _oweLabels = ['5A', '1C', '1E', '6A', '7', '7C'];
const List<String> _refundLabels = ['5B', '1D', '1F', '6B', '7D'];
const List<String> _allExtraLabels = [
  '5A', '5B', 'W4', '1C', '1D', '1E', '1F', '6A', '6B', '7', '7C', '7D',
  'G21', 'G22', 'G23', 'T1', 'T2', 'T3', 'T7', 'T8', 'T9', 'T11',
];

Future<void> showExtrasSheet(
  BuildContext context,
  AppController controller, {
  int? initialQuarter,
}) async {
  await showBasSheet<void>(
    context,
    builder: (ctx) => _ExtrasSheet(
      controller: controller,
      initialQuarter: initialQuarter,
    ),
  );
}

class _ExtrasSheet extends StatefulWidget {
  final AppController controller;
  final int? initialQuarter;

  const _ExtrasSheet({required this.controller, this.initialQuarter});

  @override
  State<_ExtrasSheet> createState() => _ExtrasSheetState();
}

class _ExtrasSheetState extends State<_ExtrasSheet> {
  late int _quarter;
  late int _gstOption;
  bool _showMethod = false;
  String? _error;
  final Map<String, TextEditingController> _fields = {};

  @override
  void initState() {
    super.initState();
    final current = widget.controller.selectedQuarter;
    _quarter = widget.initialQuarter ??
        (current > 0
            ? current
            : (widget.controller.currentQuarter ?? 1));
    for (final label in _allExtraLabels) {
      _fields[label] = TextEditingController();
    }
    _loadQuarter(_quarter);
  }

  void _loadQuarter(int quarter) {
    _quarter = quarter;
    for (final label in _allExtraLabels) {
      final value = widget.controller.extraValue(label, quarter);
      final nil = extraIsNil(widget.controller.extras, label, quarter);
      _fields[label]!.text =
          nil ? '0' : (value == 0 ? '' : decimal(value));
    }
    final option = widget.controller.extraValue('gst_option', quarter).round();
    _gstOption = option == 2 || option == 3 ? option : 1;
    setState(() {});
  }

  void _clear(VoidCallback fn) => setState(fn);

  @override
  void dispose() {
    for (final c in _fields.values) {
      c.dispose();
    }
    super.dispose();
  }

  double? _value(String label) {
    final text = _fields[label]!.text.trim();
    if (text.isEmpty) return 0;
    return parseAmount(text);
  }

  void _save() {
    final values = <String, double>{};
    for (final label in _allExtraLabels) {
      final raw = _fields[label]!.text.trim();
      final value = _value(label);
      if (value == null || value < 0) {
        setState(() => _error =
            'Check ${basLabels[label] ?? label}: enter an amount of zero or more.');
        return;
      }
      final rounded = roundCents(value);
      values[label] = rounded;
      if (nilVariationLabels.contains(label)) {
        values[nilMarkerLabel(label)] =
            raw.isNotEmpty && rounded == 0 ? 1.0 : 0.0;
      }
    }
    values['gst_option'] = _gstOption.toDouble();
    try {
      widget.controller.saveExtras(_quarter, values);
      Navigator.of(context).pop();
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
            content: Text(
                'Other labels updated for ${quarterShort[_quarter]}')),
      );
    } catch (error) {
      setState(() => _error = error.toString());
    }
  }

  String _caption(String label) => switch (label) {
        '5A' => 'PAYG instalment',
        '1C' => 'WET',
        '1E' => 'Luxury car',
        '6A' => 'FBT instalment',
        '7' => 'Deferred',
        '7C' => 'Fuel over-claim',
        '5B' => 'PAYG credit',
        '1D' => 'WET refund',
        '1F' => 'LCT refund',
        '6B' => 'FBT credit',
        '7D' => 'Fuel tax credit',
        'W4' => 'No ABN withheld',
        'G21' => 'Instalment amount',
        'G22' => 'Est. GST for year',
        'G23' => 'Varied amount',
        'T1' => 'PAYG income tax',
        'T2' => 'Instalment rate %',
        'T3' => 'Varied rate %',
        'T7' => 'Amount',
        'T8' => 'Amount',
        'T9' => 'Varied amount',
        'T11' => 'Calculated amount',
        _ => label,
      };

  @override
  Widget build(BuildContext context) {
    final ws = widget.controller.worksheet!;
    final maxHeight = MediaQuery.sizeOf(context).height * 0.92;
    return ConstrainedBox(
      constraints: BoxConstraints(maxHeight: maxHeight),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        mainAxisSize: MainAxisSize.min,
        children: [
          SheetHeader(
            'Other ATO labels',
            subtitle: 'WET, LCT, FBT, PAYG instalments, fuel credits and W4',
            trailing: IconButton(
              icon: const Icon(Icons.close),
              onPressed: () => Navigator.of(context).pop(),
            ),
          ),
          Expanded(
            child: SingleChildScrollView(
              padding: const EdgeInsets.fromLTRB(20, 0, 20, 18),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  if (widget.controller.isAnnual)
                    Padding(
                      padding: const EdgeInsets.only(bottom: 12),
                      child: Text(
                        'The annual view adds all four quarters. Choose a quarter '
                        'to edit its labels.',
                        style: context.text.bodySmall,
                      ),
                    ),
                  _QuarterPicker(
                    selected: _quarter,
                    onChanged: _loadQuarter,
                  ),
                  const SizedBox(height: 18),
                  _BlockTitle('GST reporting option'),
                  DropdownButtonFormField<int>(
                    key: ValueKey('gst-option-$_gstOption-$_quarter'),
                    initialValue: _gstOption,
                    decoration: const InputDecoration(),
                    items: [
                      for (final option in const [1, 2, 3])
                        DropdownMenuItem(
                          value: option,
                          child: Text(
                            gstOptionLabels[option]!,
                            overflow: TextOverflow.ellipsis,
                          ),
                        ),
                    ],
                    onChanged: (value) {
                      if (value != null) setState(() => _gstOption = value);
                    },
                  ),
                  if (_gstOption == 3) ...[
                    const SizedBox(height: 12),
                    _twoUp([
                      _amountField('G21', _caption('G21')),
                      _amountField('G22', _caption('G22')),
                      _amountField('G23', _caption('G23')),
                    ]),
                    Padding(
                      padding: const EdgeInsets.only(top: 6),
                      child: Text(
                        'Option 3 reports G21 (or G23 if varied) at 1A and '
                        'leaves 1B blank.',
                        style: context.text.bodySmall!.copyWith(fontSize: 11.5),
                      ),
                    ),
                  ],
                  const SizedBox(height: 20),
                  _BlockTitle('Amounts you owe the ATO'),
                  _twoUp([
                    for (final label in _oweLabels)
                      _amountField(label, _caption(label)),
                  ]),
                  const SizedBox(height: 18),
                  _BlockTitle('Amounts the ATO owes you'),
                  _twoUp([
                    for (final label in _refundLabels)
                      _amountField(label, _caption(label)),
                  ]),
                  const SizedBox(height: 18),
                  _BlockTitle('Withholding'),
                  _twoUp([
                    _amountField('W4', _caption('W4')),
                  ]),
                  const SizedBox(height: 10),
                  Material(
                    color: context.tint.sunken,
                    borderRadius: BorderRadius.circular(14),
                    child: InkWell(
                      borderRadius: BorderRadius.circular(14),
                      onTap: () => setState(() => _showMethod = !_showMethod),
                      child: Padding(
                        padding: const EdgeInsets.symmetric(
                            horizontal: 13, vertical: 12),
                        child: Row(
                          children: [
                            Expanded(
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Text('PAYG instalment method',
                                      style: context.text.bodyMedium!
                                          .copyWith(fontWeight: FontWeight.w700)),
                                  const SizedBox(height: 2),
                                  Text(
                                    'T1 × T2 or T3, with T9/T8/T7/T11 taking '
                                    'priority. Only used when 5A is left blank.',
                                    style: context.text.bodySmall!
                                        .copyWith(fontSize: 11.5),
                                  ),
                                ],
                              ),
                            ),
                            Icon(_showMethod ? Icons.expand_less : Icons.expand_more,
                                size: 20),
                          ],
                        ),
                      ),
                    ),
                  ),
                  if (_showMethod) ...[
                    const SizedBox(height: 12),
                    _twoUp([
                      _amountField('T1', _caption('T1')),
                      _amountField('T2', _caption('T2')),
                      _amountField('T3', _caption('T3')),
                      _amountField('T7', _caption('T7')),
                      _amountField('T8', _caption('T8')),
                      _amountField('T9', _caption('T9')),
                      _amountField('T11', _caption('T11')),
                    ]),
                  ],
                  const SizedBox(height: 18),
                  if (_error != null)
                    Padding(
                      padding: const EdgeInsets.only(bottom: 6),
                      child: Text(
                        _error!,
                        style: context.text.bodySmall!.copyWith(
                            color: context.tint.bad, fontSize: 12.5),
                      ),
                    ),
                  Center(
                    child: Text(
                      'FY ${ws.fy} · ${quarterShort[_quarter]} ${quarterMonths[_quarter]}',
                      style: context.text.bodySmall!.copyWith(fontSize: 11),
                    ),
                  ),
                ],
              ),
            ),
          ),
          Container(
            padding: EdgeInsets.fromLTRB(
                20, 11, 20, 12 + MediaQuery.paddingOf(context).bottom),
            decoration: BoxDecoration(
              color: context.scheme.surface,
              border: Border(
                  top: BorderSide(color: context.scheme.outlineVariant)),
            ),
            child: FilledButton.icon(
              onPressed: _save,
              icon: const Icon(Icons.check, size: 19),
              label: Text('Save ${quarterShort[_quarter]} labels'),
            ),
          ),
        ],
      ),
    );
  }

  Widget _twoUp(List<Widget> children) {
    return LayoutBuilder(
      builder: (context, constraints) {
        final twoColumns = constraints.maxWidth > 380;
        if (!twoColumns) {
          return Column(
            children: [
              for (final child in children)
                Padding(
                  padding: const EdgeInsets.only(bottom: 10),
                  child: child,
                ),
            ],
          );
        }
        return Wrap(
          spacing: 10,
          runSpacing: 10,
          children: [
            for (final child in children)
              SizedBox(
                width: (constraints.maxWidth - 10) / 2,
                child: child,
              ),
          ],
        );
      },
    );
  }

  Widget _amountField(String label, String caption) {
    return TextField(
      controller: _fields[label]!,
      keyboardType: const TextInputType.numberWithOptions(decimal: true),
      inputFormatters: [ThousandsInputFormatter()],
      decoration: InputDecoration(
        labelText: '$label  $caption',
        labelStyle: context.text.bodySmall!.copyWith(fontSize: 10.2),
        hintText: '0.00',
        prefixText: r'$ ',
        isDense: true,
        contentPadding:
            const EdgeInsets.symmetric(horizontal: 12, vertical: 13),
      ),
      onChanged: (_) => _clear(() {}),
    );
  }
}

class _BlockTitle extends StatelessWidget {
  final String text;

  const _BlockTitle(this.text);

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 9),
      child: Text(
        text.toUpperCase(),
        style: context.text.labelSmall!.copyWith(
          letterSpacing: 1.1,
          color: context.scheme.primary,
          fontWeight: FontWeight.w800,
        ),
      ),
    );
  }
}

class _QuarterPicker extends StatelessWidget {
  final int selected;
  final ValueChanged<int> onChanged;

  const _QuarterPicker({required this.selected, required this.onChanged});

  @override
  Widget build(BuildContext context) {
    return Row(
      children: [
        for (final q in [1, 2, 3, 4])
          Expanded(
            child: Padding(
              padding: const EdgeInsets.only(right: 6),
              child: Material(
                color: selected == q
                    ? context.scheme.primary
                    : context.tint.sunken,
                borderRadius: BorderRadius.circular(11),
                child: InkWell(
                  borderRadius: BorderRadius.circular(11),
                  onTap: () => onChanged(q),
                  child: Padding(
                    padding: const EdgeInsets.symmetric(vertical: 9),
                    child: Column(
                      children: [
                        Text(
                          quarterShort[q]!,
                          style: context.text.labelMedium!.copyWith(
                            fontWeight: FontWeight.w800,
                            color: selected == q
                                ? context.scheme.onPrimary
                                : context.scheme.onSurface,
                          ),
                        ),
                        Text(
                          quarterMonths[q]!,
                          style: context.text.labelSmall!.copyWith(
                            fontSize: 8.5,
                            letterSpacing: 0.1,
                            color: selected == q
                                ? context.scheme.onPrimary.withValues(alpha: 0.8)
                                : context.scheme.onSurfaceVariant,
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
              ),
            ),
          ),
      ],
    );
  }
}

/// Small formatter so people can type 1,234.50 without the comma breaking
/// `double.tryParse`.
class ThousandsInputFormatter extends TextInputFormatter {
  @override
  TextEditingValue formatEditUpdate(
    TextEditingValue oldValue,
    TextEditingValue newValue,
  ) {
    final text = newValue.text;
    if (text.isEmpty) return newValue;
    if (!RegExp(r'^[0-9.,\-]*$').hasMatch(text)) return oldValue;
    return newValue;
  }
}
