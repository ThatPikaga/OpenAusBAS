import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/money.dart';
import '../../data/app_controller.dart';
import '../../services/sound_service.dart';
import '../theme/app_theme.dart';
import '../widgets/common.dart';

const _incomeTypes = ['Income with GST', 'GST-Free Income', 'Export Income'];
const _expenseTypes = [
  'Non-Capital Expense',
  'Capital Expense',
  'GST-Free Expense',
];

/// Edits the same fields on every selected Income or Expenses row. Anything
/// left blank stays as it is on each row. Resolves to true when applied.
Future<bool?> showBatchEditSheet(
  BuildContext context,
  AppController controller, {
  required String kind,
  required List<int> rowIds,
}) {
  return showBasSheet<bool>(
    context,
    builder: (ctx) =>
        _BatchEditSheet(controller: controller, kind: kind, rowIds: rowIds),
  );
}

class _BatchEditSheet extends StatefulWidget {
  final AppController controller;
  final String kind;
  final List<int> rowIds;

  const _BatchEditSheet({
    required this.controller,
    required this.kind,
    required this.rowIds,
  });

  @override
  State<_BatchEditSheet> createState() => _BatchEditSheetState();
}

class _BatchEditSheetState extends State<_BatchEditSheet> {
  // Empty string means "keep the existing value".
  String _category = '';
  String _type = '';
  final _amount = TextEditingController();
  final _businessUse = TextEditingController();
  final _notes = TextEditingController();
  String? _error;

  bool get _isIncome => widget.kind == 'income';
  int get _count => widget.rowIds.length;

  @override
  void dispose() {
    _amount.dispose();
    _businessUse.dispose();
    _notes.dispose();
    super.dispose();
  }

  /// Only the filled-in fields, keyed the way the database expects them.
  Map<String, Object?>? _changes() {
    final data = <String, Object?>{};
    if (_category.isNotEmpty) {
      data[_isIncome ? 'income_category' : 'expense_category'] = _category;
    }
    if (_type.isNotEmpty) {
      data[_isIncome ? 'income_type' : 'expense_type'] = _type;
    }
    if (_amount.text.trim().isNotEmpty) {
      final amount = parseAmount(_amount.text);
      if (amount == null || amount <= 0) {
        setState(() => _error = 'Enter an amount more than zero.');
        return null;
      }
      data['amount'] = roundCents(amount);
    }
    if (!_isIncome && _businessUse.text.trim().isNotEmpty) {
      final use = parseAmount(_businessUse.text);
      if (use == null || use < 0 || use > 100) {
        setState(() => _error = 'Business use must be between 0 and 100.');
        return null;
      }
      data['business_use'] = use.round();
    }
    if (_notes.text.trim().isNotEmpty) data['notes'] = _notes.text.trim();
    if (data.isEmpty) {
      setState(() => _error = 'Fill in at least one field to change.');
      return null;
    }
    return data;
  }

  Future<void> _apply() async {
    final data = _changes();
    if (data == null) return;
    final ok = await showConfirmDialog(
      context,
      title: 'Update $_count ${_count == 1 ? 'entry' : 'entries'}?',
      message:
          'Only the filled-in fields change. Every other field, '
          'including each row\'s date, stays as it is.',
      confirmLabel: 'Update',
      destructive: false,
    );
    if (!ok || !mounted) return;
    try {
      widget.controller.updateTransactions(widget.kind, widget.rowIds, data);
      widget.controller.playSound(AppSound.success);
      Navigator.of(context).pop(true);
      ScaffoldMessenger.of(
        context,
      ).showSnackBar(SnackBar(content: Text('$_count updated · backup kept')));
    } catch (error) {
      setState(() => _error = error.toString());
    }
  }

  @override
  Widget build(BuildContext context) {
    final controller = widget.controller;
    final categories = controller.categoryNames(
      _isIncome ? 'INCOME' : 'EXPENSE',
    );
    final types = _isIncome ? _incomeTypes : _expenseTypes;
    final noun = _count == 1 ? 'entry' : 'entries';

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      mainAxisSize: MainAxisSize.min,
      children: [
        SheetHeader(
          'Edit $_count $noun',
          subtitle: 'Blank fields stay as they are on every selected row.',
        ),
        SheetBody(
          children: [
            FieldGroup(
              label: 'Category',
              child: _dropdown(
                value: _category,
                keepLabel: 'Keep each category',
                options: categories,
                onChanged: (value) => setState(() => _category = value),
              ),
            ),
            const SizedBox(height: 14),
            FieldGroup(
              label: _isIncome ? 'GST treatment' : 'Expense type',
              child: _dropdown(
                value: _type,
                keepLabel: 'Keep each type',
                options: types,
                onChanged: (value) => setState(() => _type = value),
              ),
            ),
            const SizedBox(height: 14),
            FieldGroup(
              label: 'Total',
              child: TextField(
                controller: _amount,
                keyboardType: const TextInputType.numberWithOptions(
                  decimal: true,
                ),
                inputFormatters: [
                  FilteringTextInputFormatter.allow(RegExp(r'[0-9.,]')),
                ],
                decoration: const InputDecoration(hintText: 'Keep each total'),
              ),
            ),
            if (!_isIncome) ...[
              const SizedBox(height: 14),
              FieldGroup(
                label: 'Business use %',
                child: TextField(
                  controller: _businessUse,
                  keyboardType: const TextInputType.numberWithOptions(
                    decimal: true,
                  ),
                  decoration: const InputDecoration(
                    hintText: 'Keep each percentage',
                  ),
                ),
              ),
            ],
            const SizedBox(height: 14),
            FieldGroup(
              label: 'Notes',
              child: TextField(
                controller: _notes,
                textCapitalization: TextCapitalization.sentences,
                decoration: const InputDecoration(hintText: 'Keep each note'),
              ),
            ),
            if (_error != null)
              Padding(
                padding: const EdgeInsets.only(top: 10),
                child: Text(
                  _error!,
                  style: context.text.bodySmall!.copyWith(
                    color: context.tint.bad,
                    fontSize: 12.5,
                  ),
                ),
              ),
            const SizedBox(height: 18),
            FilledButton.icon(
              onPressed: _apply,
              icon: const Icon(Icons.check, size: 20),
              label: Text('Update $_count $noun'),
            ),
          ],
        ),
      ],
    );
  }

  Widget _dropdown({
    required String value,
    required String keepLabel,
    required List<String> options,
    required ValueChanged<String> onChanged,
  }) {
    return DropdownButtonFormField<String>(
      initialValue: value,
      isExpanded: true,
      items: [
        DropdownMenuItem(value: '', child: Text(keepLabel)),
        for (final option in options)
          DropdownMenuItem(value: option, child: Text(option)),
      ],
      onChanged: (value) => onChanged(value ?? ''),
    );
  }
}
