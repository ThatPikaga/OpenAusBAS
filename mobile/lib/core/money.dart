import 'package:intl/intl.dart';

/// Money in this app is stored as a double, like the `.qbs` file stores it.
/// Rounding follows the ATO's ROUND_HALF_UP rule, done on the decimal
/// representation so 1.005 rounds to 1.01 rather than 1.00.
double roundCents(num value) {
  if (value is double && !value.isFinite) return 0;
  final text = value.toString();
  if (text.contains('e') || text.contains('E')) {
    return _roundFromString(value.toStringAsFixed(10));
  }
  return _roundFromString(text);
}

double _roundFromString(String text) {
  var s = text;
  var negative = false;
  if (s.startsWith('-')) {
    negative = true;
    s = s.substring(1);
  }
  final parts = s.split('.');
  final whole = int.tryParse(parts[0]) ?? 0;
  final fraction = parts.length > 1 ? parts[1] : '';
  final digits = fraction.padRight(3, '0');
  var cents = int.parse(digits.substring(0, 2));
  if (int.parse(digits[2]) >= 5) cents += 1;
  final result = (whole * 100 + cents) / 100;
  return negative ? -result : result;
}

double asDouble(Object? value, [double fallback = 0]) {
  if (value == null) return fallback;
  if (value is num) {
    final d = value.toDouble();
    return d.isFinite ? d : fallback;
  }
  return double.tryParse(value.toString().trim()) ?? fallback;
}

int asInt(Object? value, [int fallback = 0]) {
  if (value == null) return fallback;
  if (value is int) return value;
  if (value is num) return value.toInt();
  return int.tryParse(value.toString().trim()) ?? fallback;
}

bool asBool(Object? value) {
  final s = value?.toString() ?? '';
  return s.toUpperCase() == 'TRUE' || s.toUpperCase() == 'YES' || s == '1';
}

final NumberFormat _money = NumberFormat.currency(
  locale: 'en_AU',
  symbol: r'$',
  decimalDigits: 2,
);
final NumberFormat _moneyWhole = NumberFormat.currency(
  locale: 'en_AU',
  symbol: r'$',
  decimalDigits: 0,
);
final NumberFormat _decimal = NumberFormat('#,##0.00', 'en_AU');

/// `$1,234.56`. Negative values are shown as `-$1,234.56`.
String money(num value, {bool zeroDash = false}) {
  if (zeroDash && value.abs() < 0.005) return '—';
  return _money.format(value);
}

/// `$1,235` — used for headlines and compact tiles.
String moneyWhole(num value) => _moneyWhole.format(value);

String decimal(num value) => _decimal.format(value);

String signedMoney(num value) {
  final formatted = money(value.abs());
  return value < -0.005 ? '-$formatted' : formatted;
}

/// Parses what people type into amount fields: `$1,234.50`, `1234.5`, `-2`.
double? parseAmount(String raw) {
  final cleaned = raw.replaceAll(RegExp(r'[^0-9.\-]'), '');
  if (cleaned.isEmpty || cleaned == '-' || cleaned == '.') return null;
  return double.tryParse(cleaned);
}

String plainNumber(num value) {
  if (value == value.roundToDouble()) return value.toStringAsFixed(0);
  return value.toStringAsFixed(2);
}

final NumberFormat _compactMoney = NumberFormat.compactCurrency(
  locale: 'en_AU',
  symbol: r'$',
  decimalDigits: 1,
);

/// `$1.2K`, `-$3.4K` — for charts where space is tight.
String compactMoney(num value) => _compactMoney.format(value);
