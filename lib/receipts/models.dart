/// Shared models for the receipt pipeline: capture -> OCR -> parse ->
/// classify -> prefill the record editor.
///
/// These are deliberately free of Flutter and `dart:io` imports so they can be
/// unit tested, run on the web, and reused by every platform adapter.
library;

import 'dart:typed_data';

/// Canonical `category_type` values stored in a `.qbs` worksheet.
abstract final class CategoryTypes {
  static const income = 'INCOME';
  static const expense = 'EXPENSE';
  static const employee = 'EMPLOYEE';
}

/// Canonical `expense_type` / `income_type` strings.
///
/// `.qbs` stores these as free text and the BAS calculator matches on
/// substrings, so the wording here matters. Keep `non-capital` before
/// `capital` checks upstream (see `core/bas.dart`).
abstract final class ExpenseTypes {
  static const nonCapital = 'Non-Capital Expense';
  static const capital = 'Capital Expense';
  static const gstFree = 'GST-Free Expense';
  static const inputTaxed = 'Input-Taxed Expense';

  static const all = [nonCapital, capital, gstFree, inputTaxed];

  /// True when the purchase carries no claimable GST (GST-free or
  /// input-taxed supplies both produce no 1B credit).
  static bool noGstCredit(String? type) {
    final t = (type ?? '').toLowerCase();
    return t.contains('gst-free') ||
        t.contains('gst free') ||
        t.contains('input-taxed') ||
        t.contains('input taxed');
  }
}

abstract final class IncomeTypes {
  static const withGst = 'Income with GST';
  static const gstFree = 'GST-Free Income';
  static const export = 'Export Income';

  static const all = [withGst, gstFree, export];

  static bool noGst(String? type) {
    final t = (type ?? '').toLowerCase();
    return t.contains('gst-free') ||
        t.contains('gst free') ||
        t.contains('export');
  }
}

/// One line of a printed receipt ("FLAT WHITE 4.50").
class ReceiptLine {
  final String description;
  final double? amount;
  final double? gst;

  const ReceiptLine({required this.description, this.amount, this.gst});

  @override
  String toString() =>
      'ReceiptLine($description, amount: $amount, gst: $gst)';
}

/// The outcome of reading text out of a photo.
class OcrResult {
  /// Text as recognised, in reading order, with line breaks preserved.
  final String text;

  /// 0..1 where the engine reports it; null when it does not.
  final double? confidence;

  /// Human readable notes, e.g. "Blurry image, only a few words found".
  final List<String> warnings;

  const OcrResult({
    required this.text,
    this.confidence,
    this.warnings = const [],
  });

  static const empty = OcrResult(text: '');

  bool get isEmpty => text.trim().isEmpty;
}

/// A receipt after the OCR text has been interpreted.
///
/// Every field is best-effort: the UI shows what was found and lets the person
/// correct anything before saving.
class ParsedReceipt {
  final String rawText;
  final String? merchant;

  /// 11-digit Australian Business Number, only set when the ABN checksum
  /// validates.
  final String? abn;
  final DateTime? date;

  /// Amount before GST, when the receipt prints it.
  final double? subtotal;

  /// Amount actually paid (GST inclusive).
  final double? total;

  /// GST component, only when the receipt prints it explicitly.
  final double? gst;

  /// 'card' | 'cash' | null.
  final String? paymentMethod;

  final List<ReceiptLine> lines;

  /// 0..1 — how much of the important trio (merchant/date/total) we found.
  final double confidence;

  final List<String> warnings;

  const ParsedReceipt({
    this.rawText = '',
    this.merchant,
    this.abn,
    this.date,
    this.subtotal,
    this.total,
    this.gst,
    this.paymentMethod,
    this.lines = const [],
    this.confidence = 0,
    this.warnings = const [],
  });

  static const empty = ParsedReceipt();

  bool get hasTotal => total != null && total! > 0;
  bool get hasDate => date != null;

