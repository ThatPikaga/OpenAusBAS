/// CSV and on-screen report builders, ported from the desktop OpenAusBAS.
library;

import 'bas.dart';
import 'money.dart';
import 'rules.dart';

const List<String> reportMonths = [
  'Jul',
  'Aug',
  'Sep',
  'Oct',
  'Nov',
  'Dec',
  'Jan',
  'Feb',
  'Mar',
  'Apr',
  'May',
  'Jun',
];
const List<String> reportQuarters = [
  'Jul–Sep',
  'Oct–Dec',
  'Jan–Mar',
  'Apr–Jun',
];

enum ReportKind { income, expenses, wages, superannuation, profitLoss }

enum ReportPeriod { monthly, quarterly, annual }

enum ReportMode { inclusive, exclusive, gstOnly }

extension ReportKindLabel on ReportKind {
  String get label => switch (this) {
    ReportKind.income => 'Income',
    ReportKind.expenses => 'Expenses',
    ReportKind.wages => 'Wages',
    ReportKind.superannuation => 'Super',
    ReportKind.profitLoss => 'P&L',
  };

  String get longLabel => switch (this) {
    ReportKind.income => 'Income categories',
    ReportKind.expenses => 'Expense categories',
    ReportKind.wages => 'Employee wages',
    ReportKind.superannuation => 'Employee super',
    ReportKind.profitLoss => 'Profit & loss',
  };
}

class ReportResult {
  final String title;
  final String subtitle;
  final List<String> headers;
  final List<List<String>> rows;
  final Set<int> boldRows;
  final Map<String, List<double>>? incomeGrid;
  final Map<String, List<double>>? expenseGrid;
  final Map<String, List<double>>? grid;
  final List<double>? net;

  const ReportResult({
    required this.title,
    required this.subtitle,
    required this.headers,
    required this.rows,
    this.boldRows = const {},
    this.incomeGrid,
    this.expenseGrid,
    this.grid,
    this.net,
  });
}

String reportTitle(ReportKind kind, ReportPeriod period, ReportMode mode) {
  final pword = switch (period) {
    ReportPeriod.monthly => 'by Month',
    ReportPeriod.quarterly => 'by Quarter',
    ReportPeriod.annual => 'for the Year',
  };
  final gstWord = switch (mode) {
    ReportMode.inclusive => 'Including GST',
    ReportMode.exclusive => 'Excluding GST',
    ReportMode.gstOnly => 'GST Only',
  };
  final taxWord = switch (mode) {
    ReportMode.inclusive => 'Including Tax Withheld',
    ReportMode.exclusive => 'Excluding Tax Withheld',
    ReportMode.gstOnly => 'Tax Withheld Only',
  };
  return switch (kind) {
    ReportKind.income => 'Income Categories $pword $gstWord',
    ReportKind.expenses => 'Expense Categories $pword $gstWord',
    ReportKind.wages => 'Employee Wages $pword $taxWord',
    ReportKind.superannuation => 'Employee Superannuation $pword',
    ReportKind.profitLoss => 'Profit and Loss Report',
  };
}

List<String> reportColumns(ReportPeriod period) {
  switch (period) {
    case ReportPeriod.monthly:
      return [...reportMonths, 'Annual'];
    case ReportPeriod.quarterly:
      return [...reportQuarters, 'Annual'];
    case ReportPeriod.annual:
      return ['Annual'];
  }
}

int? _bucket(Object? date, int fyEnd, ReportPeriod period) {
  final q = quarterOf(date, fyEnd);
  if (q == null) return null;
  if (period == ReportPeriod.quarterly) return q - 1;
  if (period == ReportPeriod.annual) return 0;
  final parsed = parseLooseDate(date);
  if (parsed == null) return null;
  return parsed.month >= 7 ? parsed.month - 7 : parsed.month + 5;
}

