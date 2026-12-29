"""BAS tab (BAS sheet): nav, values per period, extras edits, dialogs, exports."""
import os
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication, QDialog

from open_ausbas import bas as bas_mod
from open_ausbas import gui_qt, theme, ui_bas_sheet
from open_ausbas.db import DataFile


class _FakeAmount:
    """Stands in for AmountDialog: accepted, with a fixed value."""
    value_to_return = 0.0

    def __init__(self, *_a, **_k):
        pass

    def exec(self):
        return QDialog.DialogCode.Accepted

    def value(self):
        return float(self.value_to_return)


class _FakePayg:
    values_to_return = {}

    def __init__(self, quarter, t7, t8, t9, t4, direct_5a=0.0, parent=None):
        self.direct_5a = direct_5a

    def exec(self):
        return QDialog.DialogCode.Accepted

    def values(self):
        return dict(self.values_to_return)


class TestBasSheet(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        theme.set_theme("light")
        theme.set_layout("classic")
        theme.set_ui_style("rounded")
        self.tmp = tempfile.mkdtemp()
        self.qbs = os.path.join(self.tmp, "data", "OpenAusBAS.qbs")
        with DataFile(self.qbs, read_only=False) as db:
            ws = db.create_worksheet("Test Co", abn="51824753556", tax_year=2025,
                                     copy_categories=False)
            # Q1 (Jul-Sep 2024): 110 income with GST, 55 expense, wage with PAYG.
            db.add_transaction(ws, "income", {
                "entry_date": "2024-08-01", "income_category": "Sales",
                "income_type": "Income with GST", "amount": 110.0, "notes": ""})
            db.add_transaction(ws, "expenses", {
                "entry_date": "2024-08-02", "expense_category": "Office",
                "expense_type": "Non-Capital Expense", "amount": 55.0,
                "business_use": 100, "notes": ""})
            db.add_transaction(ws, "wages", {
                "entry_date": "2024-08-03", "employee": "Alex", "wage": 800.0,
                "withheld_type": "PAYG Tax Withheld", "withheld": 100.0,
                "superannuation": 0.0, "notes": ""})
            # Q2 (Oct-Dec 2024): 220 income with GST only.
            db.add_transaction(ws, "income", {
                "entry_date": "2024-11-05", "income_category": "Sales",
                "income_type": "Income with GST", "amount": 220.0, "notes": ""})
        self.settings = QSettings(
            os.path.join(self.tmp, "settings.ini"), QSettings.Format.IniFormat)
        patches = [
            patch.object(gui_qt, "_make_settings", lambda: self.settings),
            patch.object(gui_qt.App, "_start_rules_check", lambda self: None),
            patch.object(gui_qt.App, "_start_update_check", lambda self: None),
            patch.object(gui_qt.App, "_mark_data_changed", lambda self: None),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        self.win = gui_qt.App(self.qbs)
        self.win.show()
        self.app.processEvents()
        self.addCleanup(self._close)

    def _close(self):
        try:
            overlay = getattr(self.win, "_tutorial_overlay", None)
            if overlay is not None:
                overlay.skip()
        except Exception:
            pass
        try:
            self.win.db.close()
        except Exception:
            pass
        self.win.close()
        self.app.processEvents()
        self.win.deleteLater()
        self.app.processEvents()

    def _label(self, key, idx=0):
        return self.win.bas_sheet._value_labels[key][idx].text()

    def _stored(self, label, quarter):
        with DataFile(self.qbs) as db:
            ws = db.worksheet(2025, "Test Co")
            return [(r["label"], r["quarter"], r["amount"])
                    for r in db.transactions(ws, "extras")
                    if r["label"] == label and r["quarter"] == quarter]

    # ---- navigation -----------------------------------------------------
    def test_nav_has_no_calculator_tab(self):
        self.assertNotIn("Calculator", self.win.nav_order)
        self.assertNotIn("Calculator", [self.win.tabs.tabText(i)
                                        for i in range(self.win.tabs.count())])
        self.assertFalse(hasattr(self.win, "calc_tab"))
        self.assertIn("BAS", self.win.nav_order)
        self.assertEqual(self.win.nav_order,
                         ["Worksheets", "Categories", "Income", "Expenses",
                          "Wages", "BAS", "Data Health", "Reports"])

    # ---- what the tab shows ---------------------------------------------
    def test_bas_tab_shows_gst_payg_and_summary_fields(self):
        sheet = self.win.bas_sheet
        for key in ("G1", "G2", "G3", "G10", "G11", "1A", "1B", "W1", "W2",
                    "W3", "W4", "W5", "1C", "1D", "1E", "1F", "5A", "5B", "6A",
                    "6B", "7", "7C", "7D", "8A", "8B"):
            self.assertIn(key, sheet._value_labels, key)
        self.assertEqual(sheet.heading.text(), "BAS")
        self.assertEqual([b.text() for b in sheet.period_buttons.values()],
                         ui_bas_sheet.PERIOD_LABELS)
        self.assertEqual(sheet.monthly_btn.text(), "Monthly")
        self.assertEqual(sheet.gst_option.count(), 3)
        self.assertEqual(sheet.form_picker.currentText(), "Show All Options")
        self.assertIn("Business Activity Statement", sheet.side_title.text())
        self.assertIn("Test Co", sheet.side_name.text())
        self.assertIn("Tax Year Summary", sheet.side_sub.text())
        # Annual view: Q1 + Q2 income, the single Q1 expense and wage.
        self.assertEqual(self._label("G1"), "$330.00")
        self.assertEqual(self._label("G11"), "$55.00")
        self.assertEqual(self._label("W1"), "$800.00")
        self.assertEqual(self._label("W5"), "$100.00")
        self.assertEqual(self._label("1A"), "$30.00")

    def test_period_switch_changes_values(self):
        sheet = self.win.bas_sheet
        sheet.period_buttons[1].click()
        self.app.processEvents()
        self.assertEqual(self.win._quarter(), 1)
        self.assertEqual(self._label("G1"), "$110.00")
        self.assertEqual(self._label("W1"), "$800.00")
        self.assertEqual(sheet.side_sub.text(), "Quarter 1 Jul-Sep")
        sheet.period_buttons[2].click()
        self.app.processEvents()
        self.assertEqual(self._label("G1"), "$220.00")
        self.assertEqual(self._label("W1"), "$0.00")
        sheet.period_buttons[0].click()
        self.app.processEvents()
        self.assertIsNone(self.win._quarter())
        self.assertEqual(self._label("G1"), "$330.00")

    def test_payment_strip_follows_nine(self):
        sheet = self.win.bas_sheet
        sheet.period_buttons[1].click()
        self.app.processEvents()
        self.assertEqual(sheet.nine_title.text(), "Amount owing to ATO")
        self.assertEqual(sheet.nine_value.text(), "$105.00")  # 8A 110 - 8B 5
        self.assertIn("9 = 8A - 8B", sheet.workings.text())

    # ---- annual view is read-only ---------------------------------------
    def test_annual_view_is_read_only(self):
        sheet = self.win.bas_sheet
        self.assertIsNone(self.win._quarter())
        self.assertFalse(sheet.edit_hint.isHidden())
        self.assertTrue(sheet._edit_buttons)
        for button in sheet._edit_buttons.values():
            self.assertFalse(button.isEnabled())
        self.assertFalse(sheet.gst_option.isEnabled())

        sheet.period_buttons[1].click()
        self.app.processEvents()
        self.assertTrue(sheet.edit_hint.isHidden())
        for button in sheet._edit_buttons.values():
            self.assertTrue(button.isEnabled())

    # ---- extras edits persist -------------------------------------------
    def test_extras_edit_persists_via_set_extra(self):
        sheet = self.win.bas_sheet
        sheet.period_buttons[2].click()
        self.app.processEvents()
        _FakeAmount.value_to_return = 55.0
        with patch.object(ui_bas_sheet, "AmountDialog", _FakeAmount):
            sheet._edit_key("1C")
        self.app.processEvents()
        self.assertEqual(self._stored("1C", 2), [("1C", 2, 55.0)])
        self.assertEqual(self._label("1C"), "$55.00")
        self.assertEqual(self.win._values(2)["1C"], 55.0)
        # Quarter 1 is untouched.
        self.assertEqual(self._stored("1C", 1), [])

    def test_extras_values_persist_across_reopen(self):
        sheet = self.win.bas_sheet
        sheet.period_buttons[1].click()
        self.app.processEvents()
        _FakeAmount.value_to_return = 12.5
        with patch.object(ui_bas_sheet, "AmountDialog", _FakeAmount):
            sheet._edit_key("7D")
        self.app.processEvents()
        with DataFile(self.qbs) as db:
            ws = db.worksheet(2025, "Test Co")
            self.assertEqual(bas_mod.compute(
                db.transactions(ws, "income"), db.transactions(ws, "expenses"),
                db.transactions(ws, "wages"), db.transactions(ws, "extras"),
                ws.tax_year, 1)["7D"], 12.5)

    def test_payg_settings_write_t_labels_and_drive_5a(self):
        sheet = self.win.bas_sheet
        sheet.period_buttons[1].click()
        self.app.processEvents()
        _FakePayg.values_to_return = {"T7": 240.0, "T8": 0.0, "T9": 100.0, "T4": 3.0}
        with patch.object(ui_bas_sheet, "PaymentSettingsDialog", _FakePayg):
            sheet._edit_key("5A")
        self.app.processEvents()
        self.assertEqual(self._stored("T7", 1), [("T7", 1, 240.0)])
        self.assertEqual(self._stored("T9", 1), [("T9", 1, 100.0)])
        self.assertEqual(self._stored("T4", 1), [("T4", 1, 3.0)])
        # T9 (varied amount) wins over T7 for 5A.
        self.assertEqual(self._label("5A"), "$100.00")

    def test_payg_settings_replace_direct_5a(self):
        with DataFile(self.qbs, read_only=False) as db:
            ws = db.worksheet(2025, "Test Co")
            db.set_extra(ws, "5A", 1, 40.0)
        self.win.bas_sheet.period_buttons[1].click()
        self.app.processEvents()
        self.assertEqual(self._label("5A"), "$40.00")
        _FakePayg.values_to_return = {"T7": 0.0, "T8": 0.0, "T9": 0.0, "T4": 0.0}
        with patch.object(ui_bas_sheet, "PaymentSettingsDialog", _FakePayg):
            self.win.bas_sheet._edit_key("5A")
        self.app.processEvents()
        self.assertEqual(self._stored("5A", 1), [("5A", 1, 0.0)])

    def test_option3_reveals_instalment_and_sets_1a(self):
        sheet = self.win.bas_sheet
        sheet.period_buttons[1].click()
        self.app.processEvents()
        self.assertTrue(sheet._option3_widgets[0].isHidden())
        sheet.gst_option.setCurrentIndex(2)  # Option 3
        self.app.processEvents()
        self.assertEqual(self._stored("gst_option", 1), [("gst_option", 1, 3.0)])
        self.assertFalse(sheet._option3_widgets[0].isHidden())
        _FakeAmount.value_to_return = 75.0
        with patch.object(ui_bas_sheet, "AmountDialog", _FakeAmount):
            sheet._edit_key("G21")
        self.app.processEvents()
        values = self.win._values(1)
        self.assertEqual(values["1A"], 75.0)
        self.assertEqual(values["1B"], 0.0)
        sheet.gst_option.setCurrentIndex(0)  # back to Option 1
        self.app.processEvents()
        self.assertTrue(sheet._option3_widgets[0].isHidden())

    # ---- dialogs and copies ---------------------------------------------
    def test_monthly_dialog_opens_with_twelve_months(self):
        seen = {}

        class Recorder:
            def __init__(self, ws, months, annual, parent=None):
                seen.update(ws=ws, months=months, annual=annual)

            def exec(self):
                return 0

        with patch.object(ui_bas_sheet, "MonthlyDialog", Recorder):
            self.win.bas_sheet.monthly_btn.click()
        self.assertEqual(len(seen["months"]), 12)
        self.assertEqual(seen["months"][0][0], "Jul")
        self.assertEqual(seen["months"][-1][0], "Jun")
        self.assertEqual(seen["annual"]["G1"], 330.0)
        self.assertAlmostEqual(sum(v["G1"] for _n, v in seen["months"]), 330.0)

    def test_monthly_dialog_table_and_year_row(self):
        sheet = self.win.bas_sheet
        db, ws = self.win.db, self.win.ws
        months = bas_mod.monthly(db.transactions(ws, "income"),
                                 db.transactions(ws, "expenses"),
                                 db.transactions(ws, "wages"), ws.tax_year)
        annual = sheet._values or {}
        dlg = ui_bas_sheet.MonthlyDialog(ws, months, bas_mod.compute(
            db.transactions(ws, "income"), db.transactions(ws, "expenses"),
            db.transactions(ws, "wages"), db.transactions(ws, "extras"),
            ws.tax_year, None), parent=sheet)
        self.assertEqual(dlg.table.rowCount(), 13)
        self.assertEqual(dlg.table.item(0, 0).text(), "Jul")
        self.assertEqual(dlg.table.item(1, 0).text(), "Aug")
        self.assertEqual(dlg.table.item(1, 1).text(), "110.00")
        self.assertEqual(dlg.table.item(12, 0).text(), "Year")
        self.assertEqual(dlg.table.item(12, 1).text(), "330.00")
        self.assertTrue(annual)
        dlg.close()

    def test_copy_summary_puts_fields_on_clipboard(self):
        self.win.bas_sheet.period_buttons[1].click()
        self.app.processEvents()
        self.win.bas_sheet.copy_summary()
        text = QApplication.clipboard().text()
        self.assertIn("BAS - Test Co - FY 2024-25 - Q1 Jul-Sep", text)
        self.assertIn("GST on sales (1A): $10.00", text)
        self.assertIn("Amount owing to ATO (9)", text)

    def test_bas_csv_lists_every_field(self):
        values = self.win._values(None)
        lines = ui_bas_sheet.bas_csv(values).strip().splitlines()
        self.assertEqual(lines[0], "Code,Label,Amount")
        self.assertEqual(len(lines), 1 + len(ui_bas_sheet.BAS_ORDER))
        self.assertIn("1A,GST on sales (1A),30.00", lines)

    def test_monthly_matches_quarters_for_transaction_fields(self):
        db = self.win.db
        ws = self.win.ws
        inc = db.transactions(ws, "income")
        exp = db.transactions(ws, "expenses")
        wag = db.transactions(ws, "wages")
        months = bas_mod.monthly(inc, exp, wag, ws.tax_year)
        annual = bas_mod.compute(inc, exp, wag, [], ws.tax_year, None)
        for key in ("G1", "G11", "1A", "1B", "W1", "W2", "W5"):
            total = sum(v[key] for _n, v in months)
            self.assertAlmostEqual(total, annual[key], places=2, msg=key)

    # ---- no worksheet ----------------------------------------------------
    def test_no_worksheet_disables_editing(self):
        self.win.set_active_worksheet(None)
        self.app.processEvents()
        sheet = self.win.bas_sheet
        self.assertEqual(self._label("8A"), "$0.00")
        self.assertFalse(sheet.monthly_btn.isEnabled())
        for button in sheet._edit_buttons.values():
            self.assertFalse(button.isEnabled())


if __name__ == "__main__":
    unittest.main()
