/// The result of the receipt workflow: what to prefill in the record editor,
/// and what the person agreed to after reviewing the scan.
library;

import 'dart:typed_data';

import 'models.dart';

/// Everything the review screen needs to show a scanned receipt.
class ReceiptReviewArgs {
  final ParsedReceipt receipt;
  final OcrResult? ocr;
  final Uint8List? imageBytes;
  final String imageMime;

  /// Best suggestion from the categoriser.
  final Classification suggestion;

  /// Other plausible categories, best first.
  final List<Classification> alternatives;

  /// Expense category names already in this worksheet, in the stored casing.
  final List<String> knownCategories;

  /// GST rate for the worksheet, e.g. 0.10.
  final double gstRate;

  /// Set when an existing expense looks like the same purchase.
  final Map<String, Object?>? duplicate;

  /// Cents-per-kilometre and similar hints, shown as a note.
  final List<String> hints;

  const ReceiptReviewArgs({
    required this.receipt,
    this.ocr,
    this.imageBytes,
    this.imageMime = 'image/jpeg',
    this.suggestion = Classification.unknown,
    this.alternatives = const [],
    required this.knownCategories,
    this.gstRate = 0.10,
    this.duplicate,
    this.hints = const [],
  });
}

/// What the person confirmed on the review screen.
class ReceiptDecision {
  final String category;
  final String expenseType;
  final DateTime date;

  /// Amount paid, GST inclusive.
  final double amount;
  final int businessUse;
  final String notes;

  /// GST the person corrected on the review screen, or null when the derived
  /// 1/11th (or no GST credit for the expense type) should be used.
  final double? gst;

  /// False when the person removed the photo before saving.
  final bool attachImage;

  /// True when they chose to save anyway despite the duplicate warning.
  final bool allowDuplicate;

  const ReceiptDecision({
    required this.category,
    required this.expenseType,
    required this.date,
    required this.amount,
    this.businessUse = 100,
    this.notes = '',
    this.gst,
    this.attachImage = true,
    this.allowDuplicate = false,
  });
}
