/// Turns raw OCR text from an Australian receipt (tax invoice) into a
/// [ParsedReceipt].
///
/// This module is deliberately pure Dart: no Flutter, no `dart:io`, no
/// packages. OCR output is messy, so every regex is defensive and every
/// accessor is bounds-checked — [parseReceipt] must never throw on arbitrary
/// text, it just returns fewer fields and more warnings.
library;

import 'dart:math' as math;

import 'models.dart';

// ---------------------------------------------------------------------------
// Public API
// ---------------------------------------------------------------------------

/// Turns raw OCR text from an Australian receipt / tax invoice into fields.
///
/// [now] is used to sanity-check dates: a receipt that prints a future date
/// (typically an expiry date) is dropped rather than reported. It defaults to
/// [DateTime.now].
ParsedReceipt parseReceipt(String rawText, {DateTime? now}) {
  final moment = now ?? DateTime.now();
  final text = rawText.replaceAll('\r\n', '\n').replaceAll('\r', '\n');
  final rawLines = text.split('\n');
  final lines = <_Line>[for (final raw in rawLines) _Line(raw)];

  final warnings = <String>[];
  var totalIssue = false;

  final totalResult = _findTotal(lines);
  final total = totalResult.value;
  if (total == null) {
    warnings.add('No total found — check the photo');
    totalIssue = true;
  } else if (totalResult.usedSubtotal) {
    warnings.add('Only the subtotal was clear — check the total');
    totalIssue = true;
  }

  if (total != null && total < 0) {
    warnings.add('This looks like a refund — the total is negative');
  }
  if (total != null && total.abs() >= 5000) {
    warnings.add('Total looks unusual: ${_formatMoney(total)}');
    totalIssue = true;
  }

  final subtotal = _findSubtotal(lines);
  final gstFree = _looksGstFree(text);
  var gst = _findGst(lines, total: total, gstFree: gstFree);

  if (gstFree) {
    warnings.add('Receipt appears to be GST-free');
    gst ??= 0.0;
  }

  if (total != null) {
    final absTotal = total.abs();
    if (gst != null && absTotal > 0 && !gstFree) {
      final expected = absTotal / 11;
      if ((gst.abs() - expected).abs() > 0.02) {
        warnings.add('GST printed does not match total/11');
      }
    }
    if (gst == null &&
        subtotal != null &&
        total > 0 &&
        subtotal > 0 &&
        total > subtotal) {
      final difference = _roundCents(total - subtotal);
      if (difference > 0) {
        gst = difference;
        if ((difference - absTotal / 11).abs() > 0.02) {
          warnings.add(
            'Subtotal and total do not agree on GST — check the photo',
          );
        }
      }
    }
    if (subtotal != null && total > 0 && subtotal > total) {
      warnings.add('Subtotal is larger than the total — check the photo');
    }
  }

  // Date: prefer a candidate that is not in the future. An expiry date later
  // in the text must not become the receipt date.
  final dateCandidates = _dateCandidates(text);
  DateTime? date;
  for (final candidate in dateCandidates) {
    if (!candidate.date.isAfter(moment.add(const Duration(days: 1)))) {
      date = candidate.date;
      break;
    }
  }
  if (date == null && dateCandidates.isNotEmpty) {
    warnings.add(
      'Receipt date looks like it is in the future — check the photo',
    );
  } else if (date == null) {
    warnings.add('No date found — check the photo');
  }

  final merchant = _findMerchant(lines);
  if (merchant == null) {
    warnings.add('No merchant name found — check the photo');
  }

  final abn = _findAbn(text);
  final paymentMethod = _findPaymentMethod(text);
  final items = _findItems(lines);

  var confidence = 0.0;
  if (merchant != null) confidence += 0.30;
  if (date != null) confidence += 0.30;
  if (total != null) confidence += 0.40;
  if (totalIssue) confidence -= 0.10;
  confidence = (math.max(0.0, math.min(1.0, confidence)) * 100).round() / 100;

  return ParsedReceipt(
    rawText: rawText,
    merchant: merchant,
    abn: abn,
    date: date,
    subtotal: subtotal,
    total: total,
    gst: gst,
    paymentMethod: paymentMethod,
    lines: items,
    confidence: confidence,
    warnings: warnings,
  );
}

/// Validates the AU ABN checksum. Returns the eleven digits, or null.
///
/// `51 824 753 556` is valid; anything with a bad modulus, the wrong number of
/// digits, or a leading zero is rejected.
String? validateAbn(String? digits) {
  final value = (digits ?? '').replaceAll(RegExp(r'\D'), '');
  if (value.length != 11 || value.startsWith('0')) return null;
  final numbers = <int>[];
  for (var i = 0; i < 11; i++) {
    final digit = int.tryParse(value[i]);
    if (digit == null) return null;
    numbers.add(digit);
  }
  numbers[0] -= 1;
  var sum = 0;
  for (var i = 0; i < 11; i++) {
    sum += numbers[i] * _abnWeights[i];
  }
  return sum % 89 == 0 ? value : null;
}

/// Date parser tuned for Australian receipt formats. Returns null when the
/// text has no understandable date.
///
/// Unlike [parseReceipt] this is time-independent: it does not know "now", so
/// it does not drop future dates. Calendar validity is still enforced.
DateTime? parseReceiptDate(String text) {
  final candidates = _dateCandidates(text);
  return candidates.isEmpty ? null : candidates.first.date;
}

// ---------------------------------------------------------------------------
// Small value types
// ---------------------------------------------------------------------------

