import 'package:bas_mate/data/au_categories.dart';
import 'package:bas_mate/receipts/categoriser.dart';
import 'package:bas_mate/receipts/models.dart';
import 'package:flutter_test/flutter_test.dart';

PresetCategory presetFor(String name) {
  final preset = presetByName(name);
  expect(preset, isNotNull, reason: 'expected a preset named "$name"');
  return preset!;
}

List<PresetCategory> presetsOfType(String type) => [
  for (final preset in auPresetCategories)
    if (preset.type == type) preset,
];

void main() {
  group('Australian chart of accounts', () {
    test('has at least 28 income and 110 expense presets', () {
      expect(
        presetsOfType(CategoryTypes.income).length,
        greaterThanOrEqualTo(28),
      );
      expect(
        presetsOfType(CategoryTypes.expense).length,
        greaterThanOrEqualTo(110),
      );
      expect(auPresetCategories.length, auPresetCategories.toSet().length);
    });

    test('preset names are unique case-insensitively', () {
      final seen = <String>{};
      for (final preset in auPresetCategories) {
        final key = preset.name.trim().toLowerCase();
        expect(
          seen.add(key),
          isTrue,
          reason: 'duplicate preset name "${preset.name}"',
        );
      }
    });

    test('income presets use the canonical income type constants', () {
      for (final preset in presetsOfType(CategoryTypes.income)) {
        expect(
          IncomeTypes.all,
          contains(preset.incomeType),
          reason: '${preset.name} has income type ${preset.incomeType}',
        );
        expect(preset.isIncome, isTrue);
      }
    });

    test('expense presets use the canonical expense type constants', () {
      for (final preset in presetsOfType(CategoryTypes.expense)) {
        expect(
          ExpenseTypes.all,
          contains(preset.expenseType),
          reason: '${preset.name} has expense type ${preset.expenseType}',
        );
        expect(preset.isExpense, isTrue);
      }
    });

    test('no-GST presets are GST-free or input-taxed', () {
      for (final preset in auPresetCategories) {
        if (preset.includesGst) continue;
        expect(
          [ExpenseTypes.gstFree, ExpenseTypes.inputTaxed],
          contains(preset.expenseType),
          reason: '${preset.name} has no GST but type ${preset.expenseType}',
        );
        expect(ExpenseTypes.noGstCredit(preset.expenseType), isTrue);
      }
    });

    test('GST-free and input-taxed presets never claim GST', () {
      for (final preset in auPresetCategories) {
        if (preset.expenseType == ExpenseTypes.nonCapital) continue;
        if (preset.expenseType == ExpenseTypes.capital) continue;
        expect(
          preset.includesGst,
          isFalse,
          reason: '${preset.name} is ${preset.expenseType} but includes GST',
        );
      }
    });

    test('capital presets agree with expense type', () {
      for (final preset in presetsOfType(CategoryTypes.expense)) {
        if (preset.capital) {
          expect(
            preset.expenseType,
            ExpenseTypes.capital,
            reason: '${preset.name} is capital but not a Capital Expense',
          );
        }
      }
    });

    test('presetsFor filters by type and is case-insensitive', () {
      final income = presetsFor('income');
      final expense = presetsFor('EXPENSE');
      expect(income.length, greaterThanOrEqualTo(28));
      expect(expense.length, greaterThanOrEqualTo(110));
      expect(income.every((preset) => preset.isIncome), isTrue);
      expect(expense.every((preset) => preset.isExpense), isTrue);
      expect(presetsFor(CategoryTypes.employee), isEmpty);
    });

    test('presetByName is case-insensitive and trims', () {
      expect(presetByName('fUeL')?.name, 'Fuel');
      expect(presetByName('  Council Rates ')?.name, 'Council Rates');
      expect(presetByName('Not A Category'), isNull);
    });

    test('key AU tax treatments are correct', () {
      expect(presetFor('Vehicle Registration & CTP').includesGst, isFalse);
      expect(presetFor('Council Rates').includesGst, isFalse);
      expect(presetFor('Water & Sewerage').includesGst, isFalse);
      expect(presetFor('Land Tax').includesGst, isFalse);
      expect(
        presetFor('Bank Fees & Charges').expenseType,
        ExpenseTypes.inputTaxed,
      );
      expect(
        presetFor('Payment Gateway Fees').expenseType,
        ExpenseTypes.inputTaxed,
      );
      expect(presetFor('Wages & Salaries').includesGst, isFalse);
      expect(presetFor('Superannuation').includesGst, isFalse);
      expect(presetFor('Donations').includesGst, isFalse);
      expect(presetFor('Stock Purchases').cogs, isTrue);
      expect(presetFor('Freight Inward').cogs, isTrue);
      expect(presetFor('Freight Outward').cogs, isFalse);
      expect(presetFor('Computer Hardware').capital, isTrue);
      expect(presetFor('Computer Equipment').expenseType, ExpenseTypes.capital);
    });

    test('GST-free and export income presets claim no GST', () {
      expect(presetFor('Fresh Food Sales').incomeType, IncomeTypes.gstFree);
      expect(presetFor('Fresh Food Sales').includesGst, isFalse);
      expect(presetFor('Export Sales').incomeType, IncomeTypes.export);
      expect(presetFor('Export Sales').includesGst, isFalse);
      expect(presetFor('Interest Income').includesGst, isFalse);
      expect(presetFor('Retail Sales').includesGst, isTrue);
    });

    test('starter employee list is empty or plain names', () {
      expect(auDefaultEmployeeNames, isEmpty);
    });
  });

  group('merchant knowledge base', () {
    test('has at least 220 entries with uppercase keys', () {
      expect(auMerchantCategories.length, greaterThanOrEqualTo(220));
      for (final key in auMerchantCategories.keys) {
        expect(
          key,
          key.toUpperCase(),
          reason: 'merchant key "$key" is not uppercase',
        );
        expect(key.trim(), key);
      }
    });

    test('every merchant value is a real preset', () {
      for (final entry in auMerchantCategories.entries) {
        expect(
          presetByName(entry.value),
          isNotNull,
          reason: 'merchant "${entry.key}" -> "$entry.value" is not a preset',
        );
        expect(
          presetByName(entry.value)!.isExpense,
          isTrue,
          reason: 'merchant "${entry.key}" must map to an expense category',
        );
      }
    });

    test('required Australian merchants are covered', () {
      for (final key in [
        'WOOLWORTHS',
        'COLES',
        'BUNNINGS',
        'OFFICEWORKS',
        'AMPOL',
        'TELSTRA',
        'XERO',
        'QANTAS',
        'UBER',
        'NAB',
        'ATO',
        'CHEMIST WAREHOUSE',
        'HARRIS FARM',
        'GUZMAN Y GOMEZ',
      ]) {
        expect(auMerchantCategories, contains(key));
      }
    });
  });

  group('keyword knowledge base', () {
    test('has at least 260 entries with uppercase keys', () {
      expect(auCategoryKeywords.length, greaterThanOrEqualTo(260));
      for (final key in auCategoryKeywords.keys) {
        expect(
          key,
          key.toUpperCase(),
          reason: 'keyword "$key" is not uppercase',
        );
        expect(key.trim(), key);
      }
    });

    test('every keyword value is a real preset', () {
      for (final entry in auCategoryKeywords.entries) {
        expect(
          presetByName(entry.value),
          isNotNull,
          reason: 'keyword "${entry.key}" -> "${entry.value}" is not a preset',
        );
        expect(
          presetByName(entry.value)!.isExpense,
          isTrue,
          reason: 'keyword "${entry.key}" must map to an expense category',
        );
      }
    });
  });

  group('normalisation', () {
    test('uppercases, collapses whitespace and strips punctuation', () {
      expect(
        normaliseText("  Woolworth's   #1234\n\tMilk & Bread - 3.50 "),
        'WOOLWORTH S 1234 MILK & BREAD - 3 50',
      );
    });

    test('empty and punctuation-only text normalises to empty', () {
      expect(normaliseText(''), '');
      expect(normaliseText('  ###  '), '');
    });
  });

  group('expense classification', () {
    test('Woolworths is a groceries/COGS category at high confidence', () {
      final result = classifyExpense(
        merchant: 'Woolworths',
        text: 'WOOLWORTHS 1234 EPPING\nMILK 3.50\nBREAD 4.20',
        amount: 86.40,
      );
      expect(result.category, 'Stock Purchases');
      expect(result.confidence, greaterThanOrEqualTo(0.8));
      expect(presetFor(result.category).cogs, isTrue);
      expect(result.reason.toLowerCase(), contains('woolworths'));
    });

    test('Bunnings maps to tools/hardware', () {
      final result = classifyExpense(
        merchant: 'Bunnings Warehouse',
        text: 'TIMBER SCREWS DRILL BITS',
        amount: 149.90,
      );
      expect(result.category, 'Tools & Consumables');
      expect(result.confidence, greaterThanOrEqualTo(0.8));
      expect(presetFor(result.category).cogs, isFalse);
    });

    test('Ampol plus UNLEADED maps to fuel', () {
      final result = classifyExpense(
        merchant: 'Ampol',
        text: 'UNLEADED 91  45.20 LITRES',
        amount: 72.10,
      );
      expect(result.category, 'Fuel');
      expect(result.includesGst, isTrue);
    });

    test('NAB BANK FEE is a Bank Fees & Charges input-taxed expense', () {
      final result = classifyExpense(
        merchant: 'NAB',
        text: 'MONTHLY ACCOUNT FEE\nBANK FEE 10.00',
        amount: 10,
      );
      expect(result.category, 'Bank Fees & Charges');
      expect(result.includesGst, isFalse);
      expect(result.expenseType, ExpenseTypes.inputTaxed);
      expect(result.confidence, greaterThanOrEqualTo(0.8));
    });

    test('COUNCIL RATES is GST-free', () {
      final result = classifyExpense(
        text: 'COUNCIL RATES NOTICE 2026\nAMOUNT DUE 890.00',
        amount: 890,
      );
      expect(result.category, 'Council Rates');
      expect(result.includesGst, isFalse);
      expect(result.expenseType, ExpenseTypes.gstFree);
    });

    test('SUPERANNUATION is wages/super with no GST', () {
      final result = classifyExpense(
        text: 'SUPERANNUATION CONTRIBUTION',
        amount: 350,
      );
      expect(result.category, 'Superannuation');
      expect(result.includesGst, isFalse);
      expect(result.expenseType, ExpenseTypes.gstFree);
    });

    test('Officeworks plus PRINTER is an office/computer category', () {
      final result = classifyExpense(
        merchant: 'Officeworks',
        text: 'HP PRINTER\nTONER CARTRIDGE\nA4 PAPER',
        amount: 129,
      );
      expect(
        [result.category, ...result.alternatives].any(
          (name) =>
              name.toLowerCase().contains('office') ||
              name.toLowerCase().contains('computer'),
        ),
        isTrue,
        reason: 'got ${result.category} with ${result.alternatives}',
      );
      expect(result.category, 'Office Supplies');
      expect(result.alternatives, contains('Computer Equipment'));
    });

    test('Uber trip is travel/taxi', () {
      final result = classifyExpense(
        merchant: 'Uber',
        text: 'TRIP FARE',
        amount: 18.50,
      );
      expect(result.category, 'Taxi & Rideshare');
    });

    test('history wins over the merchant knowledge base', () {
      final history = [
        const Classification(
          category: 'Staff Amenities',
          expenseType: ExpenseTypes.nonCapital,
          includesGst: true,
          confidence: 0.92,
          reason: 'You filed Woolworths here before',
        ),
      ];
      final result = classifyExpense(
        merchant: 'Woolworths',
        text: 'WOOLWORTHS 1234',
        amount: 42,
        history: history,
      );
      expect(result.category, 'Staff Amenities');
      expect(result.confidence, greaterThanOrEqualTo(0.8));
      expect(result.reason, contains('Woolworths'));
    });

    test('history without a reason is trusted as pre-filtered', () {
      final history = [
        const Classification(category: 'Staff Amenities', confidence: 0.9),
      ];
      final result = classifyExpense(merchant: 'Woolworths', history: history);
      expect(result.category, 'Staff Amenities');
      expect(result.confidence, greaterThanOrEqualTo(0.8));
    });

    test('history confidence grows with repeated choices and caps at 0.98', () {
      final history = [
        for (var i = 0; i < 8; i++)
          const Classification(
            category: 'Fuel',
            confidence: 0.9,
            reason: 'You filed Ampol here before',
          ),
      ];
      final result = classifyExpense(
        merchant: 'Ampol',
        text: 'UNLEADED',
        amount: 60,
        history: history,
      );
      expect(result.category, 'Fuel');
      expect(result.confidence, closeTo(0.98, 0.001));
    });

    test('knownCategories casing is returned exactly', () {
      final result = classifyExpense(
        merchant: 'Woolworths',
        text: 'WOOLWORTHS',
        knownCategories: ['stock purchases'],
      );
      expect(result.category, 'stock purchases');
    });

    test('a known alternative is preferred over an unknown suggestion', () {
      final result = classifyExpense(
        merchant: 'Officeworks',
        text: 'PRINTER',
        knownCategories: ['computer equipment'],
      );
      expect(result.category, 'computer equipment');
      expect(result.alternatives.first.toLowerCase(), 'office supplies');
    });

    test('unknown merchant falls back to Uncategorised', () {
      final result = classifyExpense(
        merchant: 'Zqx Holdings',
        text: 'LOREM IPSUM DOLOR SIT AMET',
        amount: 12.34,
      );
      expect(result.category, 'Uncategorised');
      expect(result.confidence, 0);
      expect(result.alternatives.length, lessThanOrEqualTo(3));
      expect(
        result.alternatives.map((name) => name.toLowerCase()),
        isNot(contains('uncategorised')),
      );
    });

    test('amount >= 1000 nudges equipment purchases towards capital', () {
      final result = classifyExpense(
        text: 'LAPTOP COMPUTER FOR THE OFFICE',
        amount: 1800,
      );
      expect(presetFor(result.category).capital, isTrue);
      expect(result.expenseType, ExpenseTypes.capital);
    });

    test('amount < 20 with food nudges staff amenities', () {
      final result = classifyExpense(text: 'COFFEE', amount: 4.50);
      expect(result.category, 'Staff Amenities');
    });

    test('alternatives never include the chosen category and cap at three', () {
      final samples = [
        classifyExpense(
          merchant: 'Officeworks',
          text: 'PRINTER TONER PAPER STATIONERY',
          amount: 80,
        ),
        classifyExpense(
          merchant: 'Bunnings Warehouse',
          text: 'TOOLS EQUIPMENT MACHINERY SAFETY PPE',
          amount: 900,
        ),
        classifyIncome(text: 'CONSULTING SERVICES INVOICE', amount: 2200),
      ];
      for (final result in samples) {
        expect(result.alternatives.length, lessThanOrEqualTo(3));
        expect(
          result.alternatives.map((name) => name.toLowerCase()),
          isNot(contains(result.category.toLowerCase())),
          reason: '${result.category} appears in ${result.alternatives}',
        );
      }
    });

    test('ABN hint is used when nothing else matches', () {
      final result = classifyExpense(
        abn: '33 051 775 556',
        text: 'TAX INVOICE',
        amount: 99,
      );
      expect(result.category, 'Telephone & Internet');
      expect(result.reason, contains('ABN'));
    });
  });

  group('income classification', () {
    test('consulting services maps to consulting income', () {
      final result = classifyIncome(
        text: 'TAX INVOICE 1042\nCONSULTING SERVICES',
        amount: 2200,
      );
      expect(result.category, 'Consulting Income');
      expect(result.categoryType, CategoryTypes.income);
      expect(result.includesGst, isTrue);
    });

    test('export sales maps to export income with no GST', () {
      final result = classifyIncome(
        text: 'EXPORT SALES TO JAPAN',
        amount: 5000,
      );
      expect(result.category, 'Export Sales');
      expect(result.incomeType, IncomeTypes.export);
      expect(result.includesGst, isFalse);
    });

    test('bank interest is input-taxed with no GST', () {
      final result = classifyIncome(text: 'BANK INTEREST PAID', amount: 12.50);
      expect(result.category, 'Interest Income');
      expect(result.includesGst, isFalse);
      expect(result.expenseType, ExpenseTypes.inputTaxed);
    });

    test('known income category casing is returned exactly', () {
      final result = classifyIncome(
        text: 'ONLINE SALES',
        knownCategories: ['online sales'],
      );
      expect(result.category, 'online sales');
    });

    test('unreadable income falls back to Uncategorised', () {
      final result = classifyIncome(text: 'LOREM IPSUM', amount: 0);
      expect(result.category, 'Uncategorised');
      expect(result.confidence, 0);
    });
  });
}
