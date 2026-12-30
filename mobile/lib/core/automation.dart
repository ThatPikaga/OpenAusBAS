/// Australian compliance helpers that turn bookkeeping into something the app
/// can tell you: when the BAS is due, which purchases need a tax invoice, what
/// looks like a recurring bill you may have missed, and where the GST numbers
/// look wrong.
///
/// Pure Dart, no Flutter — so it is unit tested and works on every platform.
library;

import 'bas.dart' show quarterOf, parseLooseDate;
import 'money.dart';

/// One BAS lodgment and payment obligation.
class BasDeadline {
  /// 1..4 for a quarter, 0 for the annual BAS.
  final int quarter;
  final DateTime due;
  final int taxYear;

  const BasDeadline({
    required this.quarter,
    required this.due,
    required this.taxYear,
  });

  String get label => quarter == 0 ? 'Annual BAS' : 'Q$quarter BAS';

  /// "Jul–Sep" style period the return covers.
  String get period {
    if (quarter == 0) return 'the full year';
    return switch (quarter) {
      1 => 'Jul–Sep',
      2 => 'Oct–Dec',
      3 => 'Jan–Mar',
      _ => 'Apr–Jun',
    };
  }

  bool isOverdueAt(DateTime now) =>
      DateTime(now.year, now.month, now.day).isAfter(due);

  int daysLeftFrom(DateTime now) {
    final today = DateTime(now.year, now.month, now.day);
    return due.difference(today).inDays;
  }

  /// Friendly line for a card: "Due in 12 days" / "Overdue by 4 days".
  String statusAt(DateTime now) {
    final days = daysLeftFrom(now);
    if (days == 0) return 'Due today';
    if (days > 0) return 'Due in $days day${days == 1 ? '' : 's'}';
    final late = -days;
    return 'Overdue by $late day${late == 1 ? '' : 's'}';
  }
}

/// BAS due dates for a financial year.
///
/// The ATO's standard dates: quarterly activity statements are due 28 October,
/// 28 February, 28 April and 28 July. A quarter that has not ended yet is not
/// due, so this returns all four and callers filter with [BasDeadline.isOverdueAt]
/// and [nextBasDeadline].
List<BasDeadline> basDeadlines(int taxYear) {
  final start = taxYear - 1;
  return [
    BasDeadline(quarter: 1, due: DateTime(start, 10, 28), taxYear: taxYear),
    BasDeadline(quarter: 2, due: DateTime(taxYear, 2, 28), taxYear: taxYear),
    BasDeadline(quarter: 3, due: DateTime(taxYear, 4, 28), taxYear: taxYear),
    BasDeadline(quarter: 4, due: DateTime(taxYear, 7, 28), taxYear: taxYear),
  ];
}

/// The next deadline that is not yet past, or the last one when they all are.
BasDeadline? nextBasDeadline(int taxYear, {DateTime? now}) {
  final today = now ?? DateTime.now();
  for (final deadline in basDeadlines(taxYear)) {
    if (!deadline.isOverdueAt(today)) return deadline;
  }
  final all = basDeadlines(taxYear);
  return all.isEmpty ? null : all.last;
}

/// Super guarantee is paid 28 days after the end of each quarter.
List<BasDeadline> superDeadlines(int taxYear) {
  final start = taxYear - 1;
  return [
    BasDeadline(quarter: 1, due: DateTime(start, 10, 28), taxYear: taxYear),
    BasDeadline(quarter: 2, due: DateTime(taxYear, 1, 28), taxYear: taxYear),
    BasDeadline(quarter: 3, due: DateTime(taxYear, 4, 28), taxYear: taxYear),
    BasDeadline(quarter: 4, due: DateTime(taxYear, 7, 28), taxYear: taxYear),
  ];
}

/// A tax invoice is required to claim a GST credit when the purchase is
/// $82.50 or more (GST inclusive) — $82.50 is $75 plus 10% GST.
const double taxInvoiceThreshold = 82.50;

bool needsTaxInvoice(double amountIncludingGst) =>
    amountIncludingGst >= taxInvoiceThreshold - 0.001;

/// The instant asset write-off threshold for a financial year, for the note we
/// show on capital purchases. Thresholds change with legislation, so this is a
/// guide only — the app never decides the deduction for the person.
double instantAssetWriteOffThreshold(int taxYear) {
  // FY2024-25 and FY2025-26: $20,000 for businesses under the aggregated
  // turnover cap. Earlier years: $1,000 (2021-22 to 2022-23) and $150,000
  // (2020-21 and before).
  if (taxYear >= 2025) return 20000;
  if (taxYear >= 2024) return 20000;
  if (taxYear >= 2022) return 1000;
  return 150000;
}

