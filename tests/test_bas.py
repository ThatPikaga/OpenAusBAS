#!/usr/bin/env python3
"""Unit tests for the BAS calculator using synthetic rows."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from open_ausbas import bas as bas_mod


def inc(date, itype, amount, gst):
    return {"entry_date": date, "income_type": itype, "amount": amount,
            "nett_gst": round(amount - gst, 2), "gst": gst}


def exp(date, etype, amount, business_use=100, gst=None, business_amount=None):
    if gst is None:
        gst = round(amount / 11, 2)
    if business_amount is None:
        business_amount = round(amount * business_use / 100, 2)
    return {"entry_date": date, "expense_type": etype, "amount": amount,
            "business_use": business_use, "business_amount": business_amount,
            "nett_gst": round(amount - gst, 2), "gst": gst}


def wage(date, wtype, wage, withheld):
    return {"entry_date": date, "withheld_type": wtype, "wage": wage, "withheld": withheld}


class TestBAS(unittest.TestCase):
    def test_income_gst_and_free(self):
        rows = [inc("2024-01-10", "Income with GST", 1100.00, 100.00),
                inc("2024-02-10", "GST-Free Income", 500.00, 0.0),
                inc("2024-03-10", "Export Income", 300.00, 0.0)]
        v = bas_mod.compute(rows, [], [], [], 2024)
        self.assertEqual(v["G1"], 1900.00)
        self.assertEqual(v["G2"], 300.00)
        self.assertEqual(v["G3"], 500.00)
        self.assertEqual(v["1A"], 100.00)

    def test_expense_capital_vs_noncapital(self):
        rows = [exp("2024-01-10", "Non-Capital Expense", 110.00),
                exp("2024-02-10", "Capital Expense", 1100.00),
                exp("2024-03-10", "GST-Free Expense", 110.00, gst=0.0)]
        v = bas_mod.compute([], rows, [], [], 2024)
        self.assertEqual(v["G11"], 110.00)      # non-capital only
        self.assertEqual(v["G10"], 1100.00)     # capital only
        self.assertEqual(v["1B"], 10.00 + 100.00)  # GST-free adds no GST

    def test_business_use_partial(self):
        row = exp("2024-01-10", "Non-Capital Expense", 1100.00, business_use=50)
        v = bas_mod.compute([], [row], [], [], 2024)
        self.assertEqual(v["G11"], 550.00)
        self.assertEqual(v["1B"], 50.00)  # GST 100 scaled by 50% business use

    def test_wages_and_withholding(self):
        rows = [wage("2024-01-10", "PAYG Tax Withheld", 1000.0, 200.0),
                wage("2024-02-10", "Other Amounts Withheld", 500.0, 50.0)]
        v = bas_mod.compute([], [], rows, [], 2024)
        self.assertEqual(v["W1"], 1500.0)
        self.assertEqual(v["W2"], 200.0)
        self.assertEqual(v["W3"], 50.0)
        self.assertEqual(v["W5"], 250.0)

    def test_wages_no_abn_and_withheld_other_buckets(self):
        rows = [wage("2024-01-10", "PAYG Tax Withheld", 1000.0, 100.0),
                wage("2024-02-10", "Withheld No ABN", 600.0, 60.0),
                wage("2024-03-10", "Withheld Other", 400.0, 40.0),
                wage("2024-04-10", "Other Amounts Withheld", 300.0, 30.0)]
        v = bas_mod.compute([], [], rows, [], 2024)
        self.assertEqual(v["W1"], 2300.0)
        self.assertEqual(v["W2"], 100.0)
        self.assertEqual(v["W4"], 60.0)
        self.assertEqual(v["W3"], 70.0)      # Withheld Other + legacy label
        self.assertEqual(v["W5"], 230.0)     # W2 + W3 + W4, each row counted once

    def test_w4_wage_plus_extras_no_double_count(self):
        rows = [wage("2024-01-10", "Withheld No ABN", 600.0, 60.0)]
        extras = [{"label": "W4", "quarter": 3, "amount": 15.0}]
        v = bas_mod.compute([], [], rows, extras, 2024, quarter=3)
        self.assertEqual(v["W4"], 75.0)
        self.assertEqual(v["W5"], 75.0)

    def test_extras_and_totals(self):
        incs = [inc("2024-01-10", "Income with GST", 1100.00, 100.00)]
        exps = [exp("2024-01-11", "Non-Capital Expense", 220.00)]  # GST 20
        exts = [{"label": "5A", "quarter": 3, "amount": 400.0},
                {"label": "5B", "quarter": 3, "amount": 50.0},
                {"label": "1C", "quarter": 3, "amount": 30.0}]
        v = bas_mod.compute(incs, exps, [], exts, 2024, quarter=3)
        self.assertEqual(v["1A"], 100.0)
        self.assertEqual(v["1B"], 20.0)
        self.assertEqual(v["5A"], 400.0)
        self.assertEqual(v["1C"], 30.0)
        self.assertEqual(v["8A"], 530.0)   # 1A + 5A + 1C
        self.assertEqual(v["8B"], 70.0)    # 1B + 5B
        self.assertEqual(v["9"], 460.0)

    def test_refund_when_atos_owes(self):
        exps = [exp("2024-01-11", "Non-Capital Expense", 1100.00)]  # GST 100
        incs = [inc("2024-01-10", "Income with GST", 110.00, 10.00)]
        v = bas_mod.compute(incs, exps, [], [], 2024)
        self.assertEqual(v["9"], 10.0 - 100.0)  # negative => refund

    def test_fuel_tax_credit_direction(self):
        # ATO: 7D is the credit (ATO owes you), 7C is an over-claim (you owe)
        exts = [{"label": "7D", "quarter": 1, "amount": 100.0},
                {"label": "7C", "quarter": 1, "amount": 30.0}]
        v = bas_mod.compute([], [], [], exts, 2024, quarter=1)
        self.assertEqual(v["8B"], 100.0)
        self.assertEqual(v["8A"], 30.0)
        self.assertEqual(v["9"], -70.0)  # net refund of 70

    def test_gst_instalment_option3(self):
        # ATO: option 3 reports G21 (or G23 varied) at 1A, 1B left blank
        incs = [inc("2024-01-10", "Income with GST", 1100.00, 100.00)]
        exps = [exp("2024-01-11", "Non-Capital Expense", 220.00)]
        exts = [{"label": "gst_option", "quarter": 3, "amount": 3.0},
                {"label": "G21", "quarter": 3, "amount": 500.0}]
        v = bas_mod.compute(incs, exps, [], exts, 2024, quarter=3)
        self.assertEqual(v["1A"], 500.0)
        self.assertEqual(v["1B"], 0.0)
        exts.append({"label": "G23", "quarter": 3, "amount": 450.0})
        v = bas_mod.compute(incs, exps, [], exts, 2024, quarter=3)
        self.assertEqual(v["1A"], 450.0)

    def test_payg_instalment_option2(self):
        # ATO: T11 = T1 x T2, written at 5A; T9 (varied) takes precedence
        exts = [{"label": "gst_option", "quarter": 1, "amount": 1.0},
                {"label": "T1", "quarter": 1, "amount": 20000.0},
                {"label": "T2", "quarter": 1, "amount": 4.0}]
        v = bas_mod.compute([], [], [], exts, 2024, quarter=1)
        self.assertEqual(v["5A"], 800.0)
        exts.append({"label": "T9", "quarter": 1, "amount": 600.0})
        v = bas_mod.compute([], [], [], exts, 2024, quarter=1)
        self.assertEqual(v["5A"], 600.0)

    def test_quarters(self):
        self.assertEqual(bas_mod.quarter_of("2023-07-05", 2024), 1)
        self.assertEqual(bas_mod.quarter_of("2023-12-31", 2024), 2)
        self.assertEqual(bas_mod.quarter_of("2024-01-01", 2024), 3)
        self.assertEqual(bas_mod.quarter_of("2024-06-30", 2024), 4)
        self.assertIsNone(bas_mod.quarter_of("2024-07-01", 2024))


if __name__ == "__main__":
    unittest.main(verbosity=2)


class TestBasFixes(unittest.TestCase):
    """Regression tests for the per-quarter refactor."""

    def test_annual_equals_sum_of_quarters(self):
        incs = [inc("2023-08-01", "Income with GST", 1100.00, 100.00),
                inc("2024-08-01", "Income with GST", 5500.00, 500.00)]
        check = bas_mod.annual_check(incs, [], [], [], 2024)
        self.assertTrue(check["ok"])
        self.assertEqual(check["annual"]["G1"], 1100.00)

    def test_mixed_gst_option3_annual(self):
        incs = [inc("2023-08-01", "Income with GST", 1100.00, 100.00)]
        exts = [{"label": "gst_option", "quarter": 1, "amount": 3.0},
                {"label": "G21", "quarter": 1, "amount": 400.0}]
        v = bas_mod.compute(incs, [], [], exts, 2024)
        self.assertEqual(v["1A"], 400.0)
        self.assertEqual(v["1B"], 0.0)

    def test_loose_date_formats(self):
        self.assertEqual(bas_mod.quarter_of("2023-7-5", 2024), 1)
        self.assertEqual(bas_mod.quarter_of("05/07/2023", 2024), 1)
        self.assertIsNone(bas_mod.quarter_of("2023-01-01", 2024))

    def test_data_health_warnings(self):
        rows = [{"id": 7, "entry_date": "2024-01-10", "income_category": "",
                 "income_type": "Income with GST", "amount": -5.0, "gst": 0.0}]
        exps = [exp("2024-01-11", "Non-Capital Expense", 110.0, business_use=0)]
        wags = [{"id": 9, "entry_date": "2024-01-12", "employee": "",
                 "wage": 100.0, "withheld": 10.0}]
        warnings = bas_mod.data_warnings(rows, exps, wags, 2024)
        text = " | ".join(warnings)
        self.assertIn("negative amount", text)
        self.assertIn("0% business use", text)
        self.assertIn("missing category", text)
        self.assertIn("missing employee", text)

    def test_out_of_fy_warning(self):
        incs = [inc("2024-08-01", "Income with GST", 5500.00, 500.00)]
        w = bas_mod.data_warnings(incs, [], [], 2024)
        self.assertTrue(any("outside" in item for item in w))