List<String> _categoryNames(
  List<Map<String, Object?>> categories,
  String type,
) {
  final out = <String>[];
  for (final c in categories) {
    if ((c['category_type'] ?? '').toString().toUpperCase() != type) continue;
    final name = (c['category'] ?? '').toString();
    if (name.isNotEmpty && !out.contains(name)) out.add(name);
  }
  return out;
}

List<String> _employeeNames(
  List<Map<String, Object?>> categories,
  List<Map<String, Object?>> wages,
) {
  final out = _categoryNames(categories, 'EMPLOYEE');
  for (final row in wages) {
    final name = (row['employee'] ?? '').toString();
    if (name.isNotEmpty && !out.contains(name)) out.add(name);
  }
  return out;
}

Map<String, List<double>> _assemble({
  required List<String> names,
  required List<Map<String, Object?>> rows,
  required String Function(Map<String, Object?>) nameFn,
  required double Function(Map<String, Object?>) valueFn,
  required ReportPeriod period,
  required int fyEnd,
  required List<String> columns,
  String? plPeriod,
}) {
  final grid = <String, List<double>>{
    for (final name in names) name: List<double>.filled(columns.length, 0),
  };
  final annualIndex = columns.indexOf('Annual');
  for (final row in rows) {
    final bucket = _bucket(row['entry_date'], fyEnd, period);
    if (bucket == null) continue;
    final name = nameFn(row);
    grid.putIfAbsent(name, () => List<double>.filled(columns.length, 0));
    final value = valueFn(row);
    if (plPeriod != null) {
      final q = quarterOf(row['entry_date'], fyEnd);
      if (q == null || reportQuarters[q - 1] != plPeriod) continue;
      grid[name]![0] += value;
      continue;
    }
    if (period == ReportPeriod.annual) {
      grid[name]![0] += value;
    } else {
      if (bucket < columns.length - 1) grid[name]![bucket] += value;
      if (annualIndex >= 0) grid[name]![annualIndex] += value;
    }
  }
  return grid;
}

String _fmt(double value) => value.abs() > 1e-9 ? money(value) : '–';