const List<int> _abnWeights = [10, 1, 3, 5, 7, 9, 11, 13, 15, 17, 19];

class _Line {
  final String raw;

  const _Line(this.raw);
}

class _Span {
  final int start;
  final int end;

  const _Span(this.start, this.end);
}

class _Amount {
  final double value;
  final int start;
  final int end;
  final bool hasCurrency;
  final bool hasDecimal;

  const _Amount({
    required this.value,
    required this.start,
    required this.end,
    required this.hasCurrency,
    required this.hasDecimal,
  });
}

class _Anchor {
  final int priority;

  /// True when this is a "last resort" subtotal/ex-GST anchor.
  final bool fallback;

  const _Anchor(this.priority, {this.fallback = false});
}

class _Candidate {
  final int score;
  final double value;
  final int index;

  const _Candidate(this.score, this.value, this.index);
}

class _TotalResult {
  final double? value;
  final bool usedSubtotal;

  const _TotalResult(this.value, {this.usedSubtotal = false});
}

class _GstCandidate {
  final double value;
  final String label;
  final bool rate;

  const _GstCandidate(this.value, this.label, this.rate);
}

class _DateCandidate {
  final DateTime date;
  final int score;
  final int lineIndex;
  final int start;

  const _DateCandidate(this.date, this.score, this.lineIndex, this.start);
}

// ---------------------------------------------------------------------------
// Text helpers
// ---------------------------------------------------------------------------

final RegExp _newlineRe = RegExp(r'\r\n|\r|\n');
final RegExp _timeRe = RegExp(
  r'\b\d{1,2}:\d{2}(?::\d{2})?\s*(?:AM|PM)?\b',
  caseSensitive: false,
);
final RegExp _wordTenderRe = RegExp(
  r'\b(?:EFTPOS|CASH|CHANGE|ROUNDING|SAVINGS|DISCOUNT|YOU\s+SAVED|'
  r'VISA|MASTERCARD|AMEX|AMERICAN\s+EXPRESS|DEBIT|CREDIT|CARD|'
  r'CONTACTLESS|PAYPAL|AFTERPAY|KLARNA|TENDER|TENDERED|'
  r'GIFT\s+CARD|STORE\s+CREDIT|LAYBY|LAYBUY)\b',
);
final RegExp _incGstRe = RegExp(
  r'\b(?:INC|INCL|INCLUDING|INCORPORATING)\s+GST\b|\bGST\s+INC(?:LUDED)?\b',
);
final RegExp _totalWordRe = RegExp(r'\bTOTAL\b');
final RegExp _gstWordRe = RegExp(r'\bGST\b');
final RegExp _subtotalRe = RegExp(r'\bSUB\s*TOTAL\b');

/// Uppercase and fold the letters OCR commonly confuses with digits so that
/// `T0TAL`, `TOTAl`, `G5T` and `1NC GST` all match. Only used for label
/// matching, never for amounts.
String _label(String line) {
  var upper = line.toUpperCase();
  upper = upper
      .replaceAll('0', 'O')
      .replaceAll('1', 'I')
      .replaceAll('5', 'S')
      .replaceAll('8', 'B')
      .replaceAll('|', 'I');
  upper = upper.replaceAll(RegExp(r'[^A-Z%$]+'), ' ');
  return upper.trim().replaceAll(RegExp(r'\s+'), ' ');
}

bool _isMeaningful(String line) {
  final trimmed = line.trim();
  if (trimmed.isEmpty) return false;
  final alnum = RegExp(r'[A-Za-z0-9]').allMatches(trimmed).length;
  return alnum >= 2;
}

bool _hasTotalAnchor(String label) => _totalWordRe.hasMatch(label);

bool _hasIncGst(String label) => _incGstRe.hasMatch(label);

bool _isGstLine(String label) {
  if (!_gstWordRe.hasMatch(label)) return false;
  // "TOTAL INCL GST" is a total, not a GST amount.
  if (_hasTotalAnchor(label) && _hasIncGst(label)) return false;
  return true;
}

bool _isTenderLine(String label) => _wordTenderRe.hasMatch(label);

String _foldOcrNumbers(String line) {
  var out = line;
  for (var pass = 0; pass < 3; pass++) {
    out = out
        .replaceAllMapped(RegExp(r'(?<=[\d$.,])([Oo])(?=[\d.,Oo])'), (_) => '0')
        .replaceAllMapped(RegExp(r'(?<=\d)([Oo])(?=$|[^\w])'), (_) => '0')
        .replaceAllMapped(RegExp(r'(?<=[\d$.,])([lI])(?=[\d.,lI])'), (_) => '1')
        .replaceAllMapped(RegExp(r'(?<=\d)([lI])(?=$|[^\w])'), (_) => '1')
        .replaceAllMapped(RegExp(r'(?<=[\d.,])S(?=[\d.,])'), (_) => '5');
  }
  return out;
}

// ---------------------------------------------------------------------------
// Amounts
// ---------------------------------------------------------------------------

final RegExp _amountRe = RegExp(
  r'(?<![\d.,])'
  r'(?:'
  r'\(\s*\$?\s*-?\d{1,3}(?:[,\s]\d{3})*(?:[.,]\d{1,2})?\s*\)'
  r'|'
  r'\$?\s*-?\d{1,3}(?:[,\s]\d{3})+[.,]\d{1,2}(?!\d)'
  r'|'
  r'\$?\s*-?\d+[.,]\d{1,2}(?!\d)-?'
  r'|'
  r'\$\s*-?\d+(?![\d.,])'
  r')',
);

