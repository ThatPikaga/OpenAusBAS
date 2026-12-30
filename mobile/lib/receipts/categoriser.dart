/// Rule-based receipt classifier for an Australian small business.
///
/// The classifier is deliberately explainable: every suggestion carries a
/// `reason` a person can check, and up to three alternatives. It never writes
/// to a worksheet — callers prefill the editor and let the user confirm.
///
/// Sources are consulted in descending priority:
///   1. the user's own history for the same merchant
///   2. an exact merchant match in [auMerchantCategories]
///   3. keyword hits in [auCategoryKeywords] over merchant + receipt text
///   4. a small table of well-known ABNs
///   5. amount heuristics
///   6. an "Uncategorised" fallback with the best keyword alternatives
///
/// History entries are matched by the merchant recorded in their `reason`
/// (`Known merchant: Woolworths` or `You filed Woolworths here before`).
/// Keep that reason when storing a confirmed classification so the next receipt
/// from the same shop can learn from it.
library;

import '../data/au_categories.dart';
import 'models.dart';

/// Uppercase, collapse whitespace and drop punctuation except `-` and `&`.
///
/// Receipt OCR is noisy, so this is the only normalisation the matcher needs:
/// `"Woolworth's  #1234"` becomes `"WOOLWORTH S 1234"`.
String normaliseText(String input) {
  final upper = input.toUpperCase();
  final buffer = StringBuffer();
  for (final code in upper.codeUnits) {
    final keep =
        (code >= 48 && code <= 57) || // 0-9
        (code >= 65 && code <= 90) || // A-Z
        code == 32 || // space
        code == 45 || // -
        code == 38; // &
    buffer.writeCharCode(keep ? code : 32);
  }
  return buffer.toString().replaceAll(RegExp(r'\s+'), ' ').trim();
}

// ---------------------------------------------------------------------------
// Public API
// ---------------------------------------------------------------------------

/// Suggest a category for a purchase.
///
/// [merchant] is the shop name, [text] the full receipt text, [amount] the
/// total paid. [knownCategories] are the category names already in the open
/// worksheet; when the best guess is one of them its exact casing is returned.
/// [history] holds earlier user-confirmed classifications, most recent first.
Classification classifyExpense({
  String? merchant,
  String? abn,
  String text = '',
  double? amount,
  List<String> knownCategories = const [],
  List<Classification> history = const [],
}) {
  final merchantNorm = normaliseText(merchant ?? '');
  final textNorm = normaliseText(text);

  final candidates = <_Candidate>[];

  final historyMatch = _bestHistory(history, merchantNorm, merchant);
  if (historyMatch != null) candidates.add(historyMatch);

  candidates.addAll(_merchantMatches(merchantNorm));
  candidates.addAll(_keywordMatches(merchantNorm, textNorm));

  final abnMatch = _abnMatch(abn);
  if (abnMatch != null) candidates.add(abnMatch);

  candidates.addAll(
    _amountMatches(
      amount: amount,
      merchantNorm: merchantNorm,
      textNorm: textNorm,
      keywordCandidates: candidates,
    ),
  );

  final ranked = _rank(candidates);
  if (ranked.isEmpty) {
    return _finalise(
      chosen: _unknownCandidate(CategoryTypes.expense),
      others: const [],
      knownCategories: knownCategories,
      fallbackType: CategoryTypes.expense,
    );
  }

  return _finalise(
    chosen: ranked.first,
    others: ranked.skip(1).toList(growable: false),
    knownCategories: knownCategories,
    fallbackType: CategoryTypes.expense,
  );
}

