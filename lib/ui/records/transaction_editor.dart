import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/bas.dart' as bas;
import '../../core/money.dart';
import '../../core/repeats.dart' as repeats;
import '../../data/app_controller.dart';
import '../../data/qbs_database.dart';
import '../../services/sound_service.dart';
import '../receipts/scan_receipt.dart';
import '../theme/app_theme.dart';
import '../widgets/common.dart';

Future<void> showTxnEditor(
  BuildContext context,
  AppController controller, {
  required String kind,
  Map<String, Object?>? row,
}) async {
  await showBasSheet<void>(
    context,
    builder: (ctx) => _TxnEditor(controller: controller, kind: kind, row: row),
  );
}

class _TxnEditor extends StatefulWidget {
  final AppController controller;
  final String kind;
  final Map<String, Object?>? row;

  const _TxnEditor({required this.controller, required this.kind, this.row});

  @override
  State<_TxnEditor> createState() => _TxnEditorState();
}

class _TxnEditorState extends State<_TxnEditor> {
  late final TextEditingController _amount;
  late final TextEditingController _notes;
  late final TextEditingController _businessUse;
  late final TextEditingController _withheld;
  late final TextEditingController _super;
  late String _date;
  String _category = '';
  String _incomeType = 'Income with GST';
  String _expenseType = 'Non-Capital Expense';
  String _withheldType = bas.defaultWithheldType;
  // Repeats applies to new entries only. Never adds the entry once.
  String _repeat = 'Never';
  String _every = '';
  DateTime? _until;
  bool _superAuto = true;
  bool _saving = false;
  String? _error;
  final _formKey = GlobalKey<FormState>();
  final _amountFocus = FocusNode();

  AppController get controller => widget.controller;
  bool get isEdit => widget.row != null;
  String get kind => widget.kind;

  @override
  void initState() {
    super.initState();
    final row = widget.row;
    _amount = TextEditingController(
      text: row == null
          ? ''
          : plainNumber(asDouble(row[kind == 'wages' ? 'wage' : 'amount'])),
    );
    _notes = TextEditingController(text: row?['notes']?.toString() ?? '');
    _businessUse = TextEditingController(
      text: row == null
          ? '100'
          : plainNumber(asDouble(row['business_use'], 100)),
    );
    _withheld = TextEditingController(
      text: row == null ? '' : plainNumber(asDouble(row['withheld'])),
    );
    _super = TextEditingController(
      text: row == null ? '' : plainNumber(asDouble(row['superannuation'])),
    );
    _date =
        (row?['entry_date']?.toString() ?? defaultEntryDate(controller, kind));
    _category = switch (kind) {
      'income' => row?['income_category']?.toString() ?? '',
      'expenses' => row?['expense_category']?.toString() ?? '',
      _ => row?['employee']?.toString() ?? '',
    };
    if (kind == 'income' && row != null) {
      _incomeType = row['income_type']?.toString() ?? _incomeType;
    }
    if (kind == 'expenses' && row != null) {
      _expenseType = row['expense_type']?.toString() ?? _expenseType;
    }
    if (kind == 'wages' && row != null) {
      _withheldType = bas.normaliseWithheldType(row['withheld_type']);
      _superAuto = false;
    }
    if (isEdit && _date.trim().isEmpty) {
      _date = defaultEntryDate(controller, kind);
    }
  }

  @override
  void dispose() {
    _amount.dispose();
    _notes.dispose();
    _businessUse.dispose();
    _withheld.dispose();
    _super.dispose();
    _amountFocus.dispose();
    super.dispose();
  }

  double get _amountValue => parseAmount(_amount.text) ?? 0;