final RegExp _numericDateRe = RegExp(
  r'\b\d{1,4}[/.-]\d{1,2}[/.-]\d{2,4}\b|\b\d{8}\b',
);
final RegExp _namedDateRe = RegExp(
  r'\b\d{1,2}\s*[-/.]?\s*'
  r'(?:JAN(?:UARY)?|FEB(?:RUARY)?|MAR(?:CH)?|APR(?:IL)?|MAY|'
  r'JUN(?:E)?|JUL(?:Y)?|AUG(?:UST)?|SEP(?:T(?:EMBER)?)?|'
  r'OCT(?:OBER)?|NOV(?:EMBER)?|DEC(?:EMBER)?)\.?\s*,?\s*\d{2,4}\b',
  caseSensitive: false,
);
final RegExp _longDigitRunRe = RegExp(r'\b\d[\d\s\-]{8,}\d\b');

List<_Span> _protectedSpans(String line) {
  final spans = <_Span>[];
  void collect(RegExp pattern) {
    for (final match in pattern.allMatches(line)) {
      spans.add(_Span(match.start, match.end));
    }
  }

  collect(_timeRe);
  collect(_numericDateRe);
  collect(_namedDateRe);
  collect(_longDigitRunRe);
  return spans;
}

bool _overlaps(int start, int end, List<_Span> spans) {
  for (final span in spans) {
    if (start < span.end && end > span.start) return true;
  }
  return false;
}

/// Finds money-looking tokens in [line]. Dates, times, ABNs, phone and card
/// numbers are excluded, as are percentages.
List<_Amount> _moneyTokens(String line) {
  final folded = _foldOcrNumbers(line);
  final spans = _protectedSpans(folded);
  final out = <_Amount>[];
  for (final match in _amountRe.allMatches(folded)) {
    var start = match.start;
    final end = match.end;
    // The alternatives allow a leading space so `$?` can sit before it;
    // walk past that space so the token starts on a digit/currency symbol.
    while (start < end && folded[start] == ' ') {
      start++;
    }
    if (start >= end) continue;
    final raw = folded.substring(start, end);
    if (raw.trim().isEmpty) continue;
    if (_overlaps(start, end, spans)) continue;
    if (start > 0 && RegExp(r'[A-Za-z]').hasMatch(folded[start - 1])) continue;
    if (end < folded.length && folded[end] == '/') continue;

    var after = end;
    while (after < folded.length && folded[after] == ' ') {
      after++;
    }
    if (after < folded.length && folded[after] == '%') continue;

    final digits = raw.replaceAll(RegExp(r'[^0-9]'), '');
    if (digits.isEmpty || digits.length > 8) continue;

    final hasCurrency = raw.contains(r'$');
    final hasDecimal = raw.contains('.') || raw.contains(',');
    final value = _parseAmount(raw);
    if (value == null) continue;

    // A bare four-digit year is not an amount.
    if (!hasCurrency && !hasDecimal && value >= 1900 && value <= 2099) {
      continue;
    }

    out.add(
      _Amount(
        value: value,
        start: start,
        end: end,
        hasCurrency: hasCurrency,
        hasDecimal: hasDecimal,
      ),
    );
  }
  return out;
}

double? _parseAmount(String raw) {
  var text = raw.trim();
  var negative = false;
  if (text.contains('(')) negative = true;
  if (text.startsWith('-')) negative = true;
  if (text.endsWith('-')) negative = true;

  text = text.replaceAll(RegExp(r'[^0-9.,]'), '');
  if (text.isEmpty) return null;

  final lastDot = text.lastIndexOf('.');
  final lastComma = text.lastIndexOf(',');
  if (lastDot >= 0 && lastComma >= 0) {
    if (lastComma > lastDot) {
      // 1.234,56 — dot groups thousands, comma is decimal.
      text = text.replaceAll('.', '').replaceAll(',', '.');
    } else {
      // 1,234.56 — comma groups thousands.
      text = text.replaceAll(',', '');
    }
  } else if (lastComma >= 0) {
    text = text.replaceAll(',', '.');
  }

  final value = double.tryParse(text);
  if (value == null || !value.isFinite) return null;
  final rounded = _roundCents(value);
  return negative ? -rounded : rounded;
}

double _roundCents(double value) => (value * 100).roundToDouble() / 100;

String _formatMoney(double value) {
  final negative = value < -0.004;
  final text = value.abs().toStringAsFixed(2);
  final parts = text.split('.');
  final whole = parts[0];
  final buffer = StringBuffer();
  for (var i = 0; i < whole.length; i++) {
    if (i > 0 && (whole.length - i) % 3 == 0) buffer.write(',');
    buffer.write(whole[i]);
  }
  return '${negative ? '-' : ''}\$${buffer.toString()}.${parts[1]}';
}

// ---------------------------------------------------------------------------
// Totals
// ---------------------------------------------------------------------------

