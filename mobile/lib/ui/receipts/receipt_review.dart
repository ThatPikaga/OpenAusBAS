/// The receipt review screen: everything OCR + the parser thought they saw,
/// laid out so a person can confirm or correct it before it becomes an expense.
///
/// The screen is deliberately a plain widget ([ReceiptReviewSheet]) with a
/// thin modal opener ([showReceiptReview]) so the flow can be hosted from the
/// Records tab, the capture flow or a widget test without a navigator dance.
library;

import 'package:flutter/services.dart';
import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/money.dart';
import '../../data/au_categories.dart';
import '../../receipts/decision.dart';
import '../../receipts/models.dart';
import '../theme/app_theme.dart';
import '../widgets/common.dart';

/// Shows the scan for confirmation. Returns null when the person cancels.
Future<ReceiptDecision?> showReceiptReview(
  BuildContext context,
  ReceiptReviewArgs args,
) {
  return showBasSheet<ReceiptDecision>(
    context,
    builder: (_) => ReceiptReviewSheet(args: args),
  );
}

/// Parses an amount the way Australians type one:
///
/// * `1,234.56` / `$1,234.56` / `1 234.56` — comma groups, dot decimal.
/// * `1234,56` — comma decimal (many card machines print this).
/// * `1,234` — group of three, so one thousand two hundred and thirty four.
/// * `1.234,56` — dot groups, comma decimal.
///
/// Returns null for blank or malformed input (and for more than one decimal
/// point), so the screen can disable saving instead of guessing.
double? parseAuAmount(String raw) {
  var text = raw
      .trim()
      .replaceAll(r'$', '')
      .replaceAll('\u00a0', '')
      .replaceAll(' ', '')
      .replaceAll("'", '');
  if (text.isEmpty) return null;

  var negative = false;
  if (text.startsWith('-')) {
    negative = true;
    text = text.substring(1);
  }
  if (text.isEmpty || !RegExp(r'^[0-9.,]+$').hasMatch(text)) return null;

  final hasDot = text.contains('.');
  final hasComma = text.contains(',');
  if (hasDot && hasComma) {
    if (text.lastIndexOf('.') > text.lastIndexOf(',')) {
      text = text.replaceAll(',', '');
    } else {
      text = text.replaceAll('.', '').replaceAll(',', '.');
    }
  } else if (hasComma) {
    final parts = text.split(',');
    if (parts.length > 1 && parts.skip(1).every((p) => p.length == 3)) {
      // 1,234 / 1,234,567 — thousands separators.
      text = parts.join();
    } else if (parts.length == 2) {
      // 1234,56 — comma is the decimal mark.
      text = '${parts[0]}.${parts[1]}';
    } else {
      return null;
    }
  }

  final dotParts = text.split('.');
  if (dotParts.length > 2) return null;
  if (dotParts.length == 2 && dotParts[1].isEmpty) text = dotParts[0];
  if (text.isEmpty || text == '.') return null;

  final value = double.tryParse(text);
  if (value == null || !value.isFinite) return null;
  return negative ? -value : value;
}

/// Keys for the review screen, so tests and the lead's navigation agree.
abstract final class ReceiptReviewKeys {
  static const sheet = Key('receipt-review');
  static const photo = Key('receipt-review-photo');
  static const confidence = Key('receipt-review-confidence');
  static const amount = Key('receipt-review-amount');
  static const amountHint = Key('receipt-review-amount-hint');
  static const gst = Key('receipt-review-gst');
  static const gstEdit = Key('receipt-review-gst-edit');
  static const gstMismatch = Key('receipt-review-gst-mismatch');
  static const merchant = Key('receipt-review-merchant');
  static const date = Key('receipt-review-date');
  static const category = Key('receipt-review-category');
  static const categoryOther = Key('receipt-review-category-other');
  static const businessUse = Key('receipt-review-business-use');
  static const businessAmount = Key('receipt-review-business-amount');
  static const notes = Key('receipt-review-notes');
  static const duplicate = Key('receipt-review-duplicate');
  static const duplicateSwitch = Key('receipt-review-duplicate-switch');
  static const attachImage = Key('receipt-review-attach-image');
  static const submit = Key('receipt-review-submit');
  static const cancel = Key('receipt-review-cancel');

  static Key categoryChip(String name) => Key('receipt-category-$name');
  static Key treatmentChip(String type) => Key('receipt-treatment-$type');
}

/// One line of explanation shown under each GST treatment.
String gstTreatmentExplanation(String expenseType) {
  if (expenseType == ExpenseTypes.capital) {
    return 'Claims a 1B GST credit, and the purchase is reported at G10.';
  }
  if (expenseType == ExpenseTypes.gstFree) {
    return 'Claims no GST credit — GST-free supplies carry none.';
  }
  if (expenseType == ExpenseTypes.inputTaxed) {
    return 'Claims no GST credit — input-taxed suppliers never charge GST.';
  }
  return 'Claims a 1B GST credit for the GST in this amount.';
}

/// The review screen as a plain widget (also used by the tests).
class ReceiptReviewSheet extends StatefulWidget {
  final ReceiptReviewArgs args;

  /// Called instead of the default `Navigator.pop` when the person taps
  /// Add expense. Lets a host show the sheet inline (tests, pages).
  final ValueChanged<ReceiptDecision>? onSubmit;

  /// Called instead of the default `Navigator.pop(null)` on cancel.
  final VoidCallback? onCancel;

  const ReceiptReviewSheet({
    super.key,
    required this.args,
    this.onSubmit,
    this.onCancel,
  });

  @override
  State<ReceiptReviewSheet> createState() => _ReceiptReviewSheetState();
}

