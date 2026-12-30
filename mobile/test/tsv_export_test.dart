import 'package:bas_mate/core/reports.dart';
import 'package:bas_mate/ui/share.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  // Income rows for FY 2024 (Jul 2023 to Jun 2024). Ids run in entry order,
  // so the newest-first Records order is the reverse of this list.
  final income = [
    {
      'id': 1,
      'entry_date': '2023-08-03',
      'income_category': 'Consulting Income',
      'income_type': 'Income with GST',
      'amount': 1100.0,
      'nett_gst': 1000.0,
      'gst': 100.0,
      'notes': 'Q1, invoice 7',
    },
    {
      'id': 2,
      'entry_date': '2023-10-14',
      'income_category': 'Consulting Income',
      'income_type': 'Income with GST',
      'amount': 2200.0,
      'nett_gst': 2000.0,
      'gst': 200.0,
      'notes': 'Q2 "retainer"',
    },
    {
      'id': 3,
      'entry_date': '2024-01-20',
      'income_category': 'Export Sales',
      'income_type': 'Export Income',
      'amount': 500.0,
      'nett_gst': 500.0,
      'gst': 0.0,
      'notes': 'Japan order',
    },
    {
      'id': 4,
      'entry_date': '2024-02-02',
      'income_category': 'Consulting Income',
      'income_type': 'Income with GST',
      'amount': 330.0,
      'nett_gst': 300.0,
      'gst': 30.0,
      'notes': 'Café\tvisit\nsecond line',
    },
  ];

  group('formats', () {
    test('CSV and TSV use their own delimiter and file extension', () {
      expect(TableFormat.csv.delimiter, ',');
      expect(TableFormat.csv.extension, 'csv');
      expect(TableFormat.tsv.delimiter, '\t');
      expect(TableFormat.tsv.extension, 'tsv');
    });

    test('TSV files are shared as tab-separated text', () {
      expect(
        mimeFor('BAS Test-Bakery 2024 Annual.tsv'),
        'text/tab-separated-values',
      );
      expect(mimeFor('Income Test-Bakery 2024 All year.csv'), 'text/csv');
    });
  });

  group('TSV output', () {
    test('records TSV has a tab-separated header and one line per row', () {
      final tsv = recordsTable('income', income, TableFormat.tsv);
      final lines = tsv.split('\n')..removeWhere((l) => l.isEmpty);
      expect(lines.first, recordsHead('income').join('\t'));
      expect(lines, hasLength(income.length + 1));
      for (final line in lines) {
        expect(line.split('\t'), hasLength(recordsHead('income').length));
      }
    });

    test('TSV never quotes cells: commas and quotes stay as typed', () {
      final tsv = recordsTable('income', income, TableFormat.tsv);
      expect(tsv, contains('Q1, invoice 7'));
      expect(tsv, contains('Q2 "retainer"'));
      expect(tsv, isNot(contains('"Q1')));
    });

    test('tabs and line breaks inside a TSV cell become spaces', () {
      final tsv = recordsTable('income', income, TableFormat.tsv);
      final lines = tsv.split('\n')..removeWhere((l) => l.isEmpty);
      expect(lines, hasLength(income.length + 1));
      expect(tsv, contains('Café visit second line'));
      expect(tsv, contains('Café'), reason: 'non-ASCII text is kept');
    });

    test('CSV quotes cells that contain the delimiter and doubles quotes', () {
      final csv = recordsTable('income', income, TableFormat.csv);
      expect(csv, contains('"Q1, invoice 7"'));
      expect(csv, contains('"Q2 ""retainer"""'));
    });

    test('money cells are numeric so spreadsheets can total them', () {
      final tsv = recordsTable('income', income, TableFormat.tsv);
      final row = tsv.split('\n').firstWhere((l) => l.startsWith('2023-08-03'));
      final cells = row.split('\t');
      expect(cells[2], '1100.0');
      expect(cells[5], '1100.0');
    });

    test(
      'expense TSV shows the business use as a number, not a percentage',
      () {
        final tsv = recordsTable('expenses', [
          {
            'id': 1,
            'entry_date': '2023-08-15',
            'expense_category': 'Office Supplies',
            'expense_type': 'Non-Capital Expense',
            'amount': 220.0,
            'business_use': 60,
            'business_amount': 132.0,
            'nett_gst': 200.0,
            'gst': 20.0,
            'notes': '',
          },
        ], TableFormat.tsv);
        final cells = tsv.split('\n')[1].split('\t');
        expect(cells[4], '60');
        expect(recordsHead('expenses')[4], '% Use');
      },
    );

    test('report TSV is the on-screen table with a tab after each cell', () {
      final report = buildReport(
        kind: ReportKind.income,
        period: ReportPeriod.quarterly,
        mode: ReportMode.inclusive,
        fyEnd: 2024,
        income: income,
        expenses: const [],
        wages: const [],
        categories: const [
          {'category': 'Consulting Income', 'category_type': 'INCOME'},
          {'category': 'Export Sales', 'category_type': 'INCOME'},
        ],
      );
      final tsv = reportTable(report, TableFormat.tsv);
      final lines = tsv.split('\n')..removeWhere((l) => l.isEmpty);
      expect(lines.first, report.headers.join('\t'));
      expect(lines, hasLength(report.rows.length + 1));
      expect(lines[1].split('\t').first, 'Consulting Income');
    });

    test('BAS TSV lists labels, codes and amounts with a header', () {
      final tsv = basTable(
        fy: '2023-24',
        period: 'Annual',
        values: const {'G1': 1100.0, '1A': 100.0, '9': 100.0},
        format: TableFormat.tsv,
      );
      final lines = tsv.split('\n')..removeWhere((l) => l.isEmpty);
      expect(lines[0], 'Label\tCode\tAmount');
      expect(lines[1], 'Financial year\t2023-24\t');
      expect(lines, contains('Total sales\tG1\t1100.00'));
      expect(lines, contains('Payment or refund\t9\t100.00'));
    });
  });

  group('export parity with the Records tab', () {
    test('TSV rows are the filtered, sorted rows the screen shows', () {
      final onScreen = filterRecordRows(
        kind: 'income',
        rows: income,
        fyEnd: 2024,
        quarter: 3, // Jan-Mar 2024
        search: '',
      );
      final tsv = recordsTable('income', onScreen, TableFormat.tsv);
      final dataLines = tsv
          .split('\n')
          .skip(1)
          .where((l) => l.isNotEmpty)
          .toList();

      expect(dataLines, hasLength(onScreen.length));
      expect(dataLines.first, startsWith('2024-02-02'), reason: 'newest first');
      expect(
        tsv,
        isNot(contains('Q1, invoice 7')),
        reason: 'rows outside the quarter stay out',
      );
    });

    test('search narrows the export to the same rows as the screen', () {
      final onScreen = filterRecordRows(
        kind: 'income',
        rows: income,
        fyEnd: 2024,
        search: 'japan',
      );
      final csv = recordsTable('income', onScreen, TableFormat.csv);
      final dataLines = csv
          .split('\n')
          .skip(1)
          .where((l) => l.isNotEmpty)
          .toList();
      expect(dataLines, hasLength(1));
      expect(dataLines.single, contains('Japan order'));
    });

    test('rows keep the newest-first order of the Records list', () {
      final onScreen = filterRecordRows(
        kind: 'income',
        rows: income,
        fyEnd: 2024,
      );
      final tsv = recordsTable('income', onScreen, TableFormat.tsv);
      final dates = tsv
          .split('\n')
          .skip(1)
          .where((l) => l.isNotEmpty)
          .map((l) => l.split('\t').first)
          .toList();
      expect(dates, ['2024-02-02', '2024-01-20', '2023-10-14', '2023-08-03']);
    });

    test('the export is empty-safe when no rows match', () {
      final onScreen = filterRecordRows(
        kind: 'income',
        rows: income,
        fyEnd: 2024,
        search: 'nothing matches this',
      );
      final tsv = recordsTable('income', onScreen, TableFormat.tsv);
      expect(tsv.split('\n').where((l) => l.isNotEmpty), hasLength(1));
    });
  });
}