_Anchor? _totalAnchorFor(String label) {
  if (label.isEmpty) return null;

  final hasTotal = _hasTotalAnchor(label);
  final isSubtotal = _subtotalRe.hasMatch(label) || label.contains('SUBTOTAL');
  final isExGst =
      label.contains('EX GST') ||
      label.contains('EXCL GST') ||
      label.contains('EXCLUDING GST') ||
      label.contains('PLUS GST');
  final hasGst = _gstWordRe.hasMatch(label);
  final incGst = _hasIncGst(label);

  if (isSubtotal || isExGst) {
    // Last resort only. SUBTOTAL / TOTAL EX GST is never the paid total when
    // anything better is printed.
    return const _Anchor(20, fallback: true);
  }

  if (hasTotal && label.contains('TOTAL AMOUNT DUE')) {
    return const _Anchor(100);
  }
  if (label.contains('TOTAL AMT DUE')) return const _Anchor(100);
  if (label.contains('AMOUNT DUE')) return const _Anchor(98);
  if (label.contains('AMT DUE')) return const _Anchor(98);

  if (hasTotal && incGst) return const _Anchor(96);

  if (hasTotal) {
    // "TOTAL GST", "TOTAL SAVINGS", "TOTAL CASH", "TOTAL DISCOUNT" etc. are
    // breakdown/tender lines, not the amount paid.
    if (hasGst) return null;
    if (_isTenderLine(label)) return null;
    if (label.contains('GRAND TOTAL')) return const _Anchor(83);
    return const _Anchor(90);
  }

  if (label.contains('BALANCE DUE')) return const _Anchor(85);
  if (label.contains('BALANCE')) return const _Anchor(84);
  if (label.contains('GRAND TOTAL')) return const _Anchor(83);
  if (label.contains('AMOUNT PAID')) return const _Anchor(80);
  if (label.contains('AMT PAID')) return const _Anchor(80);
  return null;
}

_TotalResult _findTotal(List<_Line> lines) {
  final candidates = <_Candidate>[];
  for (var i = 0; i < lines.length; i++) {
    final line = lines[i];
    if (!_isMeaningful(line.raw)) continue;
    final label = _label(line.raw);
    final anchor = _totalAnchorFor(label);
    if (anchor == null) continue;

    var tokens = _moneyTokens(line.raw);
    var distance = 0;
    if (tokens.isEmpty) {
      // Amount on one of the next two printed lines.
      for (var j = i + 1; j < lines.length && j <= i + 2; j++) {
        if (!_isMeaningful(lines[j].raw)) continue;
        final nextLabel = _label(lines[j].raw);
        if (_totalAnchorFor(nextLabel) != null ||
            _isGstLine(nextLabel) ||
            _isTenderLine(nextLabel)) {
          continue;
        }
        tokens = _moneyTokens(lines[j].raw);
        if (tokens.isNotEmpty) {
          distance = j - i;
          break;
        }
      }
    }
    if (tokens.isEmpty) continue;

    final amount = tokens.last;
    if (amount.value == 0) continue;
    // A percentage is never a total.
    if (!amount.hasCurrency && !amount.hasDecimal) continue;

    candidates.add(_Candidate(anchor.priority - distance * 2, amount.value, i));
  }

  if (candidates.isEmpty) return const _TotalResult(null);

  candidates.sort((a, b) {
    final score = b.score.compareTo(a.score);
    if (score != 0) return score;
    return a.index.compareTo(b.index);
  });

  final topScore = candidates.first.score;
  final tied = candidates.where((c) => c.score == topScore).toList();
  var best = tied.first;
  if (tied.length > 1) {
    // Duplicate totals (multi-page, LAYBUY) are fine. If the same anchor
    // score disagrees, prefer the value that repeats most often.
    final counts = <double, int>{};
    for (final candidate in tied) {
      counts.update(candidate.value, (n) => n + 1, ifAbsent: () => 1);
    }
    var bestCount = -1;
    for (final candidate in tied) {
      final count = counts[candidate.value] ?? 0;
      if (count > bestCount) {
        bestCount = count;
        best = candidate;
      }
    }
  }

  final fallback =
      _totalAnchorFor(_label(lines[best.index].raw))?.fallback ?? false;
  return _TotalResult(_roundCents(best.value), usedSubtotal: fallback);
}

// ---------------------------------------------------------------------------
// Subtotal
// ---------------------------------------------------------------------------

bool _isSubtotalAnchor(String label) {
  if (_subtotalRe.hasMatch(label) || label.contains('SUBTOTAL')) return true;
  if (label.contains('TOTAL EX GST') ||
      label.contains('TOTAL EXCL GST') ||
      label.contains('TOTAL EXCLUDING GST')) {
    return true;
  }
  if (label.contains('AMOUNT EX GST') || label.contains('AMOUNT EXCL GST')) {
    return true;
  }
  if (label.contains('NET TOTAL') || label.contains('NETT TOTAL')) return true;
  if (label.contains('EX GST') && _hasTotalAnchor(label)) return true;
  return false;
}

double? _findSubtotal(List<_Line> lines) {
  for (var i = 0; i < lines.length; i++) {
    final line = lines[i];
    if (!_isMeaningful(line.raw)) continue;
    final label = _label(line.raw);
    if (!_isSubtotalAnchor(label)) continue;

    var tokens = _moneyTokens(line.raw);
    if (tokens.isEmpty) {
      for (var j = i + 1; j < lines.length && j <= i + 2; j++) {
        if (!_isMeaningful(lines[j].raw)) continue;
        final nextLabel = _label(lines[j].raw);
        if (_totalAnchorFor(nextLabel) != null || _isGstLine(nextLabel)) {
          continue;
        }
        tokens = _moneyTokens(lines[j].raw);
        if (tokens.isNotEmpty) break;
      }
    }
    if (tokens.isEmpty) continue;
    final value = _roundCents(tokens.last.value);
    if (value != 0) return value;
  }
  return null;
}

// ---------------------------------------------------------------------------
// GST
// ---------------------------------------------------------------------------