/// Suggest a category for money coming in.
///
/// Income receipts are simpler than purchases: there is no history and far
/// less GST variety, so merchant + keyword matches are enough.
Classification classifyIncome({
  String? merchant,
  String text = '',
  double? amount,
  List<String> knownCategories = const [],
}) {
  final merchantNorm = normaliseText(merchant ?? '');
  final textNorm = normaliseText(text);

  final candidates = <_Candidate>[];
  candidates.addAll(_incomeMerchantMatches(merchantNorm));
  candidates.addAll(_incomeKeywordMatches(merchantNorm, textNorm));

  // A large round deposit is weak evidence of ordinary sales if nothing else
  // matched, but never enough to beat a real keyword.
  if (candidates.isEmpty && amount != null && amount > 0) {
    candidates.add(
      const _Candidate(
        category: 'Sales',
        confidence: 0.35,
        reason: 'Income receipt with no readable description',
        priority: 5,
        categoryType: CategoryTypes.income,
      ),
    );
  }

  final ranked = _rank(candidates);
  if (ranked.isEmpty) {
    return _finalise(
      chosen: _unknownCandidate(CategoryTypes.income),
      others: const [],
      knownCategories: knownCategories,
      fallbackType: CategoryTypes.income,
    );
  }

  return _finalise(
    chosen: ranked.first,
    others: ranked.skip(1).toList(growable: false),
    knownCategories: knownCategories,
    fallbackType: CategoryTypes.income,
  );
}

// ---------------------------------------------------------------------------
// Candidate model
// ---------------------------------------------------------------------------

class _Candidate {
  final String category;
  final double confidence;
  final String reason;

  /// Lower number wins: 1 history, 2 merchant, 3 keyword, 4 ABN, 5 heuristic.
  final int priority;
  final String? categoryType;
  final String? expenseType;
  final String? incomeType;
  final bool? includesGst;

  const _Candidate({
    required this.category,
    required this.confidence,
    required this.reason,
    required this.priority,
    this.categoryType,
    this.expenseType,
    this.incomeType,
    this.includesGst,
  });

  _Candidate withConfidence(double value) => _Candidate(
    category: category,
    confidence: value.clamp(0.0, 1.0).toDouble(),
    reason: reason,
    priority: priority,
    categoryType: categoryType,
    expenseType: expenseType,
    incomeType: incomeType,
    includesGst: includesGst,
  );
}

_Candidate _unknownCandidate(String fallbackType) => _Candidate(
  category: Classification.unknown.category,
  confidence: 0,
  reason: Classification.unknown.reason,
  priority: 6,
  categoryType: fallbackType,
  expenseType: ExpenseTypes.nonCapital,
  incomeType: IncomeTypes.withGst,
  includesGst: true,
);

List<_Candidate> _rank(Iterable<_Candidate> candidates) {
  final byCategory = <String, _Candidate>{};
  for (final candidate in candidates) {
    final key = candidate.category.toLowerCase();
    final existing = byCategory[key];
    if (existing == null || _isBetter(candidate, existing)) {
      byCategory[key] = candidate;
    }
  }
  final ranked = byCategory.values.toList()
    ..sort((a, b) {
      final byPriority = a.priority.compareTo(b.priority);
      if (byPriority != 0) return byPriority;
      final byConfidence = b.confidence.compareTo(a.confidence);
      if (byConfidence != 0) return byConfidence;
      return a.category.toLowerCase().compareTo(b.category.toLowerCase());
    });
  return ranked;
}

bool _isBetter(_Candidate a, _Candidate b) {
  if (a.priority != b.priority) return a.priority < b.priority;
  if (a.confidence != b.confidence) return a.confidence > b.confidence;
  return a.category.compareTo(b.category) < 0;
}

// ---------------------------------------------------------------------------
// History
// ---------------------------------------------------------------------------

