"""Income, Expenses and Wages tabs: filters, footer, sort, batch edit, exports.

Pure helpers are tested directly. The window tests drive the real widgets
offscreen: clicks, selections and double-clicks go through the same signals a
user would trigger.
"""
import csv
import os
import shutil
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QDate, QItemSelectionModel, QSettings, Qt  # noqa: E402
from PySide6.QtWidgets import QApplication, QHeaderView, QLabel, QPushButton  # noqa: E402

from open_ausbas import bas as bas_mod  # noqa: E402
from open_ausbas import gui_qt, paths, theme  # noqa: E402
from open_ausbas import ui_records as ur  # noqa: E402
from open_ausbas.db import DataFile  # noqa: E402

YES = gui_qt.QMessageBox.StandardButton.Yes


class TestRecordsHelpers(unittest.TestCase):
    def test_wages_split_matches_bas_compute(self):
        rows = [
            {"id": 1, "entry_date": "2024-07-12", "employee": "A", "wage": 800.0,
             "withheld_type": "PAYG Tax Withheld", "withheld": 150.0, "superannuation": 90.0},
            {"id": 2, "entry_date": "2024-07-12", "employee": "B", "wage": 900.0,
             "withheld_type": "Other Amounts Withheld", "withheld": 40.0, "superannuation": 0.0},
        ]
        totals = bas_mod.compute([], [], rows, [], 2025, 1)
        shown = [ur.wages_display(r) for r in rows]
        payg = sum(ur._num(s[3]) for s in shown)
        other = sum(ur._num(s[5]) for s in shown)
        self.assertAlmostEqual(payg, totals["W2"])
        self.assertAlmostEqual(other, totals["W3"])
        self.assertEqual(ur.HEADERS["wages"][:3], ["Date", "Employee", "Total Wages"])
        self.assertEqual(shown[0][6], "150.00")        # Total Amount Withheld
        self.assertEqual(shown[0][7], "90.00")         # Super
        self.assertEqual(shown[0][1], "A")

    def test_wages_no_abn_and_legacy_withheld_mapping(self):
        self.assertEqual(
            ur.WITHHELD_TYPES,
            ["PAYG Tax Withheld", "Withheld No ABN", "Withheld Other"])
        rows = [
            {"id": 1, "entry_date": "2024-08-01", "employee": "A", "wage": 800.0,
             "withheld_type": "PAYG Tax Withheld", "withheld": 100.0,
             "superannuation": 0.0},
            {"id": 2, "entry_date": "2024-08-01", "employee": "B", "wage": 500.0,
             "withheld_type": "Withheld No ABN", "withheld": 20.0,
             "superannuation": 0.0},
            {"id": 3, "entry_date": "2024-08-01", "employee": "C", "wage": 400.0,
             "withheld_type": "Withheld Other", "withheld": 30.0,
             "superannuation": 0.0},
            {"id": 4, "entry_date": "2024-08-01", "employee": "D", "wage": 300.0,
             "withheld_type": "Other Amounts Withheld", "withheld": 40.0,
             "superannuation": 0.0},
        ]
        totals = bas_mod.compute([], [], rows, [], 2025, 1)
        self.assertEqual(totals["W2"], 100.0)
        self.assertEqual(totals["W4"], 20.0)
        self.assertEqual(totals["W3"], 70.0)      # Withheld Other + legacy label
        self.assertEqual(totals["W5"], 190.0)
        shown = [ur.wages_display(r) for r in rows]
        self.assertEqual([s[3] for s in shown], ["100.00", "0.00", "0.00", "0.00"])
        self.assertEqual([s[4] for s in shown], ["0.00", "20.00", "0.00", "0.00"])
        self.assertEqual([s[5] for s in shown], ["0.00", "0.00", "30.00", "40.00"])
        self.assertEqual([s[6] for s in shown], ["100.00", "20.00", "30.00", "40.00"])
        self.assertAlmostEqual(sum(ur._num(s[4]) for s in shown), totals["W4"])

    def test_filters_period_category_and_hide_mode(self):
        rows = [
            {"id": 1, "entry_date": "2024-07-05", "income_category": "Sales",
             "income_type": "Income with GST", "amount": 110, "notes": "July"},
            {"id": 2, "entry_date": "2024-10-03", "income_category": "Grants",
             "income_type": "GST-Free Income", "amount": 200, "notes": "Grant Q2"},
        ]
        q1 = ur.filter_rows("income", rows, 2025, quarter=1)
        self.assertEqual([r["id"] for r in q1], [1])
        cat = ur.filter_rows("income", rows, 2025, category="Grants")
        self.assertEqual([r["id"] for r in cat], [2])
        # Search alone highlights and keeps every row; hide mode narrows.
        self.assertEqual(len(ur.filter_rows("income", rows, 2025, needle="grant")), 2)
        hidden = ur.filter_rows("income", rows, 2025, needle="grant", hide_others=True)
        self.assertEqual([r["id"] for r in hidden], [2])
        self.assertEqual(ur.cell_hits("income", rows[1], "grant"), {1, 8})

    def test_sort_and_footer_totals(self):
        rows = [
            {"id": 1, "entry_date": "2024-07-05", "income_category": "Sales",
             "income_type": "Income with GST", "amount": 1000, "notes": "a"},
            {"id": 2, "entry_date": "2024-08-10", "income_category": "Sales",
             "income_type": "Income with GST", "amount": 500, "notes": "b"},
            {"id": 3, "entry_date": "2024-10-03", "income_category": "Grants",
             "income_type": "GST-Free Income", "amount": 200, "notes": "c"},
        ]
        asc = ur.sort_rows("income", rows, 5, descending=False)
        self.assertEqual([r["id"] for r in asc], [3, 2, 1])
        desc = ur.sort_rows("income", rows, 5, descending=True)
        self.assertEqual([r["id"] for r in desc], [1, 2, 3])
        by_name = ur.sort_rows("income", rows, 1)
        self.assertEqual([r["id"] for r in by_name], [3, 1, 2])   # Grants before Sales
        cells = ur.footer_cells("income", rows, "TOTAL")
        self.assertEqual(cells[0], "TOTAL")
        self.assertEqual(cells[1], "ITEMS: 3")
        self.assertEqual(cells[5], "1,700.00")          # Income Total
        self.assertEqual(cells[2], "1,500.00")          # Income with GST

    def test_batch_payload_leaves_blank_fields_out(self):
        base = {"id": 9, "entry_date": "2024-07-05", "income_category": "Sales",
                "income_type": "Income with GST", "amount": 110.0, "notes": "keep"}
        values = ur.EntryValues(category="Grants")   # everything else blank
        self.assertEqual(ur.build_payload("income", values, base), {"income_category": "Grants"})

    def test_expense_exclusive_of_gst_adds_gst_and_mixed_needs_total(self):
        base = {"expense_type": "Non-Capital Expense"}
        v = ur.EntryValues(total=100.0, includes_gst=False)
        self.assertEqual(ur.build_payload("expenses", v, base, 0.10)["amount"], 110.0)
        gst_free = ur.build_payload("expenses", ur.EntryValues(
            total=100.0, includes_gst=False, kind_type="GST-Free Expense"), base, 0.10)
        self.assertEqual(gst_free["amount"], 100.0)
        with self.assertRaises(ValueError):
            ur.build_payload("expenses", ur.EntryValues(includes_gst=False), base, 0.10)

    def test_entry_error_names_missing_field(self):
        self.assertIn("category", ur.entry_error("income", ur.EntryValues(
            kind_type="Income with GST", total=5)))
        self.assertIsNone(ur.entry_error("income", ur.EntryValues(
            category="Sales", kind_type="Income with GST", total=5)))
        self.assertIn("total", ur.entry_error("wages", ur.EntryValues(
            category="Alex", kind_type="PAYG Tax Withheld")))

    def test_export_text_delimiters_and_totals(self):
        rows = [{"id": 1, "entry_date": "2024-07-05", "income_category": "Sales",
                 "income_type": "Income with GST", "amount": 110.0, "nett_gst": 100.0,
                 "gst": 10.0, "notes": "a\tb"}]
        tsv = ur.export_text("income", rows, tsv=True)
        lines = tsv.strip("\n").split("\n")
        self.assertEqual(lines[0].split("\t")[0], "Date")
        self.assertTrue(lines[1].startswith("05 Jul 2024") or lines[1].startswith("5 Jul 2024"))
        self.assertTrue(lines[-1].startswith("Totals"))
        csv_text = ur.export_text("income", rows)
        self.assertIn(",", csv_text.split("\n")[0])