  /// GST to record. Uses the printed GST, else derives it from the total at
  /// 10%, else zero when the receipt claims to be GST-free.
  double gstAt(double rate, {bool gstFree = false}) {
    if (gstFree) return 0;
    if (gst != null) return gst!;
    final base = total ?? subtotal ?? 0;
    if (base <= 0) return 0;
    return _roundCents(base * rate / (1 + rate));
  }

  ParsedReceipt copyWith({
    String? merchant,
    String? abn,
    DateTime? date,
    double? subtotal,
    double? total,
    double? gst,
    String? paymentMethod,
    List<ReceiptLine>? lines,
    double? confidence,
    List<String>? warnings,
  }) {
    return ParsedReceipt(
      rawText: rawText,
      merchant: merchant ?? this.merchant,
      abn: abn ?? this.abn,
      date: date ?? this.date,
      subtotal: subtotal ?? this.subtotal,
      total: total ?? this.total,
      gst: gst ?? this.gst,
      paymentMethod: paymentMethod ?? this.paymentMethod,
      lines: lines ?? this.lines,
      confidence: confidence ?? this.confidence,
      warnings: warnings ?? this.warnings,
    );
  }

  @override
  String toString() => 'ParsedReceipt(merchant: $merchant, abn: $abn, '
      'date: $date, total: $total, gst: $gst, confidence: $confidence)';
}

double _roundCents(double value) => (value * 100).roundToDouble() / 100;

/// A category suggestion produced by the classifier.
class Classification {
  /// Must match the name of a category in the worksheet, or one of the AU
  /// presets that get seeded on first run.
  final String category;
  final String categoryType;
  final String expenseType;
  final String incomeType;
  final bool includesGst;

  /// 0..1.
  final double confidence;

  /// Why we think so, e.g. 'Known merchant: Bunnings Warehouse'.
  final String reason;

  /// Other plausible categories, best first.
  final List<String> alternatives;

  const Classification({
    required this.category,
    this.categoryType = CategoryTypes.expense,
    this.expenseType = ExpenseTypes.nonCapital,
    this.incomeType = IncomeTypes.withGst,
    this.includesGst = true,
    this.confidence = 0,
    this.reason = '',
    this.alternatives = const [],
  });

  static const unknown = Classification(
    category: 'Uncategorised',
    confidence: 0,
    reason: 'No match — pick a category',
  );
}

/// One category in the built-in Australian chart of accounts.
class PresetCategory {
  final String name;
  final String type;
  final bool includesGst;

  /// Stored in the optional `capital` column (older files do not have it, so
  /// the BAS calculator also infers capital from [expenseType]).
  final bool capital;

  /// Cost of goods sold — shown in the profit report as a separate block.
  final bool cogs;

  /// 'Non-Capital Expense' / 'Capital Expense' / 'GST-Free Expense' /
  /// 'Input-Taxed Expense' for expenses.
  final String expenseType;
  final String incomeType;

  /// Default business-use percentage (100 for most, lower for mixed-use).
  final int businessUse;

  /// Short ATO-flavoured hint shown under the category in the picker.
  final String note;

  const PresetCategory({
    required this.name,
    this.type = CategoryTypes.expense,
    this.includesGst = true,
    this.capital = false,
    this.cogs = false,
    this.expenseType = ExpenseTypes.nonCapital,
    this.incomeType = IncomeTypes.withGst,
    this.businessUse = 100,
    this.note = '',
  });

  bool get isIncome => type == CategoryTypes.income;
  bool get isExpense => type == CategoryTypes.expense;
  bool get isEmployee => type == CategoryTypes.employee;
}

/// A photo/screenshot being processed, kept so the record can attach it later.
class ReceiptImage {
  final Uint8List bytes;
  final String mimeType;
  final String? fileName;

  const ReceiptImage({
    required this.bytes,
    this.mimeType = 'image/jpeg',
    this.fileName,
  });

  int get lengthInBytes => bytes.length;
}