_Candidate? _bestHistory(
  List<Classification> history,
  String merchantNorm,
  String? merchant,
) {
  if (history.isEmpty || merchantNorm.isEmpty) return null;

  Classification? first;
  Classification? firstWithoutProvenance;

  for (final entry in history) {
    if (_isIgnorableHistory(entry)) continue;
    if (_reasonMentionsMerchant(entry.reason, merchantNorm)) {
      first = entry;
      break;
    }
    // Callers often pass history already filtered to this merchant. When an
    // entry has no reason text at all we cannot disprove that, so keep the
    // most recent one as a fallback.
    if (entry.reason.trim().isEmpty) {
      firstWithoutProvenance ??= entry;
    }
  }
  first ??= firstWithoutProvenance;
  if (first == null) return null;

  final wanted = first.category.toLowerCase();
  var count = 0;
  for (final entry in history) {
    if (_isIgnorableHistory(entry)) continue;
    if (entry.category.toLowerCase() != wanted) continue;
    if (entry.reason.trim().isEmpty ||
        _reasonMentionsMerchant(entry.reason, merchantNorm)) {
      count++;
    }
  }
  if (count == 0) count = 1;

  final confidence = (0.80 + 0.03 * count).clamp(0.0, 0.98).toDouble();
  final shop = (merchant ?? '').trim();
  return _Candidate(
    category: first.category,
    confidence: confidence,
    reason: 'You filed ${shop.isEmpty ? 'this merchant' : shop} here before',
    priority: 1,
    categoryType: first.categoryType,
    expenseType: first.expenseType,
    incomeType: first.incomeType,
    includesGst: first.includesGst,
  );
}

bool _isIgnorableHistory(Classification entry) {
  final category = entry.category.trim().toLowerCase();
  if (category.isEmpty) return true;
  return category == Classification.unknown.category.toLowerCase();
}

bool _reasonMentionsMerchant(String reason, String merchantNorm) {
  if (reason.trim().isEmpty) return false;
  return _containsPhrase(normaliseText(reason), merchantNorm);
}

// ---------------------------------------------------------------------------
// Merchant knowledge base
// ---------------------------------------------------------------------------

List<_Candidate> _merchantMatches(String merchantNorm) {
  if (merchantNorm.isEmpty) return const [];

  final matches =
      [
        for (final entry in auMerchantCategories.entries)
          if (_containsPhrase(merchantNorm, entry.key)) entry,
      ]..sort((a, b) {
        final byLength = b.key.length.compareTo(a.key.length);
        if (byLength != 0) return byLength;
        return a.key.compareTo(b.key);
      });

  return [
    for (var rank = 0; rank < matches.length; rank++)
      _Candidate(
        category: matches[rank].value,
        confidence: (0.90 - 0.05 * rank).clamp(0.50, 0.90).toDouble(),
        reason: 'Known merchant: ${_titleCase(matches[rank].key)}',
        priority: 2,
        categoryType: CategoryTypes.expense,
      ),
  ];
}

const Set<String> _keepUpper = {
  'BP',
  'IGA',
  'KFC',
  'ANZ',
  'NAB',
  'TPG',
  'ATO',
  'ASIC',
  'QBE',
  'CGU',
  'GIO',
  'NRMA',
  'RACV',
  'HCF',
  'NIB',
  'BWS',
  'DHL',
  'TNT',
  'CNW',
  'COS',
  'JB',
  'EG',
  'SA',
  'LJ',
  'R&D',
  'FX',
  'PPE',
  'IT',
};

String _titleCase(String input) {
  final words = input.split(' ');
  return words
      .map((word) {
        if (_keepUpper.contains(word)) return word;
        return word
            .split('-')
            .map((part) {
              if (part.isEmpty) return part;
              if (_keepUpper.contains(part)) return part;
              return part[0] + part.substring(1).toLowerCase();
            })
            .join('-');
      })
      .join(' ');
}

// ---------------------------------------------------------------------------
// Keyword knowledge base
// ---------------------------------------------------------------------------