/// Builds the on-screen report table.
ReportResult buildReport({
  required ReportKind kind,
  required ReportPeriod period,
  required ReportMode mode,
  required int fyEnd,
  required List<Map<String, Object?>> income,
  required List<Map<String, Object?>> expenses,
  required List<Map<String, Object?>> wages,
  required List<Map<String, Object?>> categories,
}) {
  final columns = reportColumns(period);
  final title = reportTitle(kind, period, mode);
  final subtitle = 'FY ${fyLabel(fyEnd)}';

  double valueFor(Map<String, Object?> r) {
    switch (kind) {
      case ReportKind.income:
        return switch (mode) {
          ReportMode.inclusive => asDouble(r['amount']),
          ReportMode.exclusive => asDouble(r['nett_gst']),
          ReportMode.gstOnly => asDouble(r['gst']),
        };
      case ReportKind.expenses:
        return switch (mode) {
          ReportMode.inclusive => asDouble(r['amount']),
          ReportMode.exclusive => asDouble(r['nett_gst']),
          ReportMode.gstOnly => asDouble(r['gst']),
        };
      case ReportKind.wages:
        return switch (mode) {
          ReportMode.inclusive => asDouble(r['wage']),
          ReportMode.exclusive => asDouble(r['wage']) - asDouble(r['withheld']),
          ReportMode.gstOnly => asDouble(r['withheld']),
        };
      case ReportKind.superannuation:
        return asDouble(r['superannuation']);
      case ReportKind.profitLoss:
        return asDouble(r['nett_gst']);
    }
  }

  if (kind == ReportKind.profitLoss) {
    final incNames = _categoryNames(categories, 'INCOME');
    final expNames = _categoryNames(categories, 'EXPENSE');
    final incGrid = _assemble(
      names: incNames,
      rows: income,
      nameFn: (r) => (r['income_category'] ?? '').toString().isEmpty
          ? '[ no category set ]'
          : r['income_category'].toString(),
      valueFn: (r) => asDouble(r['nett_gst']),
      period: period,
      fyEnd: fyEnd,
      columns: columns,
    );
    final expGrid = _assemble(
      names: expNames,
      rows: expenses,
      nameFn: (r) => (r['expense_category'] ?? '').toString().isEmpty
          ? '[ no category set ]'
          : r['expense_category'].toString(),
      valueFn: (r) => asDouble(r['nett_gst']),
      period: period,
      fyEnd: fyEnd,
      columns: columns,
    );
    final n = columns.length;
    final totalIncome = [
      for (var i = 0; i < n; i++)
        incNames.fold(0.0, (sum, name) => sum + (incGrid[name]?[i] ?? 0)),
    ];
    final totalExpenses = [
      for (var i = 0; i < n; i++)
        expNames.fold(0.0, (sum, name) => sum + (expGrid[name]?[i] ?? 0)),
    ];
    final net = [for (var i = 0; i < n; i++) totalIncome[i] - totalExpenses[i]];
    final rows = <List<String>>[];
    final bold = <int>{};
    void blankLine() => rows.add(List<String>.filled(n + 1, ''));
    void totalRow(String label, List<double> values) {
      rows.add([label, ...values.map(_fmt)]);
      bold.add(rows.length - 1);
    }

    rows.add(['INCOME', ...List<String>.filled(n, '')]);
    bold.add(rows.length - 1);
    for (final name in incNames) {
      rows.add([name, for (final v in incGrid[name]!) _fmt(v)]);
    }
    totalRow('Total Income', totalIncome);
    blankLine();
    rows.add(['EXPENSES', ...List<String>.filled(n, '')]);
    bold.add(rows.length - 1);
    for (final name in expNames) {
      rows.add([name, for (final v in expGrid[name]!) _fmt(v)]);
    }
    totalRow('Total Expenses', totalExpenses);
    blankLine();
    totalRow('Net Profit / Loss', net);

    return ReportResult(
      title: title,
      subtitle: subtitle,
      headers: ['Profit and Loss (GST-exclusive)', ...columns],
      rows: rows,
      boldRows: bold,
      incomeGrid: incGrid,
      expenseGrid: expGrid,
      net: net,
    );
  }

  final List<String> names;
  final List<Map<String, Object?>> source;
  final String Function(Map<String, Object?>) nameFn;
  switch (kind) {
    case ReportKind.income:
      names = _categoryNames(categories, 'INCOME');
      source = income;
      nameFn = (r) => (r['income_category'] ?? '').toString().isEmpty
          ? '[ no category set ]'
          : r['income_category'].toString();
    case ReportKind.expenses:
      names = _categoryNames(categories, 'EXPENSE');
      source = expenses;
      nameFn = (r) => (r['expense_category'] ?? '').toString().isEmpty
          ? '[ no category set ]'
          : r['expense_category'].toString();
    case ReportKind.wages:
    case ReportKind.superannuation:
      names = _employeeNames(categories, wages);
      source = wages;
      nameFn = (r) => (r['employee'] ?? '').toString().isEmpty
          ? '[ not specified ]'
          : r['employee'].toString();
    case ReportKind.profitLoss:
      throw StateError('handled above');
  }

  final grid = _assemble(
    names: names,
    rows: source,
    nameFn: nameFn,
    valueFn: valueFor,
    period: period,
    fyEnd: fyEnd,
    columns: columns,
  );

  return ReportResult(
    title: title,
    subtitle: subtitle,
    headers: [
      switch (kind) {
        ReportKind.income => 'Income Category',
        ReportKind.expenses => 'Expense Category',
        ReportKind.wages || ReportKind.superannuation => 'Employee',
        ReportKind.profitLoss => 'Profit and Loss',
      },
      ...columns,
    ],
    rows: [
      for (final name in names)
        [name, for (final value in grid[name]!) _fmt(value)],
    ],
    grid: grid,
  );
}

// ---------------------------------------------------------------------------
// Delimited exports (CSV and TSV) and the Records cells shared with the PDF.
// ---------------------------------------------------------------------------