  @override
  Widget build(BuildContext context) {
    final ws = controller.worksheet!;
    final rate = _gstRate(ws.gst);
    final amount = _amountValue;
    final use = (parseAmount(_businessUse.text) ?? 100)
        .clamp(0, 100)
        .toDouble();
    final quarter = bas.quarterOf(_date, ws.taxYear);
    final title = switch (kind) {
      'income' => isEdit ? 'Edit income' : 'Add income',
      'expenses' => isEdit ? 'Edit expense' : 'Add expense',
      _ => isEdit ? 'Edit wage' : 'Add wage',
    };
    final categories = kind == 'wages'
        ? controller.employeeNames
        : controller.categoryNames(kind == 'income' ? 'INCOME' : 'EXPENSE');

    return ConstrainedBox(
      constraints: BoxConstraints(
        maxHeight: MediaQuery.sizeOf(context).height * 0.93,
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          SheetHeader(
            title,
            subtitle: ws.businessName,
            trailing: IconButton(
              icon: const Icon(Icons.close),
              onPressed: () => Navigator.of(context).pop(),
            ),
          ),
          Expanded(
            child: Form(
              key: _formKey,
              child: SingleChildScrollView(
                padding: const EdgeInsets.fromLTRB(20, 0, 20, 16),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    _amountField(rate, amount),
                    const SizedBox(height: 6),
                    _calcPreview(context, amount, use, rate),
                    const SizedBox(height: 18),
                    _categoryField(context, categories),
                    const SizedBox(height: 14),
                    if (kind == 'income') ...[
                      FieldGroup(
                        label: 'GST treatment',
                        child: _choiceWrap(
                          [
                            'Income with GST',
                            'GST-Free Income',
                            'Export Income',
                          ],
                          selected: _incomeType,
                          onChanged: (value) =>
                              setState(() => _incomeType = value),
                        ),
                      ),
                      _dateField(context, quarter, ws),
                    ] else if (kind == 'expenses') ...[
                      FieldGroup(
                        label: 'Expense type',
                        child: _choiceWrap(
                          [
                            'Non-Capital Expense',
                            'Capital Expense',
                            'GST-Free Expense',
                          ],
                          selected: _expenseType,
                          onChanged: (value) =>
                              setState(() => _expenseType = value),
                        ),
                      ),
                      const SizedBox(height: 6),
                      _businessUseField(context, use, amount, rate),
                      _dateField(context, quarter, ws),
                    ] else ...[
                      _wageFields(context, ws),
                      _dateField(context, quarter, ws),
                    ],
                    const SizedBox(height: 14),
                    if (!isEdit) ...[
                      _repeatSection(context, ws),
                      const SizedBox(height: 14),
                    ],
                    FieldGroup(
                      label: 'Notes',
                      child: TextFormField(
                        controller: _notes,
                        maxLines: 2,
                        minLines: 1,
                        textCapitalization: TextCapitalization.sentences,
                        decoration: const InputDecoration(
                          hintText:
                              'Optional — invoice number, supplier, reminder',
                        ),
                      ),
                    ),
                    if (_error != null)
                      Padding(
                        padding: const EdgeInsets.only(top: 4, bottom: 8),
                        child: Text(
                          _error!,
                          style: context.text.bodySmall!.copyWith(
                            color: context.tint.bad,
                            fontSize: 12.5,
                          ),
                        ),
                      ),
                  ],
                ),
              ),
            ),
          ),
          _actionBar(context),
        ],
      ),
    );
  }

  Widget _amountField(double rate, double amount) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          kind == 'wages' ? 'Wage' : 'Amount',
          style: context.text.labelMedium!.copyWith(
            fontSize: 12.5,
            fontWeight: FontWeight.w700,
            color: context.scheme.onSurface,
          ),
        ),
        Row(
          crossAxisAlignment: CrossAxisAlignment.center,
          children: [
            Text(
              r'$',
              style: context.text.displayMedium!.copyWith(
                fontSize: 30,
                color: context.scheme.onSurfaceVariant,
                fontWeight: FontWeight.w600,
              ),
            ),
            const SizedBox(width: 8),
            Expanded(
              child: TextFormField(
                key: const Key('txn-amount'),
                controller: _amount,
                focusNode: _amountFocus,
                keyboardType: const TextInputType.numberWithOptions(
                  decimal: true,
                ),
                inputFormatters: [
                  FilteringTextInputFormatter.allow(RegExp(r'[0-9.,]')),
                ],
                style: context.text.displayMedium!.copyWith(fontSize: 32),
                decoration: InputDecoration(
                  hintText: '0.00',
                  hintStyle: context.text.displayMedium!.copyWith(
                    fontSize: 32,
                    color: context.scheme.onSurfaceVariant.withValues(
                      alpha: 0.35,
                    ),
                  ),
                  filled: false,
                  border: InputBorder.none,
                  enabledBorder: InputBorder.none,
                  focusedBorder: InputBorder.none,
                  contentPadding: const EdgeInsets.symmetric(vertical: 4),
                  isDense: true,
                ),
                validator: (value) {
                  final parsed = parseAmount(value ?? '');
                  if (parsed == null) return 'Enter an amount';
                  if (parsed <= 0) return 'Amount must be more than zero';
                  return null;
                },
                onChanged: (_) => setState(() {
                  if (kind == 'wages' && _superAuto) _autoSuper();
                }),
              ),
            ),
          ],
        ),
        Divider(color: context.tint.basHead.withValues(alpha: 0.7)),
        if (kind == 'wages') _wageTotals(),
      ],
    );
  }

  Widget _calcPreview(
    BuildContext context,
    double amount,
    double use,
    double rate,
  ) {
    if (kind == 'wages') return const SizedBox(height: 2);
    if (kind == 'income') {
      final derived = QbsDatabase.deriveIncome(
        amount,
        _incomeType,
        gstRate: rate,
      );
      final noGst =
          _incomeType.toLowerCase().contains('gst-free') ||
          _incomeType.toLowerCase().contains('export');
      return Container(
        margin: const EdgeInsets.only(top: 8),
        padding: const EdgeInsets.symmetric(horizontal: 13, vertical: 10),
        decoration: BoxDecoration(
          color: noGst ? context.tint.sunken : context.tint.income,
          borderRadius: BorderRadius.circular(13),
        ),
        child: noGst
            ? Row(
                children: [
                  Icon(
                    Icons.info_outline,
                    size: 16,
                    color: context.scheme.onSurfaceVariant,
                  ),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Text(
                      'No GST on this income. It still counts in G1 and G2/G3.',
                      style: context.text.bodySmall!.copyWith(fontSize: 12),
                    ),
                  ),
                ],
              )
            : Row(
                children: [
                  _PreviewStat('GST', derived.gst),
                  _PreviewStat('Net', derived.nettGst, alignEnd: true),
                  const SizedBox(width: 8),
                  Text(
                    '1/11th of ${money(amount)}',
                    style: context.text.bodySmall!.copyWith(fontSize: 10.5),
                  ),
                ],
              ),
      );
    }
    final derived = QbsDatabase.deriveExpense(
      amount,
      use,
      _expenseType,
      gstRate: rate,
    );
    final gstFree =
        _expenseType.toLowerCase().contains('gst-free') ||
        _expenseType.toLowerCase().contains('gst free');
    return Container(
      margin: const EdgeInsets.only(top: 8),
      padding: const EdgeInsets.symmetric(horizontal: 13, vertical: 10),
      decoration: BoxDecoration(
        color: gstFree ? context.tint.sunken : context.tint.expense,
        borderRadius: BorderRadius.circular(13),
      ),
      child: Row(
        children: [
          _PreviewStat('Business cost', derived.businessAmount),
          _PreviewStat('GST credit', derived.gst * use / 100, alignEnd: true),
          if (gstFree)
            Padding(
              padding: const EdgeInsets.only(left: 8),
              child: Text(
                'GST-free',
                style: context.text.bodySmall!.copyWith(fontSize: 10.5),
              ),
            ),
        ],
      ),
    );
  }

  Widget _categoryField(BuildContext context, List<String> categories) {
    final isEmployee = kind == 'wages';
    final label = isEmployee ? 'Employee' : 'Category';
    return FieldGroup(
      label: label,
      child: Material(
        color:
            Theme.of(context).inputDecorationTheme.fillColor ??
            context.scheme.surface,
        borderRadius: BorderRadius.circular(14),
        child: InkWell(
          borderRadius: BorderRadius.circular(14),
          onTap: () => _pickCategory(context, categories),
          child: Container(
            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 14),
            decoration: BoxDecoration(
              borderRadius: BorderRadius.circular(14),
              border: Border.all(
                color: _category.isEmpty
                    ? context.scheme.outline
                    : context.scheme.primary.withValues(alpha: 0.6),
              ),
            ),
            child: Row(
              children: [
                Icon(
                  isEmployee ? Icons.person_outline : Icons.sell_outlined,
                  size: 19,
                  color: _category.isEmpty
                      ? context.scheme.onSurfaceVariant
                      : context.scheme.primary,
                ),
                const SizedBox(width: 10),
                Expanded(
                  child: Text(
                    _category.isEmpty ? 'Choose $label' : _category,
                    style: context.text.bodyMedium!.copyWith(
                      color: _category.isEmpty
                          ? context.scheme.onSurfaceVariant
                          : context.scheme.onSurface,
                      fontWeight: _category.isEmpty
                          ? FontWeight.w400
                          : FontWeight.w600,
                    ),
                  ),
                ),
                const Icon(Icons.expand_more, size: 20),
              ],
            ),
          ),
        ),
      ),
    );
  }

  Widget _choiceWrap(
    List<String> options, {
    required String selected,
    required ValueChanged<String> onChanged,
  }) {
    final all = [...options];
    if (selected.isNotEmpty && !all.contains(selected)) all.add(selected);
    return Wrap(
      spacing: 7,
      runSpacing: 7,
      children: [
        for (final option in all)
          ChoiceChip(
            label: Text(option),
            selected: option == selected,
            onSelected: (_) => onChanged(option),
            labelStyle: context.text.bodySmall!.copyWith(
              fontSize: 12,
              fontWeight: option == selected
                  ? FontWeight.w700
                  : FontWeight.w500,
              color: option == selected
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
      ],
    );
  }

  Widget _businessUseField(
    BuildContext context,
    double use,
    double amount,
    double rate,
  ) {
    return FieldGroup(
      label: 'Business use',
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Expanded(
                child: Slider(
                  value: use,
                  min: 0,
                  max: 100,
                  divisions: 20,
                  onChanged: (value) {
                    setState(() {
                      _businessUse.text = value.toStringAsFixed(0);
                    });
                  },
                ),
              ),
              SizedBox(
                width: 78,
                child: TextFormField(
                  controller: _businessUse,
                  keyboardType: TextInputType.number,
                  inputFormatters: [FilteringTextInputFormatter.digitsOnly],
                  textAlign: TextAlign.right,
                  decoration: const InputDecoration(
                    suffixText: '%',
                    isDense: true,
                    contentPadding: EdgeInsets.symmetric(
                      horizontal: 10,
                      vertical: 10,
                    ),
                  ),
                  onChanged: (_) => setState(() {}),
                  validator: (value) {
                    final parsed = parseAmount(value ?? '');
                    if (parsed == null || parsed < 0 || parsed > 100) {
                      return '0–100';
                    }
                    return null;
                  },
                ),
              ),
            ],
          ),
          Padding(
            padding: const EdgeInsets.only(left: 2, top: 2),
            child: Text(
              '${money(amount * use / 100)} counts towards G10 or G11.',
              style: context.text.bodySmall!.copyWith(fontSize: 11.5),
            ),
          ),
        ],
      ),
    );
  }

  Widget _wageFields(BuildContext context, Worksheet ws) {
    return Column(
      children: [
        Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Expanded(
              child: FieldGroup(
                label: 'PAYG withheld',
                child: TextFormField(
                  controller: _withheld,
                  keyboardType: const TextInputType.numberWithOptions(
                    decimal: true,
                  ),
                  inputFormatters: [
                    FilteringTextInputFormatter.allow(RegExp(r'[0-9.,]')),
                  ],
                  decoration: const InputDecoration(prefixText: r'$ '),
                  onChanged: (_) => setState(() {}),
                ),
              ),
            ),
            const SizedBox(width: 10),
            Expanded(
              child: FieldGroup(
                label: 'Superannuation',
                child: TextFormField(
                  controller: _super,
                  keyboardType: const TextInputType.numberWithOptions(
                    decimal: true,
                  ),
                  inputFormatters: [
                    FilteringTextInputFormatter.allow(RegExp(r'[0-9.,]')),
                  ],
                  decoration: InputDecoration(
                    prefixText: r'$ ',
                    hintText: _superRateLabel(ws),
                  ),
                  onChanged: (_) {
                    _superAuto = false;
                    setState(() {});
                  },
                ),
              ),
            ),
          ],
        ),
        FieldGroup(
          label: 'Withheld type',
          child: _choiceWrap(
            bas.withheldTypes,
            selected: _withheldType,
            onChanged: (value) => setState(() => _withheldType = value),
          ),
        ),
      ],
    );
  }

  Widget _wageTotals() {
    final superValue = parseAmount(_super.text) ?? 0;
    return Padding(
      padding: const EdgeInsets.only(top: 2, bottom: 2),
      child: Row(
        children: [
          _PreviewStat('PAYG withheld', parseAmount(_withheld.text) ?? 0),
          _PreviewStat('Super', superValue, alignEnd: true),
          const SizedBox(width: 8),
          Text(
            _superAuto
                ? 'Super is suggested at ${_superRateLabel(controller.worksheet!)}'
                : 'Total cost ${money(_amountValue + superValue)}',
            style: context.text.bodySmall!.copyWith(fontSize: 10.5),
          ),
        ],
      ),
    );
  }

  Widget _dateField(BuildContext context, int? quarter, Worksheet ws) {
    final outside = quarter == null;
    return Column(
      children: [
        FieldGroup(
          label: 'Date',
          child: Material(
            color:
                Theme.of(context).inputDecorationTheme.fillColor ??
                context.scheme.surface,
            borderRadius: BorderRadius.circular(14),
            child: InkWell(
              borderRadius: BorderRadius.circular(14),
              onTap: _pickDate,
              child: Container(
                padding: const EdgeInsets.symmetric(
                  horizontal: 14,
                  vertical: 13,
                ),
                decoration: BoxDecoration(
                  borderRadius: BorderRadius.circular(14),
                  border: Border.all(
                    color: outside
                        ? context.tint.warningFg.withValues(alpha: 0.5)
                        : context.scheme.outline,
                  ),
                ),
                child: Row(
                  children: [
                    Icon(
                      Icons.calendar_today_outlined,
                      size: 18,
                      color: outside
                          ? context.tint.warningFg
                          : context.scheme.onSurfaceVariant,
                    ),
                    const SizedBox(width: 10),
                    Expanded(
                      child: Text(
                        longDate(_date),
                        style: context.text.bodyMedium!.copyWith(
                          fontWeight: FontWeight.w600,
                        ),
                      ),
                    ),
                    Icon(
                      Icons.edit_calendar_outlined,
                      size: 18,
                      color: context.scheme.onSurfaceVariant,
                    ),
                  ],
                ),
              ),
            ),
          ),
        ),
        Align(
          alignment: Alignment.centerLeft,
          child: Padding(
            padding: const EdgeInsets.only(left: 2, bottom: 8),
            child: Text(
              outside
                  ? 'This date is outside FY ${ws.fy}'
                  : 'Falls in ${bas.quarterShort[quarter]} ${bas.quarterMonths[quarter]}',
              style: context.text.bodySmall!.copyWith(
                fontSize: 11,
                color: outside ? context.tint.warningFg : context.tint.ok,
                fontWeight: FontWeight.w600,
              ),
            ),
          ),
        ),
      ],
    );
  }

  Widget _actionBar(BuildContext context) {
    return Container(
      padding: EdgeInsets.fromLTRB(
        20,
        12,
        20,
        14 + MediaQuery.paddingOf(context).bottom,
      ),
      decoration: BoxDecoration(
        color: context.scheme.surface,
        border: Border(top: BorderSide(color: context.scheme.outlineVariant)),
      ),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          FilledButton.icon(
            onPressed: _saving ? null : () => _save(keepOpen: false),
            icon: _saving
                ? const SizedBox(
                    width: 17,
                    height: 17,
                    child: CircularProgressIndicator(strokeWidth: 2),
                  )
                : const Icon(Icons.check, size: 20),
            label: Text(_addLabel(_entryDates().length)),
          ),
          if (!isEdit)
            TextButton.icon(
              onPressed: _saving ? null : () => _save(keepOpen: true),
              icon: const Icon(Icons.playlist_add, size: 18),
              label: const Text('Save & add another'),
            ),
          if (isEdit && kind == 'expenses') _receiptActions(context),
          if (isEdit)
            TextButton.icon(
              onPressed: _saving ? null : _delete,
              icon: const Icon(Icons.delete_outline, size: 18),
              label: const Text('Delete This Entry'),
              style: TextButton.styleFrom(
                foregroundColor: context.scheme.error,
              ),
            ),
        ],
      ),
    );
  }

  /// View, replace or attach the receipt photo of this expense.
  Widget _receiptActions(BuildContext context) {
    final id = asInt(widget.row!['id']);
    final has = controller.hasAttachment(id);
    Future<void> run(Future<void> Function() action) async {
      await action();
      if (mounted) setState(() {});
    }

    return Row(
      children: [
        Expanded(
          child: OutlinedButton.icon(
            onPressed: () => run(
              () => has
                  ? showReceiptPhoto(context, controller, id, widget.row!)
                  : attachReceiptToExpense(context, controller, widget.row!),
            ),
            icon: Icon(
              has ? Icons.receipt_long_outlined : Icons.add_a_photo_outlined,
              size: 18,
            ),
            label: Text(has ? 'View receipt photo' : 'Attach receipt photo'),
          ),
        ),
        if (has) ...[
          const SizedBox(width: 8),
          IconButton(
            tooltip: 'Replace the receipt photo',
            icon: const Icon(Icons.add_a_photo_outlined),
            onPressed: () => run(
              () => attachReceiptToExpense(context, controller, widget.row!),
            ),
          ),
        ],
      ],
    );
  }

  /// Dates a new entry is added on: the entry date, plus any repeats.
  List<DateTime> _entryDates() {
    final start = bas.parseLooseDate(_date) ?? DateTime.now();
    return repeats.repeatDates(
      start: start,
      mode: _repeat,
      every: _every,
      until: _until,
    );
  }

  String _addLabel(int count) {
    if (isEdit) return 'Save changes';
    if (count > 1) return 'Add $count entries';
    return 'Add ${kind == 'income'
        ? 'income'
        : kind == 'expenses'
        ? 'expense'
        : 'wage'}';
  }

  void _setRepeat(String mode) {
    setState(() {
      _repeat = mode;
      if (mode == 'Never') {
        _every = '';
        _until = null;
      } else {
        _every = repeats.repeatEveryOptions[mode]!.first;
        _until ??= repeats.addMonthsClamped(DateTime.now(), 1);
      }
    });
  }

  Widget _repeatSection(BuildContext context, Worksheet ws) {
    final off = _repeat == 'Never';
    final everyChoices = repeats.repeatEveryOptions[_repeat] ?? const <String>[];
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        FieldGroup(
          label: 'Repeats',
          child: _choiceWrap(
            repeats.repeatChoices,
            selected: _repeat,
            onChanged: _setRepeat,
          ),
        ),
        const SizedBox(height: 10),
        Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Expanded(
              child: FieldGroup(
                label: 'Repeats Every',
                child: DropdownButtonFormField<String>(
                  key: ValueKey('repeat-every-$_repeat'),
                  initialValue: off ? null : _every,
                  isExpanded: true,
                  decoration: const InputDecoration(isDense: true),
                  items: [
                    for (final choice in everyChoices)
                      DropdownMenuItem(
                        value: choice,
                        child: Text(choice),
                      ),
                  ],
                  onChanged: off
                      ? null
                      : (value) {
                          if (value != null) setState(() => _every = value);
                        },
                ),
              ),
            ),
            const SizedBox(width: 10),
            Expanded(
              child: FieldGroup(
                label: 'Repeats Until',
                child: _untilField(context, ws, disabled: off),
              ),
            ),
          ],
        ),
      ],
    );
  }

  Widget _untilField(
    BuildContext context,
    Worksheet ws, {
    required bool disabled,
  }) {
    final scheme = context.scheme;
    final text = disabled
        ? ''
        : (_until == null ? 'Choose a date' : longDate(bas.isoDate(_until!)));
    return Material(
      color:
          Theme.of(context).inputDecorationTheme.fillColor ?? scheme.surface,
      borderRadius: BorderRadius.circular(14),
      child: InkWell(
        key: const Key('repeat-until'),
        borderRadius: BorderRadius.circular(14),
        onTap: disabled ? null : () => _pickUntil(ws),
        child: Container(
          padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 13),
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(14),
            border: Border.all(
              color: scheme.outline.withValues(alpha: disabled ? 0.35 : 1),
            ),
          ),
          child: Row(
            children: [
              Icon(
                Icons.calendar_today_outlined,
                size: 18,
                color: disabled
                    ? scheme.onSurfaceVariant.withValues(alpha: 0.4)
                    : scheme.onSurfaceVariant,
              ),
              const SizedBox(width: 10),
              Expanded(
                child: Text(
                  text,
                  style: context.text.bodyMedium!.copyWith(
                    fontWeight: FontWeight.w600,
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  Future<void> _pickUntil(Worksheet ws) async {
    final first = DateTime(ws.taxYear - 3, 7, 1);
    final last = DateTime(ws.taxYear + 3, 6, 30);
    var initial = _until ?? repeats.addMonthsClamped(DateTime.now(), 1);
    if (initial.isBefore(first)) initial = first;
    if (initial.isAfter(last)) initial = last;
    final picked = await showDatePicker(
      context: context,
      initialDate: initial,
      firstDate: first,
      lastDate: last,
      helpText: 'Repeat until',
      fieldLabelText: 'Date (d/m/yyyy)',
      initialEntryMode: DatePickerEntryMode.calendarOnly,
    );
    if (picked != null) {
      setState(() => _until = DateTime(picked.year, picked.month, picked.day));
    }
  }

  Future<void> _pickCategory(
    BuildContext context,
    List<String> categories,
  ) async {
    final isEmployee = kind == 'wages';
    final type = isEmployee
        ? 'EMPLOYEE'
        : (kind == 'income' ? 'INCOME' : 'EXPENSE');
    final selected = await showBasSheet<String>(
      context,
      builder: (ctx) => _CategoryPickerSheet(
        title: isEmployee ? 'Employee' : 'Category',
        subtitle: categories.isEmpty
            ? 'No ${isEmployee ? 'employees' : 'categories'} yet'
            : 'Choose one from this worksheet',
        isEmployee: isEmployee,
        categories: categories,
        selected: _category,
        onCreate: (sheetCtx) => _newCategory(sheetCtx, type),
      ),
    );
    if (selected != null) setState(() => _category = selected);
  }

  Future<String?> _newCategory(BuildContext context, String type) async {
    final name = TextEditingController();
    var includesGst = true;
    final created = await showDialog<String>(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setDialogState) => AlertDialog(
          title: Text(
            type == 'EMPLOYEE'
                ? 'New employee'
                : 'New ${type == 'INCOME' ? 'income' : 'expense'} category',
          ),
          content: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              TextField(
                controller: name,
                autofocus: true,
                textCapitalization: TextCapitalization.words,
                decoration: const InputDecoration(hintText: 'Category name'),
                onChanged: (_) => setDialogState(() {}),
              ),
              if (type != 'EMPLOYEE')
                SwitchListTile.adaptive(
                  value: includesGst,
                  onChanged: (value) =>
                      setDialogState(() => includesGst = value),
                  contentPadding: EdgeInsets.zero,
                  title: Text(
                    'Includes GST',
                    style: Theme.of(ctx).textTheme.bodyMedium,
                  ),
                ),
            ],
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.of(ctx).pop(),
              child: const Text('Cancel'),
            ),
            TextButton(
              onPressed: name.text.trim().isEmpty
                  ? null
                  : () => Navigator.of(ctx).pop(name.text.trim()),
              child: const Text('Add'),
            ),
          ],
        ),
      ),
    );
    if (created == null || created.isEmpty) return null;
    final exists =
        (type == 'EMPLOYEE'
                ? controller.employeeNames
                : controller.categoryNames(type))
            .any((c) => c.toLowerCase() == created.toLowerCase());
    if (!exists) {
      controller.addCategory({
        'category': created,
        'category_type': type,
        'includes_gst': includesGst ? 'TRUE' : 'FALSE',
        'business_use': 100,
      });
    }
    return created;
  }

  Future<void> _pickDate() async {
    final initial = bas.parseLooseDate(_date) ?? DateTime.now();
    final ws = controller.worksheet!;
    final picked = await showDatePicker(
      context: context,
      initialDate: initial,
      firstDate: DateTime(ws.taxYear - 3, 7, 1),
      lastDate: DateTime(ws.taxYear + 1, 6, 30),
      helpText: 'Entry date',
      fieldLabelText: 'Date (d/m/yyyy)',
      initialEntryMode: DatePickerEntryMode.calendarOnly,
    );
    if (picked != null) {
      setState(() => _date = bas.isoDate(picked));
    }
  }

  /// The shared "possible duplicate" prompt. Cancel skips that entry.
  Future<bool> _confirmDuplicate(
    Map<String, Object?> duplicate, {
    required bool isEdit,
  }) async {
    final label = kind == 'income'
        ? 'income'
        : kind == 'expenses'
        ? 'expense'
        : 'wage';
    final nameKey = kind == 'wages'
        ? 'employee'
        : kind == 'income'
        ? 'income_category'
        : 'expense_category';
    final amountKey = kind == 'wages' ? 'wage' : 'amount';
    final dupDate = (duplicate['entry_date'] ?? '').toString();
    final dupName = (duplicate[nameKey] ?? '').toString();
    final dupAmount = asDouble(duplicate[amountKey]);
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        key: const Key('duplicate-dialog'),
        title: const Text('Possible duplicate'),
        content: Text(
          "You've already entered this $label:\n\n"
          "$dupDate · $dupName · ${money(dupAmount)}\n\n"
          "Do you still want to ${isEdit ? 'save this duplicate' : 'add this duplicate'}?",
        ),
        actions: [
          TextButton(
            key: const Key('duplicate-cancel'),
            onPressed: () => Navigator.of(ctx).pop(false),
            child: const Text('Cancel'),
          ),
          TextButton(
            key: const Key('duplicate-confirm'),
            onPressed: () => Navigator.of(ctx).pop(true),
            child: Text(isEdit ? 'Save anyway' : 'Add anyway'),
          ),
        ],
      ),
    );
    return confirmed == true;
  }

  Future<void> _save({required bool keepOpen}) async {
    if (!(_formKey.currentState?.validate() ?? true)) return;
    final amount = parseAmount(_amount.text);
    if (amount == null || amount <= 0) {
      setState(() => _error = 'Enter an amount more than zero.');
      return;
    }
    if (_category.trim().isEmpty) {
      setState(
        () => _error = kind == 'wages'
            ? 'Choose an employee.'
            : 'Choose a category.',
      );
      return;
    }
    final fields = <String, Object?>{'notes': _notes.text.trim()};
    if (kind == 'income') {
      fields['income_category'] = _category;
      fields['income_type'] = _incomeType;
      fields['amount'] = amount;
    } else if (kind == 'expenses') {
      fields['expense_category'] = _category;
      fields['expense_type'] = _expenseType;
      fields['amount'] = amount;
      fields['business_use'] = (parseAmount(_businessUse.text) ?? 100)
          .clamp(0, 100)
          .round();
    } else {
      fields['employee'] = _category;
      fields['wage'] = amount;
      fields['withheld_type'] = _withheldType;
      fields['withheld'] = roundCents(parseAmount(_withheld.text) ?? 0);
      fields['superannuation'] = roundCents(parseAmount(_super.text) ?? 0);
    }

    if (isEdit) {
      await _saveEdit(fields);
    } else {
      await _saveNew(fields, keepOpen: keepOpen);
    }
  }

  /// Edit one existing row. Repeats never apply here.
  Future<void> _saveEdit(Map<String, Object?> fields) async {
    final data = {...fields, 'entry_date': _date};
    final rowId = asInt(widget.row!['id']);
    final duplicate = controller.findDuplicateTransaction(
      kind,
      data,
      excludeId: rowId,
    );
    if (duplicate != null) {
      final confirmed = await _confirmDuplicate(duplicate, isEdit: true);
      if (!confirmed) return;
      if (!mounted) return;
    }

    setState(() {
      _saving = true;
      _error = null;
    });
    try {
      controller.updateTransaction(kind, rowId, data);
      controller.playSound(AppSound.success);
      if (mounted) Navigator.of(context).pop();
      if (mounted) {
        ScaffoldMessenger.of(
          context,
        ).showSnackBar(const SnackBar(content: Text('Changes saved')));
      }
    } catch (error) {
      setState(() {
        _saving = false;
        _error = error.toString();
      });
    }
  }

  /// Add the entry on every repeat date. Each date is checked for duplicates
  /// against the rows already on the worksheet, so an earlier date in the
  /// same batch counts too.
  Future<void> _saveNew(
    Map<String, Object?> fields, {
    required bool keepOpen,
  }) async {
    final dates = _entryDates();
    setState(() => _error = null);
    var added = 0;
    var skipped = 0;
    try {
      for (final date in dates) {
        final data = {...fields, 'entry_date': bas.isoDate(date)};
        final duplicate = controller.findDuplicateTransaction(kind, data);
        if (duplicate != null) {
          final confirmed = await _confirmDuplicate(duplicate, isEdit: false);
          if (!mounted) return;
          if (!confirmed) {
            skipped++;
            continue;
          }
        }
        controller.addTransaction(kind, data);
        added++;
      }
    } catch (error) {
      if (mounted) setState(() => _error = error.toString());
      return;
    }
    if (!mounted) return;
    if (added == 0) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('No entries added (duplicates skipped)')),
      );
      return;
    }
    controller.playSound(AppSound.success);
    final label = kind == 'income'
        ? 'Income'
        : kind == 'expenses'
        ? 'Expense'
        : 'Wage';
    final skippedText = skipped == 0
        ? ''
        : ' ($skipped duplicate${skipped == 1 ? '' : 's'} skipped)';
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Text(
          added == 1 && skipped == 0
              ? '$label added · backup kept'
              : 'Added $added ${added == 1 ? 'entry' : 'entries'}'
                    '$skippedText · backup kept',
        ),
        duration: const Duration(seconds: 2),
      ),
    );
    if (keepOpen) {
      setState(() {
        _amount.clear();
        _notes.clear();
        _error = null;
        if (kind == 'wages' && _superAuto) _super.clear();
        _repeat = 'Never';
        _every = '';
        _until = null;
      });
      _amountFocus.requestFocus();
    } else {
      Navigator.of(context).pop();
    }
  }

  Future<void> _delete() async {
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Delete this row?'),
        content: const Text(
          'The row is removed from this worksheet. A timestamped backup of '
          'the file is made first.',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(ctx).pop(false),
            child: const Text('Cancel'),
          ),
          TextButton(
            onPressed: () => Navigator.of(ctx).pop(true),
            style: TextButton.styleFrom(foregroundColor: ctx.scheme.error),
            child: const Text('Delete'),
          ),
        ],
      ),
    );
    if (ok != true) return;
    try {
      controller.deleteTransaction(kind, asInt(widget.row!['id']));
      controller.playSound(AppSound.delete);
      if (mounted) Navigator.of(context).pop();
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Row deleted · backup kept')),
        );
      }
    } catch (error) {
      setState(() => _error = error.toString());
    }
  }

  void _autoSuper() {
    final rate =
        controller.atoRules.superRate(controller.worksheet!.taxYear) ?? 0.12;
    final wage = _amountValue;
    if (wage > 0) {
      _super.text = plainNumber(roundCents(wage * rate));
    }
  }

  String _superRateLabel(Worksheet ws) {
    final rate = controller.atoRules.superRate(controller.worksheet!.taxYear);
    if (rate == null) return '12%';
    return '${(rate * 100).toStringAsFixed(1)}%';
  }
}