bool _looksGstFree(String text) {
  final upper = text.toUpperCase();
  final patterns = <RegExp>[
    RegExp(r'\bGST[\s\-]*FREE\b'),
    RegExp(r'\bNO\s+GST\b'),
    RegExp(r'\bGST[\s\-]*EXEMPT(?:ION|ED)?\b'),
    RegExp(r'\bGST\s+NOT\s+APPLICABLE\b'),
    RegExp(r'\bGST\s+N/?A\b'),
    RegExp(r'\bNOT\s+GST\s+APPLICABLE\b'),
  ];
  for (final pattern in patterns) {
    if (pattern.hasMatch(upper)) return true;
  }
  return false;
}

double? _findGst(
  List<_Line> lines, {
  required double? total,
  required bool gstFree,
}) {
  final candidates = <_GstCandidate>[];
  for (var i = 0; i < lines.length; i++) {
    final line = lines[i];
    if (!_isMeaningful(line.raw)) continue;
    final label = _label(line.raw);
    if (!_isGstLine(label)) continue;
    if (_looksGstFree(line.raw)) continue;

    var tokens = _moneyTokens(line.raw);
    if (tokens.isEmpty) {
      for (var j = i + 1; j < lines.length && j <= i + 2; j++) {
        if (!_isMeaningful(lines[j].raw)) continue;
        final nextLabel = _label(lines[j].raw);
        if (_totalAnchorFor(nextLabel) != null) continue;
        tokens = _moneyTokens(lines[j].raw);
        if (tokens.isNotEmpty) break;
      }
    }
    if (tokens.isEmpty) continue;

    final amount = tokens.last;
    if (amount.value == 0 && !amount.hasDecimal && !amount.hasCurrency) {
      continue;
    }
    final rate = label.contains('%') || RegExp(r'\d\s*%').hasMatch(line.raw);
    candidates.add(_GstCandidate(_roundCents(amount.value), label, rate));
  }

  if (candidates.isEmpty) return gstFree ? 0.0 : null;

  // If the only "GST" amount is actually the total (a mangled line), ignore
  // it rather than reporting GST equal to the whole receipt.
  final filtered = <_GstCandidate>[
    for (final candidate in candidates)
      if (total == null || total == 0 || candidate.value != total) candidate,
  ];
  if (filtered.isEmpty) return gstFree ? 0.0 : null;

  for (final candidate in filtered) {
    if (candidate.label.contains('TOTAL GST')) return candidate.value;
  }

  final unique = <double, _GstCandidate>{};
  for (final candidate in filtered) {
    unique.putIfAbsent(candidate.value, () => candidate);
  }
  if (unique.length == 1) return unique.keys.first;

  // Per-rate breakdown lines (GST 10.00% 2.31 / GST 0.00% 0.00) add up.
  final rateValues = <double>{};
  for (final candidate in filtered) {
    if (candidate.rate) rateValues.add(candidate.value);
  }
  if (rateValues.isNotEmpty) {
    final sum = rateValues.fold(0.0, (a, b) => a + b);
    return _roundCents(sum);
  }

  // Last resort for duplicate/conflicting lines: the most common value.
  final counts = <double, int>{};
  for (final candidate in filtered) {
    counts.update(candidate.value, (n) => n + 1, ifAbsent: () => 1);
  }
  var best = filtered.first.value;
  var bestCount = 0;
  for (final entry in counts.entries) {
    if (entry.value > bestCount) {
      best = entry.key;
      bestCount = entry.value;
    }
  }
  return best;
}

// ---------------------------------------------------------------------------
// Dates
// ---------------------------------------------------------------------------

const Map<String, int> _monthNumbers = {
  'JAN': 1,
  'FEB': 2,
  'MAR': 3,
  'APR': 4,
  'MAY': 5,
  'JUN': 6,
  'JUL': 7,
  'AUG': 8,
  'SEP': 9,
  'OCT': 10,
  'NOV': 11,
  'DEC': 12,
};

final RegExp _isoDateRe = RegExp(r'\b(\d{4})[-/](\d{1,2})[-/](\d{1,2})\b');
final RegExp _dayMonthYearRe = RegExp(
  r'(?<![\d/.-])(\d{1,2})([/.-])(\d{1,2})([/.-])(\d{2,4})(?![\d/.-])',
);
final RegExp _monthNameDateRe = RegExp(
  r'\b(\d{1,2})\s*[-/.]?\s*'
  r'(JAN(?:UARY)?|FEB(?:RUARY)?|MAR(?:CH)?|APR(?:IL)?|MAY|'
  r'JUN(?:E)?|JUL(?:Y)?|AUG(?:UST)?|SEP(?:T(?:EMBER)?)?|'
  r'OCT(?:OBER)?|NOV(?:EMBER)?|DEC(?:EMBER)?)\.?\s*,?\s*(\d{2,4})\b',
  caseSensitive: false,
);
final RegExp _compactDateRe = RegExp(
  r'(?<!\d)((?:19|20)\d{2})(\d{2})(\d{2})(?!\d)',
);
final RegExp _weekdayRe = RegExp(
  r'\b(?:MON|TUE|WED|THU|FRI|SAT|SUN)(?:DAY|S)?\b',
);
final RegExp _dateKeywordRe = RegExp(r'\bDATE\b');
final RegExp _timeKeywordRe = RegExp(r'\bTIME\b');
final RegExp _expiryKeywordRe = RegExp(
  r'\b(?:EXP|EXPIRY|EXPIRES|VALID|VALID\s+UNTIL|BEST\s+BEFORE|USE\s+BY)\b',
);

String _stripTimes(String line) => line.replaceAll(_timeRe, ' ');

