/// ATO rates loaded from `rules.json`.
///
/// The rate table is a plain JSON document so it can be inspected and updated
/// without rebuilding the app. The copy bundled with the app is the fallback;
/// a newer copy downloaded by the user is preferred when it is valid.
class AtoRules {
  final Map<String, dynamic> raw;

  const AtoRules(this.raw);

  factory AtoRules.fallback() => const AtoRules({});

  double get gstRate {
    final value = (raw['gst_rate'] as num?)?.toDouble() ?? 0.10;
    return value > 0 && value < 0.5 ? value : 0.10;
  }

  String get checkedOn => (raw['checked_on'] ?? '').toString();

  Map<String, dynamic> get financialYears {
    final years = raw['financial_years'];
    return years is Map<String, dynamic> ? years : const {};
  }

  double? superRate(int taxYear) {
    final entry = financialYears[fyLabel(taxYear)];
    if (entry is! Map) return null;
    final value = (entry['super_rate'] as num?)?.toDouble();
    if (value == null || value <= 0 || value > 0.5) return null;
    return value;
  }

  int? get daysSinceChecked {
    final date = DateTime.tryParse(checkedOn);
    if (date == null) return null;
    return DateTime.now().difference(date).inDays;
  }

  static bool isValid(Map<String, dynamic> data) {
    final rate = data['gst_rate'];
    final years = data['financial_years'];
    if (rate is! num || years is! Map) return false;
    return rate.toDouble() > 0 && rate.toDouble() < 0.5;
  }
}

/// `taxYear` 2025 -> `2024-25`.
String fyLabel(int taxYear) =>
    '${taxYear - 1}-${(taxYear % 100).toString().padLeft(2, '0')}';