List<_Candidate> _keywordMatches(String merchantNorm, String textNorm) {
  final scores = <String, double>{};
  final bestKeyword = <String, String>{};
  final bestLength = <String, int>{};

  for (final entry in auCategoryKeywords.entries) {
    final merchantHits = _countPhrase(merchantNorm, entry.key);
    final textHits = _countPhrase(textNorm, entry.key);
    final hits = merchantHits * 2 + textHits;
    if (hits == 0) continue;

    final weight = entry.key.replaceAll(' ', '').length * hits;
    final category = entry.value;
    scores[category] = (scores[category] ?? 0) + weight;
    final length = entry.key.length;
    if (!bestLength.containsKey(category) || length > bestLength[category]!) {
      bestLength[category] = length;
      bestKeyword[category] = entry.key;
    }
  }

  final categories = scores.keys.toList()
    ..sort((a, b) {
      final byScore = scores[b]!.compareTo(scores[a]!);
      if (byScore != 0) return byScore;
      final byLength = (bestLength[b] ?? 0).compareTo(bestLength[a] ?? 0);
      if (byLength != 0) return byLength;
      return a.toLowerCase().compareTo(b.toLowerCase());
    });

  return [
    for (final category in categories)
      _Candidate(
        category: category,
        confidence: (0.50 + 0.04 * scores[category]!)
            .clamp(0.0, 0.85)
            .toDouble(),
        reason: 'Receipt mentions "${bestKeyword[category]}"',
        priority: 3,
        categoryType: CategoryTypes.expense,
      ),
  ];
}

// ---------------------------------------------------------------------------
// ABN hints
// ---------------------------------------------------------------------------

/// A tiny, high-confidence set only. A wrong ABN table is worse than none, so
/// this deliberately stays small.
const Map<String, String> _abnCategories = {
  '88000014675': 'Stock Purchases', // Woolworths Group
  '33051775556': 'Telephone & Internet', // Telstra Corporation
  '28864970579': 'Postage', // Australia Post
  '26008937301': 'Tools & Consumables', // Bunnings Group
};

_Candidate? _abnMatch(String? abn) {
  if (abn == null) return null;
  final digits = abn.replaceAll(RegExp(r'\D'), '');
  if (digits.length != 11) return null;
  final category = _abnCategories[digits];
  if (category == null) return null;
  return _Candidate(
    category: category,
    confidence: 0.75,
    reason: 'Known ABN: ${_formatAbn(digits)}',
    priority: 4,
    categoryType: CategoryTypes.expense,
  );
}

String _formatAbn(String digits) =>
    '${digits.substring(0, 2)} ${digits.substring(2, 5)} '
    '${digits.substring(5, 8)} ${digits.substring(8)}';

// ---------------------------------------------------------------------------
// Amount heuristics
// ---------------------------------------------------------------------------

const Set<String> _foodWords = {
  'COFFEE',
  'FOOD',
  'MEAL',
  'MEALS',
  'LUNCH',
  'DINNER',
  'BREAKFAST',
  'SNACK',
  'CAKE',
  'SANDWICH',
  'JUICE',
  'TEA',
};

List<_Candidate> _amountMatches({
  required double? amount,
  required String merchantNorm,
  required String textNorm,
  required List<_Candidate> keywordCandidates,
}) {
  if (amount == null || amount <= 0) return const [];
  final out = <_Candidate>[];
  final hasCapitalCandidate = keywordCandidates.any((candidate) {
    final preset = presetByName(candidate.category);
    return preset != null && preset.capital;
  });

  if (amount >= 1000 && !hasCapitalCandidate) {
    out.add(
      const _Candidate(
        category: 'Plant & Equipment',
        confidence: 0.62,
        reason: 'Purchase over \$1,000 looks capital',
        priority: 5,
        categoryType: CategoryTypes.expense,
        expenseType: ExpenseTypes.capital,
        includesGst: true,
      ),
    );
  }

  if (amount >= 1000 && hasCapitalCandidate) {
    for (final candidate in keywordCandidates) {
      final preset = presetByName(candidate.category);
      if (preset == null || !preset.capital) continue;
      out.add(candidate.withConfidence(candidate.confidence + 0.05));
    }
  }

  if (amount < 20) {
    final combined = '$merchantNorm $textNorm';
    final food = _foodWords.any((word) => _containsPhrase(combined, word));
    if (food) {
      out.add(
        const _Candidate(
          category: 'Staff Amenities',
          confidence: 0.72,
          reason: 'Small food purchase looks like staff amenities',
          priority: 3,
          categoryType: CategoryTypes.expense,
        ),
      );
    }
  }

  return out;
}