int _dateKeywordBonus(String upperLine) {
  var bonus = 0;
  if (_dateKeywordRe.hasMatch(upperLine)) bonus += 12;
  if (_timeKeywordRe.hasMatch(upperLine)) bonus += 4;
  if (_weekdayRe.hasMatch(upperLine)) bonus += 4;
  if (_expiryKeywordRe.hasMatch(upperLine)) bonus -= 12;
  return bonus;
}

DateTime? _validDate(int year, int month, int day) {
  if (year < 1900 || year > 2199) return null;
  if (month < 1 || month > 12 || day < 1 || day > 31) return null;
  final value = DateTime(year, month, day);
  if (value.year != year || value.month != month || value.day != day) {
    return null;
  }
  return DateTime(value.year, value.month, value.day);
}

int? _yearFrom(String text) {
  final year = int.tryParse(text);
  if (year == null) return null;
  if (text.length == 4) return year;
  if (text.length == 2) return year >= 70 ? 1900 + year : 2000 + year;
  return null;
}

List<_DateCandidate> _dateCandidates(String text) {
  final results = <_DateCandidate>[];
  final lines = text.split(_newlineRe);
  for (var i = 0; i < lines.length; i++) {
    final stripped = _stripTimes(lines[i]);
    final upper = stripped.toUpperCase();
    final bonus = _dateKeywordBonus(upper);

    void add(DateTime? date, int start) {
      if (date != null) {
        results.add(_DateCandidate(date, bonus, i, start));
      }
    }

    for (final match in _isoDateRe.allMatches(upper)) {
      final year = _yearFrom(match.group(1)!);
      final month = int.tryParse(match.group(2)!);
      final day = int.tryParse(match.group(3)!);
      if (year == null || month == null || day == null) continue;
      add(_validDate(year, month, day), match.start);
    }

    for (final match in _dayMonthYearRe.allMatches(upper)) {
      final first = int.tryParse(match.group(1)!);
      final second = int.tryParse(match.group(3)!);
      final year = _yearFrom(match.group(5)!);
      if (first == null || second == null || year == null) continue;
      // Australian day/month/year first. Swap when that is impossible and
      // month/day/year is valid.
      var day = first;
      var month = second;
      var date = _validDate(year, month, day);
      if (date == null || (second > 12 && first <= 12)) {
        final swapped = _validDate(year, first, second);
        if (swapped != null) {
          date = swapped;
          day = second;
          month = first;
        }
      }
      add(date, match.start);
    }

    for (final match in _monthNameDateRe.allMatches(upper)) {
      final day = int.tryParse(match.group(1)!);
      final monthName = match.group(2)!.substring(0, 3);
      final month = _monthNumbers[monthName];
      final year = _yearFrom(match.group(3)!);
      if (day == null || month == null || year == null) continue;
      add(_validDate(year, month, day), match.start);
    }

    for (final match in _compactDateRe.allMatches(upper)) {
      final year = _yearFrom(match.group(1)!);
      final month = int.tryParse(match.group(2)!);
      final day = int.tryParse(match.group(3)!);
      if (year == null || month == null || day == null) continue;
      add(_validDate(year, month, day), match.start);
    }
  }

  results.sort((a, b) {
    final score = b.score.compareTo(a.score);
    if (score != 0) return score;
    final line = a.lineIndex.compareTo(b.lineIndex);
    if (line != 0) return line;
    return a.start.compareTo(b.start);
  });
  return results;
}

// ---------------------------------------------------------------------------
// Merchant
// ---------------------------------------------------------------------------

const List<(String, String)> _chainAliases = [
  ('BUNNINGSWAREHOUSE', 'Bunnings Warehouse'),
  ('CHEMISTWAREHOUSE', 'Chemist Warehouse'),
  ('WOOLWORTHS', 'Woolworths'),
  ('OFFICEWORKS', 'Officeworks'),
  ('DANMURPHYS', 'Dan Murphy\'s'),
  ('DOORDASH', 'DoorDash'),
  ('MENULOG', 'Menulog'),
  ('TELSTRA', 'Telstra'),
  ('BUNNINGS', 'Bunnings'),
  ('UBEREATS', 'Uber Eats'),
  ('7ELEVEN', '7-Eleven'),
  ('JBHIFI', 'JB Hi-Fi'),
  ('CALTEX', 'Caltex'),
  ('AMPOL', 'Ampol'),
  ('KMART', 'Kmart'),
  ('ALDI', 'ALDI'),
  ('COLES', 'Coles'),
  ('MYOB', 'MYOB'),
  ('XERO', 'Xero'),
  ('OPTUS', 'Optus'),
  ('PAYPAL', 'PayPal'),
  ('BIGW', 'Big W'),
  ('IGA', 'IGA'),
  ('BWS', 'BWS'),
  ('UBER', 'Uber'),
  ('BP', 'BP'),
];

final List<(String, String)> _chainsByLength = (() {
  final list = List<(String, String)>.of(_chainAliases);
  list.sort((a, b) => b.$1.length.compareTo(a.$1.length));
  return list;
})();

