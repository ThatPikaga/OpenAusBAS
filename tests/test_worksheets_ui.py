import os
import shutil
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, QSettings, Qt
from PySide6.QtWidgets import QApplication, QPushButton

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

    @staticmethod
    def _row_for(manager, bas_name):
        for row in range(manager.table.rowCount()):
            item = manager.table.item(row, 1)
            if item and item.data(Qt.ItemDataRole.UserRole) == bas_name:
                return row
        return -1

    # ---- top navigation and chrome --------------------------------------
    def test_top_nav_has_worksheets_first_and_no_old_top_bar(self):
        def seed(db):
            db.create_worksheet(
                "Alpha", abn="51824753556", tax_year=2025, copy_categories=False)

        win = self._open_app(seed)
        self.assertFalse(hasattr(win, "pick"))
        self.assertTrue(win.tabs.tabBar().isHidden())
        self.assertEqual(
            win.nav_order,
            ["Worksheets", "Categories", "Income", "Expenses", "Wages",
             "BAS", "Data Health", "Reports"])
        self.assertNotIn("Calculator", win.nav_order)
        self.assertEqual(win.tabs.tabText(0), "Worksheets")
        self.assertEqual(win.tabs.currentIndex(), 0)
        self.assertTrue(win.nav_buttons["Worksheets"].isChecked())
        self.assertIs(win.manage_btn, win.nav_buttons["Worksheets"])
        self.assertFalse(win.import_btn.isHidden())
        self.assertIn("Import", win.import_btn.text())
        self.assertTrue(win.findChildren(gui_qt.FancyText))
        # Worksheets is the leftmost nav button in the layout order.
        nav_buttons = [win.nav_buttons[t] for t in win.nav_order]
        self.assertEqual(nav_buttons[0].text(), "Worksheets")

        # Clicking a nav button changes the tab and checked state.
        win.nav_buttons["Reports"].click()
        self.app.processEvents()
        self.assertEqual(win.tabs.tabText(win.tabs.currentIndex()), "Reports")
        self.assertTrue(win.nav_buttons["Reports"].isChecked())
        self.assertFalse(win.nav_buttons["Worksheets"].isChecked())
        win.nav_buttons["Worksheets"].click()
        self.app.processEvents()
        self.assertEqual(win.tabs.currentIndex(), 0)

    def test_worksheets_tab_is_inside_a_scroll_area(self):
        from PySide6.QtWidgets import QScrollArea
        win = self._open_app()
        page = win.tabs.widget(0)
        self.assertIsInstance(page, QScrollArea)
        self.assertTrue(page.widgetResizable())
        self.assertIsNotNone(page.widget().findChild(type(win.worksheets_tab)))
        # The manager still fills the page when there is room.
        self.assertIs(win.worksheets_page, page)
        self.assertIn(win.worksheets_tab, page.findChildren(type(win.worksheets_tab)))
        win.resize(900, 540)
        self.app.processEvents()
        win._update_nav_overflow()
        self.app.processEvents()
        self.assertGreaterEqual(page.verticalScrollBar().maximum(), 0)

    def test_top_nav_scrolls_when_narrow_and_keeps_watermark_visible(self):
        win = self._open_app()
        win.resize(1500, 720)
        self.app.processEvents()
        win._update_nav_overflow()
        self.app.processEvents()
        self.assertFalse(win.nav_left_btn.isVisible())
        self.assertFalse(win.nav_right_btn.isVisible())
        wm_pos = win.watermark.mapTo(win, QPoint(0, 0))
        self.assertTrue(win.watermark.isVisible())
        self.assertGreaterEqual(wm_pos.x(), 0)
        self.assertLessEqual(wm_pos.x() + win.watermark.width(), win.width() + 1)

        win.resize(900, 720)
        self.app.processEvents()
        win._update_nav_overflow()
        self.app.processEvents()
        win._update_nav_overflow()
        buttons = [win.nav_buttons[t] for t in win.nav_order]
        for a, b in zip(buttons, buttons[1:]):
            self.assertFalse(a.geometry().intersects(b.geometry()),
                             f"{a.text()} overlaps {b.text()}")
        for button in buttons:
            self.assertGreaterEqual(
                button.width(),
                button.fontMetrics().horizontalAdvance(button.text()))

        hbar = win.nav_scroll.horizontalScrollBar()
        self.assertTrue(win.nav_left_btn.isVisible()
                        or win.nav_right_btn.isVisible())
        self.assertGreater(hbar.maximum(), 0)
        self.assertFalse(win.nav_left_btn.isEnabled())
        before = hbar.value()
        win.nav_right_btn.click()
        self.app.processEvents()
        self.assertGreater(hbar.value(), before)
        self.assertTrue(win.nav_left_btn.isEnabled())

        wm_pos = win.watermark.mapTo(win, QPoint(0, 0))
        self.assertTrue(win.watermark.isVisible())
        self.assertLessEqual(wm_pos.x() + win.watermark.width(), win.width() + 1)
        self.assertGreaterEqual(wm_pos.x(), 0)

        win.nav_buttons["Reports"].click()
        self.app.processEvents()
        self.assertEqual(win.tabs.tabText(win.tabs.currentIndex()), "Reports")
        self.assertTrue(win.nav_buttons["Reports"].isChecked())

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
        manager = win.worksheets_tab
        with patch.object(
                gui_qt.QMessageBox, "question",
                return_value=gui_qt.QMessageBox.StandardButton.Yes):
            manager.row_button(0, "delete").click()
        self.app.processEvents()

        self.assertIsNone(win.ws)
        self.assertEqual(win.ws_list, [])
        for _kind, (table, _cols) in win.tables.items():
            self.assertEqual(table.rowCount(), 0)
        for table in win.cat_tables.values():
            self.assertEqual(table.rowCount(), 0)
        self.assertEqual(win.bas_sheet.nine_value.text(), "$0.00")
        self.assertEqual(win.bas_sheet._value_labels["8A"][0].text(), "$0.00")
        self.assertFalse(win.bas_sheet.monthly_btn.isEnabled())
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
        self.assertEqual(manager.table.rowCount(), 0)

        # Every worksheet action is a safe no-op with no worksheet open.
        win._delete("income")
        win._edit("income")
        win._add("wages")
        win._cat_save()
        win._cat_delete()
        manager.delete_selected()
        win._export_table_pdf("income")
        win._export_table_csv("expenses")
        win._export_bas_pdf()
        win._export_bas_html()
        win._report_export_menu()
        self.assertIsNone(win.ws)
        self.assertEqual(manager.table.rowCount(), 0)

    # ---- new worksheet flow ---------------------------------------------
    def test_new_worksheet_works_from_zero_and_existing(self):
        win = self._open_app()
        manager = win.worksheets_tab
        self.assertIsNone(win.ws)
        self.assertTrue(win.no_worksheet_banner.isVisible())
        self.assertEqual(win.tabs.currentIndex(), 0)
        self.assertEqual(manager.mode, "new")
        self.assertFalse(manager.empty_label.isHidden())
        self.assertEqual(manager.new_gst.value(), 10.0)

        # ABN checksum updates live.
        manager.new_business.setText("Zero Co")
        manager.new_abn.setText("123")
        self.assertIn("invalid", manager.new_abn_status.text().lower())
        manager.new_abn.setText("51824753556")
        self.assertIn("valid", manager.new_abn_status.text().lower())
        manager.new_year.setValue(2025)
        manager.new_gst.setValue(10.0)
        manager.new_save_btn.click()
        self.app.processEvents()
        self.assertIsNotNone(win.ws)
        self.assertEqual(win.ws.business_name, "Zero Co")
        self.assertFalse(win.no_worksheet_banner.isVisible())
        self.assertEqual(manager.table.rowCount(), 1)
        self.assertEqual(manager.new_business.text(), "")
        self.assertEqual(manager.new_gst.value(), 10.0)

        # Blank business is rejected without changing anything.
        manager.new_business.setText("")
        with patch.object(gui_qt.QMessageBox, "information") as info:
            self.assertFalse(manager.save_new())
        info.assert_called_once()
        self.assertEqual(len(win.db.worksheets()), 1)

        # A second worksheet opens automatically and refreshes the views.
        manager.new_business.setText("New Co")
        manager.new_abn.setText("51824753556")
        manager.new_year.setValue(2026)
        manager.new_gst.setValue(12.5)
        manager.new_save_btn.click()
        self.app.processEvents()
        self.assertEqual(win.ws.business_name, "New Co")
        self.assertEqual(win.ws.tax_year, 2026)
        self.assertAlmostEqual(win.ws.gst, 12.5)
        self.assertEqual(manager.table.rowCount(), 2)
        status = win.statusBar().currentMessage()
        self.assertIn("New Co", status)
        self.assertIn("2025-26", status)

        # Duplicate creates from an explicit source and opens it.
        manager.dup_mode_btn.click()
        self.app.processEvents()
        self.assertEqual(manager.mode, "duplicate")
        self.assertIn("categories", manager.mode_caption.text().lower())
        src = win.db.worksheets()[0]
        manager.dup_source.setCurrentIndex(
            manager.dup_source.findData(src.bas_name))
        manager.dup_year.setValue(2026)
        manager.dup_copy_cats.setChecked(True)
        manager.dup_save_btn.click()
        self.app.processEvents()
        self.assertEqual(win.ws.tax_year, 2026)
        self.assertEqual(len(win.db.worksheets()), 3)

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

        # Delete lives in the entry panel ("Delete This Entry"), not on the strip.
        for kind, title in (("income", "Income"), ("expenses", "Expenses"),
                            ("wages", "Wages")):
            page = page_by_title[title]
            button_texts = [b.text() for b in page.findChildren(QPushButton)]
            self.assertNotIn("Edit", button_texts)
            self.assertNotIn("Delete", button_texts)

            before = len(win.db.transactions(win.ws, kind))
            others = {k: len(win.db.transactions(win.ws, k))
                      for k in ("income", "expenses", "wages") if k != kind}
            table = win.tables[kind][0]
            table.selectRow(0)
            self.app.processEvents()
            target = win._selected_id(kind)
            self.assertIsNotNone(target)
            delete_btn = win.entry_panels[kind].delete_btn
            self.assertEqual(delete_btn.text(), "Delete This Entry")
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

        # Double-click puts the row in Edit mode; Update saves it.
        with patch.object(
                gui_qt.QMessageBox, "question",
                return_value=gui_qt.QMessageBox.StandardButton.Yes):
            for kind in ("income", "expenses", "wages"):
                table = win.tables[kind][0]
                table.selectRow(0)
                self.app.processEvents()
                table.doubleClicked.emit(table.model().index(0, 0))
                self.app.processEvents()
                panel = win.entry_panels[kind]
                self.assertEqual(panel.mode, "edit")
                self.assertEqual(panel.title.text(), "Edit")
                panel.fields["notes"].setText("edited via double-click")
                panel.add_btn.click()
                self.app.processEvents()
                rows = win.db.transactions(win.ws, kind)
                self.assertTrue(any(r.get("notes") == "edited via double-click"
                                    for r in rows), kind)

    # ---- worksheet manager ----------------------------------------------
    def test_manager_table_actions_edit_complete_filter_and_open(self):
        def seed(db):
            ws = db.create_worksheet(
                "Alpha", abn="51824753556", tax_year=2025, copy_categories=False)
            self._add_cats(db, ws)
            self._add_txns(db, ws)

        win = self._open_app(seed)
        self.assertEqual(win.tabs.currentIndex(), 0)
        self.assertEqual(win.tabs.tabText(0), "Worksheets")
        manager = win.worksheets_tab
        headers = [manager.table.horizontalHeaderItem(i).text()
                   for i in range(manager.table.columnCount())]
        self.assertEqual(headers, [
            "Created", "Business Name", "Tax Year", "ABN", "GST",
            "Open", "Done", "Edit", "Delete"])
        self.assertEqual(manager.table.rowCount(), 1)
        alpha = win.db.worksheet(2025, "Alpha")
        self.assertEqual(manager.table.item(0, 0).text(),
                         alpha.created_date[:10])
        self.assertEqual(manager.table.item(0, 1).text(), "Alpha")
        self.assertEqual(manager.table.item(0, 2).text(), "2024 - 2025")
        self.assertEqual(manager.table.item(0, 3).text(), "51824753556")
        self.assertEqual(manager.table.item(0, 4).text(), "10%")
        for action in ("open", "done", "edit", "delete"):
            button = manager.row_button(0, action)
            self.assertIsNotNone(button)
            self.assertFalse(button.icon().isNull())
            self.assertTrue(button.toolTip())
            self.assertEqual(button.property("rowAction"), action)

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
        self.assertEqual(manager.table.rowCount(), 2)
        self.assertEqual(manager.new_business.text(), "")

        # Blank business is rejected without changing anything.
        manager.new_business.setText("")
        with patch.object(gui_qt.QMessageBox, "information") as info:
            self.assertFalse(manager.save_new())
        info.assert_called_once()
        self.assertEqual(len(win.db.worksheets()), 2)

        # Row pencil opens the clean Edit mode in the sidebar.
        win.db.add_transaction(
            win.ws, "income",
            {"entry_date": "2025-08-01", "income_category": "Sales",
             "income_type": "Income with GST", "amount": 220.0, "notes": "keep"})
        win._load_worksheets(select_bas_name=win.ws.bas_name)
        manager.refresh()
        old_bas = win.ws.bas_name
        old_tables = [win.db._table(win.ws, k) for k in KINDS]
        beta_row = self._row_for(manager, old_bas)
        self.assertGreaterEqual(beta_row, 0)
        manager.row_button(beta_row, "edit").click()
        self.app.processEvents()
        self.assertEqual(manager.mode, "edit")
        self.assertEqual(manager.form_stack.currentWidget(), manager.edit_page)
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
        status = win.statusBar().currentMessage()
        self.assertIn("Beta Pty", status)
        self.assertIn("2025-26", status)
        self.assertIn("51824753556", status)
        beta_row = self._row_for(manager, old_bas)
        self.assertEqual(manager.table.item(beta_row, 2).text(), "2025 - 2026")

        # Cancel leaves Edit mode and discards unsaved field text.
        manager.edit_business.setText("Discarded")
        manager.edit_cancel_btn.click()
        self.app.processEvents()
        self.assertEqual(manager.mode, "new")
        self.assertEqual(win.db.worksheet(2026, "Beta Pty").business_name,
                         "Beta Pty")

        # Done icon toggles completed/reopen and updates active status.
        beta_row = self._row_for(manager, old_bas)
        manager.row_button(beta_row, "done").click()
        self.app.processEvents()
        raw = win.db.con.execute(
            "SELECT complete FROM bas WHERE bas_name = ?",
            (win.ws.bas_name,)).fetchone()[0]
        self.assertEqual(raw, "TRUE")
        self.assertTrue(win.ws.complete)
        self.assertIn("complete", win.statusBar().currentMessage())
        beta_row = self._row_for(manager, old_bas)
        done_btn = manager.row_button(beta_row, "done")
        self.assertTrue(done_btn.property("completed"))
        self.assertIn("Reopen", done_btn.toolTip())

        # Hide Completed / Show All segmented filter with clear active state.
        self.assertTrue(manager.show_all_btn.isChecked())
        self.assertFalse(manager.hide_completed_btn.isChecked())
        manager.hide_completed_btn.click()
        self.app.processEvents()
        self.assertTrue(manager.hide_completed_btn.isChecked())
        self.assertFalse(manager.show_all_btn.isChecked())
        self.assertEqual(manager.table.rowCount(), 1)
        self.assertEqual(manager.table.item(0, 1).text(), "Alpha")
        self.assertTrue(manager.empty_label.isHidden())
        manager.show_all_btn.click()
        self.app.processEvents()
        self.assertTrue(manager.show_all_btn.isChecked())
        self.assertEqual(manager.table.rowCount(), 2)

        # Reopen from the row Done icon.
        beta_row = self._row_for(manager, old_bas)
        manager.row_button(beta_row, "done").click()
        self.app.processEvents()
        raw = win.db.con.execute(
            "SELECT complete FROM bas WHERE bas_name = ?",
            (win.ws.bas_name,)).fetchone()[0]
        self.assertEqual(raw, "FALSE")
        self.assertFalse(win.ws.complete)
        self.assertIn("open", win.statusBar().currentMessage().lower())

        # Open icon activates the worksheet and switches to the BAS tab.
        alpha_row = self._row_for(manager, alpha.bas_name)
        manager.row_button(alpha_row, "open").click()
        self.app.processEvents()
        self.assertEqual(win.ws.bas_name, alpha.bas_name)
        self.assertEqual(win.tabs.tabText(win.tabs.currentIndex()), "BAS")

        # Double-click also opens the selected worksheet (back to BAS).
        win._show_worksheets_tab()
        beta_row = self._row_for(manager, old_bas)
        manager.table.selectRow(beta_row)
        manager.table.doubleClicked.emit(manager.table.model().index(beta_row, 1))
        self.app.processEvents()
        self.assertEqual(win.ws.bas_name, old_bas)
        self.assertEqual(win.tabs.tabText(win.tabs.currentIndex()), "BAS")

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
        manager.dup_mode_btn.click()
        self.app.processEvents()
        manager.refresh()
        manager.dup_source.setCurrentIndex(
            manager.dup_source.findData(source.bas_name))
        manager.dup_year.setValue(2026)
        manager.dup_copy_cats.setChecked(True)
        manager.dup_save_btn.click()
        self.app.processEvents()
        self.assertEqual(win.ws.business_name, "Alpha")
        self.assertEqual(win.ws.tax_year, 2026)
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

        # Delete non-active from manager leaves the active worksheet alone.
        active_name = win.ws.bas_name
        row_2026 = self._row_for(manager, "alpha2026")
        self.assertGreaterEqual(row_2026, 0)
        manager.table.selectRow(row_2026)
        self.app.processEvents()
        with patch.object(
                gui_qt.QMessageBox, "question",
                return_value=gui_qt.QMessageBox.StandardButton.No):
            manager.row_button(row_2026, "delete").click()
        self.app.processEvents()
        self.assertEqual(len(win.db.worksheets()), 3)

        row_2026 = self._row_for(manager, "alpha2026")
        with patch.object(
                gui_qt.QMessageBox, "question",
                return_value=gui_qt.QMessageBox.StandardButton.Yes):
            manager.row_button(row_2026, "delete").click()
        self.app.processEvents()
        self.assertEqual(len(win.db.worksheets()), 2)
        self.assertEqual(win.ws.bas_name, active_name)

        # Deleting the active worksheet from the manager picks another one.
        row_active = self._row_for(manager, active_name)
        with patch.object(
                gui_qt.QMessageBox, "question",
                return_value=gui_qt.QMessageBox.StandardButton.Yes):
            manager.row_button(row_active, "delete").click()
        self.app.processEvents()
        self.assertEqual(len(win.db.worksheets()), 1)
        self.assertIsNotNone(win.ws)
        self.assertNotEqual(win.ws.bas_name, active_name)

        # Deleting the last active worksheet clears the whole UI.
        manager.refresh()
        with patch.object(
                gui_qt.QMessageBox, "question",
                return_value=gui_qt.QMessageBox.StandardButton.Yes):
            manager.row_button(0, "delete").click()
        self.app.processEvents()
        self.assertEqual(win.db.worksheets(), [])
        self.assertIsNone(win.ws)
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
        self.assertFalse(win.no_worksheet_banner.isVisible())

    def test_contrast_dark_selected_row_actions_are_black_on_yellow(self):
        def seed(db):
            ws = db.create_worksheet(
                "Alpha", abn="51824753556", tax_year=2025,
                copy_categories=False)
            db.set_worksheet_complete(ws, True)

        win = self._open_app(seed)
        try:
            theme.set_theme("dark")
            theme.set_color_theme("contrast")
            win._apply_theme()
            manager = win.worksheets_tab
            manager.table.selectRow(0)
            self.app.processEvents()
            self.assertEqual(theme.colors()["selection_bg"], "#ffff00")
            self.assertEqual(theme.colors()["selection_text"], "#000000")
            for action in ("open", "done", "edit", "delete"):
                button = manager.row_button(0, action)
                self.assertTrue(button.property("rowSelected"))
                img = button.icon().pixmap(24, 24).toImage()
                dark = sum(1 for x in range(24) for y in range(24)
                           if img.pixelColor(x, y).alpha() > 200
                           and img.pixelColor(x, y).lightness() < 40)
                white = sum(1 for x in range(24) for y in range(24)
                            if img.pixelColor(x, y).alpha() > 200
                            and img.pixelColor(x, y).red() > 240
                            and img.pixelColor(x, y).green() > 240
                            and img.pixelColor(x, y).blue() > 240)
                yellow = sum(1 for x in range(24) for y in range(24)
                             if img.pixelColor(x, y).alpha() > 200
                             and img.pixelColor(x, y).red() > 240
                             and img.pixelColor(x, y).green() > 240
                             and img.pixelColor(x, y).blue() < 50)
                self.assertGreater(dark, 0, action)
                self.assertEqual(white, 0, action)
                self.assertEqual(yellow, 0, action)
        finally:
            theme.set_color_theme("classic")
            theme.set_theme("light")

    def test_manager_theme_switch_rebuilds_action_icons(self):
        def seed(db):
            db.create_worksheet(
                "Alpha", abn="51824753556", tax_year=2025, copy_categories=False)

        win = self._open_app(seed)
        manager = win.worksheets_tab
        before = manager.row_button(0, "open").icon().cacheKey()
        theme.set_theme("dark")
        win._apply_theme()
        self.app.processEvents()
        after = manager.row_button(0, "open").icon().cacheKey()
        self.assertNotEqual(before, after)
        self.assertIn(theme.colors()["surface"], manager.styleSheet())


if __name__ == "__main__":
    unittest.main()
