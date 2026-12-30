import os
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent, QSettings, Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QApplication, QProgressBar, QScrollArea

from open_ausbas import gui_qt, theme, ui_tutorial
from open_ausbas.db import DataFile
from open_ausbas.ui_settings import SettingsDialog


class TestTutorial(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        theme.set_theme("light")
        theme.set_layout("classic")
        theme.set_ui_style("rounded")
        self.tmp = tempfile.mkdtemp()
        qbs = os.path.join(self.tmp, "data", "OpenAusBAS.qbs")
        with DataFile(qbs, read_only=False) as db:
            db.create_worksheet("Test Co", abn="51824753556", tax_year=2025)
        self.settings = QSettings(
            os.path.join(self.tmp, "settings.ini"), QSettings.Format.IniFormat)
        patches = [
            patch.object(gui_qt, "_make_settings", lambda: self.settings),
            patch.object(gui_qt.App, "_start_rules_check", lambda self: None),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        self.win = gui_qt.App(qbs)
        self.win.cloud_status_info = lambda: {
            "available": False, "configured": False, "connected": False,
            "email": None, "detail": "unavailable in test",
        }
        self.win.show()
        self.app.processEvents()
        self.addCleanup(self._close_window)

    def _close_window(self):
        try:
            overlay = getattr(self.win, "_tutorial_overlay", None)
            if overlay is not None:
                overlay.skip()
        except Exception:
            pass
        self.app.processEvents()
        try:
            self.win.db.close()
        except Exception:
            pass
        self.win.close()
        self.settings.sync()
        self.app.processEvents()
        self.win.deleteLater()
        self.app.processEvents()
        self.win = None

    def test_first_launch_shows_once(self):
        self.assertFalse(ui_tutorial.tutorial_seen(self.settings))
        overlay = ui_tutorial.maybe_show_tutorial(self.win, self.settings)
        self.assertIsNotNone(overlay)
        self.assertTrue(overlay.isVisible())
        self.assertEqual(overlay.index, 0)
        overlay.skip()
        self.app.processEvents()
        self.assertTrue(ui_tutorial.tutorial_seen(self.settings))
        self.assertIsNone(
            ui_tutorial.maybe_show_tutorial(self.win, self.settings))

    def test_skip_button_closes_and_persists(self):
        overlay = ui_tutorial.show_tutorial(self.win, self.settings)
        reasons = []
        overlay.closed.connect(reasons.append)
        self.assertTrue(overlay.isVisible())
        overlay.skip_btn.click()
        self.app.processEvents()
        self.assertFalse(overlay.isVisible())
        self.assertEqual(reasons, ["skip"])
        self.assertTrue(ui_tutorial.tutorial_seen(self.settings))
        self.assertIsNone(getattr(self.win, "_tutorial_overlay", None))

    def test_dismiss_via_close_marks_seen(self):
        overlay = ui_tutorial.show_tutorial(self.win, self.settings)
        self.assertTrue(overlay.isVisible())
        overlay.close()
        self.app.processEvents()
        self.assertFalse(overlay.isVisible())
        self.assertTrue(ui_tutorial.tutorial_seen(self.settings))

    def test_escape_key_closes_and_marks_seen(self):
        overlay = ui_tutorial.show_tutorial(self.win, self.settings)
        event = QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Escape,
                          Qt.KeyboardModifier.NoModifier)
        overlay.keyPressEvent(event)
        self.app.processEvents()
        self.assertFalse(overlay.isVisible())
        self.assertTrue(ui_tutorial.tutorial_seen(self.settings))

    def test_next_back_and_done_step(self):
        overlay = ui_tutorial.show_tutorial(self.win, self.settings)
        total = len(overlay.steps)
        self.assertGreaterEqual(total, 20)
        self.assertLessEqual(total, 24)
        self.assertFalse(overlay.back_btn.isEnabled())
        overlay.next_btn.click()
        self.assertEqual(overlay.index, 1)
        self.assertTrue(overlay.back_btn.isEnabled())
        overlay.back_btn.click()
        self.assertEqual(overlay.index, 0)
        for _ in range(total - 1):
            overlay.next_btn.click()
        self.assertEqual(overlay.index, total - 1)
        self.assertEqual(overlay.step["key"], "finish")
        self.assertEqual(overlay.next_btn.text(), "Done")
        overlay.next_btn.click()
        self.app.processEvents()
        self.assertFalse(overlay.isVisible())
        self.assertTrue(ui_tutorial.tutorial_seen(self.settings))

    def test_tutorial_covers_expected_areas(self):
        overlay = ui_tutorial.show_tutorial(self.win, self.settings)
        keys = [step["key"] for step in overlay.steps]
        for key in ("welcome", "worksheet_bar", "worksheet_dialog",
                    "worksheet_manager", "categories_overview",
                    "category_fields", "income", "expenses", "wages",
                    "records_tools", "repeats", "bas_overview", "bas_extras", "data_health",
                    "bas_actions", "reports", "report_transactions", "exports",
                    "files", "cloud_sync", "settings", "updates", "finish"):
            self.assertIn(key, keys)
        combined = "\n".join(str(step.get("body", ""))
                             for step in overlay.steps)
        for term in (
                "data folder", "New worksheet", "ABN", "tax year", "GST rate",
                "Categories", "Income with GST", "GST-Free Income",
                "Export Income", "Capital Expense", "Business Use",
                "PAYG Tax Withheld", "Withheld No ABN", "Withheld Other",
                "Superannuation", "Repeats",
                "duplicate", "Show All Options", "G1", "G2", "G3", "G10",
                "G11", "G21", "G22", "G24", "1A", "1B",
                "W1", "W2", "W3", "W4", "W5", "5A", "6A", "6B", "7C", "7D",
                "1C", "1D", "1E", "1F", "8A", "8B", "does not lodge",
                "Data Health", "Profit and Loss", "PDF", "CSV",
                "Monthly", "July to June", "GST Summary", "PAYG Withholding",
                "Copy summary", "Edit", "T7", "T8", "T9", "T4",
                "Up to Date", "Export BAS PDF", "OpenAusBAS footer",
                "HTML", "backups/", "exports/", "openausbas-sync.qbs",
                "Sync now", "Disconnect", "conflict", "no OpenAusBAS server",
                "Classic", "Theme", "Layout", "Spacious", "Compact",
                "Rounded", "High Contrast", "Sound effects", "About",
                "MIT", "GitHub", "ATO", "not tax advice", "does not lodge",
                "stays on this device", "offline", "system default",
                "Update now", "Later",
                "Tutorial", "single top navigation row",
                "far top-left", "Categories", "Income", "Expenses", "Wages",
                "BAS", "Data Health", "Reports",
                "OpenAusBAS watermark", "status bar", "WORKSHEET MANAGER",
                "Worksheet Manager", "Show All", "Hide Completed",
                "Import .qbs", "Copy Income and Expense Categories",
                "Mark Completed", "Reopen", "blue folder icon",
                "green check icon", "orange pencil icon", "red bin icon",
                "switches to the **BAS**", "Created", "Business Name",
                "Tax Year", "ABN", "GST", "double-click", "Update",
                "Delete This Entry", "Income Transactions",
                "Expenses Transactions", "Wages Transactions", "Totals",
                "unused", "search", "Filter", "TOTAL", "FILTERED",
                "Export TSV", "Page N of M", "Shift", "Use this device",
                "Use Google Drive", "Not now"):
            self.assertIn(term, combined, f"tutorial missing {term!r}")
        for stale in ("Manage worksheets", "Worksheet** selector",
                      "New worksheet** card", "stacked", "Calculator",
                      "Full export", "scratchpad", "no Edit button",
                      "Qt widget style", "seven themes/layouts",
                      "Qt widget style applies on OK"):
            self.assertNotIn(stale, combined, f"tutorial still mentions {stale!r}")
        chapters = {step.get("chapter") for step in overlay.steps}
        self.assertGreaterEqual(len(chapters), 8)
        overlay.skip()

    def test_rich_body_text_is_scrollable_and_bounded(self):
        overlay = ui_tutorial.show_tutorial(self.win, self.settings)
        self.app.processEvents()
        self.assertIsInstance(overlay.body_scroll, QScrollArea)
        self.assertTrue(overlay.body_scroll.widgetResizable())
        self.assertLessEqual(overlay.body_scroll.maximumHeight(), 300)
        self.assertGreater(overlay.body_scroll.maximumHeight(), 0)
        self.assertGreater(overlay.card.maximumHeight(), 0)
        self.assertEqual(overlay.body_label.textFormat(),
                         Qt.TextFormat.RichText)
        # Move to a long multi-section step and check rich markup.
        keys = [step["key"] for step in overlay.steps]
        overlay._show_step(keys.index("bas_extras"))
        self.app.processEvents()
        body = overlay.body_label.text()
        self.assertIn("<p", body)
        self.assertIn("<b>", body)
        self.assertIn("<ul", body)
        self.assertIn("<li", body)
        self.assertIn("does not lodge", body)
        self.assertGreaterEqual(overlay.body_scroll.verticalScrollBar().minimum(), 0)
        overlay.skip()

    def test_progress_chapter_and_accessibility(self):
        overlay = ui_tutorial.show_tutorial(self.win, self.settings)
        self.app.processEvents()
        total = len(overlay.steps)
        self.assertTrue(overlay.chapter_label.text())
        self.assertEqual(overlay.step_label.text(), f"Step 1 of {total}")
        self.assertIsInstance(overlay.progress_bar, QProgressBar)
        self.assertEqual(overlay.progress_bar.maximum(), total)
        self.assertEqual(overlay.progress_bar.value(), 1)
        self.assertTrue(overlay.accessibleName())
        self.assertTrue(overlay.body_label.accessibleDescription())
        self.assertIn("previous", overlay.back_btn.toolTip().lower())
        self.assertIn("esc", overlay.skip_btn.toolTip().lower())
        overlay.next_btn.click()
        self.app.processEvents()
        self.assertEqual(overlay.step_label.text(), f"Step 2 of {total}")
        self.assertEqual(overlay.progress_bar.value(), 2)
        self.assertTrue(overlay.chapter_label.text())
        overlay.skip()

    def test_steps_target_real_widgets(self):
        overlay = ui_tutorial.show_tutorial(self.win, self.settings)
        keys = [step["key"] for step in overlay.steps]
        for i, step in enumerate(overlay.steps):
            overlay._show_step(i)
            self.app.processEvents()
            if step["key"] == "finish":
                self.assertTrue(overlay.spot_rect.isNull())
            else:
                self.assertFalse(
                    overlay.spot_rect.isNull(),
                    f"step {step['key']} has no spotlight target")
        manager = self.win.worksheets_tab
        nav_targets = overlay.steps[keys.index("worksheet_bar")]["target"](
            self.win)
        self.assertEqual(
            [w.text() for w in nav_targets],
            self.win.nav_order)
        new_targets = overlay.steps[keys.index("worksheet_dialog")]["target"](
            self.win)
        for widget in (manager.new_business, manager.new_year,
                       manager.new_abn, manager.new_gst,
                       manager.new_save_btn):
            self.assertIn(widget, new_targets)
        manager_targets = overlay.steps[keys.index("worksheet_manager")][
            "target"](self.win)
        for widget in (manager.table, manager.sidebar,
                       manager.show_all_btn, manager.hide_completed_btn,
                       manager.import_btn):
            self.assertIn(widget, manager_targets)
        overlay.skip()

    def test_replay_from_settings_even_when_seen(self):
        ui_tutorial.mark_tutorial_seen(self.settings)
        self.assertIsNone(
            ui_tutorial.maybe_show_tutorial(self.win, self.settings))
        dialog = SettingsDialog(self.win)
        dialog.show()
        self.app.processEvents()
        self.assertEqual(dialog.tutorial_btn.text(), "Tutorial")
        dialog.tutorial_btn.click()
        self.app.processEvents()
        self.app.processEvents()
        overlay = getattr(self.win, "_tutorial_overlay", None)
        self.assertIsNotNone(overlay)
        self.assertTrue(overlay.isVisible())
        self.assertEqual(dialog.result(), dialog.DialogCode.Rejected)
        overlay.skip()
        self.app.processEvents()

    def test_overlay_styles_follow_dark_theme(self):
        theme.set_theme("dark")
        overlay = ui_tutorial.show_tutorial(self.win, self.settings)
        self.assertIn(theme.colors()["surface"], overlay.card.styleSheet())
        self.assertFalse(overlay.spot_rect.isNull())
        theme.set_theme("light")
        overlay.apply_theme()
        self.assertIn(theme.colors()["surface"], overlay.card.styleSheet())
        overlay.skip()


if __name__ == "__main__":
    unittest.main()