// ---------------------------------------------------------------------------
// Income rules
// ---------------------------------------------------------------------------

const Map<String, String> _incomeMerchants = {
  'SHOPIFY': 'Online Sales',
  'STRIPE': 'Online Sales',
  'SQUARE': 'Sales',
  'PAYPAL': 'Online Sales',
  'EBAY': 'Online Sales',
  'AMAZON': 'Online Sales',
  'ETSY': 'Online Sales',
  'AIRBNB': 'Rent Received',
  'UBER': 'Service Income',
};

const Map<String, String> _incomeKeywords = {
  'SALES': 'Sales',
  'SALE': 'Sales',
  'TAKINGS': 'Sales',
  'INVOICE': 'Sales',
  'PAYOUT': 'Sales',
  'RETAIL': 'Retail Sales',
  'WHOLESALE': 'Wholesale Sales',
  'ONLINE': 'Online Sales',
  'CAFE': 'Cafe & Bar Sales',
  'BAR SALES': 'Cafe & Bar Sales',
  'RESTAURANT': 'Restaurant Sales',
  'SERVICE': 'Service Income',
  'SERVICES': 'Service Income',
  'CONSULTING': 'Consulting Income',
  'LABOUR': 'Labour Income',
  'CONTRACT': 'Contract Income',
  'COMMISSION': 'Commission Income',
  'RENT': 'Rent Received',
  'HIRE': 'Hire Income',
  'FREIGHT': 'Freight & Delivery Income',
  'CATERING': 'Catering Income',
  'TUITION': 'Tuition & Course Fees',
  'COURSE': 'Tuition & Course Fees',
  'MEMBERSHIP': 'Membership Income',
  'TICKET': 'Ticket Sales',
  'EXPORT': 'Export Sales',
  'DONATION': 'Donations Received',
  'GRANT': 'Government Grants',
  'SUBSIDY': 'Government Subsidies',
  'INTEREST': 'Interest Income',
  'FX GAIN': 'Foreign Exchange Gains',
  'ASSET SALE': 'Asset Sale Proceeds',
};

List<_Candidate> _incomeMerchantMatches(String merchantNorm) {
  if (merchantNorm.isEmpty) return const [];
  final matches =
      [
        for (final entry in _incomeMerchants.entries)
          if (_containsPhrase(merchantNorm, entry.key)) entry,
      ]..sort((a, b) {
        final byLength = b.key.length.compareTo(a.key.length);
        if (byLength != 0) return byLength;
        return a.key.compareTo(b.key);
      });
  return [
    for (var rank = 0; rank < matches.length; rank++)
      _Candidate(
        category: matches[rank].value,
        confidence: (0.90 - 0.05 * rank).clamp(0.50, 0.90).toDouble(),
        reason: 'Known merchant: ${_titleCase(matches[rank].key)}',
        priority: 2,
        categoryType: CategoryTypes.income,
      ),
  ];
}

List<_Candidate> _incomeKeywordMatches(String merchantNorm, String textNorm) {
  final scores = <String, double>{};
  final bestKeyword = <String, String>{};
  final bestLength = <String, int>{};

  for (final entry in _incomeKeywords.entries) {
    final hits =
        _countPhrase(merchantNorm, entry.key) * 2 +
        _countPhrase(textNorm, entry.key);
    if (hits == 0) continue;
    final weight = entry.key.replaceAll(' ', '').length * hits;
    scores[entry.value] = (scores[entry.value] ?? 0) + weight;
    final length = entry.key.length;
    if (!bestLength.containsKey(entry.value) ||
        length > bestLength[entry.value]!) {
      bestLength[entry.value] = length;
      bestKeyword[entry.value] = entry.key;
    }
  }

  final categories = scores.keys.toList()
    ..sort((a, b) {
      final byScore = scores[b]!.compareTo(scores[a]!);
      if (byScore != 0) return byScore;
      return a.toLowerCase().compareTo(b.toLowerCase());
    });

  return [
    for (final category in categories)
      _Candidate(
        category: category,
        confidence: (0.50 + 0.04 * scores[category]!)
            .clamp(0.0, 0.85)
            .toDouble(),
        reason: 'Receipt mentions "${bestKeyword[category]}"',
        priority: 3,
        categoryType: CategoryTypes.income,
      ),
  ];
}