/// The delimited formats a table can be shared as: CSV for spreadsheets that
/// expect commas, TSV for tools that take tabs.
enum TableFormat {
  csv(delimiter: ',', extension: 'csv'),
  tsv(delimiter: '\t', extension: 'tsv');

  const TableFormat({required this.delimiter, required this.extension});

  final String delimiter;
  final String extension;
}

const List<String> _incomeHead = [
  'Date',
  'Category',
  'Income with GST',
  'GST-Free Income',
  'Export Income',
  'Income Total',
  'Income Net',
  'GST Received',
  'Notes',
];
const List<String> _expenseHead = [
  'Date',
  'Category',
  'Non-Capital',
  'Capital',
  '% Use',
  'Business Cost',
  'Net GST',
  'GST Paid',
  'Notes',
];
const List<String> _wagesHead = [
  'Date',
  'Employee',
  'Total Wages',
  'PAYG Tax Withheld',
  'Withheld No ABN',
  'Withheld Other',
  'Total Amount Withheld',
  'Superannuation',
  'Notes',
];

/// A wage row's withholding split by BAS bucket: PAYG (W2), Withheld No ABN
/// (W4) and Withheld Other (W3, including legacy "Other Amounts Withheld").
/// The three add up to the row's withheld amount.
({double payg, double noAbn, double other}) wageWithholdingSplit(
  Map<String, Object?> row,
) {
  final withheld = roundCents(asDouble(row['withheld']));
  final bucket = withheldBucket(row['withheld_type']);
  return (
    payg: bucket == 'W2' ? withheld : 0.0,
    noAbn: bucket == 'W4' ? withheld : 0.0,
    other: bucket == 'W3' ? withheld : 0.0,
  );
}

/// A money value of a Records row. The wage keys 'payg', 'no_abn' and 'other'
/// read the split of 'withheld' from [wageWithholdingSplit]; every other key
/// is the stored value.
double recordMoney(Map<String, Object?> row, String key) {
  switch (key) {
    case 'payg':
      return wageWithholdingSplit(row).payg;
    case 'no_abn':
      return wageWithholdingSplit(row).noAbn;
    case 'other':
      return wageWithholdingSplit(row).other;
    default:
      return asDouble(row[key]);
  }
}

/// Column headers of a Records list (`income`, `expenses` or `wages`).
List<String> recordsHead(String kind) => switch (kind) {
  'income' => _incomeHead,
  'expenses' => _expenseHead,
  'wages' => _wagesHead,
  _ => throw ArgumentError('unknown records kind $kind'),
};

/// The cells of one Records row, in [recordsHead] order. The PDF, CSV and TSV
/// all draw from this, so the three always show the same figures.
List<Object?> recordCells(String kind, Map<String, Object?> r) {
  switch (kind) {
    case 'income':
      final type = (r['income_type'] ?? '').toString().toLowerCase();
      final amount = asDouble(r['amount']);
      return [
        r['entry_date'] ?? '',
        r['income_category'] ?? '',
        roundCents(type.contains('with gst') ? amount : 0),
        roundCents(
          type.contains('gst-free') || type.contains('gst free') ? amount : 0,
        ),
        roundCents(type.contains('export') ? amount : 0),
        roundCents(amount),
        roundCents(asDouble(r['nett_gst'])),
        roundCents(asDouble(r['gst'])),
        r['notes'] ?? '',
      ];
    case 'expenses':
      final type = (r['expense_type'] ?? '').toString().toLowerCase();
      final amount = asDouble(r['amount']);
      final isCapital =
          type.contains('capital') &&
          !type.contains('non-capital') &&
          !type.contains('non capital');
      return [
        r['entry_date'] ?? '',
        r['expense_category'] ?? '',
        roundCents(isCapital ? 0 : amount),
        roundCents(isCapital ? amount : 0),
        asInt(r['business_use'], 100),
        roundCents(asDouble(r['business_amount'])),
        roundCents(asDouble(r['nett_gst'])),
        roundCents(asDouble(r['gst'])),
        r['notes'] ?? '',
      ];
    case 'wages':
      final split = wageWithholdingSplit(r);
      return [
        r['entry_date'] ?? '',
        r['employee'] ?? '',
        roundCents(asDouble(r['wage'])),
        roundCents(split.payg),
        roundCents(split.noAbn),
        roundCents(split.other),
        roundCents(split.payg + split.noAbn + split.other),
        roundCents(asDouble(r['superannuation'])),
        r['notes'] ?? '',
      ];
    default:
      throw ArgumentError('unknown records kind $kind');
  }
}