/// A bill that shows up again and again, and when it is next expected.
class RecurringExpense {
  final String category;
  final String merchant;
  final double typicalAmount;
  final int occurrences;

  /// 'monthly', 'fortnightly', 'weekly' or 'irregular'.
  final String cadence;
  final DateTime lastDate;
  final DateTime? expectedNext;

  const RecurringExpense({
    required this.category,
    required this.merchant,
    required this.typicalAmount,
    required this.occurrences,
    required this.cadence,
    required this.lastDate,
    this.expectedNext,
  });

  String get label => merchant.isEmpty
      ? category
      : '$merchant · $category';
}

/// Finds repeating expenses (subscriptions, rent, insurance) from the ledger.
///
/// Groups by category plus the cleaned notes, needs at least three
/// occurrences, and infers the cadence from the median gap between dates.
List<RecurringExpense> findRecurringExpenses(
  List<Map<String, Object?>> expenses, {
  DateTime? asOf,
}) {
  final groups = <String, List<({DateTime date, double amount, String notes})>>{};
  for (final row in expenses) {
    final date = parseLooseDate(row['entry_date']);
    if (date == null) continue;
    final category = (row['expense_category'] ?? '').toString().trim();
    if (category.isEmpty) continue;
    final amount = asDouble(row['amount']).abs();
    if (amount <= 0) continue;
    final notes = (row['notes'] ?? '').toString().trim();
    groups.putIfAbsent('$category|${notes.toLowerCase()}', () => [])
        .add((date: date, amount: amount, notes: notes));
  }

  final out = <RecurringExpense>[];
  for (final entry in groups.entries) {
    final rows = entry.value..sort((a, b) => a.date.compareTo(b.date));
    if (rows.length < 3) continue;
    // Without a note we cannot tell two different bills in the same category
    // apart, so require one more sighting before suggesting it.
    final hasNote = rows.any((r) => r.notes.isNotEmpty);
    if (!hasNote && rows.length < 4) continue;
    final gaps = <int>[];
    for (var i = 1; i < rows.length; i++) {
      gaps.add(rows[i].date.difference(rows[i - 1].date).inDays);
    }
    final median = _median(gaps);
    final cadence = _cadenceFor(median);
    if (cadence == 'irregular') continue;
    final amounts = rows.map((r) => r.amount).toList()..sort();
    final typical = amounts[amounts.length ~/ 2];
    final last = rows.last.date;
    final period = switch (cadence) {
      'weekly' => 7,
      'fortnightly' => 14,
      'monthly' => 30,
      _ => 0,
    };
    final expected = period == 0
        ? null
        : DateTime(last.year, last.month, last.day + period);
    out.add(RecurringExpense(
      category: entry.key.split('|').first,
      merchant: rows.first.notes,
      typicalAmount: typical,
      occurrences: rows.length,
      cadence: cadence,
      lastDate: last,
      expectedNext: expected,
    ));
  }
  out.sort((a, b) {
    final left = a.expectedNext;
    final right = b.expectedNext;
    if (left == null && right == null) return 0;
    if (left == null) return 1;
    if (right == null) return -1;
    return left.compareTo(right);
  });
  return out;
}

int _median(List<int> values) {
  if (values.isEmpty) return 0;
  final sorted = [...values]..sort();
  return sorted[sorted.length ~/ 2];
}

String _cadenceFor(int medianGap) {
  if (medianGap >= 5 && medianGap <= 9) return 'weekly';
  if (medianGap >= 12 && medianGap <= 17) return 'fortnightly';
  if (medianGap >= 25 && medianGap <= 35) return 'monthly';
  return 'irregular';
}

/// A problem worth showing before the BAS is lodged.
class GstAnomaly {
  final int rowId;
  final String category;
  final double amount;
  final String message;

  /// 'error' for a figure that will be wrong, 'warning' for something to check.
  final String severity;

  const GstAnomaly({
    required this.rowId,
    required this.category,
    required this.amount,
    required this.message,
    this.severity = 'warning',
  });
}

