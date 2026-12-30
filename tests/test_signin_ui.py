import os
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QLineEdit, QWidget

from open_ausbas import __version__, theme, ui_settings
from open_ausbas.cloud_sync import GoogleOAuthConfig
from open_ausbas.sound import SoundPlayer
from open_ausbas.ui_settings import SettingsDialog


class FakeSettings:
    def value(self, key, default=None):
        return default


class FakeApp(QWidget):
    def __init__(self, status):
        super().__init__()
        self.settings = FakeSettings()
        self.sound = SoundPlayer(enabled=False)
        self._cloud_auto_sync = True
        self._status = status
        self.applied = None
        self.previewed = []

    def cloud_status_info(self):
        return dict(self._status)

    def cloud_oauth_config(self):
        return self._oauth_config

    def preview_theme(self, name):
        theme.set_color_theme(name)
        self.previewed.append(("theme", name))

    def preview_layout(self, name):
        theme.set_layout(name)
        self.previewed.append(("layout", name))

    def preview_ui_style(self, name):
        theme.set_ui_style(name)
        self.previewed.append(("ui_style", name))

    def apply_settings(self, theme_name, layout, ui_style, sound_enabled,
                       cloud_auto):
        theme.set_color_theme(theme_name)
        theme.set_layout(layout)
        theme.set_ui_style(ui_style)
        self.sound.set_enabled(bool(sound_enabled))
        self._cloud_auto_sync = bool(cloud_auto)
        self.applied = {
            "theme_name": theme_name,
            "layout": layout,
            "ui_style": ui_style,
            "sound_enabled": sound_enabled,
            "cloud_auto": cloud_auto,
        }

    def _set_sound_enabled(self, enabled, persist=True):
        self.sound.set_enabled(bool(enabled))

    def _set_cloud_auto_sync(self, enabled, persist=True):
        self._cloud_auto_sync = bool(enabled)


class TestSignInSettingsUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        theme.set_theme("light")
        theme.set_color_theme("classic")
        theme.set_layout("classic")
        theme.set_ui_style("rounded")

    def tearDown(self):
        theme.set_theme("light")
        theme.set_color_theme("classic")
        theme.set_layout("classic")
        theme.set_ui_style("rounded")

    def make_dialog(self, status, config=None):
        app = FakeApp(status)
        app._oauth_config = config or GoogleOAuthConfig()
        dialog = SettingsDialog(app)
        dialog.show()
        self.app.processEvents()
        return dialog

    def test_cloud_tab_has_sign_in_button_and_no_client_fields(self):
        dialog = self.make_dialog(
            {"available": True, "configured": True, "connected": False,
             "email": None, "detail": None},
            GoogleOAuthConfig("app-id", "app-secret"),
        )
        try:
            self.assertEqual(dialog.connect_btn.text(), "Sign in with Google")
            self.assertEqual(dialog.findChildren(QLineEdit), [])
            self.assertTrue(dialog.connect_btn.isEnabled())
            self.assertFalse(dialog.sync_btn.isEnabled())
            self.assertFalse(dialog.disconnect_btn.isEnabled())
        finally:
            dialog.close()

    def test_unconfigured_build_shows_clear_status_and_disables_connect(self):
        dialog = self.make_dialog(
            {"available": True, "configured": False, "connected": False,
             "email": None, "detail": None},
            GoogleOAuthConfig(),
        )
        try:
            self.assertIn("not configured in this build",
                          dialog.cloud_status.text())
            self.assertFalse(dialog.connect_btn.isEnabled())
            self.assertFalse(dialog.sync_btn.isEnabled())
            self.assertFalse(dialog.disconnect_btn.isEnabled())
        finally:
            dialog.close()

    def test_connected_status_enables_sync_and_disconnect(self):
        dialog = self.make_dialog(
            {"available": True, "configured": True, "connected": True,
             "email": "user@example.com", "detail": None},
            GoogleOAuthConfig("app-id", "app-secret"),
        )
        try:
            self.assertIn("Connected to Google Drive",
                          dialog.cloud_status.text())
            self.assertIn("user@example.com", dialog.cloud_status.text())
            self.assertTrue(dialog.sync_btn.isEnabled())
            self.assertTrue(dialog.disconnect_btn.isEnabled())
        finally:
            dialog.close()

    def test_settings_tabs_remove_sound_tab_and_qt_style(self):
        dialog = self.make_dialog(
            {"available": True, "configured": False, "connected": False,
             "email": None, "detail": None})
        try:
            tabs = [dialog.tabs.tabText(i) for i in range(dialog.tabs.count())]
            self.assertEqual(tabs, ["Appearance", "Cloud Backup", "About"])
            self.assertNotIn("Sound", tabs)
            self.assertFalse(hasattr(dialog, "qt_style_combo"))
            self.assertIsNotNone(dialog.sound_check)
            self.assertEqual(dialog.sound_check.text(), "Sound effects")
        finally:
            dialog.close()

    def test_theme_layout_and_sound_preview_and_cancel(self):
        dialog = self.make_dialog(
            {"available": True, "configured": False, "connected": False,
             "email": None, "detail": None})
        try:
            theme_data = [dialog.theme_combo.itemData(i)
                          for i in range(dialog.theme_combo.count())]
            layout_data = [dialog.layout_combo.itemData(i)
                           for i in range(dialog.layout_combo.count())]
            self.assertEqual(theme_data, theme.color_theme_names())
            self.assertEqual(layout_data, theme.layout_names())
            self.assertEqual(dialog.theme_combo.currentData(), "classic")
            self.assertEqual(dialog.layout_combo.currentData(), "classic")

            dialog.theme_combo.setCurrentIndex(
                dialog.theme_combo.findData("ocean"))
            dialog.layout_combo.setCurrentIndex(
                dialog.layout_combo.findData("spacious"))
            dialog.ui_style_combo.setCurrentIndex(
                dialog.ui_style_combo.findData("flat"))
            dialog.sound_check.setChecked(True)
            self.app.processEvents()
            self.assertEqual(theme.color_theme_name(), "ocean")
            self.assertEqual(theme.layout_name(), "spacious")
            self.assertEqual(theme.ui_style_name(), "flat")
            self.assertTrue(dialog.app.sound.enabled)

            dialog.reject()
            self.app.processEvents()
            self.assertEqual(theme.color_theme_name(), "classic")
            self.assertEqual(theme.layout_name(), "classic")
            self.assertEqual(theme.ui_style_name(), "rounded")
            self.assertFalse(dialog.app.sound.enabled)
        finally:
            dialog.close()

    def test_accept_applies_theme_layout_style_and_sound(self):
        dialog = self.make_dialog(
            {"available": True, "configured": False, "connected": False,
             "email": None, "detail": None})
        try:
            dialog.theme_combo.setCurrentIndex(
                dialog.theme_combo.findData("contrast"))
            dialog.layout_combo.setCurrentIndex(
                dialog.layout_combo.findData("compact"))
            dialog.sound_check.setChecked(True)
            dialog.accept()
            self.assertIsNotNone(dialog.app.applied)
            self.assertEqual(dialog.app.applied["theme_name"], "contrast")
            self.assertEqual(dialog.app.applied["layout"], "compact")
            self.assertEqual(dialog.app.applied["ui_style"], "rounded")
            self.assertTrue(dialog.app.applied["sound_enabled"])
            self.assertEqual(theme.color_theme_name(), "contrast")
            self.assertEqual(theme.layout_name(), "compact")
        finally:
            dialog.close()

    def test_about_tab_content_and_links(self):
        dialog = self.make_dialog(
            {"available": True, "configured": False, "connected": False,
             "email": None, "detail": None})
        try:
            self.assertEqual(dialog.about_version.text(),
                             f"OpenAusBAS {__version__}")
            self.assertIn("MIT", dialog.github_link.text())
            self.assertIn(ui_settings.GITHUB_URL,
                          dialog.github_link.text())
            self.assertIn(ui_settings.ATO_BAS_URL, dialog.ato_link.text())
            legal = dialog.about_legal.text()
            for phrase in ("Not tax advice", "does not lodge",
                           "does not give tax advice", "amended BAS",
                           "penalties", "ATO or your accountant", "MIT",
                           "not affiliated with the ATO"):
                self.assertIn(phrase, legal)
            data = dialog.about_data.text()
            self.assertIn("stays on this device", data)
            self.assertIn("offline", data)
            with patch.object(ui_settings.QDesktopServices, "openUrl") as open_url:
                dialog.github_link.linkActivated.emit(ui_settings.GITHUB_URL)
                dialog.ato_link.linkActivated.emit(ui_settings.ATO_BAS_URL)
                self.assertEqual(open_url.call_count, 2)
                urls = [call.args[0].toString()
                        for call in open_url.call_args_list]
                self.assertEqual(urls,
                                 [ui_settings.GITHUB_URL,
                                  ui_settings.ATO_BAS_URL])
        finally:
            dialog.close()


if __name__ == "__main__":
    unittest.main()