/// Sort orders offered on the Records screen.
enum RecordSort { date, category, amount }

/// The name a Records row is listed under: its category, or the employee.
String recordTitle(String kind, Map<String, Object?> row) => switch (kind) {
  'income' => (row['income_category'] ?? '').toString(),
  'expenses' => (row['expense_category'] ?? '').toString(),
  _ => (row['employee'] ?? '').toString(),
};

/// The money column a Records row is sorted and totalled by.
String recordAmountKey(String kind) => kind == 'wages' ? 'wage' : 'amount';

/// Whether a row matches a free-text search over its name, notes, date and
/// amount. An empty search matches everything.
bool recordMatchesSearch(String kind, Map<String, Object?> row, String search) {
  final needle = search.trim().toLowerCase();
  if (needle.isEmpty) return true;
  final haystack = [
    recordTitle(kind, row),
    row['notes'] ?? '',
    row['entry_date'] ?? '',
    money(asDouble(row[recordAmountKey(kind)])),
  ].join(' ').toLowerCase();
  return haystack.contains(needle);
}

/// Distinct, alphabetically sorted category (or employee) names in [rows].
List<String> recordTitles(String kind, List<Map<String, Object?>> rows) {
  final names = <String>{
    for (final row in rows)
      if (recordTitle(kind, row).trim().isNotEmpty) recordTitle(kind, row),
  }.toList()..sort((a, b) => a.toLowerCase().compareTo(b.toLowerCase()));
  return names;
}

/// Orders Records rows by [sort]. Ties fall back to newest date first, then
/// newest id.
List<Map<String, Object?>> sortRecordRows(
  String kind,
  List<Map<String, Object?>> rows, {
  RecordSort sort = RecordSort.date,
  bool descending = true,
}) {
  final amountKey = recordAmountKey(kind);
  int byDate(Map<String, Object?> a, Map<String, Object?> b) =>
      (a['entry_date'] ?? '').toString().compareTo(
        (b['entry_date'] ?? '').toString(),
      );
  final out = [...rows];
  out.sort((a, b) {
    final main = switch (sort) {
      RecordSort.date => byDate(a, b),
      RecordSort.category => recordTitle(
        kind,
        a,
      ).toLowerCase().compareTo(recordTitle(kind, b).toLowerCase()),
      RecordSort.amount => asDouble(
        a[amountKey],
      ).compareTo(asDouble(b[amountKey])),
    };
    final ordered = descending ? -main : main;
    if (ordered != 0) return ordered;
    final newest = byDate(b, a);
    if (newest != 0) return newest;
    return asInt(b['id']).compareTo(asInt(a['id']));
  });
  return out;
}

/// Filters a Records list the way the Records tab does: financial year,
/// optional quarter (0 means all year), optional category or employee, a
/// free-text search and a sort order. The screen and the exports both use it.
List<Map<String, Object?>> filterRecordRows({
  required String kind,
  required List<Map<String, Object?>> rows,
  required int fyEnd,
  int quarter = 0,
  String category = '',
  String search = '',
  RecordSort sort = RecordSort.date,
  bool descending = true,
}) {
  final out = rows.where((row) {
    final q = quarterOf(row['entry_date'], fyEnd);
    if (q == null) return false;
    if (quarter != 0 && q != quarter) return false;
    if (category.isNotEmpty && recordTitle(kind, row) != category) {
      return false;
    }
    return recordMatchesSearch(kind, row, search);
  }).toList();
  return sortRecordRows(kind, out, sort: sort, descending: descending);
}