class _CategoryPickerSheet extends StatefulWidget {
  final String title;
  final String subtitle;
  final bool isEmployee;
  final List<String> categories;
  final String selected;
  final Future<String?> Function(BuildContext context) onCreate;

  const _CategoryPickerSheet({
    required this.title,
    required this.subtitle,
    required this.isEmployee,
    required this.categories,
    required this.selected,
    required this.onCreate,
  });

  @override
  State<_CategoryPickerSheet> createState() => _CategoryPickerSheetState();
}

class _CategoryPickerSheetState extends State<_CategoryPickerSheet> {
  final _searchCtrl = TextEditingController();
  String _query = '';

  @override
  void dispose() {
    _searchCtrl.dispose();
    super.dispose();
  }

  List<String> get _filtered {
    final q = _query.trim().toLowerCase();
    if (q.isEmpty) return widget.categories;
    return [
      for (final name in widget.categories)
        if (name.toLowerCase().contains(q)) name,
    ];
  }

  Future<void> _create() async {
    final created = await widget.onCreate(context);
    if (created != null && mounted) Navigator.of(context).pop(created);
  }

  @override
  Widget build(BuildContext context) {
    final filtered = _filtered;
    final hasQuery = _query.trim().isNotEmpty;
    final available =
        MediaQuery.sizeOf(context).height -
        MediaQuery.viewInsetsOf(context).bottom;
    final height = (available * 0.72).clamp(280.0, 620.0).toDouble();
    return SizedBox(
      height: height,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          SheetHeader(
            widget.title,
            subtitle: widget.subtitle,
            trailing: IconButton(
              icon: const Icon(Icons.close),
              onPressed: () => Navigator.of(context).pop(),
            ),
          ),
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 20),
            child: TextField(
              key: const Key('category-search'),
              controller: _searchCtrl,
              textInputAction: TextInputAction.search,
              decoration: InputDecoration(
                hintText: widget.isEmployee
                    ? 'Search employees'
                    : 'Search categories',
                prefixIcon: const Icon(Icons.search, size: 20),
                suffixIcon: _query.isEmpty
                    ? null
                    : IconButton(
                        tooltip: 'Clear search',
                        icon: const Icon(Icons.clear, size: 18),
                        onPressed: () {
                          _searchCtrl.clear();
                          setState(() => _query = '');
                        },
                      ),
              ),
              onChanged: (value) => setState(() => _query = value),
            ),
          ),
          const SizedBox(height: 8),
          Expanded(
            child: filtered.isEmpty
                ? SingleChildScrollView(
                    padding: const EdgeInsets.symmetric(
                      horizontal: 20,
                      vertical: 16,
                    ),
                    child: EmptyState(
                      icon: Icons.search_off,
                      title: 'No categories match',
                      message: hasQuery
                          ? 'Try another name or clear the search.'
                          : (widget.isEmployee
                                ? 'No employees yet. Add one below.'
                                : 'No categories yet. Add one below.'),
                    ),
                  )
                : ListView.builder(
                    padding: const EdgeInsets.symmetric(horizontal: 8),
                    itemCount: filtered.length,
                    itemBuilder: (context, index) {
                      final name = filtered[index];
                      final selected = name == widget.selected;
                      return ListTile(
                        dense: true,
                        leading: Icon(
                          widget.isEmployee
                              ? Icons.person_outline
                              : Icons.sell_outlined,
                          size: 20,
                        ),
                        title: Text(name),
                        selected: selected,
                        trailing: selected
                            ? Icon(
                                Icons.check,
                                color: context.scheme.primary,
                                size: 20,
                              )
                            : null,
                        onTap: () => Navigator.of(context).pop(name),
                      );
                    },
                  ),
          ),
          Divider(height: 1, color: context.scheme.outlineVariant),
          Padding(
            padding: const EdgeInsets.fromLTRB(8, 4, 8, 10),
            child: ListTile(
              dense: true,
              leading: Icon(
                Icons.add_circle_outline,
                size: 20,
                color: context.scheme.primary,
              ),
              title: Text(
                'New ${widget.isEmployee ? 'employee' : 'category'}',
                style: TextStyle(
                  color: context.scheme.primary,
                  fontWeight: FontWeight.w700,
                ),
              ),
              onTap: _create,
            ),
          ),
        ],
      ),
    );
  }
}

