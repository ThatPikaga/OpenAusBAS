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


def inc_row(date, itype, amount, gst):
    return inc(date, itype, amount, gst)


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



class TestBasForms(unittest.TestCase):
    """BAS form profiles, GST option 3 instalments and per-worksheet settings."""

    def test_form_field_sets(self):
        shows = bas_mod.form_shows
        self.assertTrue(all(shows("all", t) for t in
                            ("W1", "W5", "4", "1C", "1E", "5A", "6A", "7", "7C",
                             "1D", "1F", "5B", "6B", "7D")))
        # Simpler BAS and Form D: GST, PAYG 5A, 1A, 1B only.
        for form in ("simpler", "D"):
            self.assertFalse(any(shows(form, t) for t in
                                 ("W1", "4", "1C", "5A", "7", "7C", "7D")), form)
        self.assertEqual(sorted(t for t in bas_mod.FORM_FIELDS["A"]),
                         sorted(["W1", "W2", "W4", "W3", "W5", "4", "5A", "5B", "7"]))
        self.assertFalse(shows("C", "7C") or shows("C", "7D"))
        self.assertTrue(shows("C", "7") and shows("C", "6A") and shows("C", "1E"))
        self.assertFalse(shows("V", "7"))
        self.assertTrue(shows("V", "7C") and shows("V", "7D"))
        self.assertEqual({t for t in bas_mod.FORM_FIELDS["W"]}, {"7C", "7D"})
        self.assertEqual(bas_mod.FORM_FIELDS["X"],
                         frozenset(["W1", "W2", "W4", "W3", "W5", "4", "7C", "7D"]))
        self.assertFalse(bas_mod.form_has_wages("simpler"))
        self.assertFalse(bas_mod.form_has_wages("W"))
        self.assertTrue(bas_mod.form_has_wages("F"))
        # 1A and 1B are on every form.
        for form in bas_mod.FORM_CODES:
            self.assertTrue(shows(form, "1A") and shows(form, "1B"), form)

    def test_form_choices_are_the_quickbas_list(self):
        self.assertEqual([name for _c, name in bas_mod.FORM_CHOICES], [
            "Show All Options", "Simpler BAS", "Form A", "Form C", "Form D",
            "Form F", "Form U", "Form V", "Form W", "Form X"])
        self.assertEqual(bas_mod.form_for([]), "all")

    def test_hidden_values_lists_only_hidden_non_zero_fields(self):
        vals = {"W1": 800.0, "W5": 0.0, "7C": 12.0, "5A": 300.0, "1A": 10.0}
        hidden = bas_mod.hidden_values("simpler", vals)
        self.assertIn(("7C", 12.0), hidden)
        self.assertIn(("W1", 800.0), hidden)
        self.assertNotIn("5A", [t for t, _a in hidden])   # PAYG line always shown
        self.assertNotIn("4", [t for t, _a in hidden])    # same amount as W5
        self.assertEqual(bas_mod.hidden_values("all", vals), [])

    def test_form_is_stored_in_extras_quarter_zero(self):
        extras = [{"label": bas_mod.FORM_LABEL, "quarter": 0,
                   "amount": float(bas_mod.FORM_CODES.index("X"))}]
        self.assertEqual(bas_mod.form_for(extras), "X")
        # Quarter 0 never adds into a quarter or the year.
        rows = [inc_row("2023-08-01", "Income with GST", 1100.00, 100.00)]
        v = bas_mod.compute(rows, [], [], extras, 2024, None)
        self.assertEqual(v["G1"], 1100.0)

    def test_option3_instalment_uses_g23_then_g22_then_g21(self):
        ex = [{"label": "gst_option", "quarter": 1, "amount": 3.0},
              {"label": "G21", "quarter": 1, "amount": 100.0}]
        self.assertEqual(bas_mod.gst_instalment(ex, 1), 100.0)
        ex.append({"label": "G22", "quarter": 1, "amount": 1000.0})
        self.assertEqual(bas_mod.gst_instalment(ex, 1), 250.0)
        ex.append({"label": "G23", "quarter": 1, "amount": 300.0})
        self.assertEqual(bas_mod.gst_instalment(ex, 1), 300.0)
        v = bas_mod.compute([], [], [], ex, 2024, 1)
        self.assertEqual((v["1A"], v["1B"], v["G23"]), (300.0, 0.0, 300.0))

    def test_auto_varied_amount_formula_per_quarter(self):
        ex = []
        for q in (1, 2, 3, 4):
            ex += [{"label": "gst_option", "quarter": q, "amount": 3.0},
                   {"label": "G22", "quarter": q, "amount": 1000.0}]
        # 25%, then 50%/75%/100% less the instalments already paid.
        self.assertEqual([bas_mod.gst_instalment(ex, q) for q in (1, 2, 3, 4)],
                         [250.0, 250.0, 250.0, 250.0])
        ex.append({"label": "G23", "quarter": 3, "amount": 600.0})
        self.assertEqual([bas_mod.gst_instalment(ex, q) for q in (1, 2, 3, 4)],
                         [250.0, 250.0, 600.0, 0.0])  # Q4 is never negative

    def test_auto_formula_ignores_quarters_not_on_option_3(self):
        ex = [{"label": "gst_option", "quarter": 2, "amount": 3.0},
              {"label": "G22", "quarter": 2, "amount": 1000.0},
              {"label": "G21", "quarter": 1, "amount": 900.0}]  # Q1 is option 1
        self.assertEqual(bas_mod.gst_instalment(ex, 2), 500.0)

    def test_gst_options_used_and_export_settings(self):
        ex = [{"label": "gst_option", "quarter": 1, "amount": 1.0},
              {"label": "gst_option", "quarter": 2, "amount": 2.0},
              {"label": "gst_option", "quarter": 3, "amount": 3.0},
              {"label": bas_mod.FORM_LABEL, "quarter": 0, "amount": 2.0}]
        self.assertEqual(bas_mod.gst_options_used(ex, 2), [2])
        self.assertEqual(bas_mod.gst_options_used(ex), [1, 2, 3])
        settings = bas_mod.export_settings(ex, 3)
        self.assertEqual(settings["form"], "A")
        self.assertEqual(settings["gst_options"], [3])
        self.assertFalse(bas_mod.export_settings(ex, 1)["payg_set"])

    def test_payg_option_set_for_quarters(self):
        ex = [{"label": "T7", "quarter": 1, "amount": 240.0}]
        self.assertTrue(bas_mod.payg_option_set(ex, 1))
        self.assertFalse(bas_mod.payg_option_set(ex, 2))
        self.assertTrue(bas_mod.payg_option_set(
            [{"label": "5A", "quarter": 4, "amount": 1.0}], 4))

    def test_monthly_names_and_order(self):
        self.assertEqual(bas_mod.MONTH_FULL[0], "July")
        self.assertEqual(bas_mod.MONTH_FULL[5], "December")
        self.assertEqual(bas_mod.MONTH_FULL[-1], "June")
        months = bas_mod.monthly([inc_row("2024-12-03", "Income with GST", 110.0, 10.0)],
                                 [], [], 2025)
        self.assertEqual([m for m, _v in months][5], "Dec")
        self.assertEqual(months[5][1]["G1"], 110.0)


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
