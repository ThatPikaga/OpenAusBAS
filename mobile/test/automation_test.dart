import 'package:bas_mate/core/automation.dart';
import 'package:flutter_test/flutter_test.dart';

Map<String, Object?> expense(
  String date,
  double amount, {
  String category = 'Fuel',
  String type = 'Non-Capital Expense',
  double? gst,
  String notes = '',
  int id = 1,
}) {
  return {
    'id': id,
    'entry_date': date,
    'expense_category': category,
    'expense_type': type,
    'amount': amount,
    'gst': gst ?? amount / 11,
    'notes': notes,
    'business_use': 100,
  };
}

void main() {
  group('BAS deadlines', () {
    test('quarterly dates follow the ATO calendar', () {
      final deadlines = basDeadlines(2027);
      expect(deadlines.map((d) => d.quarter), [1, 2, 3, 4]);
      expect(deadlines[0].due, DateTime(2026, 10, 28));
      expect(deadlines[1].due, DateTime(2027, 2, 28));
      expect(deadlines[2].due, DateTime(2027, 4, 28));
      expect(deadlines[3].due, DateTime(2027, 7, 28));
    });

    test('next deadline skips ones already past', () {
      final next = nextBasDeadline(2027, now: DateTime(2026, 11, 1));
      expect(next!.quarter, 2);
      expect(next.statusAt(DateTime(2026, 11, 1)), 'Due in 119 days');
    });

    test('overdue is reported in days', () {
      final q1 = basDeadlines(2027).first;
      expect(q1.isOverdueAt(DateTime(2026, 10, 29)), isTrue);
      expect(q1.statusAt(DateTime(2026, 10, 30)), 'Overdue by 2 days');
      expect(q1.statusAt(DateTime(2026, 10, 28)), 'Due today');
    });

    test('super deadlines are 28 days after each quarter', () {
      final super1 = superDeadlines(2027)[1];
      expect(super1.due, DateTime(2027, 1, 28));
    });
  });

  group('tax invoices', () {
    test(r'$82.50 including GST is the threshold', () {
      expect(needsTaxInvoice(82.49), isFalse);
      expect(needsTaxInvoice(82.50), isTrue);
      expect(needsTaxInvoice(120), isTrue);
    });
  });

  group('instant asset write-off', () {
    test('thresholds by year', () {
      expect(instantAssetWriteOffThreshold(2025), 20000);
      expect(instantAssetWriteOffThreshold(2023), 1000);
      expect(instantAssetWriteOffThreshold(2020), 150000);
    });
  });

  group('recurring expenses', () {
    test('spots a monthly subscription', () {
      final rows = [
        expense('2026-07-05', 55, category: 'Software Subscriptions',
            notes: 'Xero', gst: 5),
        expense('2026-08-05', 55, category: 'Software Subscriptions',
            notes: 'Xero', gst: 5),
        expense('2026-09-04', 55, category: 'Software Subscriptions',
            notes: 'Xero', gst: 5),
      ];
      final found = findRecurringExpenses(rows);
      expect(found, hasLength(1));
      expect(found.first.cadence, 'monthly');
      expect(found.first.occurrences, 3);
      expect(found.first.expectedNext, DateTime(2026, 10, 4));
    });

    test('keeps the calendar day across the April DST change', () {
      final rows = [
        expense('2025-02-01', 55, category: 'Software Subscriptions',
            notes: 'Xero'),
        expense('2025-03-03', 55, category: 'Software Subscriptions',
            notes: 'Xero'),
        expense('2025-04-02', 55, category: 'Software Subscriptions',
            notes: 'Xero'),
      ];
      final found = findRecurringExpenses(rows);
      expect(found, hasLength(1));
      expect(found.first.cadence, 'monthly');
      expect(found.first.expectedNext, DateTime(2025, 5, 2));
    });

    test('ignores one-offs and irregular spending', () {
      final rows = [
        expense('2026-07-01', 100, notes: 'A'),
        expense('2026-07-20', 100, notes: 'A'),
        expense('2026-09-11', 100, notes: 'A'),
      ];
      expect(findRecurringExpenses(rows), isEmpty);
    });

    test('needs a note before trusting three sightings', () {
      final two = [
        expense('2026-07-01', 40, category: 'Packaging'),
        expense('2026-08-01', 40, category: 'Packaging'),
        expense('2026-09-01', 40, category: 'Packaging'),
      ];
      expect(findRecurringExpenses(two), isEmpty);
    });
  });

  group('GST anomalies', () {
    test('flags GST claimed on a GST-free purchase', () {
      final rows = [
        expense('2026-08-01', 110, type: 'GST-Free Expense', gst: 10),
      ];
      final found = gstAnomalies(rows);
      expect(found, hasLength(1));
      expect(found.first.severity, 'error');
      expect(found.first.message, contains('no 1B credit'));
    });

    test('flags a big purchase with no GST', () {
      final rows = [expense('2026-08-01', 500, gst: 0)];
      final found = gstAnomalies(rows);
      expect(found.single.message, contains('tax invoice'));
    });

    test('accepts correct input-taxed rows', () {
      final rows = [
        expense('2026-08-01', 30, category: 'Bank Fees & Charges',
            type: 'Input-Taxed Expense', gst: 0),
      ];
      expect(gstAnomalies(rows), isEmpty);
    });

    test('flags arithmetic mismatches', () {
      final rows = [expense('2026-08-01', 110, gst: 12.50)];
      expect(gstAnomalies(rows).single.severity, 'error');
    });
  });

  group('receipt hints', () {
    test('warns about a missing tax invoice over the threshold', () {
      final hints = receiptHints(
        merchant: 'Bunnings',
        amount: 200,
        category: 'Tools & Consumables',
        expenseType: 'Non-Capital Expense',
        hasImage: false,
      );
      expect(hints.any((h) => h.contains('tax invoice')), isTrue);
    });

    test('mentions the write-off for capital purchases', () {
      final hints = receiptHints(
        merchant: 'Officeworks',
        amount: 900,
        category: 'Computer Equipment',
        expenseType: 'Capital Expense',
        hasImage: true,
        taxYear: 2027,
      );
      expect(hints.any((h) => h.contains('instant asset write-off')), isTrue);
    });

    test('asks for a merchant when the OCR found none', () {
      final hints = receiptHints(
        merchant: null,
        amount: 12,
        category: 'Office Supplies',
        expenseType: 'Non-Capital Expense',
        hasImage: true,
      );
      expect(hints.any((h) => h.contains('No business name')), isTrue);
    });
  });

  group('quarter coverage', () {
    test('counts rows and days per quarter', () {
      final income = [
        {'entry_date': '2026-08-01', 'amount': 100},
        {'entry_date': '2026-08-01', 'amount': 50},
      ];
      final expenses = [{'entry_date': '2026-09-02', 'amount': 10}];
      final coverage = quarterCoverage(
        income: income,
        expenses: expenses,
        taxYear: 2027,
      );
      expect(coverage[0].transactions, 3);
      expect(coverage[0].daysWithRecords, 2);
      expect(coverage[1].looksEmpty, isTrue);
    });
  });
}