final RegExp _invoiceWordRe = RegExp(
  r'\b(?:TAX\s+INVOICE|INVOICE|RECEIPT|ABN|GST|PHONE|PH|TEL|FAX|'
  r'WWW|HTTP|HTTPS|EMAIL|THANK\s+YOU|WELCOME|CUSTOMER\s+COPY)\b',
);
final RegExp _streetSuffixRe = RegExp(
  r'\b(?:ST|STREET|RD|ROAD|HWY|HIGHWAY|AVE|AVENUE|DR|DRIVE|LANE|LN|'
  r'PLACE|PL|CTR|CENTRE|CENTER|SHOP|LEVEL|UNIT|SUITE|TCE|TERRACE|'
  r'CRES|CRESCENT|PDE|PARADE|BLVD|BOULEVARD|ARCADE|SQUARE|SQ)\b',
);
final RegExp _stateRe = RegExp(r'\b(?:NSW|VIC|QLD|WA|SA|TAS|NT|ACT)\b');
final RegExp _phoneRe = RegExp(
  r'\b(?:0\d[\d\s\-]{7,}\d|\+?61[\d\s\-]{8,}\d|'
  r'1[38]00[\d\s\-]{6,}\d|13[\s\-]?\d{2}[\s\-]?\d{2})\b',
);
final RegExp _postcodeRe = RegExp(r'\b\d{4}\b');
final RegExp _companySuffixRe = RegExp(
  r'\s+(?:PTY\.?\s*LTD\.?|PTY\.?\s*LIMITED|PTY|LTD\.?|LIMITED)\s*$',
  caseSensitive: false,
);

String? _findMerchant(List<_Line> lines) {
  var examined = 0;
  for (final line in lines) {
    if (!_isMeaningful(line.raw)) continue;
    if (examined >= 8) break;
    examined++;

    if (_couldBeChainLine(line.raw)) {
      final chain = _matchChain(line.raw);
      if (chain != null) return chain;
    }
    if (_merchantLineLooksOk(line.raw)) {
      final cleaned = _cleanMerchant(line.raw);
      if (cleaned != null) return cleaned;
    }
  }
  return null;
}

/// A chain line may carry a store number or an address; it just must not be a
/// tax-invoice, amount or timestamp line.
bool _couldBeChainLine(String line) {
  final upper = line.toUpperCase();
  if (_invoiceWordRe.hasMatch(upper)) return false;
  if (upper.contains('@') || upper.contains(r'$')) return false;
  if (_timeRe.hasMatch(line)) return false;
  if (_moneyTokens(line).isNotEmpty) return false;
  return true;
}

String? _matchChain(String line) {
  final upper = line.toUpperCase();
  final key = upper
      .replaceAll('0', 'O')
      .replaceAll('1', 'I')
      .replaceAll('5', 'S')
      .replaceAll(RegExp(r'[^A-Z0-9]'), '');
  if (key.isEmpty) return null;
  final tokens = upper
      .split(RegExp(r'[^A-Z0-9]+'))
      .where((token) => token.isNotEmpty)
      .map(
        (token) => token
            .replaceAll('0', 'O')
            .replaceAll('1', 'I')
            .replaceAll('5', 'S'),
      )
      .toList();
  for (final chain in _chainsByLength) {
    final alias = chain.$1;
    if (alias.length <= 4) {
      if (key == alias || tokens.contains(alias)) return chain.$2;
    } else if (alias.length <= 7) {
      if (key == alias ||
          key.startsWith(alias) ||
          key.endsWith(alias) ||
          tokens.contains(alias)) {
        return chain.$2;
      }
    } else if (key.contains(alias)) {
      return chain.$2;
    }
  }
  return null;
}

bool _merchantLineLooksOk(String line) {
  final trimmed = line.trim();
  if (trimmed.isEmpty) return false;

  final upper = trimmed.toUpperCase();
  if (_invoiceWordRe.hasMatch(upper)) return false;
  if (upper.contains('@')) return false;
  if (upper.contains(r'$')) return false;
  if (_streetSuffixRe.hasMatch(upper)) return false;
  if (_stateRe.hasMatch(upper)) return false;
  if (_phoneRe.hasMatch(upper)) return false;
  if (_postcodeRe.hasMatch(upper)) return false;
  if (_timeRe.hasMatch(trimmed)) return false;
  if (_moneyTokens(trimmed).isNotEmpty) return false;
  if (_numericDateRe.hasMatch(upper) || _namedDateRe.hasMatch(upper)) {
    return false;
  }
  if (upper.contains('WWW') || upper.contains('HTTP')) return false;

  final letters = RegExp(r'[A-Za-z]').allMatches(trimmed).length;
  final digits = RegExp(r'\d').allMatches(trimmed).length;
  if (letters < 3) return false;
  if (digits > 0 && letters < digits * 2) return false;
  final stripped = trimmed.replaceAll(RegExp(r'[^A-Za-z0-9]'), '');
  if (stripped.isEmpty) return false;
  return true;
}

String? _cleanMerchant(String line) {
  var text = line.trim();
  text = text.replaceAll(RegExp(r'^[\s*#~=_+\\|/:;,.?!\-]+'), '');
  text = text.replaceAll(RegExp(r'[\s*#~=_+\\|/:;,.?!\-]+$'), '');
  text = text.replaceAll(RegExp(r'\s+'), ' ').trim();
  if (text.isEmpty) return null;

  // Drop legal-entity suffixes: "JOE'S CAFE PTY LTD" -> "Joe's Cafe".
  var previous = '';
  while (previous != text) {
    previous = text;
    text = text.replaceFirst(_companySuffixRe, '').trim();
  }
  if (text.isEmpty) return null;

  if (text == text.toUpperCase()) text = _titleCase(text);
  if (text.length > 48) text = text.substring(0, 48).trim();
  final letters = RegExp(r'[A-Za-z]').allMatches(text).length;
  if (letters < 3) return null;
  return text;
}

