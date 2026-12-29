import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QLineEdit, QWidget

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

    def cloud_status_info(self):
        return dict(self._status)

    def cloud_oauth_config(self):
        return self._oauth_config

    def preview_layout(self, name):
        pass

    def preview_ui_style(self, name):
        pass

    def _set_sound_enabled(self, enabled, persist=True):
        pass

    def _set_cloud_auto_sync(self, enabled, persist=True):
        pass


class TestSignInSettingsUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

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


if __name__ == "__main__":
    unittest.main()