class _ReceiptReviewSheetState extends State<ReceiptReviewSheet> {
  late final TextEditingController _amount;
  late final TextEditingController _merchant;
  late final TextEditingController _notes;

  late DateTime _date;
  late String _category;
  late String _expenseType;
  late int _businessUse;
  late bool _attachImage;

  bool _allowDuplicate = false;
  bool _businessUseEdited = false;

  /// GST the person typed over the derived figure, when they corrected it.
  double? _gstOverride;

  ReceiptReviewArgs get args => widget.args;
  ParsedReceipt get receipt => args.receipt;

  @override
  void initState() {
    super.initState();
    final total = receipt.total;
    _amount = TextEditingController(
      text: total == null || total <= 0 ? '' : total.toStringAsFixed(2),
    );
    _merchant = TextEditingController(text: receipt.merchant ?? '');
    _notes = TextEditingController(text: _notesFromLines(receipt.lines));
    _date = receipt.date ?? DateTime.now();

    final suggestion = args.suggestion;
    _category = suggestion.category;
    _expenseType = ExpenseTypes.all.contains(suggestion.expenseType)
        ? suggestion.expenseType
        : ExpenseTypes.nonCapital;
    _businessUse = _defaultBusinessUse();
    _attachImage = args.imageBytes != null;
  }

  @override
  void dispose() {
    _amount.dispose();
    _merchant.dispose();
    _notes.dispose();
    super.dispose();
  }

  int _defaultBusinessUse() {
    final preset = presetByName(_category);
    if (preset != null) return preset.businessUse.clamp(0, 100);
    // `Classification` carries no business-use field, so an unknown category
    // means "fully business" unless the person moves the slider.
    return 100;
  }

  /// Receipt line items collapsed to one line each, capped at ten.
  static String _notesFromLines(List<ReceiptLine> lines) {
    if (lines.isEmpty) return '';
    return lines.take(10).map((line) {
      final description = line.description.trim();
      final amount = line.amount;
      if (amount == null || description.isEmpty) return description;
      return '$description ${money(amount)}';
    }).join('\n');
  }

  // ---------------------------------------------------------------------
  // Derived values
  // ---------------------------------------------------------------------

  double? get _parsedAmount => parseAuAmount(_amount.text);

  bool get _amountValid {
    final amount = _parsedAmount;
    return amount != null && amount > 0;
  }

  double get _amountValue => _parsedAmount ?? 0;

  bool get _noGstCredit => ExpenseTypes.noGstCredit(_expenseType);

  /// GST included in the amount: none for GST-free/input-taxed, otherwise the
  /// person's correction or 1/11th at [ReceiptReviewArgs.gstRate].
  double get _gstValue {
    if (_noGstCredit) return 0;
    final override = _gstOverride;
    if (override != null) return roundCents(override);
    return roundCents(_amountValue * args.gstRate / (1 + args.gstRate));
  }

  String get _rateLabel {
    final percent = args.gstRate * 100;
    final text = percent == percent.roundToDouble()
        ? percent.toStringAsFixed(0)
        : percent.toStringAsFixed(1);
    return '$text%';
  }

  /// The printed GST, when the receipt prints one that is not 1/11th of the
  /// total it also prints.
  String? get _gstMismatchMessage {
    final printed = receipt.gst;
    final base = receipt.total;
    if (printed == null || base == null || base <= 0) return null;
    final expected = roundCents(base * args.gstRate / (1 + args.gstRate));
    if ((printed - expected).abs() < 0.02) return null;
    return 'The receipt prints ${money(printed)} GST, but 1/11th of '
        '${money(base)} is ${money(expected)}. Check which one is right.';
  }

  double? get _confidence => args.ocr?.confidence ?? receipt.confidence;

  String get _ocrText =>
      receipt.rawText.trim().isNotEmpty ? receipt.rawText : (args.ocr?.text ?? '');

  List<Classification> get _suggestionAlternatives => [
        for (final alternative in args.alternatives)
          if (alternative.category.trim().isNotEmpty &&
              alternative.category != _category)
            alternative,
      ];

  String get _selectedCategoryNote {
    final preset = presetByName(_category);
    if (preset != null && preset.note.trim().isNotEmpty) return preset.note;
    return '';
  }

  // ---------------------------------------------------------------------
  // Actions
  // ---------------------------------------------------------------------

  void _submit() {
    if (!_amountValid) return;
    final decision = ReceiptDecision(
      category: _category,
      expenseType: _expenseType,
      date: _date,
      amount: roundCents(_amountValue),
      businessUse: _businessUse,
      notes: _notes.text.trim(),
      gst: _noGstCredit ? null : _gstOverride,
      attachImage: _attachImage,
      allowDuplicate: _allowDuplicate,
    );
    final onSubmit = widget.onSubmit;
    if (onSubmit != null) {
      onSubmit(decision);
      return;
    }
    Navigator.of(context).pop(decision);
  }

  void _cancel() {
    final onCancel = widget.onCancel;
    if (onCancel != null) {
      onCancel();
      return;
    }
    Navigator.of(context).maybePop();
  }

  void _chooseCategory(String name) {
    setState(() {
      _category = name;
      final preset = presetByName(name);
      if (preset != null) {
        if (ExpenseTypes.all.contains(preset.expenseType)) {
          _expenseType = preset.expenseType;
        }
        if (!_businessUseEdited) _businessUse = preset.businessUse.clamp(0, 100);
      }
    });
  }