String _csvCell(Object? value) {
  final text = value?.toString() ?? '';
  final needsQuotes =
      text.contains(',') ||
      text.contains('"') ||
      text.contains('\n') ||
      text.contains('\r');
  return needsQuotes ? '"${text.replaceAll('"', '""')}"' : text;
}

/// TSV keeps one record per line, so tabs and line breaks inside a cell become
/// spaces (the same rule the desktop app uses) and cells are never quoted.
String _tsvCell(Object? value) =>
    (value?.toString() ?? '').replaceAll(RegExp(r'[\t\r\n]+'), ' ').trim();

/// Delimited text for a header row and data rows, one record per line.
String delimitedText(
  List<String> head,
  List<List<Object?>> rows,
  TableFormat format,
) {
  String cell(Object? value) => switch (format) {
    TableFormat.csv => _csvCell(value),
    TableFormat.tsv => _tsvCell(value),
  };
  final buffer = StringBuffer()..writeln(head.map(cell).join(format.delimiter));
  for (final row in rows) {
    buffer.writeln(row.map(cell).join(format.delimiter));
  }
  return buffer.toString();
}

/// A Records list as CSV or TSV. Pass the rows exactly as the Records tab
/// shows them (see [filterRecordRows]).
String recordsTable(
  String kind,
  List<Map<String, Object?>> rows,
  TableFormat format,
) {
  return delimitedText(recordsHead(kind), [
    for (final r in rows) recordCells(kind, r),
  ], format);
}

/// A Reports table as CSV or TSV, exactly as it is on screen.
String reportTable(ReportResult report, TableFormat format) =>
    delimitedText(report.headers, report.rows, format);

/// The BAS labels, ATO codes and amounts (non-zero fields and the totals), as
/// CSV or TSV.
String basTable({
  required String fy,
  required String period,
  required Map<String, double> values,
  required TableFormat format,
}) {
  final rows = <List<Object?>>[
    ['Financial year', fy, ''],
    ['Period', period, ''],
    for (final key in fieldKeys)
      if ((values[key] ?? 0).abs() > 0.00001 ||
          const ['8A', '8B', '9'].contains(key))
        [basLabels[key] ?? key, key, (values[key] ?? 0).toStringAsFixed(2)],
  ];
  return delimitedText(const ['Label', 'Code', 'Amount'], rows, format);
}

/// A shareable plain-text BAS summary.
String basSummaryText({
  required String businessName,
  required String abn,
  required int fyEnd,
  required int? quarter,
  required Map<String, double> values,
}) {
  final period = quarter == null ? 'Annual' : quarterNames[quarter]!;
  final buffer = StringBuffer()
    ..writeln('BAS — $businessName')
    ..writeln('FY ${fyLabel(fyEnd)}  ·  $period');
  if (abn.trim().isNotEmpty) buffer.writeln('ABN ${abn.trim()}');
  buffer.writeln();
  for (final key in const [
    'G1',
    'G2',
    'G3',
    'G10',
    'G11',
    '1A',
    '1B',
    'W1',
    'W2',
    'W3',
    'W4',
    'W5',
    '5A',
    '5B',
    '6A',
    '6B',
    '7',
    '1C',
    '1D',
    '1E',
    '1F',
    '7C',
    '7D',
  ]) {
    final value = values[key] ?? 0;
    if (value.abs() > 0.00001) {
      buffer.writeln('${basLabels[key]} ($key): ${money(value)}');
    }
  }
  buffer
    ..writeln()
    ..writeln('8A Amounts you owe: ${money(values['8A'] ?? 0)}')
    ..writeln('8B Amounts the ATO owes: ${money(values['8B'] ?? 0)}')
    ..writeln('9 Payment or refund: ${money(values['9'] ?? 0)}');
  buffer
    ..writeln()
    ..writeln(
      'Calculated on your phone from your own .qbs data and the ATO '
      'rate table. Not tax advice — check every figure against the ATO '
      'before lodging.',
    );
  return buffer.toString();
}