class TestRecordsWindow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        theme.set_theme("light")
        theme.set_layout("classic")
        theme.set_ui_style("rounded")
        self.tmp = tempfile.mkdtemp(prefix="openausbas-records-")
        self._old_root = paths._ROOT
        paths._ROOT = self.tmp
        self.qbs = os.path.join(self.tmp, "data", "OpenAusBAS.qbs")
        self.settings = QSettings(
            os.path.join(self.tmp, "settings.ini"), QSettings.Format.IniFormat)
        self._patches = [
            patch.object(gui_qt, "_make_settings", lambda: self.settings),
            patch.object(gui_qt.App, "_start_rules_check", lambda self: None),
            patch.object(gui_qt.App, "_start_update_check", lambda self: None),
            patch.object(gui_qt.App, "_mark_data_changed", lambda self: None),
        ]
        for p in self._patches:
            p.start()
            self.addCleanup(p.stop)
        self.win = None

    def tearDown(self):
        if self.win is not None:
            try:
                self.win.db.close()
            except Exception:
                pass
            self.win.close()
            self.win.deleteLater()
        self.app.processEvents()
        self.settings.sync()
        paths._ROOT = self._old_root
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _open(self):
        with DataFile(self.qbs, read_only=False) as db:
            ws = db.create_worksheet("Alpha", abn="51824753556", tax_year=2025,
                                     copy_categories=False)
            for name, ctype in (("Sales", "INCOME"), ("Grants", "INCOME"),
                                ("Office", "EXPENSE")):
                db.add_category(ws, {"category": name, "category_type": ctype,
                                     "includes_gst": "Yes", "business_use": 100})
            db.add_transaction(ws, "income", {
                "entry_date": "2024-07-05", "income_category": "Sales",
                "income_type": "Income with GST", "amount": 1000.0, "notes": "July sale"})
            db.add_transaction(ws, "income", {
                "entry_date": "2024-08-10", "income_category": "Sales",
                "income_type": "Income with GST", "amount": 500.0, "notes": "Aug"})
            db.add_transaction(ws, "income", {
                "entry_date": "2024-10-03", "income_category": "Grants",
                "income_type": "GST-Free Income", "amount": 200.0, "notes": "Grant Q2"})
            db.add_transaction(ws, "expenses", {
                "entry_date": "2024-07-20", "expense_category": "Office",
                "expense_type": "Non-Capital Expense", "amount": 110.0,
                "business_use": 100, "notes": "paper"})
            db.add_transaction(ws, "expenses", {
                "entry_date": "2024-09-01", "expense_category": "Office",
                "expense_type": "Non-Capital Expense", "amount": 55.0,
                "business_use": 50, "notes": "phone"})
            db.add_transaction(ws, "wages", {
                "entry_date": "2024-07-12", "employee": "Alex", "wage": 800.0,
                "withheld_type": "PAYG Tax Withheld", "withheld": 150.0,
                "superannuation": 90.0, "notes": "fortnight"})
            db.add_transaction(ws, "wages", {
                "entry_date": "2024-07-12", "employee": "Bo", "wage": 900.0,
                "withheld_type": "Other Amounts Withheld", "withheld": 40.0,
                "superannuation": 0.0, "notes": "casual"})
        win = gui_qt.App(self.qbs)
        win.cloud_status_info = lambda: {
            "available": False, "configured": False, "connected": False,
            "email": None, "detail": "unavailable in test"}
        win.show()
        self.app.processEvents()
        self.win = win
        return win

    def _select(self, kind, indexes):
        t = self.win.tables[kind][0]
        t.clearSelection()
        sm = t.selectionModel()
        flags = QItemSelectionModel.SelectionFlag.Select | QItemSelectionModel.SelectionFlag.Rows
        for r in indexes:
            sm.select(t.model().index(r, 0), flags)
        self.app.processEvents()

    def _visible(self, kind):
        t = self.win.tables[kind][0]
        return [[t.item(i, j).text() for j in range(t.columnCount())]
                for i in range(t.rowCount())]

    def _footer(self, kind):
        f = self.win.records[kind].footer
        return [f.item(0, j).text() if f.item(0, j) else "" for j in range(f.columnCount())]

    def _ids(self, kind):
        return sorted(r["id"] for r in self.win.db.transactions(self.win.ws, kind))

    # ---- filters, footer and highlight -------------------------------------
    def test_period_category_and_footer_totals(self):
        win = self._open()
        view = win.records["income"]
        self.assertEqual(len(self._visible("income")), 3)
        self.assertEqual(self._footer("income")[0:2], ["TOTAL", "ITEMS: 3"])
        self.assertEqual(self._footer("income")[5], "1,700.00")

        win.filter_boxes["income"].setCurrentIndex(1)            # Q1
        self.app.processEvents()
        self.assertEqual(len(self._visible("income")), 2)
        self.assertEqual(self._footer("income")[5], "1,500.00")

        win.filter_boxes["income"].setCurrentIndex(2)            # Q2
        view.category.setCurrentIndex(view.category.findData("Grants"))
        self.app.processEvents()
        self.assertEqual(self._visible("income")[0][1], "Grants")
        self.assertEqual(self._footer("income")[5], "200.00")

    def test_search_highlights_then_filter_hides(self):
        win = self._open()
        view = win.records["income"]
        win.search_boxes["income"].setText("grant")
        self.app.processEvents()
        self.assertEqual(len(self._visible("income")), 3)        # highlight keeps rows
        self.assertEqual(self._footer("income")[0], "TOTAL")
        self.assertEqual(self._footer("income")[5], "1,700.00")  # totals of full list
        t = win.tables["income"][0]
        self.assertEqual(t.item(2, 1).background().color().name(),
                         ur.HIGHLIGHT_LIGHT[0].lower())
        self.assertEqual(t.item(0, 1).background().style(), Qt.BrushStyle.NoBrush)

        view.filter_btn.setChecked(True)
        self.app.processEvents()
        self.assertEqual(len(self._visible("income")), 1)
        self.assertEqual(self._footer("income")[0], "FILTERED")
        self.assertEqual(self._footer("income")[1], "ITEMS: 1")
        self.assertEqual(self._footer("income")[5], "200.00")

        view.search.clear()
        self.app.processEvents()
        self.assertEqual(self._footer("income")[0], "TOTAL")

    def test_wages_columns_and_split(self):
        win = self._open()
        self.assertEqual(
            [win.tables["wages"][0].horizontalHeaderItem(i).text() for i in range(9)],
            ["Date", "Employee", "Total Wages", "PAYG Tax Withheld", "Withheld No ABN",
             "Withheld Other", "Total Amount Withheld", "Super", "Notes"])
        rows = {r[1]: r for r in self._visible("wages")}
        self.assertEqual(rows["Alex"][3], "150.00")
        self.assertEqual(rows["Alex"][5], "0.00")
        self.assertEqual(rows["Bo"][5], "40.00")
        self.assertEqual(rows["Bo"][6], "40.00")
        self.assertEqual(self._footer("wages")[2], "1,700.00")

    # ---- sort ---------------------------------------------------------------
    def test_header_click_sorts_then_toggles(self):
        win = self._open()
        header = win.tables["income"][0].horizontalHeader()
        header.sectionClicked.emit(2)                            # Income with GST
        self.app.processEvents()
        values = [row[2] for row in self._visible("income")]
        self.assertEqual(values, ["0.00", "500.00", "1,000.00"])
        header.sectionClicked.emit(2)
        self.app.processEvents()
        values = [row[2] for row in self._visible("income")]
        self.assertEqual(values, ["1,000.00", "500.00", "0.00"])

    # ---- selection, panel modes and edits ----------------------------------
    def test_single_click_edit_mode_and_cancel(self):
        win = self._open()
        panel = win.entry_panels["income"]
        self.assertEqual(panel.mode, "new")
        self._select("income", [1])
        self.assertEqual(panel.mode, "edit")
        self.assertEqual(panel.title.text(), "Edit")
        self.assertEqual(panel.subtitle.text(), "Modify this highlighted transaction")
        self.assertEqual(panel.fields["notes"].text(), "Aug")
        self.assertEqual(panel.delete_btn.text(), "Delete This Entry")
        self.assertEqual(panel.cancel_btn.text(), "Cancel")
        panel.cancel_btn.click()
        self.app.processEvents()
        self.assertEqual(panel.mode, "new")
        self.assertEqual(win.records["income"].selected_ids(), [])

    def test_double_click_edit_updates_single_entry(self):
        win = self._open()
        t = win.tables["income"][0]
        self._select("income", [0])
        t.doubleClicked.emit(t.model().index(0, 0))
        self.app.processEvents()
        panel = win.entry_panels["income"]
        self.assertEqual(panel.mode, "edit")
        panel.fields["total"].setValue(1200.0)
        panel.add_btn.click()
        self.app.processEvents()
        july = next(r for r in win.db.transactions(win.ws, "income")
                    if r["entry_date"] == "2024-07-05")
        self.assertEqual(july["amount"], 1200.0)
        self.assertEqual(july["nett_gst"], round(1200.0 - 1200.0 / 11, 2))

    def test_batch_update_changes_only_filled_fields(self):
        win = self._open()
        before = {r["id"]: r for r in win.db.transactions(win.ws, "income")}
        self._select("income", [0, 1])
        panel = win.entry_panels["income"]
        self.assertEqual(panel.mode, "batch")
        self.assertIn("2 highlighted", panel.subtitle.text())
        self.assertEqual(panel.values().category, None)
        self.assertEqual(panel.values().total, None)
        panel.fields["category"].setCurrentIndex(panel.fields["category"].findText("Grants"))
        with patch.object(gui_qt.QMessageBox, "question", return_value=YES) as q:
            panel.add_btn.click()
            self.app.processEvents()
        self.assertTrue(q.called)                               # warned first
        after = {r["id"]: r for r in win.db.transactions(win.ws, "income")}
        selected = [rid for rid, r in before.items()
                    if r["entry_date"] in ("2024-07-05", "2024-08-10")]
        self.assertEqual(len(selected), 2)
        for rid in selected:
            self.assertEqual(after[rid]["income_category"], "Grants")
            self.assertEqual(after[rid]["amount"], before[rid]["amount"])
            self.assertEqual(after[rid]["notes"], before[rid]["notes"])
            self.assertEqual(after[rid]["income_type"], before[rid]["income_type"])
        untouched = [rid for rid in before if rid not in selected]
        for rid in untouched:
            self.assertEqual(after[rid]["income_category"], "Grants")

    def test_batch_update_expense_business_use(self):
        win = self._open()
        self._select("expenses", [0, 1])
        panel = win.entry_panels["expenses"]
        panel.fields["business_use"].setValue(60)
        with patch.object(gui_qt.QMessageBox, "question", return_value=YES):
            panel.add_btn.click()
            self.app.processEvents()
        rows = win.db.transactions(win.ws, "expenses")
        self.assertEqual({r["business_use"] for r in rows}, {60.0})
        self.assertEqual(sorted(r["amount"] for r in rows), [55.0, 110.0])

    def test_multi_select_delete_and_delete_this_entry(self):
        win = self._open()
        self._select("income", [0, 1])
        panel = win.entry_panels["income"]
        self.assertEqual(panel.delete_btn.text(), "Delete 2 Entries")
        with patch.object(gui_qt.QMessageBox, "question", return_value=YES):
            panel.delete_btn.click()
            self.app.processEvents()
        self.assertEqual(len(win.db.transactions(win.ws, "income")), 1)
        self.assertEqual(panel.mode, "new")

        self._select("income", [0])
        self.assertEqual(panel.delete_btn.text(), "Delete This Entry")
        with patch.object(gui_qt.QMessageBox, "question", return_value=YES):
            panel.delete_btn.click()
            self.app.processEvents()
        self.assertEqual(win.db.transactions(win.ws, "income"), [])

    def test_wages_multi_select_has_no_batch_update(self):
        win = self._open()
        self._select("wages", [0, 1])
        panel = win.entry_panels["wages"]
        self.assertEqual(panel.mode, "wages-batch")
        self.assertFalse(panel.add_btn.isEnabled())
        self.assertEqual(panel.delete_btn.text(), "Delete 2 Entries")

    def test_repeats_never_blank_disabled_and_frequency_options(self):
        win = self._open()
        panel = win.entry_panels["income"]
        f = panel.fields
        self.assertEqual(f["repeat"].currentText(), "Never")
        self.assertFalse(f["every"].isEnabled())
        self.assertEqual(f["every"].currentText(), "")
        self.assertEqual(f["every"].count(), 0)
        self.assertFalse(f["until"].isEnabled())
        self.assertEqual(f["until"].date(), ur.BLANK_DATE)
        self.assertEqual(f["until"].text().strip(), "")
        expected = {
            "Daily": ["1 Day", "2 Days", "3 Days", "4 Days", "5 Days",
                      "6 Days", "7 Days"],
            "Weekly": ["Week", "2 Weeks", "3 Weeks", "4 Weeks", "5 Weeks",
                       "6 Weeks"],
            "Monthly": ["Month", "2 Months", "3 Months", "4 Months",
                        "5 Months", "6 Months"],
        }
        for freq, options in expected.items():
            f["repeat"].setCurrentText(freq)
            self.assertTrue(f["every"].isEnabled())
            self.assertEqual(
                [f["every"].itemText(i) for i in range(f["every"].count())],
                options)
            self.assertEqual(f["every"].currentText(), options[0])
            self.assertTrue(f["until"].isEnabled())
            self.assertEqual(f["until"].date(), QDate.currentDate().addMonths(1))
        f["repeat"].setCurrentText("Never")
        self.assertFalse(f["every"].isEnabled())
        self.assertEqual(f["every"].currentText(), "")
        self.assertEqual(f["every"].count(), 0)
        self.assertFalse(f["until"].isEnabled())
        self.assertEqual(f["until"].date(), ur.BLANK_DATE)
        self.assertEqual(f["until"].text().strip(), "")
        panel.clear_entry()
        self.assertEqual(f["repeat"].currentText(), "Never")
        self.assertFalse(f["every"].isEnabled())
        self.assertFalse(f["until"].isEnabled())

    def test_repeat_dates_use_every_selection(self):
        win = self._open()
        panel = win.entry_panels["income"]
        f = panel.fields
        f["date"].setDate(QDate(2024, 8, 1))
        f["repeat"].setCurrentText("Daily")
        f["every"].setCurrentText("3 Days")
        f["until"].setDate(QDate(2024, 8, 8))
        self.assertEqual(panel.repeat_dates(),
                         ["2024-08-01", "2024-08-04", "2024-08-07"])
        self.assertEqual(panel.add_btn.text(), "Add 3 Entries")
        f["repeat"].setCurrentText("Weekly")
        f["every"].setCurrentText("2 Weeks")
        f["until"].setDate(QDate(2024, 9, 1))
        self.assertEqual(panel.repeat_dates(),
                         ["2024-08-01", "2024-08-15", "2024-08-29"])
        self.assertEqual(panel.add_btn.text(), "Add 3 Entries")
        f["repeat"].setCurrentText("Monthly")
        f["every"].setCurrentText("3 Months")
        f["until"].setDate(QDate(2025, 2, 1))
        self.assertEqual(panel.repeat_dates(),
                         ["2024-08-01", "2024-11-01", "2025-02-01"])
        self.assertEqual(panel.add_btn.text(), "Add 3 Entries")
        f["repeat"].setCurrentText("Monthly")
        f["repeat"].setCurrentText("Never")
        self.assertEqual(panel.repeat_dates(), ["2024-08-01"])
        self.assertEqual(panel.add_btn.text(), "Add")

    def test_repeats_wages_dropdown_and_legacy_edit_value(self):
        win = self._open()
        panel = win.entry_panels["wages"]
        f = panel.fields
        self.assertEqual(
            [f["type"].itemText(i) for i in range(1, f["type"].count())],
            ur.WITHHELD_TYPES)
        rows = self._visible("wages")
        bo_index = next(i for i, r in enumerate(rows) if r[1] == "Bo")
        self._select("wages", [bo_index])
        self.assertEqual(panel.mode, "edit")
        self.assertIn(f["type"].currentText(),
                      ("Other Amounts Withheld", "Withheld Other"))
        self.assertFalse(f["repeat"].isEnabled())

    def test_repeats_add_weekly_entries(self):
        win = self._open()
        panel = win.entry_panels["income"]
        panel.fields["category"].setCurrentIndex(panel.fields["category"].findText("Sales"))
        panel.fields["type"].setCurrentIndex(panel.fields["type"].findText("Income with GST"))
        panel.fields["total"].setValue(10.0)
        panel.fields["date"].setDate(QDate(2024, 8, 1))
        panel.fields["repeat"].setCurrentText("Weekly")
        panel.fields["until"].setDate(QDate(2024, 8, 15))
        self.assertEqual(panel.add_btn.text(), "Add 3 Entries")
        before = len(win.db.transactions(win.ws, "income"))
        panel.add_btn.click()
        self.app.processEvents()
        self.assertEqual(len(win.db.transactions(win.ws, "income")), before + 3)

    # ---- exports match the visible rows ------------------------------------
    def _export(self, kind, tsv):
        ext = "tsv" if tsv else "csv"
        path = os.path.join(self.tmp, f"{kind}.{ext}")
        self.win._asksave = lambda _d, _f, p=path: p
        if tsv:
            self.win._export_table_tsv(kind)
        else:
            self.win._export_table_csv(kind)
        with open(path, newline="", encoding="utf-8") as f:
            text = f.read()
        delim = "\t" if tsv else ","
        return list(csv.reader(text.splitlines(), delimiter=delim)), text

    def test_tsv_and_csv_export_match_visible_rows(self):
        win = self._open()
        win.filter_boxes["income"].setCurrentIndex(1)                # Q1
        win.records["income"].search.setText("july")
        win.records["income"].filter_btn.setChecked(True)
        win.tables["income"][0].horizontalHeader().sectionClicked.emit(2)
        self.app.processEvents()
        visible = self._visible("income")
        notes_shown = [row[8] for row in visible]
        self.assertEqual(len(visible), 1)                            # only "July sale"

        rows, text = self._export("income", tsv=True)
        self.assertEqual(rows[0][0], "Date")
        data = rows[1:-1]
        self.assertEqual([r[-1] for r in data], notes_shown)
        self.assertEqual(rows[-1][0], "Totals")
        self.assertEqual(len(rows[0]), 9)

        csv_rows, _ = self._export("income", tsv=False)
        self.assertEqual([r[-1] for r in csv_rows[1:-1]], notes_shown)

    def test_export_order_follows_sort(self):
        win = self._open()
        win.tables["expenses"][0].horizontalHeader().sectionClicked.emit(2)  # ascending
        win.tables["expenses"][0].horizontalHeader().sectionClicked.emit(2)  # descending
        self.app.processEvents()
        visible_notes = [row[8] for row in self._visible("expenses")]
        rows, _ = self._export("expenses", tsv=True)
        self.assertEqual([r[-1] for r in rows[1:-1]], visible_notes)
        self.assertEqual(visible_notes, ["paper", "phone"])

    def test_notes_column_widens_to_longest_note_on_every_tab(self):
        def button(_name, text="", size=32):
            return QPushButton(text)

        long_note = ("Office chairs, standing desk, monitor arms and a label "
                     "printer for the store room")
        for kind in ur.KINDS:
            self.assertEqual(ur.HEADERS[kind][-1], "Notes")
            view = ur.RecordsView(kind, QLabel(kind), button)
            view.resize(760, 320)
            view.show()
            self.app.processEvents()
            notes_col = view.table.columnCount() - 1
            base = {"entry_date": "2024-07-20", "notes": "paper"}
            view.show_rows([dict(base, id=1)])
            self.app.processEvents()
            short_width = view.table.columnWidth(notes_col)
            table_width = sum(view.table.columnWidth(j)
                              for j in range(view.table.columnCount()))
            self.assertGreaterEqual(table_width,
                                    view.table.viewport().width() - 2)
            view.show_rows([dict(base, id=1),
                            dict(base, id=2, notes=long_note)])
            self.app.processEvents()
            wide = view.table.columnWidth(notes_col)
            self.assertGreater(wide, short_width)
            note_px = view.table.fontMetrics().horizontalAdvance(long_note)
            self.assertGreaterEqual(wide, note_px)
            self.assertEqual(view.footer.columnWidth(notes_col), wide)
            hdr = view.table.horizontalHeader()
            self.assertEqual(
                hdr.sectionResizeMode(notes_col),
                QHeaderView.ResizeMode.Interactive)
            # The footer follows the table when a column is resized by hand.
            view.table.setColumnWidth(0, view.table.columnWidth(0) + 25)
            self.app.processEvents()
            self.assertEqual(view.footer.columnWidth(0),
                             view.table.columnWidth(0))
            view.close()
            self.app.processEvents()

    def test_period_button_exclusive_and_export_suffix(self):
        win = self._open()
        view = win.records["income"]
        view.period.setCurrentIndex(2)
        self.assertEqual(view.period.currentIndex(), 2)
        self.assertTrue(view.period._buttons[2].isChecked())
        self.assertFalse(view.period._buttons[0].isChecked())
        self.assertIn("Q2", win._export_suffix("income"))
        buttons = {b.text(): b for b in win.records["income"].findChildren(QPushButton)}
        self.assertIn("Export TSV", buttons)
        self.assertIn("Export PDF", buttons)
        self.assertNotIn("Delete", buttons)


if __name__ == "__main__":
    unittest.main()