  Future<void> _pickDate() async {
    final now = DateTime.now();
    final picked = await showDatePicker(
      context: context,
      initialDate: _date,
      firstDate: DateTime(now.year - 8),
      lastDate: DateTime(now.year + 1, 12, 31),
      helpText: 'Date on the receipt',
    );
    if (picked != null) setState(() => _date = picked);
  }

  Future<void> _editGst() async {
    final entered = await showDialog<double>(
      context: context,
      builder: (_) => _GstEditDialog(
        initialText: _gstValue == 0 ? '' : _gstValue.toStringAsFixed(2),
        hintText: money(_gstValue),
        helperText: 'Usually 1/11th of the total — '
            '${money(roundCents(_amountValue * args.gstRate / (1 + args.gstRate)))}',
      ),
    );
    if (entered != null && mounted) {
      setState(() => _gstOverride = entered);
    }
  }

  Future<void> _pickOtherCategory() async {
    final chosen = await showDialog<String>(
      context: context,
      builder: (_) => _CategorySearchDialog(
        categories: args.knownCategories,
        selected: _category,
      ),
    );
    if (chosen != null && mounted) _chooseCategory(chosen);
  }

  void _openPhoto() {
    final bytes = args.imageBytes;
    if (bytes == null) return;
    showDialog<void>(
      context: context,
      builder: (ctx) {
        final size = MediaQuery.sizeOf(ctx);
        return Dialog(
          backgroundColor: Colors.black,
          insetPadding: const EdgeInsets.all(8),
          child: SizedBox(
            width: size.width - 16,
            height: size.height - 16,
            child: Stack(
              children: [
                Positioned.fill(
                  child: InteractiveViewer(
                    minScale: 0.8,
                    maxScale: 6,
                    child: Center(
                      child: Image.memory(
                        bytes,
                        fit: BoxFit.contain,
                        semanticLabel: 'Receipt photo',
                      ),
                    ),
                  ),
                ),
                Positioned(
                  top: 4,
                  right: 4,
                  child: IconButton(
                    tooltip: 'Close the photo',
                    style: IconButton.styleFrom(
                      backgroundColor: Colors.black54,
                      foregroundColor: Colors.white,
                    ),
                    icon: const Icon(Icons.close),
                    onPressed: () => Navigator.of(ctx).pop(),
                  ),
                ),
              ],
            ),
          ),
        );
      },
    );
  }

  // ---------------------------------------------------------------------
  // Build
  // ---------------------------------------------------------------------

