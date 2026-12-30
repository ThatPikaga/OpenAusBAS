import os
import shutil
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import (
    QApplication,
    QTableWidget,
    QTableWidgetItem,
)

from open_ausbas import gui_qt, paths, theme, ui_tables
from open_ausbas.db import DataFile


class TestSharedTableHelper(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def tearDown(self):
        theme.set_theme("light")
        theme.set_layout("classic")
        theme.set_ui_style("rounded")

    def test_header_floor_even_spare_and_horizontal_scroll(self):
        theme.set_layout("classic")
        theme.set_ui_style("rounded")
        t = QTableWidget(2, 3)
        t.setHorizontalHeaderLabels(["Alpha", "Business Income Categories", "Delete"])
        for row, values in enumerate([("1", "2", "3"), ("x", "short", "y")]):
            for col, value in enumerate(values):
                t.setItem(row, col, QTableWidgetItem(value))
        t.resize(760, 240)
        t.show()
        self.app.processEvents()

        hdr = t.horizontalHeader()
        natural = ui_tables.natural_widths(t)
        fit = ui_tables.fit_table(t, mode="even")
        self.app.processEvents()
        self.assertEqual(len(fit), 3)
        for col in range(t.columnCount()):
            self.assertGreaterEqual(t.columnWidth(col), natural[col])
            self.assertGreaterEqual(t.columnWidth(col), hdr.sectionSizeHint(col))
        # A short value like "1" still keeps the whole heading visible.
        heading = t.horizontalHeaderItem(0).text()
        self.assertGreaterEqual(t.columnWidth(0),
                                t.fontMetrics().horizontalAdvance(heading))
        # Spare viewport width is shared evenly after natural widths.
        extras = [t.columnWidth(i) - natural[i] for i in range(3)]
        self.assertLessEqual(max(extras) - min(extras), 1)
        self.assertGreaterEqual(sum(t.columnWidth(i) for i in range(3)),
                                t.viewport().width() - 2)
        t.close()

        # Long content grows the column and the table scrolls horizontally.
        wide = QTableWidget(1, 2)
        wide.setHorizontalHeaderLabels(["Name", "Notes"])
        long_note = "A very long note that should never be cut off " * 5
        wide.setItem(0, 0, QTableWidgetItem("Short"))
        wide.setItem(0, 1, QTableWidgetItem(long_note))
        wide.resize(320, 180)
        wide.show()
        self.app.processEvents()
        wide_natural = ui_tables.natural_widths(wide)
        ui_tables.fit_table(wide, mode="even")
        self.app.processEvents()
        self.assertGreaterEqual(wide_natural[1],
                                wide.fontMetrics().horizontalAdvance(long_note))
        self.assertGreaterEqual(wide.columnWidth(1), wide_natural[1])
        self.assertGreater(wide.horizontalScrollBar().maximum(), 0)
        wide.close()

    def test_auto_fitter_refits_on_resize(self):
        t = QTableWidget(0, 2)
        t.setHorizontalHeaderLabels(["One", "Two"])
        t.resize(300, 180)
        t.show()
        ui_tables.attach_table_autofit(t, mode="even")
        self.app.processEvents()
        first_sum = sum(t.columnWidth(i) for i in range(2))
        t.resize(620, 180)
        self.app.processEvents()
        second_sum = sum(t.columnWidth(i) for i in range(2))
        self.assertGreater(second_sum, first_sum)
        self.assertGreaterEqual(second_sum, t.viewport().width() - 2)
        t.close()


class TestAppTableAndControlSizing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        theme.set_theme("light")
        theme.set_layout("classic")
        theme.set_ui_style("rounded")
        self.tmp = tempfile.mkdtemp(prefix="openausbas-tables-")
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
        theme.set_theme("light")
        theme.set_layout("classic")
        theme.set_ui_style("rounded")
        paths._ROOT = self._old_root
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _open_app(self):
        with DataFile(self.qbs, read_only=False) as db:
            ws = db.create_worksheet(
                "Alpha", abn="51824753556", tax_year=2025)
            db.create_worksheet(
                "A Very Long Business Name Proprietary Limited",
                abn="12345678901", tax_year=2024)
            db.add_category(ws, {"category": "1", "category_type": "INCOME",
                                 "includes_gst": "Yes", "business_use": 100})
            db.add_category(ws, {"category": "Office", "category_type": "EXPENSE",
                                 "includes_gst": "Yes", "business_use": 100})
            db.add_category(ws, {"category": "Alex", "category_type": "EMPLOYEE",
                                 "super_percent": 11.0})
            db.add_transaction(ws, "income", {
                "entry_date": "2024-08-01", "income_category": "1",
                "income_type": "Income with GST", "amount": 110.0,
                "notes": "a long note " * 12})
        win = gui_qt.App(self.qbs)
        win.cloud_status_info = lambda: {
            "available": False, "configured": False, "connected": False,
            "email": None, "detail": "test",
        }
        win.show()
        self.app.processEvents()
        self.wins.append(win)
        return win

    def _show_tab(self, win, title):
        for i in range(win.tabs.count()):
            if win.tabs.tabText(i) == title:
                win.tabs.setCurrentIndex(i)
                self.app.processEvents()
                return
        self.fail(f"missing tab {title}")

    def _apply_style(self, win, layout, style="outlined"):
        theme.set_layout(layout)
        theme.set_ui_style(style)
        win._apply_theme()
        self.app.processEvents()

    def test_categories_tables_fit_headings_and_share_spare_evenly(self):
        win = self._open_app()
        self._show_tab(win, "Categories")
        self._apply_style(win, "emerald")
        for ctype, table in win.cat_tables.items():
            hdr = table.horizontalHeader()
            natural = ui_tables.natural_widths(table)
            extras = []
            for col in range(table.columnCount()):
                width = table.columnWidth(col)
                heading = table.horizontalHeaderItem(col).text()
                self.assertGreaterEqual(
                    width, hdr.sectionSizeHint(col),
                    f"{ctype} column {col} chopped {heading!r}")
                self.assertGreaterEqual(
                    width,
                    hdr.fontMetrics().horizontalAdvance(heading),
                    f"{ctype} column {col} narrower than heading text")
                self.assertGreaterEqual(width, natural[col])
                extras.append(width - natural[col])
            self.assertLessEqual(max(extras) - min(extras), 1,
                                 f"{ctype} spare width was not even: {extras}")
            self.assertGreaterEqual(
                sum(table.columnWidth(c) for c in range(table.columnCount())),
                table.viewport().width() - 2)

    def test_worksheets_headers_action_columns_and_centred_buttons(self):
        win = self._open_app()
        self._show_tab(win, "Worksheets")
        self._apply_style(win, "emerald")
        manager = win.worksheets_tab
        table = manager.table
        hdr = table.horizontalHeader()
        for col in range(table.columnCount()):
            heading = table.horizontalHeaderItem(col).text()
            self.assertGreaterEqual(table.columnWidth(col),
                                    hdr.sectionSizeHint(col),
                                    f"chopped heading {heading!r}")
            if heading in ("Open", "Done", "Edit", "Delete"):
                self.assertGreaterEqual(
                    table.columnWidth(col),
                    hdr.fontMetrics().horizontalAdvance(heading))
        # Data columns fit their longest cell content.
        fm = table.fontMetrics()
        for row in range(table.rowCount()):
            for col in range(5):
                item = table.item(row, col)
                self.assertGreaterEqual(table.columnWidth(col),
                                        fm.horizontalAdvance(item.text()))
        # Row action buttons stay centred in their cells.
        for action in ("open", "done", "edit", "delete"):
            button = manager.row_button(0, action)
            self.assertIsNotNone(button)
            cell = button.parentWidget()
            self.assertLessEqual(
                abs(button.geometry().center().x() - cell.rect().center().x()), 1)
            self.assertLessEqual(
                abs(button.geometry().center().y() - cell.rect().center().y()), 1)

    def test_period_buttons_fit_text_after_style_change(self):
        win = self._open_app()
        self._show_tab(win, "Income")
        view = win.records["income"]
        for layout, style in (("emerald", "outlined"), ("violet", "sharp"),
                              ("compact", "flat")):
            self._apply_style(win, layout, style)
            for button in view.period._buttons:
                need = button.fontMetrics().horizontalAdvance(button.text())
                self.assertGreaterEqual(button.width(), need,
                                        f"{layout} clipped {button.text()!r}")
                self.assertGreaterEqual(button.minimumWidth(), need)

    def test_bas_edit_buttons_do_not_clip_after_style_change(self):
        win = self._open_app()
        self._show_tab(win, "BAS")
        self._apply_style(win, "emerald", "outlined")
        sheet = win.bas_sheet
        for button in sheet._edit_buttons.values():
            need = button.fontMetrics().horizontalAdvance(button.text())
            self.assertGreaterEqual(button.width(), need)
            self.assertGreater(button.maximumWidth(), 60)

    def test_records_report_and_health_headers_never_clip(self):
        win = self._open_app()
        self._show_tab(win, "Income")
        self._apply_style(win, "emerald", "outlined")
        for kind in ("income", "expenses", "wages"):
            table = win.tables[kind][0]
            hdr = table.horizontalHeader()
            for col in range(table.columnCount()):
                heading = table.horizontalHeaderItem(col).text()
                self.assertGreaterEqual(
                    table.columnWidth(col), hdr.sectionSizeHint(col),
                    f"{kind} chopped {heading!r}")
                self.assertGreaterEqual(
                    table.columnWidth(col),
                    hdr.fontMetrics().horizontalAdvance(heading))

        self._show_tab(win, "Reports")
        win._set_report_kind("income_transactions")
        self._apply_style(win, "emerald", "outlined")
        report = win.report_table
        hdr = report.horizontalHeader()
        for col in range(report.columnCount()):
            self.assertGreaterEqual(report.columnWidth(col),
                                    hdr.sectionSizeHint(col))
        # Long Notes content is not truncated.
        notes_col = report.columnCount() - 1
        long_note = win.db.transactions(win.ws, "income")[0]["notes"]
        self.assertGreaterEqual(
            report.columnWidth(notes_col),
            report.fontMetrics().horizontalAdvance(long_note))

        self._show_tab(win, "Data Health")
        health = win.health_tab.table
        hdr = health.horizontalHeader()
        for col in range(health.columnCount()):
            self.assertGreaterEqual(health.columnWidth(col),
                                    hdr.sectionSizeHint(col))
        # At least one row was populated and its issue column fits content.
        self.assertGreater(health.rowCount(), 0)


if __name__ == "__main__":
    unittest.main()
