"""Desktop ATO rate check: progress bar, up-to-date tick and error status."""
import os
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QObject, QSettings, Signal
from PySide6.QtWidgets import QApplication

from open_ausbas import gui_qt, theme, ui_bas_sheet
from open_ausbas.db import DataFile


class TestRulesStatusWidgets(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        theme.set_theme("light")
        theme.set_layout("classic")
        theme.set_ui_style("rounded")

    def test_progress_then_up_to_date_tick_and_error(self):
        sheet = ui_bas_sheet.BasSheet(get_data=lambda: (None, None))
        sheet.show()
        self.app.processEvents()
        self.assertTrue(sheet.rules_progress.isHidden())
        self.assertTrue(sheet.rules_status.isHidden())

        sheet.rules_check_started()
        self.app.processEvents()
        self.assertFalse(sheet.rules_progress.isHidden())
        self.assertEqual(sheet.rules_progress.minimum(), 0)
        self.assertEqual(sheet.rules_progress.maximum(), 0)  # indeterminate
        self.assertFalse(sheet.rules_status.isHidden())
        self.assertEqual(sheet.rules_status.text(), "Checking ATO rates…")

        sheet.rules_check_progress(64, 128)
        self.assertEqual(sheet.rules_progress.maximum(), 128)
        self.assertEqual(sheet.rules_progress.value(), 64)

        sheet.rules_check_finished(updated=True, checked_on="2026-12-28")
        self.app.processEvents()
        self.assertTrue(sheet.rules_progress.isHidden())
        self.assertEqual(sheet.rules_progress.value(), 100)
        self.assertEqual(sheet.rules_status.text(), "✓ Up to Date")
        self.assertIn("checked 2026-12-28", sheet.rules_status.toolTip())
        ok = theme.colors()["ok"]
        self.assertIn(ok, sheet.rules_status.styleSheet())

        sheet.rules_check_started()
        sheet.rules_check_failed()
        self.app.processEvents()
        self.assertTrue(sheet.rules_progress.isHidden())
        self.assertEqual(sheet.rules_status.text(),
                         "Could not reach ATO rates")
        self.assertNotIn("✓", sheet.rules_status.text())
        self.assertIn(theme.colors()["bad"], sheet.rules_status.styleSheet())
        sheet.close()


class _FakeRulesThread(QObject):
    progress = Signal(int, int)
    done = Signal(object)

    def __init__(self, parent=None, start_cb=None):
        super().__init__(parent)
        self._start_cb = start_cb

    def isRunning(self):
        return False

    def start(self):
        if self._start_cb:
            self._start_cb(self)


class TestRulesUpdateThreadWiring(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        theme.set_theme("light")
        self.tmp = tempfile.mkdtemp()
        qbs = os.path.join(self.tmp, "data", "OpenAusBAS.qbs")
        with DataFile(qbs, read_only=False) as db:
            db.create_worksheet("Test Co", abn="51824753556", tax_year=2025,
                                copy_categories=False)
        self.qbs = qbs
        settings = QSettings(
            os.path.join(self.tmp, "settings.ini"), QSettings.Format.IniFormat)
        patches = [
            patch.object(gui_qt, "_make_settings", lambda: settings),
            patch.object(gui_qt.App, "_start_rules_check", lambda self: None),
            patch.object(gui_qt.App, "_start_update_check", lambda self: None),
            patch.object(gui_qt.App, "_mark_data_changed", lambda self: None),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        self.win = gui_qt.App(qbs)
        self.win.show()
        self.app.processEvents()
        self.addCleanup(self._close)

    def _close(self):
        try:
            self.win.db.close()
        except Exception:
            pass
        self.win.close()
        self.app.processEvents()
        self.win.deleteLater()
        self.app.processEvents()

    def test_check_now_shows_progress_and_tick(self):
        sheet = self.win.bas_sheet
        holder = {}

        def start(thread):
            holder["thread"] = thread
            thread.progress.emit(32, 64)

        def factory(parent=None):
            thread = _FakeRulesThread(parent, start_cb=start)
            holder["fake"] = thread
            return thread

        with patch.object(gui_qt, "RulesUpdateThread", factory):
            sheet.rules_check_btn.click()
            self.app.processEvents()
            self.assertEqual(sheet.rules_status.text(),
                             "Checking ATO rates…")
            self.assertFalse(sheet.rules_progress.isHidden())
            self.assertEqual(sheet.rules_progress.maximum(), 64)
            self.assertEqual(sheet.rules_progress.value(), 32)
            holder["fake"].done.emit(
                {"status": "up_to_date", "path": None, "error": None})
            self.app.processEvents()
        self.assertEqual(sheet.rules_status.text(), "✓ Up to Date")
        self.assertTrue(sheet.rules_progress.isHidden())
        self.assertIn(theme.colors()["ok"], sheet.rules_status.styleSheet())

    def test_offline_error_is_not_green_tick(self):
        sheet = self.win.bas_sheet

        def start(thread):
            thread.done.emit({"status": "error", "path": None,
                              "error": "offline"})

        with patch.object(gui_qt, "RulesUpdateThread",
                          lambda parent=None: _FakeRulesThread(
                              parent, start_cb=start)):
            sheet.rules_check_btn.click()
            self.app.processEvents()
        self.assertEqual(sheet.rules_status.text(),
                         "Could not reach ATO rates")
        self.assertNotIn("✓", sheet.rules_status.text())
        self.assertTrue(sheet.rules_progress.isHidden())
        self.assertIn(theme.colors()["bad"], sheet.rules_status.styleSheet())

    def test_thread_emits_progress_and_structured_results(self):
        def fake_update(progress=None):
            progress(5, 10)
            progress(10, 10)
            return None

        with patch.object(gui_qt.rules_mod, "check_for_update", fake_update):
            thread = gui_qt.RulesUpdateThread()
            progress = []
            done = []
            thread.progress.connect(lambda d, t: progress.append((d, t)))
            thread.done.connect(lambda r: done.append(r))
            thread.start()
            self.assertTrue(thread.wait(3000))
            self.app.processEvents()
        self.assertEqual(progress, [(5, 10), (10, 10)])
        self.assertEqual(done[0]["status"], "up_to_date")

    def test_thread_error_result(self):
        def boom(progress=None):
            raise OSError("no network")

        with patch.object(gui_qt.rules_mod, "check_for_update", boom):
            thread = gui_qt.RulesUpdateThread()
            done = []
            thread.done.connect(lambda r: done.append(r))
            thread.start()
            self.assertTrue(thread.wait(3000))
            self.app.processEvents()
        self.assertEqual(done[0]["status"], "error")
        self.assertIn("no network", done[0]["error"])

    def test_thread_accepts_old_check_for_update_hook(self):
        with patch.object(gui_qt.rules_mod, "check_for_update",
                          lambda: None):
            thread = gui_qt.RulesUpdateThread()
            done = []
            thread.done.connect(lambda r: done.append(r))
            thread.start()
            self.assertTrue(thread.wait(3000))
            self.app.processEvents()
        self.assertEqual(done[0]["status"], "up_to_date")


if __name__ == "__main__":
    unittest.main()
