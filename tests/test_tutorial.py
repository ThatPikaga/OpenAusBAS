import os
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication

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

    def test_next_back_and_finish_step(self):
        overlay = ui_tutorial.show_tutorial(self.win, self.settings)
        total = len(overlay.steps)
        self.assertGreaterEqual(total, 8)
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
        self.assertEqual(overlay.next_btn.text(), "Finish")
        overlay.next_btn.click()
        self.app.processEvents()
        self.assertFalse(overlay.isVisible())
        self.assertTrue(ui_tutorial.tutorial_seen(self.settings))

    def test_tutorial_covers_expected_areas(self):
        overlay = ui_tutorial.show_tutorial(self.win, self.settings)
        keys = [step["key"] for step in overlay.steps]
        for key in ("worksheet", "entry", "bas", "calculator",
                    "reports", "exports", "settings", "finish"):
            self.assertIn(key, keys)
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