/// Checks the expense rows for GST mistakes the ATO would query.
List<GstAnomaly> gstAnomalies(
  List<Map<String, Object?>> expenses, {
  double gstRate = 0.10,
}) {
  final out = <GstAnomaly>[];
  for (final row in expenses) {
    final id = asInt(row['id']);
    final category = (row['expense_category'] ?? '').toString();
    final amount = asDouble(row['amount']);
    final gst = asDouble(row['gst']);
    final type = (row['expense_type'] ?? '').toString();
    final free = type.toLowerCase().contains('gst-free') ||
        type.toLowerCase().contains('gst free') ||
        type.toLowerCase().contains('input-taxed') ||
        type.toLowerCase().contains('input taxed');
    if (free && gst > 0.005) {
      out.add(GstAnomaly(
        rowId: id,
        category: category,
        amount: amount,
        severity: 'error',
        message: 'Files as "$type" but claims \$${gst.toStringAsFixed(2)} '
            'GST. GST-free and input-taxed purchases have no 1B credit.',
      ));
      continue;
    }
    if (!free && amount >= taxInvoiceThreshold && gst <= 0.005) {
      out.add(GstAnomaly(
        rowId: id,
        category: category,
        amount: amount,
        message: 'Over \$${taxInvoiceThreshold.toStringAsFixed(2)} with no GST '
            'claimed — you usually need a tax invoice to claim it.',
      ));
      continue;
    }
    final expected = amount * gstRate / (1 + gstRate);
    if (!free && expected >= 0.05 && (expected - gst).abs() > 0.02) {
      out.add(GstAnomaly(
        rowId: id,
        category: category,
        amount: amount,
        severity: 'error',
        message: 'GST \$${gst.toStringAsFixed(2)} does not match the expected '
            '\$${expected.toStringAsFixed(2)} on \$${amount.toStringAsFixed(2)}.',
      ));
    }
  }
  return out;
}

/// Short, useful notes shown under a scanned receipt before it is saved.
List<String> receiptHints({
  required String? merchant,
  required double? amount,
  required String category,
  required String expenseType,
  required bool hasImage,
  int taxYear = 0,
}) {
  final hints = <String>[];
  final value = amount ?? 0;
  if (amount != null && needsTaxInvoice(value) && !hasImage) {
    hints.add('Keep the tax invoice: over \$${taxInvoiceThreshold.toStringAsFixed(2)} '
        'you need one to claim the GST.');
  }
  final lowerType = expenseType.toLowerCase();
  if (lowerType.contains('capital')) {
    final threshold = instantAssetWriteOffThreshold(taxYear);
    if (value <= threshold && value > 0) {
      hints.add('Under the \$${_thousands(threshold)} instant asset write-off '
          'for this year — may be deductible in full, ask your accountant.');
    } else if (value > threshold) {
      hints.add('Over the \$${_thousands(threshold)} instant asset write-off — '
          'likely claimed over several years instead.');
    }
  }
  if (lowerType.contains('input-taxed') || lowerType.contains('gst-free')) {
    hints.add('No GST credit on this one, so it is not counted in 1B.');
  }
  final lowerCategory = category.toLowerCase();
  if (lowerCategory.contains('fuel') && !lowerCategory.contains('credit')) {
    hints.add('Keep a logbook or use the cents-per-km method for motor '
        'vehicle claims.');
  }
  if (lowerCategory.contains('home office')) {
    hints.add('Home office: the fixed rate is 67c per hour with records, or '
        'use actual costs with a floor plan.');
  }
  if ((merchant ?? '').isEmpty) {
    hints.add('No business name read from the photo — check who it was.');
  }
  return hints;
}

String _thousands(double value) => value == value.roundToDouble()
    ? value.toStringAsFixed(0)
    : value.toStringAsFixed(2);

/// How full a quarter is, so the app can nudge about missing records.
class QuarterCoverage {
  final int quarter;
  final int transactions;
  final int daysWithRecords;
  final int daysInQuarter;

  const QuarterCoverage({
    required this.quarter,
    required this.transactions,
    required this.daysWithRecords,
    required this.daysInQuarter,
  });

  bool get looksEmpty => transactions == 0;
}

List<QuarterCoverage> quarterCoverage({
  required List<Map<String, Object?>> income,
  required List<Map<String, Object?>> expenses,
  required int taxYear,
}) {
  final out = <QuarterCoverage>[];
  for (final q in [1, 2, 3, 4]) {
    var count = 0;
    final days = <String>{};
    for (final row in [...income, ...expenses]) {
      if (quarterOf(row['entry_date'], taxYear) != q) continue;
      count++;
      final date = parseLooseDate(row['entry_date']);
      if (date != null) days.add('${date.year}-${date.month}-${date.day}');
    }
    out.add(QuarterCoverage(
      quarter: q,
      transactions: count,
      daysWithRecords: days.length,
      daysInQuarter: 92,
    ));
  }
  return out;
}
