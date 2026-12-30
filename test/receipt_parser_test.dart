import 'package:bas_mate/receipts/models.dart';
import 'package:bas_mate/receipts/receipt_parser.dart';
import 'package:flutter_test/flutter_test.dart';

/// A fixed "now" for receipts whose dates are in mid-2026.
final DateTime _now = DateTime(2026, 8, 1);

ParsedReceipt _parse(String text) => parseReceipt(text, now: _now);

void main() {
  group('Woolworths-style receipt', () {
    const text = '''
WOOLWORTHS METRO
ABN 51 824 753 556
TAX INVOICE
DATE 12/07/2026
FULL CREAM MILK 2L          3.50
SOURDOUGH LOAF             5.50
TOTAL                     25.41
GST INCLUDED               2.31
GST 10.00%                 2.31
EFTPOS                    25.41
''';

    test('extracts merchant, ABN, date, total and GST', () {
      final receipt = _parse(text);
      expect(receipt.merchant, 'Woolworths');
      expect(receipt.abn, '51824753556');
      expect(receipt.date, DateTime(2026, 7, 12));
      expect(receipt.total, 25.41);
      expect(receipt.gst, 2.31);
      expect(receipt.paymentMethod, 'card');
      expect(receipt.warnings, isEmpty);
      expect(receipt.confidence, 1.0);
    });

    test('still extracts items', () {
      final receipt = _parse(text);
      expect(receipt.lines.length, 2);
      expect(receipt.lines.first.description, 'FULL CREAM MILK 2L');
      expect(receipt.lines.first.amount, 3.50);
    });
  });

  group('Coles with EFTPOS tender larger than the total', () {
    final receipt = _parse('''
COLES
DATE 02/07/2026
MILK 3.00
BREAD 4.00
TOTAL \$25.00
EFTPOS \$30.00
CHANGE \$5.00
''');

    test('uses TOTAL, not the tendered EFTPOS amount', () {
      expect(receipt.merchant, 'Coles');
      expect(receipt.total, 25.00);
      expect(receipt.paymentMethod, 'card');
      expect(receipt.date, DateTime(2026, 7, 2));
      expect(receipt.confidence, 1.0);
    });

    test('does not invent GST', () {
      expect(receipt.gst, isNull);
    });
  });

  group('Bunnings tax invoice', () {
    test('spaced ABN and TOTAL INCL GST', () {
      final receipt = _parse('''
BUNNINGS WAREHOUSE
TAX INVOICE
ABN 26 008 672 179
DATE 12/07/2026
TIMBER 2.4M              100.00
TOTAL INCL GST           \$123.45
''');
      expect(receipt.merchant, 'Bunnings Warehouse');
      expect(receipt.abn, '26008672179');
      expect(receipt.total, 123.45);
      expect(receipt.gst, isNull);
      expect(receipt.warnings, isEmpty);
      expect(receipt.confidence, 1.0);
    });

    test('TOTAL EX GST plus GST 10% derives the GST', () {
      final receipt = _parse('''
BUNNINGS
ABN 26 008 672 179
DATE 12/07/2026
TOTAL EX GST            100.00
GST 10%                  10.00
TOTAL                   110.00
''');
      expect(receipt.merchant, 'Bunnings');
      expect(receipt.total, 110.00);
      expect(receipt.subtotal, 100.00);
      expect(receipt.gst, 10.00);
      expect(receipt.warnings, isEmpty);
      expect(receipt.confidence, 1.0);
    });
  });

  group('Ampol servo receipt', () {
    final receipt = _parse('''
AMPOL
12/07/2026
PUMP 4
UNLEADED 91
LITRES 42.35
PRICE/L 1.799
TOTAL \$76.19
EFTPOS \$76.19
''');

    test('finds the paid total, not the litres or price per litre', () {
      expect(receipt.merchant, 'Ampol');
      expect(receipt.total, 76.19);
      expect(receipt.paymentMethod, 'card');
      expect(receipt.date, DateTime(2026, 7, 12));
      expect(receipt.warnings, isEmpty);
    });

    test('does not use the pump number or litres as the total', () {
      expect(receipt.total, isNot(4.0));
      expect(receipt.total, isNot(42.35));
      expect(receipt.total, isNot(1.799));
    });
  });

  group('Cafe receipt, all caps and no ABN', () {
    final receipt = _parse('''
THE DAILY GRIND
FLAT WHITE  4.50
BANANA BREAD 6.00
TOTAL 10.50
DATE 12 JUL 2026
''');

    test('title-cases the merchant and reads the month-name date', () {
      expect(receipt.merchant, 'The Daily Grind');
      expect(receipt.date, DateTime(2026, 7, 12));
      expect(receipt.total, 10.50);
      expect(receipt.abn, isNull);
      expect(receipt.paymentMethod, isNull);
      expect(receipt.confidence, 1.0);
    });
  });

  group('Uber Eats screenshot', () {
    final receipt = _parse('''
Uber Eats
Order total  \$1,049.50
GST \$95.41
V1SA •••• 4242
12/07/2026 6:32 PM
''');

    test('handles thousands separators and folded OCR letters', () {
      expect(receipt.merchant, 'Uber Eats');
      expect(receipt.total, 1049.50);
      expect(receipt.gst, 95.41);
      expect(receipt.paymentMethod, 'card');
      expect(receipt.date, DateTime(2026, 7, 12));
      expect(receipt.warnings, isEmpty);
    });
  });

  group('GST-free receipt', () {
    final receipt = _parse('''
FRESH FOOD MARKETS
ABN 51 824 753 556
DATE 12/07/2026
GST FREE
TOTAL 45.00
CASH 45.00
''');

    test('reports GST zero and a human warning', () {
      expect(receipt.merchant, 'Fresh Food Markets');
      expect(receipt.total, 45.00);
      expect(receipt.gst, 0.0);
      expect(receipt.paymentMethod, 'cash');
      expect(receipt.warnings, contains('Receipt appears to be GST-free'));
      expect(receipt.confidence, 1.0);
    });
  });

  group('Refund receipt', () {
    final receipt = _parse('''
HARVEY NORMAN
TAX INVOICE
DATE 12/07/2026
REFUND RECEIPT
TOTAL -12.34
CASH -12.34
''');

    test('keeps the negative total and warns', () {
      expect(receipt.merchant, 'Harvey Norman');
      expect(receipt.total, -12.34);
      expect(receipt.paymentMethod, 'cash');
      expect(
        receipt.warnings,
        contains('This looks like a refund — the total is negative'),
      );
    });
  });

  group('Messy photo OCR', () {
    final receipt = _parse('''
COlES MElBOURNE
1/2/26
rnlLK 3.SO
T0TAL 1O.5O
V1SA
''');

    test('recovers from rn/O/l substitutions', () {
      expect(receipt.merchant, 'Coles');
      expect(receipt.date, DateTime(2026, 2, 1));
      expect(receipt.total, 10.50);
      expect(receipt.paymentMethod, 'card');
      expect(receipt.warnings, isEmpty);
    });
  });

  group('Receipt with no total', () {
    final receipt = _parse('''
CORNER STORE
DATE 01/06/2026
MILK 3.50
''');

    test('returns null total, a warning and low confidence', () {
      expect(receipt.total, isNull);
      expect(receipt.warnings, contains('No total found — check the photo'));
      expect(receipt.confidence, lessThanOrEqualTo(0.55));
      expect(receipt.merchant, 'Corner Store');
      expect(receipt.date, DateTime(2026, 6, 1));
    });
  });

  group('Only a card number fragment', () {
    final receipt = _parse('''
COLES
DATE 12/07/2026
CARD **** 1234
AUTH 123456
TOTAL
''');

    test('never mistakes a card fragment for the total', () {
      expect(receipt.total, isNull);
      expect(receipt.warnings, contains('No total found — check the photo'));
      expect(receipt.paymentMethod, 'card');
    });
  });

  group('Zero total', () {
    final receipt = _parse('''
COLES
DATE 12/07/2026
TOTAL \$0.00
''');

    test('never returns 0.00 as the paid total', () {
      expect(receipt.total, isNull);
      expect(receipt.warnings, contains('No total found — check the photo'));
    });
  });

  group('Unusual total', () {
    final receipt = _parse('''
BUNNINGS
DATE 12/07/2026
TOTAL \$9,999.00
''');

    test('warns with a formatted amount and lowers confidence', () {
      expect(receipt.total, 9999.00);
      expect(receipt.warnings, contains('Total looks unusual: \$9,999.00'));
      expect(receipt.confidence, 0.9);
    });
  });

  group('Amount spellings', () {
    test('space-grouped thousands with a comma decimal', () {
      final receipt = _parse('COLES\n12/07/2026\nTOTAL 1 234,56\n');
      expect(receipt.total, 1234.56);
    });

    test('parenthesised negative', () {
      final receipt = _parse('COLES\n12/07/2026\nTOTAL (12.34)\n');
      expect(receipt.total, -12.34);
    });

    test('trailing minus and currency symbol', () {
      final receipt = _parse('COLES\n12/07/2026\nTOTAL \$12.34-\n');
      expect(receipt.total, -12.34);
    });

    test('plain four-figure decimal', () {
      final receipt = _parse('COLES\n12/07/2026\nTOTAL 1234.56\n');
      expect(receipt.total, 1234.56);
    });

    test('comma decimal', () {
      final receipt = _parse('COLES\n12/07/2026\nTOTAL 12,34\n');
      expect(receipt.total, 12.34);
    });
  });

  group('Multi-page / duplicate totals', () {
    final receipt = _parse('''
THE GOOD GUYS
DATE 12/07/2026
LAYBUY TOTAL \$1,200.00
TOTAL \$1,200.00
LAYBUY TOTAL \$1,200.00
''');

    test('handles a total printed three times', () {
      expect(receipt.total, 1200.00);
      expect(receipt.warnings, isEmpty);
      expect(receipt.confidence, 1.0);
    });
  });

  group('GST consistency', () {
    test('warns when printed GST does not match total/11', () {
      final receipt = _parse('''
COLES
DATE 12/07/2026
TOTAL \$110.00
GST \$5.00
''');
      expect(receipt.gst, 5.00);
      expect(receipt.warnings, contains('GST printed does not match total/11'));
    });

    test('derives GST from a subtotal when the difference agrees', () {
      final receipt = _parse('''
BUNNINGS
DATE 12/07/2026
SUBTOTAL 100.00
TOTAL 110.00
''');
      expect(receipt.subtotal, 100.00);
      expect(receipt.total, 110.00);
      expect(receipt.gst, 10.00);
      expect(receipt.warnings, isEmpty);
    });

    test('warns when a subtotal disagrees with total/11', () {
      final receipt = _parse('''
BUNNINGS
DATE 12/07/2026
SUBTOTAL 100.00
TOTAL 130.00
''');
      expect(receipt.gst, 30.00);
      expect(receipt.warnings, isNotEmpty);
    });

    test('TOTAL EX GST alone is only a last-resort total', () {
      final receipt = _parse('''
BUNNINGS
DATE 12/07/2026
TOTAL EX GST 100.00
GST 10% 10.00
''');
      expect(receipt.total, 100.00);
      expect(receipt.subtotal, 100.00);
      expect(receipt.warnings, isNotEmpty);
    });
  });

  group('Merchant header rejection', () {
    test('skips invoice, address, phone and ABN lines', () {
      final receipt = _parse('''
TAX INVOICE
12 Smith St, Sydney NSW 2000
PH 02 9876 5432
ABN 51 824 753 556
DATE 12/07/2026
JOES HARDWARE PTY LTD
TOTAL 10.00
''');
      expect(receipt.merchant, 'Joes Hardware');
      expect(receipt.abn, '51824753556');
      expect(receipt.total, 10.00);
    });
  });

  group('GST-free phrases', () {
    const phrases = [
      'GST FREE',
      'NO GST',
      'GST EXEMPT',
      'GST EXEMPT SUPPLY',
      'GST NOT APPLICABLE',
    ];
    for (final phrase in phrases) {
      test('recognises $phrase', () {
        final receipt = _parse(
          'COLES\nDATE 12/07/2026\n$phrase\nTOTAL 10.00\n',
        );
        expect(receipt.total, 10.00);
        expect(receipt.gst, 0.0);
        expect(receipt.warnings, contains('Receipt appears to be GST-free'));
      });
    }
  });

  group('Total anchor priority', () {
    test('TOTAL AMOUNT DUE beats BALANCE DUE', () {
      final receipt = _parse('''
THE GOOD GUYS
BALANCE DUE 999.00
TOTAL AMOUNT DUE 123.45
''');
      expect(receipt.total, 123.45);
    });

    test('TOTAL GST is a GST breakdown, not the paid total', () {
      final receipt = _parse('''
COLES
DATE 12/07/2026
TOTAL GST \$2.31
TOTAL \$25.41
''');
      expect(receipt.total, 25.41);
      expect(receipt.gst, 2.31);
    });

    test('PAID BY CASH is not the total', () {
      final receipt = _parse('''
COLES
DATE 12/07/2026
PAID BY CASH 20.00
TOTAL 20.00
''');
      expect(receipt.total, 20.00);
      expect(receipt.paymentMethod, 'cash');
    });
  });

  group('Confidence weights', () {
    test('total only scores 0.40', () {
      final receipt = _parse('TOTAL 10.00\n');
      expect(receipt.total, 10.00);
      expect(receipt.confidence, 0.40);
    });

    test('merchant and total score 0.70', () {
      final receipt = _parse('COLES\nTOTAL 10.00\n');
      expect(receipt.merchant, 'Coles');
      expect(receipt.confidence, 0.70);
    });

    test('date and total score 0.70', () {
      final receipt = _parse('DATE 12/07/2026\nTOTAL 10.00\n');
      expect(receipt.merchant, isNull);
      expect(receipt.confidence, 0.70);
    });
  });

  group('Date sanity', () {
    test('drops a future (expiry) date and warns', () {
      final receipt = _parse('COLES\nDATE 12/07/2027\nTOTAL 10.00\n');
      expect(receipt.date, isNull);
      expect(
        receipt.warnings,
        contains(
          'Receipt date looks like it is in the future — check the photo',
        ),
      );
    });
  });

  group('Item lines', () {
    test('caps the list at 40 lines', () {
      final buffer = StringBuffer('COLES\nDATE 12/07/2026\n');
      for (var i = 1; i <= 50; i++) {
        buffer.writeln('ITEM $i 1.00');
      }
      buffer.writeln('TOTAL 50.00');
      final receipt = _parse(buffer.toString());
      expect(receipt.total, 50.00);
      expect(receipt.lines.length, 40);
    });

    test('uses the price, not the per-line GST column', () {
      final receipt = _parse('''
COLES
DATE 12/07/2026
MILK 3.30 0.30
TOTAL 3.30
''');
      expect(receipt.lines, isNotEmpty);
      expect(receipt.lines.first.description, 'MILK');
      expect(receipt.lines.first.amount, 3.30);
    });
  });

  group('Merchant chains', () {
    const chains = <String, String>{
      'W00LW0RTHS': 'Woolworths',
      'C0LES': 'Coles',
      'BUNN1NGS': 'Bunnings',
      '7-ELEVEN': '7-Eleven',
      'BIG W': 'Big W',
      'JB HI-FI': 'JB Hi-Fi',
      'DAN MURPHY\'S': 'Dan Murphy\'s',
      'CHEMIST WAREHOUSE': 'Chemist Warehouse',
      'ALDI': 'ALDI',
      'KMART': 'Kmart',
    };

    for (final entry in chains.entries) {
      test('recognises ${entry.key}', () {
        final receipt = _parse('${entry.key}\n12/07/2026\nTOTAL \$20.00\n');
        expect(receipt.merchant, entry.value);
      });
    }
  });

  group('parseReceiptDate', () {
    test('dd/mm/yyyy', () {
      expect(parseReceiptDate('DATE 12/07/2026'), DateTime(2026, 7, 12));
    });

    test('dd/mm/yy', () {
      expect(parseReceiptDate('DATE 12/07/26'), DateTime(2026, 7, 12));
    });

    test('dd-mm-yyyy', () {
      expect(parseReceiptDate('12-07-2026'), DateTime(2026, 7, 12));
    });

    test('ISO yyyy-mm-dd', () {
      expect(parseReceiptDate('2026-07-12'), DateTime(2026, 7, 12));
    });

    test('dd.mm.yy', () {
      expect(parseReceiptDate('12.07.26'), DateTime(2026, 7, 12));
    });

    test('12 JULY 26', () {
      expect(parseReceiptDate('12 JULY 26'), DateTime(2026, 7, 12));
    });

    test('compact yyyymmdd', () {
      expect(parseReceiptDate('20260712'), DateTime(2026, 7, 12));
    });

    test('strips a printed time', () {
      expect(parseReceiptDate('12/07/2026 TIME 14:32'), DateTime(2026, 7, 12));
    });

    test('two-digit years before 70 are 1900s', () {
      expect(parseReceiptDate('12/07/96'), DateTime(1996, 7, 12));
    });

    test('prefers the DATE line over an EXPIRY line', () {
      expect(
        parseReceiptDate('DATE 12/07/2026\nEXPIRY 12/07/2027'),
        DateTime(2026, 7, 12),
      );
    });

    test('returns null for text without a date', () {
      expect(parseReceiptDate('TOTAL \$12.34'), isNull);
    });
  });

  group('validateAbn', () {
    test('accepts a spaced known-good ABN', () {
      expect(validateAbn('51 824 753 556'), '51824753556');
    });

    test('accepts it unformatted', () {
      expect(validateAbn('51824753556'), '51824753556');
    });

    test('rejects a bad checksum', () {
      expect(validateAbn('12 345 678 901'), isNull);
      expect(validateAbn('51824753557'), isNull);
    });

    test('rejects wrong lengths', () {
      expect(validateAbn('5182475355'), isNull);
      expect(validateAbn('518247535555'), isNull);
      expect(validateAbn('123'), isNull);
    });

    test('rejects empty/null', () {
      expect(validateAbn(null), isNull);
      expect(validateAbn(''), isNull);
    });
  });

  group('Broken input', () {
    test('empty text does not throw', () {
      final receipt = parseReceipt('');
      expect(receipt.total, isNull);
      expect(receipt.merchant, isNull);
      expect(receipt.date, isNull);
      expect(receipt.confidence, 0.0);
      expect(receipt.warnings, isNotEmpty);
    });

    test('random punctuation does not throw', () {
      final receipt = parseReceipt('''
***
***   ###
1O.OO -- 12/99/9999
@@@ ((( ))) %%%
''');
      expect(receipt.total, isNull);
      expect(receipt.confidence, greaterThanOrEqualTo(0.0));
    });

    test('zero and blank lines do not throw', () {
      final receipt = parseReceipt('\n\n0.00\n\n');
      expect(receipt.total, isNull);
    });
  });

  group('model integration', () {
    test('gstAt falls back to the total when GST is not printed', () {
      final receipt = _parse('COLES\n12/07/2026\nTOTAL 110.00\n');
      expect(receipt.gst, isNull);
      expect(receipt.gstAt(0.10), 10.00);
      expect(receipt.hasTotal, isTrue);
      expect(receipt.hasDate, isTrue);
    });

    test('ExpenseTypes still classifies the refund correctly', () {
      expect(ExpenseTypes.noGstCredit(ExpenseTypes.gstFree), isTrue);
      expect(ExpenseTypes.noGstCredit(ExpenseTypes.nonCapital), isFalse);
    });
  });
}