String _titleCase(String text) {
  final words = text.split(' ');
  final out = <String>[];
  for (final word in words) {
    if (word.isEmpty) continue;
    final lower = word.toLowerCase();
    final buffer = StringBuffer();
    var capitalise = true;
    for (var i = 0; i < lower.length; i++) {
      final character = lower[i];
      if (capitalise && RegExp(r'[a-z]').hasMatch(character)) {
        buffer.write(character.toUpperCase());
        capitalise = false;
      } else {
        buffer.write(character);
        if (character == '-') capitalise = true;
      }
    }
    out.add(buffer.toString());
  }
  return out.join(' ');
}

// ---------------------------------------------------------------------------
// ABN, payment method, item lines
// ---------------------------------------------------------------------------

final RegExp _abnLabelRe = RegExp(r'\bA\.?B\.?N\b', caseSensitive: false);
final RegExp _abnRunRe = RegExp(r'(?<!\d)\d[\d\s\-]{9,}\d(?!\d)');

String? _findAbn(String text) {
  String? fallback;
  final lines = text.split(_newlineRe);
  for (final line in lines) {
    final label = _abnLabelRe.firstMatch(line);
    if (label != null) {
      // Everything after the label, minus punctuation: the ABN is the first
      // eleven digits even when the rest of the line prints an amount.
      final digits = line.substring(label.end).replaceAll(RegExp(r'\D'), '');
      if (digits.length >= 11) {
        final valid = validateAbn(digits.substring(0, 11));
        if (valid != null) return valid;
      }
    }
    for (final match in _abnRunRe.allMatches(line)) {
      final digits = match.group(0)!.replaceAll(RegExp(r'\D'), '');
      if (digits.length != 11) continue;
      final valid = validateAbn(digits);
      if (valid != null) fallback ??= valid;
    }
  }
  if (fallback != null) return fallback;
  // Un-grouped 11-digit ABNs.
  for (final match in RegExp(r'\b\d{11}\b').allMatches(text)) {
    final valid = validateAbn(match.group(0));
    if (valid != null) return valid;
  }
  return null;
}

final RegExp _cardRe = RegExp(
  r'\b(?:VISA|MASTERCARD|MASTER\s+CARD|AMEX|AMERICAN\s+EXPRESS|'
  r'EFTPOS|DEBIT|CREDIT|CARD|CONTACTLESS|PAYPAL|AFTERPAY|ZIP|KLARNA|'
  r'APPLE\s+PAY|GOOGLE\s+PAY|TAP\s+AND\s+GO)\b',
);
final RegExp _cashRe = RegExp(r'\b(?:CASH|CHANGE|PAID\s+BY)\b');

String? _findPaymentMethod(String text) {
  // Fold the usual OCR digit/letter swaps so "V1SA" and "EFT P0S" count.
  final upper = text
      .toUpperCase()
      .replaceAll('0', 'O')
      .replaceAll('1', 'I')
      .replaceAll('5', 'S');
  if (_cardRe.hasMatch(upper)) return 'card';
  if (_cashRe.hasMatch(upper)) return 'cash';
  return null;
}

final RegExp _itemNoiseRe = RegExp(
  r'\b(?:RECEIPT|TAX\s+INVOICE|INVOICE|ABN|GST|PHONE|TEL|FAX|'
  r'WWW|HTTP|EMAIL|THANK\s+YOU|TOTAL|SUBTOTAL|DATE|TIME|CHANGE|CASH|'
  r'CARD|VISA|MASTERCARD|EFTPOS|DEBIT|CREDIT|BALANCE|POINTS|LOYALTY|'
  r'SAVINGS|DISCOUNT|ROUNDING|TERMINAL|APPROVED|AUTH|BATCH|SEQ|'
  r'TRANSACTION|ORDER|PUMP|LITRES?|LITERS?|PRICE|ODO|OPERATOR|'
  r'SERVER|TABLE|LAYBY|LAYBUY|DEPOSIT|TENDER|PAID)\b',
);

List<ReceiptLine> _findItems(List<_Line> lines) {
  final items = <ReceiptLine>[];
  for (final line in lines) {
    if (items.length >= 40) break;
    if (!_isMeaningful(line.raw)) continue;

    final label = _label(line.raw);
    if (label.isEmpty) continue;
    if (_totalAnchorFor(label) != null ||
        _isSubtotalAnchor(label) ||
        _isGstLine(label) ||
        _isTenderLine(label)) {
      continue;
    }
    if (_itemNoiseRe.hasMatch(label)) continue;

    final tokens = _moneyTokens(line.raw);
    if (tokens.isEmpty) continue;
    final trailing = line.raw.length - tokens.last.end;
    if (trailing > 6) continue;

    var amount = tokens.last;
    if (tokens.length >= 2) {
      // Receipts that print a per-line GST column: "MILK 3.50 0.32".
      final first = tokens.first;
      if ((amount.value.abs() - first.value.abs() / 11).abs() <= 0.02) {
        amount = first;
      }
    }

    final description = _cleanItemDescription(
      line.raw.substring(0, tokens.first.start),
    );
    if (description == null) continue;
    items.add(ReceiptLine(description: description, amount: amount.value));
  }
  return items;
}

String? _cleanItemDescription(String raw) {
  var text = raw
      .replaceAll(RegExp(r'^[\s*#~=_+\\|/:;,.?!\-]+'), '')
      .replaceAll(RegExp(r'[\s*#~=_+\\|/:;,.?\-]+$'), '')
      .replaceAll(RegExp(r'\s+'), ' ')
      .trim();
  if (text.isEmpty || text.length > 80) return null;
  final letters = RegExp(r'[A-Za-z]').allMatches(text).length;
  if (letters < 2) return null;
  return text;
}