  @override
  Widget build(BuildContext context) {
    final insets = MediaQuery.viewInsetsOf(context);
    final screenHeight = MediaQuery.sizeOf(context).height;
    final available = (screenHeight - insets.bottom) * 0.92;

    return ConstrainedBox(
      key: ReceiptReviewKeys.sheet,
      constraints: BoxConstraints(
        maxHeight: available.clamp(220.0, screenHeight),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          SheetHeader(
            'Check the receipt',
            subtitle: 'Nothing is saved until you tap Add expense.',
            trailing: IconButton(
              tooltip: 'Close',
              icon: const Icon(Icons.close),
              onPressed: _cancel,
            ),
          ),
          Expanded(
            child: SingleChildScrollView(
              padding: EdgeInsets.fromLTRB(
                20,
                0,
                20,
                20 + insets.bottom,
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  if (args.imageBytes != null) ...[
                    _PhotoSection(
                      bytes: args.imageBytes!,
                      confidence: _confidence,
                      onTap: _openPhoto,
                    ),
                    const SizedBox(height: 14),
                  ],
                  _moneySection(context),
                  const SizedBox(height: 16),
                  _merchantAndDate(context),
                  SectionHeading(
                    'Category',
                    caption: 'Where this expense belongs in the worksheet',
                  ),
                  _categorySection(context),
                  SectionHeading(
                    'GST treatment',
                    caption: 'What this does on the BAS',
                  ),
                  _gstTreatmentSection(context),
                  SectionHeading('Business use'),
                  _businessUseSection(context),
                  _warningsSection(context),
                  FieldGroup(
                    label: 'Notes',
                    hint: 'Saved with the expense. Line items are already here.',
                    child: Semantics(
                      textField: true,
                      label: 'Notes for this expense',
                      child: TextField(
                        key: ReceiptReviewKeys.notes,
                        controller: _notes,
                        minLines: 2,
                        maxLines: 5,
                        textCapitalization: TextCapitalization.sentences,
                        style: context.text.bodyMedium,
                        decoration: const InputDecoration(
                          hintText: 'What was it for?',
                        ),
                      ),
                    ),
                  ),
                  if (_ocrText.trim().isNotEmpty)
                    _ocrSection(context),
                ],
              ),
            ),
          ),
          _actionBar(context),
        ],
      ),
    );
  }

  // ---------------------------------------------------------------------
  // Sections
  // ---------------------------------------------------------------------

  Widget _moneySection(BuildContext context) {
    final scheme = context.scheme;
    final mismatch = _gstMismatchMessage;
    final overridden = _gstOverride != null && !_noGstCredit;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Text(
          'Amount paid',
          style: context.text.labelMedium!.copyWith(
            fontSize: 12.5,
            fontWeight: FontWeight.w700,
            color: scheme.onSurface,
          ),
        ),
        const SizedBox(height: 2),
        Text(
          'GST inclusive — type it exactly as it is on the receipt.',
          style: context.text.bodySmall!.copyWith(fontSize: 11.5),
        ),
        Row(
          crossAxisAlignment: CrossAxisAlignment.center,
          children: [
            Text(
              r'$',
              style: context.text.displayMedium!.copyWith(
                fontSize: 28,
                color: scheme.onSurfaceVariant,
                fontWeight: FontWeight.w600,
              ),
            ),
            const SizedBox(width: 8),
            Expanded(
              child: Semantics(
                textField: true,
                label: 'Amount paid, GST inclusive',
                child: TextField(
                  key: ReceiptReviewKeys.amount,
                  controller: _amount,
                  keyboardType:
                      const TextInputType.numberWithOptions(decimal: true),
                  inputFormatters: [
                    FilteringTextInputFormatter.allow(RegExp(r'[0-9.,$ ]')),
                  ],
                  style: context.text.displayMedium!.copyWith(fontSize: 30),
                  decoration: InputDecoration(
                    hintText: '0.00',
                    hintStyle: context.text.displayMedium!.copyWith(
                      fontSize: 30,
                      color: scheme.onSurfaceVariant.withValues(alpha: 0.35),
                    ),
                    filled: false,
                    border: InputBorder.none,
                    enabledBorder: InputBorder.none,
                    focusedBorder: InputBorder.none,
                    contentPadding: const EdgeInsets.symmetric(vertical: 4),
                    isDense: true,
                  ),
                  onChanged: (_) => setState(() {}),
                ),
              ),
            ),
          ],
        ),
        Divider(color: context.tint.basHead.withValues(alpha: 0.7)),
        Material(
          color: Colors.transparent,
          child: InkWell(
            key: ReceiptReviewKeys.gstEdit,
            borderRadius: BorderRadius.circular(12),
            onTap: _noGstCredit || !_amountValid ? null : _editGst,
            child: Padding(
              padding: const EdgeInsets.symmetric(vertical: 10, horizontal: 2),
              child: Row(
                children: [
                  Icon(
                    _noGstCredit
                        ? Icons.money_off_outlined
                        : Icons.receipt_long_outlined,
                    size: 18,
                    color: scheme.onSurfaceVariant,
                  ),
                  const SizedBox(width: 9),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          'GST in this amount',
                          style: context.text.bodyMedium!.copyWith(
                            fontWeight: FontWeight.w600,
                          ),
                        ),
                        Text(
                          _noGstCredit
                              ? 'No GST credit for this treatment'
                              : overridden
                                  ? 'Using the figure you typed'
                                  : '1/11th at $_rateLabel',
                          style: context.text.bodySmall!.copyWith(
                            fontSize: 11,
                            color: scheme.onSurfaceVariant,
                          ),
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(width: 8),
                  Text(
                    money(_gstValue),
                    key: ReceiptReviewKeys.gst,
                    style: moneyStyle(context, size: 15),
                  ),
                  if (!_noGstCredit) ...[
                    const SizedBox(width: 4),
                    Icon(
                      Icons.edit_outlined,
                      size: 15,
                      color: scheme.onSurfaceVariant,
                    ),
                  ],
                ],
              ),
            ),
          ),
        ),
        if (overridden)
          Align(
            alignment: Alignment.centerLeft,
            child: TextButton.icon(
              onPressed: () => setState(() => _gstOverride = null),
              icon: const Icon(Icons.restart_alt, size: 17),
              label: const Text('Go back to 1/11th of the total'),
            ),
          ),
        if (mismatch != null)
          Padding(
            padding: const EdgeInsets.only(top: 4),
            child: _NoteRow(
              key: ReceiptReviewKeys.gstMismatch,
              icon: Icons.report_gmailerrorred_outlined,
              text: mismatch,
              tone: _NoteTone.warning,
            ),
          ),
        if (!_amountValid)
          Padding(
            padding: const EdgeInsets.only(top: 6),
            child: _NoteRow(
              key: ReceiptReviewKeys.amountHint,
              icon: Icons.info_outline,
              text: _amount.text.trim().isEmpty
                  ? 'Type the amount you paid to add this expense.'
                  : 'That is not a dollar amount — try 42.50.',
              tone: _NoteTone.warning,
            ),
          ),
      ],
    );
  }

  Widget _merchantAndDate(BuildContext context) {
    final scheme = context.scheme;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        FieldGroup(
          label: 'Merchant',
          child: Semantics(
            textField: true,
            label: 'Merchant',
            child: TextField(
              key: ReceiptReviewKeys.merchant,
              controller: _merchant,
              textCapitalization: TextCapitalization.words,
              decoration: const InputDecoration(
                hintText: 'Who did you buy from?',
                prefixIcon: Icon(Icons.storefront_outlined, size: 20),
              ),
              onChanged: (_) => setState(() {}),
            ),
          ),
        ),
        FieldGroup(
          label: 'Date',
          child: Material(
            color: Theme.of(context).inputDecorationTheme.fillColor ??
                scheme.surface,
            borderRadius: BorderRadius.circular(14),
            child: InkWell(
              key: ReceiptReviewKeys.date,
              borderRadius: BorderRadius.circular(14),
              onTap: _pickDate,
              child: Container(
                constraints: const BoxConstraints(minHeight: 48),
                padding:
                    const EdgeInsets.symmetric(horizontal: 14, vertical: 13),
                decoration: BoxDecoration(
                  borderRadius: BorderRadius.circular(14),
                  border: Border.all(color: scheme.outline),
                ),
                child: Row(
                  children: [
                    Icon(Icons.calendar_today_outlined,
                        size: 18, color: scheme.onSurfaceVariant),
                    const SizedBox(width: 10),
                    Expanded(
                      child: Text(
                        DateFormat('d MMM yyyy').format(_date),
                        style: context.text.bodyMedium!.copyWith(
                          fontWeight: FontWeight.w600,
                        ),
                      ),
                    ),
                    Icon(Icons.edit_calendar_outlined,
                        size: 18, color: scheme.onSurfaceVariant),
                  ],
                ),
              ),
            ),
          ),
        ),
      ],
    );
  }

  Widget _categorySection(BuildContext context) {
    final scheme = context.scheme;
    final isSuggestion = _category == args.suggestion.category;
    final confidence = isSuggestion ? args.suggestion.confidence : 0.0;
    final reason = isSuggestion ? args.suggestion.reason.trim() : '';
    final merchant = _merchant.text.trim();
    final note = _selectedCategoryNote;
    final alternatives = _suggestionAlternatives;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        SectionCard(
          padding: const EdgeInsets.fromLTRB(14, 14, 14, 13),
          color: context.tint.sunken,
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Icon(Icons.sell_outlined, size: 19, color: scheme.primary),
                  const SizedBox(width: 10),
                  Expanded(
                    child: Text.rich(
                      TextSpan(
                        children: [
                          if (merchant.isNotEmpty) ...[
                            TextSpan(
                              text: merchant,
                              style: context.text.bodySmall!.copyWith(
                                fontSize: 12,
                                color: scheme.onSurfaceVariant,
                              ),
                            ),
                            TextSpan(
                              text: '  →  ',
                              style: context.text.bodySmall!.copyWith(
                                fontSize: 12,
                                color: scheme.onSurfaceVariant,
                              ),
                            ),
                          ],
                          TextSpan(
                            text: _category,
                            style: context.text.titleSmall!.copyWith(
                              fontWeight: FontWeight.w700,
                              color: scheme.onSurface,
                            ),
                          ),
                        ],
                      ),
                      key: ReceiptReviewKeys.category,
                      maxLines: 2,
                      overflow: TextOverflow.ellipsis,
                    ),
                  ),
                ],
              ),
              if (reason.isNotEmpty || confidence > 0) ...[
                const SizedBox(height: 6),
                Text(
                  reason.isNotEmpty
                      ? '$reason · ${(confidence * 100).round()}% confident'
                      : '${(confidence * 100).round()}% confident',
                  style: context.text.bodySmall!.copyWith(fontSize: 11.5),
                ),
              ] else if (!isSuggestion) ...[
                const SizedBox(height: 6),
                Text(
                  'You picked this one.',
                  style: context.text.bodySmall!.copyWith(fontSize: 11.5),
                ),
              ],
              if (note.isNotEmpty) ...[
                const SizedBox(height: 6),
                Text(
                  note,
                  style: context.text.bodySmall!.copyWith(
                    fontSize: 11,
                    color: scheme.onSurfaceVariant,
                  ),
                ),
              ],
            ],
          ),
        ),
        if (alternatives.isNotEmpty) ...[
          const SizedBox(height: 12),
          Text(
            'Or pick one of these',
            style: context.text.bodySmall!.copyWith(fontSize: 11.5),
          ),
          const SizedBox(height: 7),
          Wrap(
            spacing: 7,
            runSpacing: 7,
            children: [
              for (final alternative in alternatives)
                _CategoryChip(
                  key: ReceiptReviewKeys.categoryChip(alternative.category),
                  label: alternative.category,
                  selected: alternative.category == _category,
                  caption: alternative.confidence > 0
                      ? '${(alternative.confidence * 100).round()}%'
                      : null,
                  onTap: () => _chooseCategory(alternative.category),
                ),
            ],
          ),
        ],
        const SizedBox(height: 10),
        Align(
          alignment: Alignment.centerLeft,
          child: OutlinedButton.icon(
            key: ReceiptReviewKeys.categoryOther,
            onPressed: _pickOtherCategory,
            icon: const Icon(Icons.search, size: 18),
            label: const Text('Something else'),
            style: OutlinedButton.styleFrom(
              minimumSize: const Size(0, 44),
            ),
          ),
        ),
      ],
    );
  }

  Widget _gstTreatmentSection(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Wrap(
          spacing: 7,
          runSpacing: 7,
          children: [
            for (final type in ExpenseTypes.all)
              ChoiceChip(
                key: ReceiptReviewKeys.treatmentChip(type),
                label: Text(_shortTreatment(type)),
                selected: type == _expenseType,
                onSelected: (_) => setState(() => _expenseType = type),
                tooltip: gstTreatmentExplanation(type),
                labelStyle: context.text.bodySmall!.copyWith(
                  fontSize: 12,
                  fontWeight: type == _expenseType
                      ? FontWeight.w700
                      : FontWeight.w500,
                  color: type == _expenseType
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
        ),
        const SizedBox(height: 9),
        Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Icon(
              _noGstCredit ? Icons.info_outline : Icons.check_circle_outline,
              size: 16,
              color: _noGstCredit
                  ? context.scheme.onSurfaceVariant
                  : context.tint.ok,
            ),
            const SizedBox(width: 8),
            Expanded(
              child: Text(
                gstTreatmentExplanation(_expenseType),
                style: context.text.bodySmall!.copyWith(fontSize: 11.5),
              ),
            ),
          ],
        ),
      ],
    );
  }

  static String _shortTreatment(String type) => switch (type) {
        ExpenseTypes.capital => 'Capital',
        ExpenseTypes.gstFree => 'GST-free',
        ExpenseTypes.inputTaxed => 'Input-taxed',
        _ => 'Non-Capital',
      };

  Widget _businessUseSection(BuildContext context) {
    final businessAmount = _amountValue * _businessUse / 100;
    final personalAmount = _amountValue - businessAmount;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Row(
          children: [
            Expanded(
              child: Slider(
                key: ReceiptReviewKeys.businessUse,
                value: _businessUse.toDouble(),
                min: 0,
                max: 100,
                divisions: 20,
                label: '$_businessUse%',
                semanticFormatterCallback: (value) =>
                    '${value.round()} percent business use',
                onChanged: (value) {
                  setState(() {
                    _businessUse = value.round();
                    _businessUseEdited = true;
                  });
                },
              ),
            ),
            const SizedBox(width: 4),
            SizedBox(
              width: 52,
              child: Text(
                '$_businessUse%',
                textAlign: TextAlign.end,
                style: moneyStyle(context, size: 14),
              ),
            ),
          ],
        ),
        Padding(
          padding: const EdgeInsets.only(left: 2, top: 2),
          child: Text(
            '${money(businessAmount)} counts towards G10 or G11 · '
            '${money(personalAmount)} stays private.',
            key: ReceiptReviewKeys.businessAmount,
            style: context.text.bodySmall!.copyWith(fontSize: 11.5),
          ),
        ),
      ],
    );
  }

  Widget _warningsSection(BuildContext context) {
    final receiptWarnings = receipt.warnings;
    final ocrWarnings = args.ocr?.warnings ?? const <String>[];
    final hints = args.hints;
    final duplicate = args.duplicate;
    if (receiptWarnings.isEmpty &&
        ocrWarnings.isEmpty &&
        hints.isEmpty &&
        duplicate == null) {
      return const SizedBox.shrink();
    }

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        SectionHeading(
          'Check these',
          caption: 'Warnings from reading the photo',
        ),
        if (duplicate != null) ...[
          _duplicateBanner(context, duplicate),
          const SizedBox(height: 8),
        ],
        for (final warning in receiptWarnings)
          Padding(
            padding: const EdgeInsets.only(bottom: 7),
            child: _NoteRow(
              icon: Icons.error_outline,
              text: warning,
              tone: _NoteTone.warning,
            ),
          ),
        for (final warning in ocrWarnings)
          Padding(
            padding: const EdgeInsets.only(bottom: 7),
            child: _NoteRow(
              icon: Icons.document_scanner_outlined,
              text: warning,
              tone: _NoteTone.warning,
            ),
          ),
        for (final hint in hints)
          Padding(
            padding: const EdgeInsets.only(bottom: 7),
            child: _NoteRow(
              icon: Icons.lightbulb_outline,
              text: hint,
              tone: _NoteTone.info,
            ),
          ),
      ],
    );
  }

  Widget _duplicateBanner(
    BuildContext context,
    Map<String, Object?> duplicate,
  ) {
    final scheme = context.scheme;
    final amount = asDouble(
      duplicate['amount'] ?? duplicate['total'] ?? duplicate['expense_amount'],
    );
    final rawDate =
        (duplicate['entry_date'] ?? duplicate['date'] ?? '').toString().trim();
    final who = (duplicate['merchant'] ??
            duplicate['notes'] ??
            duplicate['expense_category'] ??
            '')
        .toString()
        .trim();
    final dateLabel = rawDate.isEmpty ? '' : longDate(rawDate);
    final parts = <String>[
      amount > 0 ? 'Looks like you already recorded ${money(amount)}'
          : 'Looks like you already recorded this expense',
      if (dateLabel.isNotEmpty) 'on $dateLabel',
      if (who.isNotEmpty) '($who)',
    ];
    final fg = context.tint.warningFg;

    return Container(
      key: ReceiptReviewKeys.duplicate,
      padding: const EdgeInsets.fromLTRB(13, 11, 9, 11),
      decoration: BoxDecoration(
        color: context.tint.warningBg,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: fg.withValues(alpha: 0.25)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Icon(Icons.copy_all_outlined, size: 19, color: fg),
              const SizedBox(width: 10),
              Expanded(
                child: Text(
                  '${parts.join(' ')} — save anyway?',
                  style: context.text.bodyMedium!.copyWith(
                    color: fg,
                    fontWeight: FontWeight.w700,
                  ),
                ),
              ),
            ],
          ),
          Row(
            children: [
              Expanded(
                child: Text(
                  _allowDuplicate
                      ? 'Saving a second copy.'
                      : 'Turn on to keep both copies.',
                  style: context.text.bodySmall!.copyWith(
                    fontSize: 11.5,
                    color: fg.withValues(alpha: 0.85),
                  ),
                ),
              ),
              Semantics(
                label: 'Allow a duplicate expense',
                child: Switch(
                  key: ReceiptReviewKeys.duplicateSwitch,
                  value: _allowDuplicate,
                  activeThumbColor: scheme.primary,
                  onChanged: (value) =>
                      setState(() => _allowDuplicate = value),
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }

  Widget _ocrSection(BuildContext context) {
    final scheme = context.scheme;
    return ExpansionTile(
      tilePadding: const EdgeInsets.symmetric(horizontal: 2),
      childrenPadding: const EdgeInsets.only(bottom: 10),
      shape: const Border(),
      collapsedShape: const Border(),
      leading: Icon(Icons.notes_outlined, size: 19, color: scheme.primary),
      title: Text(
        'Show the text we read',
        style: context.text.labelMedium!.copyWith(
          fontSize: 12.5,
          fontWeight: FontWeight.w700,
        ),
      ),
      children: [
        Container(
          width: double.infinity,
          padding: const EdgeInsets.all(12),
          decoration: BoxDecoration(
            color: context.tint.sunken,
            borderRadius: BorderRadius.circular(12),
          ),
          child: SelectableText(
            _ocrText.trim(),
            style: context.text.bodySmall!.copyWith(
              fontFamily: 'monospace',
              fontFamilyFallback: const ['Roboto Mono', 'Menlo'],
              fontSize: 11.5,
              height: 1.45,
              color: scheme.onSurfaceVariant,
            ),
          ),
        ),
      ],
    );
  }

  Widget _actionBar(BuildContext context) {
    final theme = Theme.of(context);
    final symbol = NumberFormat.simpleCurrency(locale: 'en_AU', decimalDigits: 2)
        .currencySymbol;
    return Container(
      padding: EdgeInsets.fromLTRB(
        20,
        10,
        20,
        12 + MediaQuery.paddingOf(context).bottom,
      ),
      decoration: BoxDecoration(
        color: context.scheme.surface,
        border: Border(top: BorderSide(color: theme.colorScheme.outlineVariant)),
      ),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          if (args.imageBytes != null) ...[
            Row(
              children: [
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        "Don't keep the photo",
                        style: context.text.bodyMedium!.copyWith(
                          fontSize: 12.5,
                          fontWeight: FontWeight.w600,
                        ),
                      ),
                      Text(
                        'Saves the expense without the picture.',
                        style: context.text.bodySmall!.copyWith(fontSize: 11),
                      ),
                    ],
                  ),
                ),
                Semantics(
                  label: "Don't attach the photo to this expense",
                  child: Switch(
                    key: ReceiptReviewKeys.attachImage,
                    value: !_attachImage,
                    onChanged: (value) =>
                        setState(() => _attachImage = !value),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 6),
          ],
          Row(
            children: [
              Expanded(
                flex: 3,
                child: FilledButton.icon(
                  key: ReceiptReviewKeys.submit,
                  onPressed: _amountValid ? _submit : null,
                  icon: const Icon(Icons.check, size: 20),
                  label: Text(
                    _amountValid
                        ? 'Add expense · $symbol${_amountValue.toStringAsFixed(2)}'
                        : 'Add expense',
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                  ),
                  style: FilledButton.styleFrom(
                    minimumSize: const Size(0, 48),
                  ),
                ),
              ),
              const SizedBox(width: 8),
              Expanded(
                flex: 2,
                child: TextButton(
                  key: ReceiptReviewKeys.cancel,
                  onPressed: _cancel,
                  style: TextButton.styleFrom(
                    minimumSize: const Size(0, 48),
                  ),
                  child: const Text('Cancel'),
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }
}

// ---------------------------------------------------------------------------
// Small pieces
// ---------------------------------------------------------------------------

enum _NoteTone { warning, info }

/// An icon + text row. Colour is never the only signal: the icon and the
/// wording carry the meaning too.
class _NoteRow extends StatelessWidget {
  final IconData icon;
  final String text;
  final _NoteTone tone;

  const _NoteRow({
    super.key,
    required this.icon,
    required this.text,
    this.tone = _NoteTone.info,
  });

  @override
  Widget build(BuildContext context) {
    final warning = tone == _NoteTone.warning;
    final foreground =
        warning ? context.tint.warningFg : context.scheme.onSurfaceVariant;
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
      decoration: BoxDecoration(
        color: warning ? context.tint.warningBg : context.tint.sunken,
        borderRadius: BorderRadius.circular(14),
        border: Border.all(
          color: warning
              ? context.tint.warningFg.withValues(alpha: 0.22)
              : Colors.transparent,
        ),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(icon, size: 17, color: foreground),
          const SizedBox(width: 9),
          Expanded(
            child: Text(
              text,
              style: context.text.bodySmall!.copyWith(
                fontSize: 12,
                color: foreground,
                fontWeight: warning ? FontWeight.w600 : FontWeight.w500,
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _CategoryChip extends StatelessWidget {
  final String label;
  final String? caption;
  final bool selected;
  final VoidCallback onTap;

  const _CategoryChip({
    super.key,
    required this.label,
    required this.selected,
    required this.onTap,
    this.caption,
  });

  @override
  Widget build(BuildContext context) {
    final scheme = context.scheme;
    return Semantics(
      button: true,
      selected: selected,
      label: caption == null ? label : '$label, $caption confident',
      child: Material(
        color: selected ? scheme.primary : context.tint.sunken,
        borderRadius: BorderRadius.circular(12),
        child: InkWell(
          onTap: onTap,
          borderRadius: BorderRadius.circular(12),
          child: Container(
            constraints: const BoxConstraints(minHeight: 44),
            padding:
                const EdgeInsets.symmetric(horizontal: 13, vertical: 10),
            child: Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                if (selected) ...[
                  Icon(Icons.check,
                      size: 15,
                      color: scheme.onPrimary),
                  const SizedBox(width: 6),
                ],
                Flexible(
                  child: Text(
                    label,
                    style: context.text.bodySmall!.copyWith(
                      fontSize: 12,
                      fontWeight:
                          selected ? FontWeight.w700 : FontWeight.w600,
                      color: selected ? scheme.onPrimary : scheme.onSurface,
                    ),
                  ),
                ),
                if (caption != null) ...[
                  const SizedBox(width: 6),
                  Text(
                    caption!,
                    style: context.text.bodySmall!.copyWith(
                      fontSize: 10.5,
                      color: selected
                          ? scheme.onPrimary.withValues(alpha: 0.8)
                          : scheme.onSurfaceVariant,
                    ),
                  ),
                ],
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class _PhotoSection extends StatelessWidget {
  final Uint8List bytes;
  final double? confidence;
  final VoidCallback onTap;

  const _PhotoSection({
    required this.bytes,
    required this.confidence,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    final c = confidence;
    final low = c != null && c < 0.6;
    final badgeText = c == null
        ? 'Check the numbers — the read was not scored'
        : low
            ? 'Low confidence — check the numbers'
            : 'Read with ${(c * 100).round()}% confidence';
    final fg = low ? context.tint.warningFg : context.scheme.onSurfaceVariant;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Semantics(
          button: true,
          label: 'Receipt photo — tap to see it full size',
          child: GestureDetector(
            key: ReceiptReviewKeys.photo,
            onTap: onTap,
            child: ClipRRect(
              borderRadius: BorderRadius.circular(16),
              child: Container(
                height: 120,
                color: context.tint.sunken,
                alignment: Alignment.center,
                child: Image.memory(
                  bytes,
                  height: 120,
                  width: double.infinity,
                  fit: BoxFit.cover,
                  semanticLabel: 'Receipt photo',
                  errorBuilder: (_, _, _) => Column(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Icon(Icons.broken_image_outlined,
                          size: 26, color: context.scheme.onSurfaceVariant),
                      const SizedBox(height: 6),
                      Text(
                        'The photo could not be shown',
                        style: context.text.bodySmall!.copyWith(fontSize: 11),
                      ),
                    ],
                  ),
                ),
              ),
            ),
          ),
        ),
        const SizedBox(height: 7),
        Container(
          key: ReceiptReviewKeys.confidence,
          padding: const EdgeInsets.symmetric(horizontal: 11, vertical: 8),
          decoration: BoxDecoration(
            color: low ? context.tint.warningBg : context.tint.sunken,
            borderRadius: BorderRadius.circular(11),
          ),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Icon(
                low ? Icons.error_outline : Icons.auto_awesome_outlined,
                size: 15,
                color: fg,
              ),
              const SizedBox(width: 8),
              Expanded(
                child: Text(
                  badgeText,
                  style: context.text.bodySmall!.copyWith(
                    fontSize: 11.5,
                    color: fg,
                    fontWeight: low ? FontWeight.w700 : FontWeight.w500,
                  ),
                ),
              ),
            ],
          ),
        ),
      ],
    );
  }
}

/// A searchable list of the worksheet's own categories, for "Something else".
class _CategorySearchDialog extends StatefulWidget {
  final List<String> categories;
  final String? selected;

  const _CategorySearchDialog({required this.categories, this.selected});

  @override
  State<_CategorySearchDialog> createState() => _CategorySearchDialogState();
}

class _CategorySearchDialogState extends State<_CategorySearchDialog> {
  final TextEditingController _filter = TextEditingController();

  @override
  void dispose() {
    _filter.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final needle = _filter.text.trim().toLowerCase();
    final matches = [
      for (final name in widget.categories)
        if (needle.isEmpty || name.toLowerCase().contains(needle)) name,
    ];

    return AlertDialog(
      title: const Text('Choose a category'),
      contentPadding: const EdgeInsets.fromLTRB(20, 12, 20, 0),
      content: SizedBox(
        width: 420,
        height: 380,
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            TextField(
              key: const Key('receipt-category-search'),
              controller: _filter,
              autofocus: true,
              onChanged: (_) => setState(() {}),
              textCapitalization: TextCapitalization.words,
              decoration: const InputDecoration(
                hintText: 'Search your categories',
                prefixIcon: Icon(Icons.search, size: 20),
                isDense: true,
              ),
            ),
            const SizedBox(height: 10),
            Expanded(
              child: matches.isEmpty
                  ? EmptyState(
                      icon: Icons.search_off,
                      title: 'No category matches',
                      message: widget.categories.isEmpty
                          ? 'This worksheet has no expense categories yet.'
                          : 'Try a shorter word.',
                    )
                  : ListView.builder(
                      itemCount: matches.length,
                      itemBuilder: (context, index) {
                        final name = matches[index];
                        final preset = presetByName(name);
                        final selected = name == widget.selected;
                        return ListTile(
                          contentPadding:
                              const EdgeInsets.symmetric(horizontal: 2),
                          title: Text(name),
                          subtitle: preset != null && preset.note.isNotEmpty
                              ? Text(
                                  preset.note,
                                  maxLines: 2,
                                  overflow: TextOverflow.ellipsis,
                                )
                              : null,
                          trailing: selected
                              ? Icon(Icons.check,
                                  size: 20, color: context.scheme.primary)
                              : null,
                          onTap: () => Navigator.of(context).pop(name),
                        );
                      },
                    ),
            ),
          ],
        ),
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.of(context).pop(),
          child: const Text('Cancel'),
        ),
      ],
    );
  }
}

class _GstEditDialog extends StatefulWidget {
  final String initialText;
  final String hintText;
  final String helperText;

  const _GstEditDialog({
    required this.initialText,
    required this.hintText,
    required this.helperText,
  });

  @override
  State<_GstEditDialog> createState() => _GstEditDialogState();
}

class _GstEditDialogState extends State<_GstEditDialog> {
  late final TextEditingController _controller;

  @override
  void initState() {
    super.initState();
    _controller = TextEditingController(text: widget.initialText);
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: const Text('GST in this amount'),
      content: TextField(
        controller: _controller,
        autofocus: true,
        keyboardType: const TextInputType.numberWithOptions(decimal: true),
        inputFormatters: [
          FilteringTextInputFormatter.allow(RegExp(r'[0-9.,]')),
        ],
        decoration: InputDecoration(
          prefixText: r'$ ',
          hintText: widget.hintText,
          helperText: widget.helperText,
        ),
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.of(context).pop(),
          child: const Text('Cancel'),
        ),
        TextButton(
          onPressed: () =>
              Navigator.of(context).pop(parseAuAmount(_controller.text) ?? 0),
          child: const Text('Use this'),
        ),
      ],
    );
  }
}