// ---------------------------------------------------------------------------
// Finalising: known-category casing, metadata, alternatives
// ---------------------------------------------------------------------------

Classification _finalise({
  required _Candidate chosen,
  required List<_Candidate> others,
  required List<String> knownCategories,
  required String fallbackType,
}) {
  final known = <String, String>{};
  for (final raw in knownCategories) {
    final trimmed = raw.trim();
    if (trimmed.isEmpty) continue;
    known.putIfAbsent(trimmed.toLowerCase(), () => trimmed);
  }

  var winner = chosen;
  final rest = [...others];

  if (known.isNotEmpty) {
    final chosenKnown = known.containsKey(winner.category.toLowerCase());
    if (!chosenKnown) {
      final index = rest.indexWhere(
        (candidate) => known.containsKey(candidate.category.toLowerCase()),
      );
      if (index >= 0) {
        final promoted = rest.removeAt(index);
        rest.insert(0, winner);
        winner = promoted;
      }
    }
  }

  String displayOf(String category) =>
      known[category.toLowerCase()] ?? category;

  final winnerName = displayOf(winner.category);
  final seen = <String>{winnerName.toLowerCase()};
  final alternatives = <String>[];
  for (final candidate in rest) {
    final name = displayOf(candidate.category);
    if (!seen.add(name.toLowerCase())) continue;
    alternatives.add(name);
    if (alternatives.length == 3) break;
  }

  final preset = presetByName(winner.category);
  final categoryType = preset?.type ?? winner.categoryType ?? fallbackType;
  final expenseType =
      preset?.expenseType ?? winner.expenseType ?? ExpenseTypes.nonCapital;
  final incomeType =
      preset?.incomeType ?? winner.incomeType ?? IncomeTypes.withGst;
  final includesGst = preset?.includesGst ?? winner.includesGst ?? true;

  return Classification(
    category: winnerName,
    categoryType: categoryType,
    expenseType: expenseType,
    incomeType: incomeType,
    includesGst: includesGst,
    confidence: winner.confidence.clamp(0.0, 1.0).toDouble(),
    reason: winner.reason,
    alternatives: List.unmodifiable(alternatives),
  );
}

// ---------------------------------------------------------------------------
// String helpers
// ---------------------------------------------------------------------------

bool _isWordChar(int code) =>
    (code >= 48 && code <= 57) || // 0-9
    (code >= 65 && code <= 90) || // A-Z
    code == 38; // &

/// True when [phrase] occurs in [haystack] on word boundaries.
bool _containsPhrase(String haystack, String phrase) {
  if (phrase.isEmpty || haystack.isEmpty) return false;
  var from = 0;
  while (true) {
    final index = haystack.indexOf(phrase, from);
    if (index < 0) return false;
    final end = index + phrase.length;
    final beforeOk = index == 0 || !_isWordChar(haystack.codeUnitAt(index - 1));
    final afterOk =
        end >= haystack.length || !_isWordChar(haystack.codeUnitAt(end));
    if (beforeOk && afterOk) return true;
    from = index + 1;
  }
}

/// Number of boundary-aligned occurrences, capped so a long receipt line
/// repeated a dozen times cannot dominate.
int _countPhrase(String haystack, String phrase, {int cap = 4}) {
  if (phrase.isEmpty || haystack.isEmpty) return 0;
  var count = 0;
  var from = 0;
  while (count < cap) {
    final index = haystack.indexOf(phrase, from);
    if (index < 0) break;
    final end = index + phrase.length;
    final beforeOk = index == 0 || !_isWordChar(haystack.codeUnitAt(index - 1));
    final afterOk =
        end >= haystack.length || !_isWordChar(haystack.codeUnitAt(end));
    if (beforeOk && afterOk) count++;
    from = index + 1;
  }
  return count;
}
