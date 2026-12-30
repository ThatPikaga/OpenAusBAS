import os
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication

from open_ausbas import gui_qt, theme
from open_ausbas.db import DataFile
from open_ausbas.ui_settings import SettingsDialog


class TestAppearanceSettingsPersistence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        theme.set_theme("light")
        theme.set_color_theme("classic")
        theme.set_layout("classic")
        theme.set_ui_style("rounded")
        self.tmp = tempfile.mkdtemp(prefix="openausbas-settings-ui-")
        self.qbs = os.path.join(self.tmp, "data", "OpenAusBAS.qbs")
        with DataFile(self.qbs, read_only=False) as db:
            db.create_worksheet("Test Co", abn="51824753556", tax_year=2025)
        self.settings = QSettings(
            os.path.join(self.tmp, "settings.ini"),
            QSettings.Format.IniFormat)
        patches = [
            patch.object(gui_qt, "_make_settings", lambda: self.settings),
            patch.object(gui_qt.App, "_start_rules_check", lambda self: None),
            patch.object(gui_qt.App, "_start_update_check", lambda self: None),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        self.windows = []

    def tearDown(self):
        for win in self.windows:
            try:
                win.db.close()
            except Exception:
                pass
            win.close()
            win.deleteLater()
        self.app.processEvents()
        theme.set_theme("light")
        theme.set_color_theme("classic")
        theme.set_layout("classic")
        theme.set_ui_style("rounded")

    def _open_app(self):
        win = gui_qt.App(self.qbs)
        win.cloud_status_info = lambda: {
            "available": False, "configured": False, "connected": False,
            "email": None, "detail": "unavailable in test",
        }
        win.show()
        self.app.processEvents()
        self.windows.append(win)
        return win

    def test_old_combined_layout_migrates_to_colour_theme(self):
        self.settings.setValue("theme", "dark")
        self.settings.setValue("layout", "ocean")
        self.settings.setValue("ui_style", "flat")
        self.settings.setValue("qt_style", "Fusion")
        self.settings.sync()
        win = self._open_app()
        self.assertTrue(theme.is_dark())
        self.assertEqual(theme.color_theme_name(), "ocean")
        self.assertEqual(theme.layout_name(), "classic")
        self.assertEqual(theme.ui_style_name(), "flat")
        self.assertFalse(self.settings.contains("qt_style"))
        self.assertEqual(win.settings.value("color_theme"), "ocean")
        self.assertEqual(win.settings.value("theme"), "ocean")
        self.assertEqual(win.settings.value("layout"), "classic")
        self.assertEqual(win.settings.value("ui_style"), "flat")
        self.assertEqual(win.settings.value("mode"), "dark")

    def test_old_compact_layout_migrates_to_compact_layout(self):
        self.settings.setValue("theme", "light")
        self.settings.setValue("layout", "compact")
        self.settings.sync()
        self._open_app()
        self.assertEqual(theme.color_theme_name(), "classic")
        self.assertEqual(theme.layout_name(), "compact")
        self.assertEqual(self.settings.value("color_theme"), "classic")
        self.assertEqual(self.settings.value("layout"), "compact")

    def test_split_settings_persist_and_preview_cancel_restores(self):
        win = self._open_app()
        dlg = SettingsDialog(win)
        dlg.show()
        self.app.processEvents()
        from PySide6.QtGui import QImage
        before_img = win.nav_buttons["Worksheets"].icon().pixmap(
            32, 32).toImage().convertToFormat(QImage.Format.Format_ARGB32)
        dlg.theme_combo.setCurrentIndex(
            dlg.theme_combo.findData("emerald"))
        dlg.layout_combo.setCurrentIndex(
            dlg.layout_combo.findData("spacious"))
        dlg.ui_style_combo.setCurrentIndex(
            dlg.ui_style_combo.findData("sharp"))
        dlg.sound_check.setChecked(False)
        self.app.processEvents()
        # Live preview updates the app colours and icons.
        self.assertEqual(theme.color_theme_name(), "emerald")
        self.assertEqual(theme.layout_name(), "spacious")
        self.assertEqual(theme.ui_style_name(), "sharp")
        preview_img = win.nav_buttons["Worksheets"].icon().pixmap(
            32, 32).toImage().convertToFormat(QImage.Format.Format_ARGB32)
        self.assertNotEqual(before_img, preview_img)
        self.assertIn(theme.colors()["selected_tab_bg"], win.styleSheet())

        dlg.reject()
        self.app.processEvents()
        self.assertEqual(theme.color_theme_name(), "classic")
        self.assertEqual(theme.layout_name(), "classic")
        self.assertEqual(theme.ui_style_name(), "rounded")
        self.assertTrue(win.sound.enabled)
        after_img = win.nav_buttons["Worksheets"].icon().pixmap(
            32, 32).toImage().convertToFormat(QImage.Format.Format_ARGB32)
        self.assertEqual(after_img, before_img)

    def test_accept_persists_theme_layout_ui_style_separately(self):
        win = self._open_app()
        dlg = SettingsDialog(win)
        dlg.show()
        self.app.processEvents()
        dlg.theme_combo.setCurrentIndex(
            dlg.theme_combo.findData("contrast"))
        dlg.layout_combo.setCurrentIndex(
            dlg.layout_combo.findData("compact"))
        dlg.ui_style_combo.setCurrentIndex(
            dlg.ui_style_combo.findData("outlined"))
        dlg.accept()
        self.app.processEvents()
        self.assertEqual(win.settings.value("color_theme"), "contrast")
        self.assertEqual(win.settings.value("theme"), "contrast")
        self.assertEqual(win.settings.value("layout"), "compact")
        self.assertEqual(win.settings.value("ui_style"), "outlined")
        self.assertIn(theme.colors()["on_accent"], win.styleSheet())
        self.assertIn(theme.colors()["selected_tab_bg"], win.styleSheet())

        # A fresh App instance reads the split settings back.
        theme.set_theme("light")
        theme.set_color_theme("classic")
        theme.set_layout("classic")
        theme.set_ui_style("rounded")
        win2 = self._open_app()
        self.assertEqual(theme.color_theme_name(), "contrast")
        self.assertEqual(theme.layout_name(), "compact")
        self.assertEqual(theme.ui_style_name(), "outlined")
        self.assertIsNotNone(win2)

    def test_new_colour_themes_load_and_preview_in_settings(self):
        win = self._open_app()
        dlg = SettingsDialog(win)
        dlg.show()
        self.app.processEvents()
        self.assertEqual(dlg.theme_combo.count(), len(theme.COLOR_THEMES))
        for key in ("rose", "forest", "nord", "amber"):
            idx = dlg.theme_combo.findData(key)
            self.assertGreaterEqual(idx, 0, f"{key} missing from Theme dropdown")
            dlg.theme_combo.setCurrentIndex(idx)
            self.app.processEvents()
            self.assertEqual(theme.color_theme_name(), key)
            self.assertEqual(theme.colors()["theme"], key)
            self.assertIn(theme.colors()["selected_tab_bg"],
                          win.styleSheet())
        dlg.accept()
        self.app.processEvents()
        self.assertEqual(self.settings.value("color_theme"), "amber")
        self.assertEqual(self.settings.value("theme"), "amber")

    def test_theme_toggle_persists_mode_without_overwriting_colour_theme(self):
        win = self._open_app()
        win.preview_theme("violet")
        win.apply_settings("violet", "classic", "rounded", True, True)
        win._toggle_theme()
        self.assertTrue(theme.is_dark())
        self.assertEqual(win.settings.value("color_theme"), "violet")
        self.assertEqual(win.settings.value("theme"), "violet")
        self.assertEqual(win.settings.value("mode"), "dark")

    def test_watermark_uses_theme_colours_in_dark_contrast(self):
        theme.set_theme("light")
        theme.set_color_theme("contrast")
        wm = gui_qt.FancyText("OpenAusBAS")
        wm.show()
        self.app.processEvents()
        light_img = wm.grab().toImage()
        theme.set_theme("dark")
        theme.set_color_theme("contrast")
        wm.update()
        self.app.processEvents()
        dark_img = wm.grab().toImage()
        wm.close()
        self.assertNotEqual(light_img, dark_img)
        yellow = sum(
            1 for x in range(dark_img.width()) for y in range(dark_img.height())
            if dark_img.pixelColor(x, y).alpha() > 0
            and dark_img.pixelColor(x, y).red() > 200
            and dark_img.pixelColor(x, y).green() > 200
            and dark_img.pixelColor(x, y).blue() < 100)
        self.assertGreater(yellow, 100)


if __name__ == "__main__":
    unittest.main()