double _gstRate(double worksheetGst) {
  var gst = worksheetGst;
  if (gst <= 0) gst = 10;
  if (gst <= 1) gst *= 100;
  return gst / 100;
}

/// Picks a sensible date for a new row: today when it lands in the selected
/// period, otherwise the first day of that quarter.
String defaultEntryDate(AppController controller, String kind) {
  final ws = controller.worksheet;
  if (ws == null) return bas.isoDate(DateTime.now());
  final today = DateTime.now();
  final q = controller.selectedQuarter;
  if (q == 0) {
    if (bas.quarterOf(today, ws.taxYear) != null) return bas.isoDate(today);
    return bas.isoDate(DateTime(ws.taxYear - 1, 7, 1));
  }
  if (bas.quarterOf(today, ws.taxYear) == q) return bas.isoDate(today);
  return switch (q) {
    1 => bas.isoDate(DateTime(ws.taxYear - 1, 7, 1)),
    2 => bas.isoDate(DateTime(ws.taxYear - 1, 10, 1)),
    3 => bas.isoDate(DateTime(ws.taxYear, 1, 1)),
    _ => bas.isoDate(DateTime(ws.taxYear, 4, 1)),
  };
}

class _PreviewStat extends StatelessWidget {
  final String label;
  final double value;
  final bool alignEnd;

  const _PreviewStat(this.label, this.value, {this.alignEnd = false});

  @override
  Widget build(BuildContext context) {
    return Expanded(
      child: Column(
        crossAxisAlignment: alignEnd
            ? CrossAxisAlignment.end
            : CrossAxisAlignment.start,
        children: [
          Text(
            label.toUpperCase(),
            style: context.text.labelSmall!.copyWith(
              fontSize: 8.5,
              letterSpacing: 0.5,
              color: context.scheme.onSurfaceVariant,
            ),
          ),
          const SizedBox(height: 1),
          MoneyText(value, size: 13.5),
        ],
      ),
    );
  }
}
