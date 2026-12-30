import 'dart:math';

import '../data/app_paths.dart';
import '../data/qbs_database.dart';

/// Builds a realistic demonstration file, used by the "See it with demo data"
/// button on first run and for screenshots. It never touches existing files.
///
/// The story is deliberately ordinary rather than a shopfront: John Doe is a
/// sole-trader IT consultant working from home three days a week. A year of his
/// household and business life is laid out — mortgage interest, water, council
/// rates, power, internet, phone, the weekly shop, takeaway, fuel, rego,
/// insurance, software, a laptop, one work trip in November, and Christmas.
/// Every figure is invented, but the GST treatment and business-use shares are
/// the ones a real return would use.
class DemoData {
  static String build(AppPaths paths, {required int taxYear}) {
    final path = paths.uniqueDataPath('John Doe.qbs');
    final db = QbsDatabase.open(
      path,
      readOnly: false,
      backupsDir: paths.backupsDir,
      fs: paths.fs,
    );
    try {
      final ws = db.createWorksheet(
        businessName: 'John Doe',
        abn: '12345678206', // invented, but passes the ATO modulus-89 check
        taxYear: taxYear,
      );

      // ---- categories -------------------------------------------------
      // name -> (GST treatment, default business-use share)
      const income = {
        'Consulting Income': 'Income with GST',
        'Service Income': 'Income with GST',
      };
      for (final entry in income.entries) {
        db.addCategory(ws, {
          'category': entry.key,
          'category_type': 'INCOME',
          'includes_gst': 'TRUE',
          'business_use': 100,
        });
      }

      // GST-free and input-taxed rows carry no 1B credit, exactly as on a real
      // BAS (water, council rates, rego, mortgage interest, bank fees).
      const expenses = <String, ({bool gst, int use})>{
        'Home Office Occupancy': (gst: true, use: 20),
        'Home Office Electricity': (gst: true, use: 25),
        'Home Office Gas': (gst: true, use: 25),
        'Home Office Internet': (gst: true, use: 60),
        'Home Office Phone & Mobile': (gst: true, use: 60),
        'Interest Expense': (gst: false, use: 20),
        'Council Rates': (gst: false, use: 20),
        'Water & Sewerage': (gst: false, use: 20),
        'Business Insurance': (gst: true, use: 100),
        'Fuel': (gst: true, use: 40),
        'Tolls & Parking': (gst: true, use: 40),
        'Vehicle Servicing & Repairs': (gst: true, use: 40),
        'Vehicle Registration & CTP': (gst: false, use: 40),
        'Vehicle Insurance': (gst: true, use: 40),
        'Groceries': (gst: false, use: 100),
        'Takeaway & Meals': (gst: true, use: 100),
        'Bank Fees & Charges': (gst: false, use: 100),
        'Software Subscriptions': (gst: true, use: 100),
        'Office Supplies': (gst: true, use: 100),
        'Accounting & BAS Agent Fees': (gst: true, use: 100),
        'Contractor & Subcontractor Fees': (gst: true, use: 100),
        'Computer Repairs': (gst: true, use: 100),
        'Computer Hardware': (gst: true, use: 100),
        'Domestic Air Travel': (gst: true, use: 100),
        'Accommodation': (gst: true, use: 100),
        'Meals While Travelling': (gst: true, use: 100),
        'Gifts & Entertainment': (gst: true, use: 100),
        'Donations': (gst: false, use: 100),
      };
      for (final entry in expenses.entries) {
        db.addCategory(ws, {
          'category': entry.key,
          'category_type': 'EXPENSE',
          'includes_gst': entry.value.gst ? 'TRUE' : 'FALSE',
          'business_use': entry.value.use,
        });
      }

      // ---- helpers ----------------------------------------------------
      final random = Random(11);
      String date(int year, int month, int day) =>
          '$year-${month.toString().padLeft(2, '0')}-${day.toString().padLeft(2, '0')}';
      double money(num base, int spread) =>
          (base + random.nextInt(spread + 1)) + (random.nextBool() ? 0.0 : 0.45);

      void spend(
        int year,
        int month,
        int day,
        String category, {
        required num base,
        int spread = 0,
        int? use,
        bool gstFree = false,
        String note = '',
      }) {
        db.addTransaction(ws, 'expenses', {
          'entry_date': date(year, month, day),
          'expense_category': category,
          'expense_type': gstFree ? 'GST-Free Expense' : 'Non-Capital Expense',
          'amount': money(base, spread),
          'business_use': use ?? expenses[category]!.use,
          'notes': note,
        });
      }

      // Financial year runs 1 Jul .. 30 Jun, so the first half is the previous
      // calendar year and the second half is [taxYear].
      final startYear = taxYear - 1;
      const firstHalf = [7, 8, 9, 10, 11, 12];
      const secondHalf = [1, 2, 3, 4, 5, 6];
      const allMonths = [...firstHalf, ...secondHalf];
      final monthYear = <int, int>{
        for (final m in firstHalf) m: startYear,
        for (final m in secondHalf) m: taxYear,
      };

      // ---- income: consulting every month, service work quarterly -----
      for (final month in allMonths) {
        final year = monthYear[month]!;
        db.addTransaction(ws, 'income', {
          'entry_date': date(year, month, 27 + random.nextInt(3)),
          'income_category': 'Consulting Income',
          'income_type': 'Income with GST',
          'amount': money(6800, 900),
          'notes': random.nextBool() ? 'Retainer — Northline Freight' : '',
        });
      }
      for (final month in [9, 12, 3, 6]) {
        db.addTransaction(ws, 'income', {
          'entry_date': date(monthYear[month]!, month, 18),
          'income_category': 'Service Income',
          'income_type': 'Income with GST',
          'amount': money(1850, 400),
          'notes': 'Onsite network install',
        });
      }

      // ---- the monthly bills ------------------------------------------
      for (final month in allMonths) {
        final year = monthYear[month]!;

        // Home loan: only the interest share of the home office is claimed.
        spend(year, month, 5, 'Interest Expense',
            base: 1450, note: 'Mortgage interest — home-office share');

        spend(year, month, 12, 'Home Office Electricity', base: 175, spread: 85);
        spend(year, month, 9, 'Home Office Internet',
            base: 95, note: 'NBN 100/20');
        spend(year, month, 9, 'Home Office Phone & Mobile', base: 85, spread: 15);
        spend(year, month, 1, 'Bank Fees & Charges',
            base: 12, note: 'Account keeping fee');
        spend(year, month, 3, 'Software Subscriptions',
            base: 39, spread: 20, note: 'IDE + cloud storage');

        // Gas only through the cooler months.
        if (month >= 5 || month <= 8) {
          spend(year, month, 14, 'Home Office Gas', base: 95, spread: 45);
        }

        // The weekly shop, and one takeaway a month.
        spend(year, month, 6, 'Groceries',
            base: 135, spread: 145, gstFree: true, note: 'Weekly shop');
        spend(year, month, 20, 'Groceries',
            base: 110, spread: 130, gstFree: true, note: 'Weekly shop');
        if (random.nextBool()) {
          spend(year, month, 22, 'Takeaway & Meals',
              base: 42, spread: 45, note: 'Dinner — personal');
        }

        // Fuel, most months.
        spend(year, month, 15, 'Fuel', base: 155, spread: 90);

        // Seasonal one-offs.
        if (month == 8) {
          spend(year, month, 21, 'Vehicle Registration & CTP',
              base: 960, gstFree: true);
          spend(year, month, 25, 'Vehicle Insurance', base: 1120);
        }
        if (month == 10) {
          spend(year, month, 30, 'Business Insurance',
              base: 780, note: 'Professional indemnity + contents');
        }
        if (month == 11) {
          // The one work trip of the year.
          spend(year, month, 4, 'Domestic Air Travel', base: 640, note: 'BNE–MEL');
          spend(year, month, 4, 'Accommodation', base: 480, spread: 60);
          spend(year, month, 5, 'Meals While Travelling', base: 165);
          spend(year, month, 16, 'Vehicle Servicing & Repairs', base: 340, spread: 60);
        }
        if (month == 12) {
          spend(year, month, 18, 'Gifts & Entertainment',
              base: 120, spread: 60, note: 'Christmas');
          spend(year, month, 20, 'Donations',
              base: 150, gstFree: true, note: 'Local footy club');
        }
        if (month == 1) {
          spend(year, month, 20, 'Computer Repairs',
              base: 180, note: 'Replaced laptop battery');
        }
        if (month == 2) {
          db.addTransaction(ws, 'expenses', {
            'entry_date': date(year, month, 11),
            'expense_category': 'Computer Hardware',
            'expense_type': 'Capital Expense',
            'amount': 2150.0,
            'business_use': 100,
            'notes': 'Laptop — instant asset write-off',
          });
        }
        if (month == 4) {
          spend(year, month, 8, 'Vehicle Servicing & Repairs', base: 470, spread: 40);
        }

        // Quarterly: rates, water, the accountant, and subcontractors.
        if (month == 9 || month == 12 || month == 3 || month == 6) {
          spend(year, month, 10, 'Council Rates', base: 520, spread: 40, gstFree: true);
          spend(year, month, 11, 'Water & Sewerage',
              base: 310, spread: 45, gstFree: true);
          spend(year, month, 28, 'Accounting & BAS Agent Fees', base: 350);
        }
        if (month == 9 || month == 3) {
          spend(year, month, 19, 'Contractor & Subcontractor Fees',
              base: 1500, note: 'Weekend cabling work');
        }

        // A few small irregulars.
        if (month % 3 == 0) {
          spend(year, month, 23, 'Tolls & Parking', base: 28, spread: 32);
        }
        if (month == 8 || month == 1 || month == 5) {
          spend(year, month, 17, 'Office Supplies', base: 45, spread: 75);
        }
      }

      // A couple of ATO labels so the "other labels" section has something real.
      db.setExtra(ws, '5A', 2, 1240);
      db.setExtra(ws, '7D', 2, 96.5);
      db.setExtra(ws, '1C', 4, 210);
    } finally {
      db.close();
    }
    return path;
  }
}
