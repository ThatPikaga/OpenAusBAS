import os
import shutil
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication, QDialog, QPushButton

from open_ausbas import gui_qt, paths, theme
from open_ausbas.db import KINDS, DataFile


class TestWorksheetsUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        theme.set_theme("light")
        theme.set_layout("classic")
        theme.set_ui_style("rounded")
        self.tmp = tempfile.mkdtemp(prefix="openausbas-ws-ui-")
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
        self.wins = []

    def tearDown(self):
        for win in self.wins:
            try:
                overlay = getattr(win, "_tutorial_overlay", None)
                if overlay is not None:
                    overlay.skip()
            except Exception:
                pass
            self.app.processEvents()
            try:
                win.db.close()
            except Exception:
                pass
            win.close()
            win.deleteLater()
        self.wins = []
        self.settings.sync()
        self.app.processEvents()
        paths._ROOT = self._old_root
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _open_app(self, seed=None):
        with DataFile(self.qbs, read_only=False) as db:
            if seed is not None:
                seed(db)
        win = gui_qt.App(self.qbs)
        win.cloud_status_info = lambda: {
            "available": False, "configured": False, "connected": False,
            "email": None, "detail": "unavailable in test",
        }
        win.show()
        self.app.processEvents()
        self.wins.append(win)
        return win

    @staticmethod
    def _add_cats(db, ws, names=("Sales", "Office")):
        for name in names:
            ctype = "INCOME" if name == "Sales" else "EXPENSE"
            db.add_category(
                ws, {"category": name, "category_type": ctype,
                     "includes_gst": "Yes", "business_use": 100})

    @staticmethod
    def _add_txns(db, ws):
        db.add_transaction(
            ws, "income",
            {"entry_date": "2024-08-01", "income_category": "Sales",
             "income_type": "Income with GST", "amount": 110.0, "notes": ""})
        db.add_transaction(
            ws, "expenses",
            {"entry_date": "2024-08-02", "expense_category": "Office",
             "expense_type": "Non-Capital Expense", "amount": 55.0,
             "business_use": 100, "notes": ""})
        db.add_transaction(
            ws, "wages",
            {"entry_date": "2024-08-03", "employee": "Alex", "wage": 800.0,
             "withheld_type": "PAYG Tax Withheld", "withheld": 0.0,
             "superannuation": 0.0, "notes": ""})

    # ---- deleting the last worksheet ------------------------------------
    def test_delete_last_worksheet_clears_every_view_immediately(self):
        def seed(db):
            ws = db.create_worksheet(
                "Alpha", abn="51824753556", tax_year=2025, copy_categories=False)
            self._add_cats(db, ws)
            self._add_txns(db, ws)

        win = self._open_app(seed)
        self.assertIsNotNone(win.ws)
        self.assertGreater(win.entries["income"]["category"].count(), 0)
        win.calc_tab.hint.setText("Loaded 2024-25 Alpha")
        win.calc_tab.inputs["G1"].setValue(100.0)
        with patch.object(
                gui_qt.QMessageBox, "question",
                return_value=gui_qt.QMessageBox.StandardButton.Yes):
            win._delete_worksheet()
        self.app.processEvents()

        self.assertIsNone(win.ws)
        self.assertEqual(win.ws_list, [])
        self.assertEqual(win.pick.count(), 0)
        self.assertEqual(win.pick.currentIndex(), -1)
        for _kind, (table, _cols) in win.tables.items():
            self.assertEqual(table.rowCount(), 0)
        for table in win.cat_tables.values():
            self.assertEqual(table.rowCount(), 0)
        self.assertEqual(win.bas_table.rowCount(), 0)
        self.assertEqual(win.report_table.rowCount(), 0)
        self.assertEqual(win.report_title.text(), "No worksheet open")
        self.assertIsNone(win.report_data)
        self.assertEqual(win.health_tab.summary.text(), "No worksheet open")
        self.assertEqual(win.entries["income"]["category"].count(), 0)
        self.assertEqual(win.entries["expenses"]["category"].count(), 0)
        self.assertEqual(win.entries["income"]["total"].value(), 0.0)
        self.assertFalse(win.cat_delete.isEnabled())
        self.assertTrue(win.no_worksheet_banner.isVisible())
        self.assertIn("No worksheet", win.statusBar().currentMessage())
        self.assertFalse(win.del_btn.isEnabled())
        self.assertEqual(win.calc_tab.hint.text(), "")
        self.assertEqual(win.calc_tab.inputs["G1"].value(), 0.0)

        # Every worksheet action is a safe no-op with no worksheet open.
        win._delete("income")
        win._edit("income")
        win._add("wages")
        win._cat_save()
        win._cat_delete()
        win._delete_worksheet()
        win._export_table_pdf("income")
        win._export_table_csv("expenses")
        win._export_bas_pdf()
        win._export_bas_html()
        win._report_export_menu()
        self.assertIsNone(win.ws)
        self.assertEqual(win.pick.count(), 0)

    # ---- new worksheet flow ---------------------------------------------
    def test_new_worksheet_works_from_zero_and_existing(self):
        win = self._open_app()
        self.assertIsNone(win.ws)
        self.assertTrue(win.no_worksheet_banner.isVisible())

        class FakeDialog:
            payload = {}
            seen_current = []

            def __init__(self, parent=None, current=None):
                self.current = current
                FakeDialog.seen_current.append(current)

            def exec(self):
                return QDialog.DialogCode.Accepted

            def data(self):
                return dict(FakeDialog.payload)

        FakeDialog.payload = {
            "business_name": "Zero Co", "abn": "51824753556",
            "tax_year": 2025, "gst": 10.0, "copy_categories": False,
        }
        with patch.object(gui_qt, "NewWorksheetDialog", FakeDialog):
            win._new_worksheet()
        self.app.processEvents()
        self.assertIsNotNone(win.ws)
        self.assertEqual(win.ws.business_name, "Zero Co")
        self.assertEqual(win.pick.count(), 1)
        self.assertIn("Zero Co", win.pick.currentText())
        self.assertFalse(win.no_worksheet_banner.isVisible())
        self.assertEqual(FakeDialog.seen_current, [None])

        # The real dialog opens cleanly for an existing worksheet (ABN is a
        # string even though SQLite stores numeric-looking ABNs as numbers).
        win.db.add_category(
            win.ws, {"category": "Sales", "category_type": "INCOME",
                     "includes_gst": "Yes", "business_use": 100})
        win._load_worksheets(select_bas_name=win.ws.bas_name)
        dlg = gui_qt.NewWorksheetDialog(win, win.ws)
        self.assertEqual(dlg.business.text(), "Zero Co")
        self.assertEqual(dlg.abn.text(), "51824753556")
        self.assertTrue(dlg.copy_cats.isEnabled())
        self.assertTrue(dlg.copy_cats.isChecked())
        self.assertEqual(dlg.data()["tax_year"], 2026)
        dlg.close()
        blank_dlg = gui_qt.NewWorksheetDialog(win, None)
        self.assertFalse(blank_dlg.copy_cats.isChecked())
        self.assertFalse(blank_dlg.copy_cats.isEnabled())
        blank_dlg.close()

        # A second worksheet copies categories from the explicit current one.
        FakeDialog.payload = {
            "business_name": "New Co", "abn": "51824753556",
            "tax_year": 2026, "gst": 12.5, "copy_categories": True,
        }
        with patch.object(gui_qt, "NewWorksheetDialog", FakeDialog):
            win._new_worksheet()
        self.app.processEvents()
        self.assertEqual(win.ws.business_name, "New Co")
        self.assertEqual(win.ws.tax_year, 2026)
        self.assertAlmostEqual(win.ws.gst, 12.5)
        self.assertEqual(FakeDialog.seen_current[-1].business_name, "Zero Co")
        cats = [c["category"] for c in win.db.transactions(win.ws, "categories")]
        self.assertEqual(cats, ["Sales"])
        self.assertIn("Sales", [win.entries["income"]["category"].itemText(i)
                                for i in range(win.entries["income"]["category"].count())])
        self.assertIn("New Co", win.pick.currentText())

        # A validation error shows a critical message and leaves state intact.
        FakeDialog.payload = {
            "business_name": "New Co", "abn": "51824753556",
            "tax_year": 2026, "gst": 10.0, "copy_categories": False,
        }
        with patch.object(gui_qt, "NewWorksheetDialog", FakeDialog), \
                patch.object(gui_qt.QMessageBox, "critical") as critical:
            win._new_worksheet()
        critical.assert_called_once()
        self.assertEqual(win.ws.business_name, "New Co")
        self.assertEqual(len(win.db.worksheets()), 2)

    # ---- row delete / edit gesture --------------------------------------
    def test_row_delete_all_tabs_no_edit_button_and_double_click_edit(self):
        def seed(db):
            ws = db.create_worksheet(
                "Alpha", abn="51824753556", tax_year=2025, copy_categories=False)
            self._add_cats(db, ws)
            for date in ("2024-08-01", "2024-08-02"):
                db.add_transaction(
                    ws, "income",
                    {"entry_date": date, "income_category": "Sales",
                     "income_type": "Income with GST", "amount": 110.0,
                     "notes": "orig"})
                db.add_transaction(
                    ws, "expenses",
                    {"entry_date": date, "expense_category": "Office",
                     "expense_type": "Non-Capital Expense", "amount": 55.0,
                     "business_use": 100, "notes": "orig"})
                db.add_transaction(
                    ws, "wages",
                    {"entry_date": date, "employee": "Alex", "wage": 800.0,
                     "withheld_type": "PAYG Tax Withheld", "withheld": 0.0,
                     "superannuation": 0.0, "notes": "orig"})

        win = self._open_app(seed)
        page_by_title = {
            win.tabs.tabText(i): win.tabs.widget(i) for i in range(win.tabs.count())}

        for kind, title in (("income", "Income"), ("expenses", "Expenses"),
                            ("wages", "Wages")):
            page = page_by_title[title]
            button_texts = [b.text() for b in page.findChildren(QPushButton)]
            self.assertNotIn("Edit", button_texts)
            self.assertIn("Delete", button_texts)

            before = len(win.db.transactions(win.ws, kind))
            others = {k: len(win.db.transactions(win.ws, k))
                      for k in ("income", "expenses", "wages") if k != kind}
            table = win.tables[kind][0]
            win._refresh_table()
            table.selectRow(0)
            self.app.processEvents()
            target = win._selected_id(kind)
            self.assertIsNotNone(target)
            delete_btn = next(
                b for b in page.findChildren(QPushButton) if b.text() == "Delete")
            with patch.object(
                    gui_qt.QMessageBox, "question",
                    return_value=gui_qt.QMessageBox.StandardButton.Yes):
                delete_btn.click()
            self.app.processEvents()
            after = win.db.transactions(win.ws, kind)
            self.assertEqual(len(after), before - 1)
            self.assertNotIn(target, [row.get("id") for row in after])
            for other, count in others.items():
                self.assertEqual(len(win.db.transactions(win.ws, other)), count)
            self.assertEqual(table.rowCount(), before - 1)
            self.assertIsNone(win._selected_id(kind))
            self.assertEqual(table.currentRow(), -1)
            self.assertIsNotNone(win.report_data)
            self.assertNotEqual(win.report_title.text(), "No worksheet open")

        # Double-click still opens the edit dialog on every entry tab.
        class FakeTxnDialog:
            def __init__(self, kind, categories, row=None, parent=None):
                self.kind = kind
                self.row = dict(row or {})

            def exec(self):
                return QDialog.DialogCode.Accepted

            def data(self):
                r = self.row
                if self.kind == "income":
                    return {"entry_date": r.get("entry_date"),
                            "income_category": r.get("income_category"),
                            "income_type": r.get("income_type"),
                            "amount": r.get("amount"),
                            "notes": "edited via double-click"}
                if self.kind == "expenses":
                    return {"entry_date": r.get("entry_date"),
                            "expense_category": r.get("expense_category"),
                            "expense_type": r.get("expense_type"),
                            "amount": r.get("amount"),
                            "business_use": r.get("business_use"),
                            "notes": "edited via double-click"}
                return {"entry_date": r.get("entry_date"),
                        "employee": r.get("employee"),
                        "withheld_type": r.get("withheld_type"),
                        "wage": r.get("wage"),
                        "withheld": r.get("withheld"),
                        "superannuation": r.get("superannuation"),
                        "notes": "edited via double-click"}

        with patch.object(gui_qt, "TransactionDialog", FakeTxnDialog):
            for kind in ("income", "expenses", "wages"):
                table = win.tables[kind][0]
                table.selectRow(0)
                self.app.processEvents()
                table.doubleClicked.emit(table.model().index(0, 0))
                self.app.processEvents()
                rows = win.db.transactions(win.ws, kind)
                self.assertTrue(any(r.get("notes") == "edited via double-click"
                                    for r in rows), kind)

    # ---- worksheet manager ----------------------------------------------
    def test_manager_create_edit_complete_filter_and_open(self):
        def seed(db):
            ws = db.create_worksheet(
                "Alpha", abn="51824753556", tax_year=2025, copy_categories=False)
            self._add_cats(db, ws)
            self._add_txns(db, ws)

        win = self._open_app(seed)
        self.assertIn("Worksheets", [win.tabs.tabText(i)
                                     for i in range(win.tabs.count())])
        self.assertEqual(win.manage_btn.text(), "Manage worksheets")
        self.assertIn("Import", win.import_btn.text())
        win.manage_btn.click()
        self.app.processEvents()
        self.assertEqual(win.tabs.tabText(win.tabs.currentIndex()), "Worksheets")
        manager = win.worksheets_tab
        self.assertEqual(manager.table.rowCount(), 1)
        self.assertEqual(manager.table.item(0, 0).text(), "Alpha")
        self.assertEqual(manager.table.item(0, 1).text(), "2024-25")
        self.assertEqual(manager.table.item(0, 2).text(), "51824753556")
        self.assertEqual(manager.table.item(0, 3).text(), "Open")

        # New worksheet form: defaults, ABN checksum hint, create + auto-open.
        self.assertEqual(manager.new_gst.value(), 10.0)
        manager.new_business.setText("Beta")
        manager.new_abn.setText("123")
        self.assertIn("invalid", manager.new_abn_status.text().lower())
        manager.new_abn.setText("51824753556")
        self.assertIn("valid", manager.new_abn_status.text().lower())
        manager.new_year.setValue(2025)
        manager.new_save_btn.click()
        self.app.processEvents()
        self.assertEqual(win.ws.business_name, "Beta")
        self.assertEqual(win.ws.tax_year, 2025)
        self.assertIn("Beta", win.pick.currentText())
        self.assertEqual(manager.table.rowCount(), 2)
        self.assertEqual(manager.new_business.text(), "")

        # Blank business is rejected without changing anything.
        manager.new_business.setText("")
        with patch.object(gui_qt.QMessageBox, "information") as info:
            self.assertFalse(manager.save_new())
        info.assert_called_once()
        self.assertEqual(len(win.db.worksheets()), 2)

        # Edit details keeps table names/data and refreshes active UI/status.
        win.db.add_transaction(
            win.ws, "income",
            {"entry_date": "2025-08-01", "income_category": "Sales",
             "income_type": "Income with GST", "amount": 220.0, "notes": "keep"})
        win._load_worksheets(select_bas_name=win.ws.bas_name)
        old_bas = win.ws.bas_name
        old_tables = [win.db._table(win.ws, k) for k in KINDS]
        manager.refresh()
        self.assertEqual(manager.edit_business.text(), "Beta")
        manager.edit_business.setText("Beta Pty")
        manager.edit_abn.setText("51824753556")
        manager.edit_year.setValue(2026)
        manager.edit_gst.setValue(12.5)
        manager.edit_save_btn.click()
        self.app.processEvents()
        self.assertEqual(win.ws.bas_name, old_bas)
        self.assertEqual(win.ws.business_name, "Beta Pty")
        self.assertEqual(win.ws.tax_year, 2026)
        self.assertAlmostEqual(win.ws.gst, 12.5)
        self.assertEqual([win.db._table(win.ws, k) for k in KINDS], old_tables)
        self.assertEqual(len(win.db.transactions(win.ws, "income")), 1)
        self.assertIn("Beta Pty", win.pick.currentText())
        self.assertIn("2025-26", win.pick.currentText())
        status = win.statusBar().currentMessage()
        self.assertIn("Beta Pty", status)
        self.assertIn("2025-26", status)
        self.assertIn("51824753556", status)
        self.assertIn("2025-26", manager.table.item(0, 1).text()
                      + manager.table.item(1, 1).text())

        # Complete / reopen and the Hide Completed / Show All filter.
        row = next(r for r in range(manager.table.rowCount())
                   if manager.table.item(r, 0).data(gui_qt.Qt.ItemDataRole.UserRole)
                   == win.ws.bas_name)
        manager.table.selectRow(row)
        self.app.processEvents()
        self.assertEqual(manager.complete_btn.text(), "Mark Completed")
        manager.complete_btn.click()
        self.app.processEvents()
        raw = win.db.con.execute(
            "SELECT complete FROM bas WHERE bas_name = ?",
            (win.ws.bas_name,)).fetchone()[0]
        self.assertEqual(raw, "TRUE")
        self.assertTrue(win.ws.complete)
        self.assertIn("complete", win.statusBar().currentMessage())
        self.assertEqual(manager.complete_btn.text(), "Reopen")

        manager.hide_completed_btn.click()
        self.app.processEvents()
        self.assertEqual(manager.hide_completed_btn.text(), "Show All")
        self.assertEqual(manager.table.rowCount(), 1)
        self.assertEqual(manager.table.item(0, 0).text(), "Alpha")
        manager.hide_completed_btn.click()
        self.app.processEvents()
        self.assertEqual(manager.hide_completed_btn.text(), "Hide Completed")
        self.assertEqual(manager.table.rowCount(), 2)

        row = next(r for r in range(manager.table.rowCount())
                   if manager.table.item(r, 0).data(gui_qt.Qt.ItemDataRole.UserRole)
                   == win.ws.bas_name)
        manager.table.selectRow(row)
        self.app.processEvents()
        self.assertEqual(manager.complete_btn.text(), "Reopen")
        manager.complete_btn.click()
        self.app.processEvents()
        raw = win.db.con.execute(
            "SELECT complete FROM bas WHERE bas_name = ?",
            (win.ws.bas_name,)).fetchone()[0]
        self.assertEqual(raw, "FALSE")
        self.assertFalse(win.ws.complete)
        self.assertEqual(manager.complete_btn.text(), "Mark Completed")
        self.assertIn("open", win.statusBar().currentMessage())

        # Open another worksheet from the manager updates active + top picker.
        alpha = win.db.worksheet(2025, "Alpha")
        row = next(r for r in range(manager.table.rowCount())
                   if manager.table.item(r, 0).data(gui_qt.Qt.ItemDataRole.UserRole)
                   == alpha.bas_name)
        manager.table.selectRow(row)
        self.app.processEvents()
        manager.open_btn.click()
        self.app.processEvents()
        self.assertEqual(win.ws.bas_name, alpha.bas_name)
        self.assertEqual(win.pick.currentText(), alpha.label)
        self.assertEqual(manager.import_btn.text(), "Import .qbs")

    def test_manager_duplicate_with_and_without_categories_and_delete(self):
        def seed(db):
            ws = db.create_worksheet(
                "Alpha", abn="51824753556", tax_year=2025, copy_categories=False)
            self._add_cats(db, ws, names=("Sales", "Office"))
            db.add_category(
                ws, {"category": "Alex", "category_type": "EMPLOYEE",
                     "super_percent": 11.0})
            self._add_txns(db, ws)

        win = self._open_app(seed)
        manager = win.worksheets_tab
        source = win.db.worksheet(2025, "Alpha")

        # Duplicate with categories selected from the chosen source.
        manager.refresh()
        manager.dup_source.setCurrentIndex(
            manager.dup_source.findData(source.bas_name))
        manager.dup_year.setValue(2026)
        manager.dup_copy_cats.setChecked(True)
        manager.dup_save_btn.click()
        self.app.processEvents()
        self.assertEqual(win.ws.business_name, "Alpha")
        self.assertEqual(win.ws.tax_year, 2026)
        self.assertIn("Alpha", win.pick.currentText())
        self.assertIn("2025-26", win.pick.currentText())
        names = sorted(c["category"] for c in win.db.transactions(win.ws, "categories"))
        self.assertEqual(names, ["Alex", "Office", "Sales"])
        for kind in ("income", "expenses", "wages"):
            self.assertEqual(win.db.transactions(win.ws, kind), [])

        # Duplicate without categories: schemas exist, categories stay empty.
        manager.refresh()
        manager.dup_source.setCurrentIndex(
            manager.dup_source.findData(source.bas_name))
        manager.dup_year.setValue(2027)
        manager.dup_copy_cats.setChecked(False)
        manager.dup_save_btn.click()
        self.app.processEvents()
        self.assertEqual(win.ws.tax_year, 2027)
        self.assertEqual(win.db.transactions(win.ws, "categories"), [])
        self.assertEqual(win.db.transactions(win.ws, "income"), [])
        for kind in KINDS:
            self.assertTrue(win.db._has(f"{win.ws.bas_name}_{kind}"))
        self.assertIn("2026-27", win.pick.currentText())

        # Delete non-active from manager leaves the active worksheet alone.
        active_name = win.ws.bas_name
        row_2026 = next(r for r in range(manager.table.rowCount())
                        if manager.table.item(r, 0).data(gui_qt.Qt.ItemDataRole.UserRole)
                        == "alpha2026")
        manager.table.selectRow(row_2026)
        self.app.processEvents()
        with patch.object(
                gui_qt.QMessageBox, "question",
                return_value=gui_qt.QMessageBox.StandardButton.No):
            manager.delete_btn.click()
        self.app.processEvents()
        self.assertIsNotNone(win.db.worksheets()[1] if len(win.db.worksheets()) > 1 else None)
        self.assertEqual(len(win.db.worksheets()), 3)

        with patch.object(
                gui_qt.QMessageBox, "question",
                return_value=gui_qt.QMessageBox.StandardButton.Yes):
            manager.delete_btn.click()
        self.app.processEvents()
        self.assertEqual(len(win.db.worksheets()), 2)
        self.assertEqual(win.ws.bas_name, active_name)

        # Deleting the active worksheet from the manager picks another one.
        row_active = next(r for r in range(manager.table.rowCount())
                          if manager.table.item(r, 0).data(gui_qt.Qt.ItemDataRole.UserRole)
                          == active_name)
        manager.table.selectRow(row_active)
        self.app.processEvents()
        with patch.object(
                gui_qt.QMessageBox, "question",
                return_value=gui_qt.QMessageBox.StandardButton.Yes):
            manager.delete_btn.click()
        self.app.processEvents()
        self.assertEqual(len(win.db.worksheets()), 1)
        self.assertIsNotNone(win.ws)
        self.assertNotEqual(win.ws.bas_name, active_name)

        # Deleting the last active worksheet clears the whole UI.
        manager.refresh()
        manager.table.selectRow(0)
        self.app.processEvents()
        with patch.object(
                gui_qt.QMessageBox, "question",
                return_value=gui_qt.QMessageBox.StandardButton.Yes):
            manager.delete_btn.click()
        self.app.processEvents()
        self.assertEqual(win.db.worksheets(), [])
        self.assertIsNone(win.ws)
        self.assertEqual(win.pick.count(), 0)
        self.assertEqual(manager.table.rowCount(), 0)
        self.assertTrue(win.no_worksheet_banner.isVisible())
        self.assertIn("No worksheet", win.statusBar().currentMessage())

    def test_manager_can_create_first_worksheet_when_none_exist(self):
        win = self._open_app()
        manager = win.worksheets_tab
        self.assertEqual(manager.table.rowCount(), 0)
        self.assertFalse(manager.empty_label.isHidden())
        manager.new_business.setText("First Co")
        manager.new_abn.setText("51824753556")
        manager.new_year.setValue(2025)
        manager.new_gst.setValue(10.0)
        manager.new_save_btn.click()
        self.app.processEvents()
        self.assertIsNotNone(win.ws)
        self.assertEqual(win.ws.business_name, "First Co")
        self.assertEqual(manager.table.rowCount(), 1)
        self.assertTrue(manager.empty_label.isHidden())
        self.assertEqual(win.pick.count(), 1)
        self.assertIn("First Co", win.pick.currentText())
        self.assertFalse(win.no_worksheet_banner.isVisible())


if __name__ == "__main__":
    unittest.main()
