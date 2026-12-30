/// Repeating entries for new Income, Expense and Wage rows, ported from the
/// desktop "Repeats" panel: the same choices, the same interval lists and the
/// same date stepping (including how months are clamped).
library;

/// The Repeats choices. A new entry is added once when this is Never.
const List<String> repeatChoices = ['Never', 'Daily', 'Weekly', 'Monthly'];

/// "Repeats Every" choices for each repeat mode, the first one is the default.
const Map<String, List<String>> repeatEveryOptions = {
  'Daily': [
    '1 Day',
    '2 Days',
    '3 Days',
    '4 Days',
    '5 Days',
    '6 Days',
    '7 Days',
  ],
  'Weekly': ['Week', '2 Weeks', '3 Weeks', '4 Weeks', '5 Weeks', '6 Weeks'],
  'Monthly': [
    'Month',
    '2 Months',
    '3 Months',
    '4 Months',
    '5 Months',
    '6 Months',
  ],
};

/// Most entries one Add creates, however far the Until date is.
const int maxRepeatOccurrences = 500;

/// The step size in the "Every" text: "3 Days" is 3, "Week" is 1.
int repeatInterval(String every) {
  final parts = every.trim().split(RegExp(r'\s+'));
  if (parts.isNotEmpty && RegExp(r'^\d+$').hasMatch(parts.first)) {
    return int.parse(parts.first) < 1 ? 1 : int.parse(parts.first);
  }
  return 1;
}

DateTime _dateOnly(DateTime d) => DateTime(d.year, d.month, d.day);

/// [date] moved by [months] calendar months. A day past the end of the target
/// month is clamped to its last day, as the desktop's month steps are.
DateTime addMonthsClamped(DateTime date, int months) {
  final total = date.month - 1 + months;
  final year = date.year + total ~/ 12;
  final month = total % 12 + 1;
  final lastDay = DateTime(year, month + 1, 0).day;
  return DateTime(year, month, date.day > lastDay ? lastDay : date.day);
}

/// Every date a new entry is added on, starting with [start].
///
/// [mode] is one of [repeatChoices]; Never gives just [start]. Dates keep
/// stepping while they are on or before [until]. Stops after
/// [maxRepeatOccurrences] entries. A missing or earlier [until] gives [start]
/// alone.
List<DateTime> repeatDates({
  required DateTime start,
  required String mode,
  required String every,
  DateTime? until,
}) {
  final first = _dateOnly(start);
  if (mode == 'Never' || until == null) return [first];
  final limit = _dateOnly(until);
  final count = repeatInterval(every);
  final out = <DateTime>[];
  var current = first;
  for (var i = 0; i < maxRepeatOccurrences; i++) {
    if (current.isAfter(limit)) break;
    out.add(current);
    current = switch (mode) {
      'Daily' => DateTime(current.year, current.month, current.day + count),
      'Weekly' => DateTime(current.year, current.month, current.day + 7 * count),
      _ => addMonthsClamped(current, count),
    };
  }
  return out.isEmpty ? [first] : out;
}
