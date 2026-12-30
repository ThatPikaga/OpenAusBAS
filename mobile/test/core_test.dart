import 'package:bas_mate/core/abn.dart';
import 'package:bas_mate/core/bas.dart' as bas;
import 'package:bas_mate/core/money.dart';
import 'package:flutter_test/flutter_test.dart';

Map<String, Object?> inc(String date, String type, double amount, double gst) =>
    {
      'entry_date': date,
      'income_type': type,
      'amount': amount,
      'nett_gst': roundCents(amount - gst),
      'gst': gst,
    };

Map<String, Object?> exp(
  String date,
  String type,
  double amount, {
  double businessUse = 100,
  double? gst,
  double? businessAmount,
}) {
  final gstValue = gst ?? roundCents(amount / 11);
  return {
    'entry_date': date,
    'expense_type': type,
    'amount': amount,
    'business_use': businessUse,
    'business_amount': businessAmount ?? roundCents(amount * businessUse / 100),
    'nett_gst': roundCents(amount - gstValue),
    'gst': gstValue,
  };
}

Map<String, Object?> wage(
  String date,
  String type,
  double amount,
  double withheld,
) => {
  'entry_date': date,
  'withheld_type': type,
  'wage': amount,
  'withheld': withheld,
};

void main() {
  group('ABN', () {
    test('valid checksum', () {
      expect(validAbn('51824753556'), isTrue);
      expect(validAbn('51 824 753 556'), isTrue);
    });
    test('invalid', () {
      expect(validAbn('12345678901'), isFalse);
      expect(validAbn('01234567890'), isFalse);
      expect(validAbn('12345'), isFalse);
      expect(validAbn(''), isFalse);
    });
    test('format', () {
      expect(formatAbn('51824753556'), '51 824 753 556');
      expect(formatAbn('not-an-abn'), 'not-an-abn');
    });
  });

  group('money', () {
    test('rounds half up on the decimal representation', () {
      expect(roundCents(1.005), 1.01);
      expect(roundCents(1100 / 11), 100.0);
      expect(roundCents(-1.005), -1.01);
    });
    test('formats Australian dollars', () {
      expect(money(1234.5), r'$1,234.50');
      expect(signedMoney(-12.3), r'-$12.30');
    });
    test('parses typed amounts', () {
      expect(parseAmount(r'$1,234.50'), 1234.5);
      expect(parseAmount('12.3'), 12.3);
      expect(parseAmount(''), isNull);
    });
  });

  group('BAS', () {
    test('income GST and free', () {
      final v = bas.computeBas(
        income: [
          inc('2024-01-10', 'Income with GST', 1100, 100),
          inc('2024-02-10', 'GST-Free Income', 500, 0),
          inc('2024-03-10', 'Export Income', 300, 0),
        ],
        fyEnd: 2024,
      );
      expect(v['G1'], 1900);
      expect(v['G2'], 300);
      expect(v['G3'], 500);
      expect(v['1A'], 100);
    });

    test('capital vs non-capital expenses', () {
      final v = bas.computeBas(
        expenses: [
          exp('2024-01-10', 'Non-Capital Expense', 110),
          exp('2024-02-10', 'Capital Expense', 1100),
          exp('2024-03-10', 'GST-Free Expense', 110, gst: 0),
        ],
        fyEnd: 2024,
      );
      expect(v['G11'], 110);
      expect(v['G10'], 1100);
      expect(v['1B'], 110);
    });

    test('partial business use', () {
      final v = bas.computeBas(
        expenses: [
          exp('2024-01-10', 'Non-Capital Expense', 1100, businessUse: 50),
        ],
        fyEnd: 2024,
      );
      expect(v['G11'], 550);
      expect(v['1B'], 50);
    });

    test('wages and withholding', () {
      final v = bas.computeBas(
        wages: [
          wage('2024-01-10', 'PAYG Tax Withheld', 1000, 200),
          wage('2024-02-10', 'Other Amounts Withheld', 500, 50),
        ],
        fyEnd: 2024,
      );
      expect(v['W1'], 1500);
      expect(v['W2'], 200);
      expect(v['W3'], 50);
      expect(v['W5'], 250);
    });

    test('extras and totals', () {
      final v = bas.computeBas(
        income: [inc('2024-01-10', 'Income with GST', 1100, 100)],
        expenses: [exp('2024-01-11', 'Non-Capital Expense', 220)],
        extras: [
          {'label': '5A', 'quarter': 3, 'amount': 400.0},
          {'label': '5B', 'quarter': 3, 'amount': 50.0},
          {'label': '1C', 'quarter': 3, 'amount': 30.0},
        ],
        fyEnd: 2024,
        quarter: 3,
      );
      expect(v['1A'], 100);
      expect(v['1B'], 20);
      expect(v['5A'], 400);
      expect(v['1C'], 30);
      expect(v['8A'], 530);
      expect(v['8B'], 70);
      expect(v['9'], 460);
    });

    test('refund when the ATO owes', () {
      final v = bas.computeBas(
        income: [inc('2024-01-10', 'Income with GST', 110, 10)],
        expenses: [exp('2024-01-11', 'Non-Capital Expense', 1100)],
        fyEnd: 2024,
      );
      expect(v['9'], -90);
    });

    test('fuel tax credit direction', () {
      final v = bas.computeBas(
        extras: [
          {'label': '7D', 'quarter': 1, 'amount': 100.0},
          {'label': '7C', 'quarter': 1, 'amount': 30.0},
        ],
        fyEnd: 2024,
        quarter: 1,
      );
      expect(v['8B'], 100);
      expect(v['8A'], 30);
      expect(v['9'], -70);
    });

    test('GST instalment option 3', () {
      final income = [inc('2024-01-10', 'Income with GST', 1100, 100)];
      final expenses = [exp('2024-01-11', 'Non-Capital Expense', 220)];
      final extras = <Map<String, Object?>>[
        {'label': 'gst_option', 'quarter': 3, 'amount': 3.0},
        {'label': 'G21', 'quarter': 3, 'amount': 500.0},
      ];
      var v = bas.computeBas(
        income: income,
        expenses: expenses,
        extras: extras,
        fyEnd: 2024,
        quarter: 3,
      );
      expect(v['1A'], 500);
      expect(v['1B'], 0);
      extras.add({'label': 'G23', 'quarter': 3, 'amount': 450.0});
      v = bas.computeBas(
        income: income,
        expenses: expenses,
        extras: extras,
        fyEnd: 2024,
        quarter: 3,
      );
      expect(v['1A'], 450);
    });

    test('PAYG instalment option 2', () {
      final extras = <Map<String, Object?>>[
        {'label': 'gst_option', 'quarter': 1, 'amount': 1.0},
        {'label': 'T1', 'quarter': 1, 'amount': 20000.0},
        {'label': 'T2', 'quarter': 1, 'amount': 4.0},
      ];
      var v = bas.computeBas(extras: extras, fyEnd: 2024, quarter: 1);
      expect(v['5A'], 800);
      extras.add({'label': 'T9', 'quarter': 1, 'amount': 600.0});
      v = bas.computeBas(extras: extras, fyEnd: 2024, quarter: 1);
      expect(v['5A'], 600);
    });

    test('quarter boundaries', () {
      expect(bas.quarterOf('2023-07-05', 2024), 1);
      expect(bas.quarterOf('2023-12-31', 2024), 2);
      expect(bas.quarterOf('2024-01-01', 2024), 3);
      expect(bas.quarterOf('2024-06-30', 2024), 4);
      expect(bas.quarterOf('2024-07-01', 2024), isNull);
    });

    test('loose date formats', () {
      expect(bas.quarterOf('2023-7-5', 2024), 1);
      expect(bas.quarterOf('05/07/2023', 2024), 1);
      expect(bas.quarterOf('2023-01-01', 2024), isNull);
    });

    test('annual equals sum of quarters', () {
      final check = bas.annualCheck(
        income: [
          inc('2023-08-01', 'Income with GST', 1100, 100),
          inc('2024-08-01', 'Income with GST', 5500, 500),
        ],
        fyEnd: 2024,
      );
      expect(check.ok, isTrue);
      expect(check.annual['G1'], 1100);
    });

    test('data health warnings', () {
      final warnings = bas.dataWarnings(
        income: [
          {
            'id': 7,
            'entry_date': '2024-01-10',
            'income_category': '',
            'income_type': 'Income with GST',
            'amount': -5.0,
            'gst': 0.0,
          },
        ],
        expenses: [
          exp('2024-01-11', 'Non-Capital Expense', 110, businessUse: 0),
        ],
        wages: [
          {
            'id': 9,
            'entry_date': '2024-01-12',
            'employee': '',
            'wage': 100.0,
            'withheld': 10.0,
          },
        ],
        fyEnd: 2024,
      );
      final text = warnings.join(' | ');
      expect(text, contains('negative amount'));
      expect(text, contains('0% business use'));
      expect(text, contains('missing category'));
      expect(text, contains('missing employee'));
    });
  });
}
