"""BAS tab (BAS sheet): nav, values per period, extras edits, dialogs, exports."""
import os
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication, QDialog, QLabel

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
        self.assertTrue(sheet._option3_box.isHidden())
        self.assertFalse(sheet._gst_box.isHidden())
        sheet.gst_option.setCurrentIndex(2)  # Option 3
        self.app.processEvents()
        self.assertEqual(self._stored("gst_option", 1), [("gst_option", 1, 3.0)])
        self.assertFalse(sheet._option3_box.isHidden())
        self.assertTrue(sheet._gst_box.isHidden())
        self.assertEqual(sheet._name_1a.text(), "GST Instalment")
        sheet.opt3_g21.setValue(75.0)
        sheet._save_option3()
        self.app.processEvents()
        self.assertEqual(self._stored("G21", 1), [("G21", 1, 75.0)])
        values = self.win._values(1)
        self.assertEqual(values["1A"], 75.0)
        self.assertEqual(values["1B"], 0.0)
        self.assertEqual(self._label("1A"), "$75.00")
        sheet.gst_option.setCurrentIndex(0)  # back to Option 1
        self.app.processEvents()
        self.assertTrue(sheet._option3_box.isHidden())
        self.assertFalse(sheet._gst_box.isHidden())
        self.assertEqual(sheet._name_1a.text(), "GST on sales")

    def test_option3_annual_view_is_read_only(self):
        sheet = self.win.bas_sheet
        sheet.period_buttons[1].click()
        self.app.processEvents()
        sheet.gst_option.setCurrentIndex(2)
        sheet.opt3_g21.setValue(40.0)
        sheet._save_option3()
        sheet.period_buttons[0].click()
        self.app.processEvents()
        self.assertFalse(sheet._option3_box.isHidden())
        self.assertFalse(sheet.opt3_g21.isEnabled())
        self.assertFalse(sheet.opt3_save.isEnabled())
        self.assertFalse(sheet.opt3_reason.isEnabled())
        self.assertEqual(sheet.opt3_g21.value(), 40.0)

    def test_payg_line_says_when_no_instalment_option_is_set(self):
        sheet = self.win.bas_sheet
        sheet.period_buttons[1].click()
        self.app.processEvents()
        self.assertEqual(sheet._payg_5a[0].text(), "No PAYG instalment set")
        self.assertIn("No PAYG tax instalment option set", sheet._payg_5a[0].toolTip())
        _FakePayg.values_to_return = {"T7": 240.0, "T8": 0.0, "T9": 0.0, "T4": 0.0}
        with patch.object(ui_bas_sheet, "PaymentSettingsDialog", _FakePayg):
            sheet._edit_key("5A")
        self.app.processEvents()
        self.assertEqual(sheet._payg_5a[0].text(), "PAYG Income Tax Instalment")
        sheet.period_buttons[0].click()
        self.app.processEvents()
        self.assertEqual(sheet._payg_5a[0].text(), "Annual PAYG income tax")

    def test_option_labels_match_quickbas(self):
        sheet = self.win.bas_sheet
        self.assertEqual([sheet.gst_option.itemText(i) for i in range(3)], [
            "Option 1: Calculate GST and report quarterly",
            "Option 2: Calculate GST quarterly, report annually",
            "Option 3: Pay GST instalment amount quarterly"])

    def test_option2_hides_gst_lines_and_shows_explanation(self):
        sheet = self.win.bas_sheet
        sheet.period_buttons[1].click()
        self.app.processEvents()
        sheet.gst_option.setCurrentIndex(1)
        self.app.processEvents()
        self.assertTrue(sheet._gst_box.isHidden())
        self.assertFalse(sheet._option2_box.isHidden())
        self.assertTrue(sheet._option3_box.isHidden())
        texts = [lbl.text() for lbl in sheet._option2_box.findChildren(QLabel)]
        self.assertIn("Calculate GST quarterly and report annually", texts)
        self.assertIn("Make sure you tick Option 2 in the GST section of your BAS form.",
                      texts)
        # The summary cards stay on screen.
        self.assertFalse(sheet.owe_card.isHidden())
        self.assertEqual(self._label("G1"), "$110.00")

    def test_option3_reason_codes_and_tooltip(self):
        sheet = self.win.bas_sheet
        self.assertEqual(sheet.opt3_reason.itemText(0), "")
        self.assertEqual([sheet.opt3_reason.itemText(i) for i in range(1, 6)], [
            "22 - Current business structure not continuing",
            "23 - Significant changes in trading conditions",
            "24 - Internal business restructure",
            "25 - Change in legislation or product mix",
            "26 - Financial market change"])
        self.assertEqual(sheet.opt3_reason.toolTip(),
                         "Choose a reason code for varying the GST amount.")

    def test_option3_help_dialog_text(self):
        sheet = self.win.bas_sheet
        seen = []
        with patch.object(ui_bas_sheet.QMessageBox, "information",
                          lambda *a, **k: seen.append(a[2])):
            sheet.opt3_help.click()
        self.assertEqual(seen, [bas_mod.OPTION3_HELP])
        self.assertIn("For Q1: G23 is 25% of estimated annual GST at G22", seen[0])
        self.assertIn("For Q4: G23 is 100% of estimated annual GST at G22 less any "
                      "instalments paid in Q1 - Q3", seen[0])

    def test_option3_varied_amount_auto_from_g22(self):
        sheet = self.win.bas_sheet
        for q in (1, 2):
            sheet.period_buttons[q].click()
            self.app.processEvents()
            sheet.gst_option.setCurrentIndex(2)
            sheet.opt3_g22.setValue(1000.0)
            sheet.opt3_g23.setValue(0.0)
            sheet._save_option3()
            self.app.processEvents()
        # Q1: 25% of 1000. Q2: 50% of 1000 less the Q1 instalment of 250.
        self.assertEqual(self.win._values(1)["G23"], 250.0)
        self.assertEqual(self.win._values(1)["1A"], 250.0)
        self.assertEqual(self.win._values(2)["1A"], 250.0)
        sheet.period_buttons[2].click()
        self.app.processEvents()
        self.assertIn("worked out from G22", sheet.opt3_note.text())
        # An explicit G23 wins over the formula.
        sheet.opt3_g23.setValue(400.0)
        sheet._save_option3()
        self.app.processEvents()
        self.assertEqual(self.win._values(2)["1A"], 400.0)
        self.assertEqual(self._stored("G23", 2), [("G23", 2, 400.0)])

    def test_option3_warns_when_g21_and_g22_both_set(self):
        sheet = self.win.bas_sheet
        sheet.period_buttons[1].click()
        self.app.processEvents()
        sheet.gst_option.setCurrentIndex(2)
        self.app.processEvents()
        self.assertTrue(sheet.opt3_note.isHidden())
        sheet.opt3_g21.setValue(100.0)
        sheet.opt3_g22.setValue(500.0)
        self.app.processEvents()
        self.assertFalse(sheet.opt3_note.isHidden())
        self.assertIn("G21 and G22 or G23 are both set", sheet.opt3_note.text())

    # ---- BAS form picker and field visibility ----------------------------
    def _pick_form(self, code):
        sheet = self.win.bas_sheet
        sheet.form_picker.setCurrentIndex(sheet.form_picker.findData(code))
        self.app.processEvents()

    def _shown(self, token):
        sheet = self.win.bas_sheet
        widgets = sheet._field_widgets[token]
        return all(not w.isHidden() for w in widgets)

    def test_form_picker_lists_exact_choices(self):
        picker = self.win.bas_sheet.form_picker
        self.assertEqual([picker.itemText(i) for i in range(picker.count())], [
            "Show All Options", "Simpler BAS", "Form A", "Form C", "Form D",
            "Form F", "Form U", "Form V", "Form W", "Form X"])
        self.assertEqual(picker.currentText(), "Show All Options")

    def test_show_all_shows_every_optional_field(self):
        self.win.bas_sheet.period_buttons[1].click()
        self.app.processEvents()
        for token in ("W1", "W5", "4", "1C", "1E", "5A", "6A", "7", "7C",
                      "1D", "1F", "5B", "6B", "7D"):
            self.assertTrue(self._shown(token), token)

    def test_simpler_form_hides_wages_and_owe_fields(self):
        sheet = self.win.bas_sheet
        sheet.period_buttons[1].click()
        self._pick_form("simpler")
        for token in ("W1", "W5", "4", "1C", "5A", "5B", "7C", "7D"):
            self.assertFalse(self._shown(token), token)
        self.assertTrue(sheet._field_widgets["W5"][0].isHidden())
        # 1A, 1B and the PAYG line 5A stay on the sheet.
        self.assertFalse(sheet._value_labels["1A"][0].isHidden())
        self.assertFalse(sheet._payg_5a[2].isHidden())

    def test_form_a_and_c_field_sets(self):
        sheet = self.win.bas_sheet
        sheet.period_buttons[1].click()
        self._pick_form("A")
        for token in ("W1", "W2", "4", "5A", "5B", "7"):
            self.assertTrue(self._shown(token), token)
        for token in ("1C", "1E", "6A", "1D", "7C", "7D"):
            self.assertFalse(self._shown(token), token)
        self._pick_form("C")
        for token in ("1C", "1E", "4", "5A", "6A", "7", "1D", "1F", "5B", "6B"):
            self.assertTrue(self._shown(token), token)
        for token in ("7C", "7D"):
            self.assertFalse(self._shown(token), token)

    def test_form_choice_is_saved_and_restored_on_reopen(self):
        self._pick_form("U")
        with DataFile(self.qbs) as db:
            ws = db.worksheet(2025, "Test Co")
            self.assertEqual(bas_mod.form_for(db.transactions(ws, "extras")), "U")
        self.assertEqual(self._stored(bas_mod.FORM_LABEL, 0),
                         [(bas_mod.FORM_LABEL, 0, float(bas_mod.FORM_CODES.index("U")))])
        win2 = gui_qt.App(self.qbs)
        win2.show()
        self.app.processEvents()
        try:
            self.assertEqual(win2.bas_sheet.form_picker.currentData(), "U")
            self.assertFalse(win2.bas_sheet._field_widgets["7C"][0].isHidden())
        finally:
            win2.db.close()
            win2.close()
            self.app.processEvents()
            win2.deleteLater()
            self.app.processEvents()

    def test_hidden_fields_with_values_are_flagged_not_dropped(self):
        with DataFile(self.qbs, read_only=False) as db:
            ws = db.worksheet(2025, "Test Co")
            db.set_extra(ws, "7C", 1, 12.0)
        sheet = self.win.bas_sheet
        sheet.period_buttons[1].click()
        self._pick_form("simpler")
        self.assertFalse(sheet.form_note.isHidden())
        self.assertIn("7C $12.00", sheet.form_note.text())
        # Still counted in the totals: 8A = 1A 10 + W5 100 (form 4) + 7C 12.
        self.assertEqual(self._label("8A"), "$122.00")
        self._pick_form("all")
        self.assertTrue(sheet.form_note.isHidden())

    def test_form_choice_is_per_worksheet(self):
        with DataFile(self.qbs, read_only=False) as db:
            db.create_worksheet("Other Co", abn="", tax_year=2025,
                                copy_categories=False)
        self._pick_form("D")
        with DataFile(self.qbs) as db:
            ws = db.worksheet(2025, "Other Co")
            self.assertEqual(bas_mod.form_for(db.transactions(ws, "extras")), "all")
        self.assertEqual(self.win.bas_sheet.form_picker.currentData(), "D")

    def test_export_pdf_uses_selected_form_and_quarter(self):
        self._pick_form("W")
        self.win.bas_sheet.period_buttons[1].click()
        self.app.processEvents()
        seen = {}

        def fake_pdf(ws, values, quarter=None, form=None, gst_options=None,
                     payg_set=None, path=None):
            seen.update(form=form, quarter=quarter, gst=gst_options,
                        payg=payg_set, path=path)
            return path

        out = os.path.join(self.tmp, "bas.pdf")
        with patch.object(gui_qt, "pdf_mod") as mod, \
                patch.object(self.win, "_asksave", lambda *a: out):
            mod.bas_pdf.side_effect = fake_pdf
            self.win._export_bas_pdf()
        self.assertEqual(seen["form"], "W")
        self.assertEqual(seen["quarter"], 1)
        self.assertEqual(seen["gst"], [1])
        self.assertTrue(seen["path"].endswith("bas.pdf"))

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

    def test_monthly_dialog_tabs_and_cards(self):
        sheet = self.win.bas_sheet
        db, ws = self.win.db, self.win.ws
        months = bas_mod.monthly(db.transactions(ws, "income"),
                                 db.transactions(ws, "expenses"),
                                 db.transactions(ws, "wages"), ws.tax_year)
        dlg = ui_bas_sheet.MonthlyDialog(ws, months, None, parent=sheet)
        self.assertEqual([b.text() for b in dlg.month_buttons],
                         ["Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
                          "Jan", "Feb", "Mar", "Apr", "May", "Jun"])
        self.assertEqual(dlg.gst_title.text(), "GST Summary for July")
        self.assertEqual(dlg.payg_title.text(), "PAYG Withholding for July")
        dlg.select_month(1)
        self.assertEqual(dlg.gst_title.text(), "GST Summary for August")
        self.assertEqual(dlg.payg_title.text(), "PAYG Withholding for August")
        self.assertEqual(dlg._value_labels["G1"].text(), "$110.00")
        # Income rows are stored GST-inclusive, so G1 does include GST.
        self.assertEqual(dlg._value_labels["INC"].text(), "Yes")
        self.assertEqual(dlg._value_labels["W1"].text(), "$800.00")
        self.assertEqual(dlg._value_labels["W5"].text(), "$100.00")
        self.assertEqual(dlg._value_labels["1A"].text(), "$10.00")
        dlg.close()

    def test_monthly_export_writes_selected_month(self):
        sheet = self.win.bas_sheet
        db, ws = self.win.db, self.win.ws
        months = bas_mod.monthly(db.transactions(ws, "income"),
                                 db.transactions(ws, "expenses"),
                                 db.transactions(ws, "wages"), ws.tax_year)
        dlg = ui_bas_sheet.MonthlyDialog(ws, months, None, parent=sheet)
        dlg.select_month(1)
        out = os.path.join(self.tmp, "aug.pdf")
        seen = {}
        with patch.object(ui_bas_sheet.file_dialog, "get_save_file_name",
                          lambda *a, **k: out), \
                patch.object(ui_bas_sheet.pdf_mod, "monthly_pdf",
                             lambda ws_, month, vals, path: seen.update(
                                 month=month, vals=vals, path=path)):
            dlg._export_pdf()
        dlg.close()
        self.assertEqual(seen["month"], "August")
        self.assertEqual(seen["vals"]["G1"], 110.0)
        self.assertEqual(seen["path"], out)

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
