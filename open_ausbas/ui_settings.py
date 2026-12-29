"""Settings dialog: UI layout, sound effects and Google Drive backup."""
from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from . import __app_name__, paths, theme

LAYOUT_CHOICES = [
    ("classic", "Classic (default)"),
    ("emerald", "Emerald \u2014 modern green & gold"),
    ("compact", "Compact \u2014 denser, smaller text"),
]


class CloudConnectThread(QThread):
    """Run the interactive Google OAuth flow off the UI thread."""

    done = Signal(object, object)

    def __init__(self, client_id, client_secret, parent=None):
        super().__init__(parent)
        self.client_id = client_id
        self.client_secret = client_secret

    def run(self):
        try:
            from . import cloud_sync
            client = cloud_sync.GoogleDriveClient(paths.config_dir())
            email = client.connect(self.client_id, self.client_secret,
                                   open_browser=True)
            self.done.emit(email, None)
        except Exception as exc:                                # noqa: BLE001
            self.done.emit(None, exc)


class SettingsDialog(QDialog):
    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self._original_layout = theme.layout_name()
        self._original_sound = bool(app.sound.enabled)
        self._original_cloud_auto = bool(getattr(app, "_cloud_auto_sync", True))
        self._connect_thread = None
        self.setWindowTitle("Settings - " + __app_name__)
        self.setMinimumWidth(540)

        root = QVBoxLayout(self)
        tabs = QTabWidget()
        tabs.addTab(self._appearance_tab(), "Appearance")
        tabs.addTab(self._sound_tab(), "Sound")
        tabs.addTab(self._cloud_tab(), "Cloud Backup")
        root.addWidget(tabs)

        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok
                              | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        root.addWidget(bb)
        self._refresh_cloud_status()

    # ---- tabs ------------------------------------------------------------
    def _appearance_tab(self):
        page = QWidget()
        v = QVBoxLayout(page)
        form = QFormLayout()
        self.layout_combo = QComboBox()
        for key, label in LAYOUT_CHOICES:
            self.layout_combo.addItem(label, key)
        idx = self.layout_combo.findData(theme.layout_name())
        if idx >= 0:
            self.layout_combo.setCurrentIndex(idx)
        self.layout_combo.currentIndexChanged.connect(self._preview_layout)
        form.addRow("UI layout", self.layout_combo)
        v.addLayout(form)
        hint = QLabel(
            "Classic keeps the original look. Emerald uses green and gold with "
            "softer surfaces and larger controls. Compact fits more rows on "
            "small screens. The light/dark switch stays in the bottom bar.")
        hint.setWordWrap(True)
        hint.setObjectName("muted")
        v.addWidget(hint)
        v.addStretch(1)
        return page

    def _sound_tab(self):
        page = QWidget()
        v = QVBoxLayout(page)
        self.sound_check = QCheckBox("Sound effects")
        self.sound_check.setChecked(self.app.sound.enabled)
        self.sound_check.toggled.connect(self._toggle_sound)
        v.addWidget(self.sound_check)
        hint = QLabel(
            "Subtle click, success and delete sounds after actions. Turn this "
            "off for silent operation.")
        hint.setWordWrap(True)
        hint.setObjectName("muted")
        v.addWidget(hint)
        v.addStretch(1)
        return page

    def _cloud_tab(self):
        page = QWidget()
        v = QVBoxLayout(page)
        self.cloud_status = QLabel("")
        self.cloud_status.setWordWrap(True)
        self.cloud_status.setObjectName("sectionTitle")
        v.addWidget(self.cloud_status)

        form = QFormLayout()
        self.cloud_id = QLineEdit(str(self.app.settings.value("cloud_client_id", "") or ""))
        self.cloud_id.setPlaceholderText("Google OAuth desktop client ID")
        form.addRow("Client ID", self.cloud_id)
        self.cloud_secret = QLineEdit(
            str(self.app.settings.value("cloud_client_secret", "") or ""))
        self.cloud_secret.setEchoMode(QLineEdit.EchoMode.Password)
        self.cloud_secret.setPlaceholderText("Optional client secret")
        form.addRow("Client secret", self.cloud_secret)
        v.addLayout(form)

        self.cloud_auto = QCheckBox("Sync automatically")
        self.cloud_auto.setChecked(bool(getattr(self.app, "_cloud_auto_sync", True)))
        self.cloud_auto.toggled.connect(self._toggle_cloud_auto)
        v.addWidget(self.cloud_auto)

        row = QHBoxLayout()
        self.connect_btn = QPushButton("Connect Google Drive")
        self.connect_btn.clicked.connect(self._on_connect)
        row.addWidget(self.connect_btn)
        self.sync_btn = QPushButton("Sync now")
        self.sync_btn.clicked.connect(self._on_sync_now)
        row.addWidget(self.sync_btn)
        self.disconnect_btn = QPushButton("Disconnect")
        self.disconnect_btn.clicked.connect(self._on_disconnect)
        row.addWidget(self.disconnect_btn)
        row.addStretch(1)
        v.addLayout(row)

        hint = QLabel(
            "Backup uses your own Google OAuth desktop client (Drive appdata "
            "scope). The token stays in the local config folder; the secret is "
            "never logged. With automatic sync on, the desktop app checks "
            "Google Drive at launch and uploads after changes. Conflicts keep "
            "timestamped copies in the backups folder.")
        hint.setWordWrap(True)
        hint.setObjectName("muted")
        v.addWidget(hint)
        v.addStretch(1)
        return page

    # ---- appearance ------------------------------------------------------
    def _preview_layout(self, *args):
        key = self.layout_combo.currentData()
        if key:
            self.app.preview_layout(key)

    def _toggle_sound(self, checked):
        self.app._set_sound_enabled(checked, persist=True)

    def _toggle_cloud_auto(self, checked):
        self.app._set_cloud_auto_sync(checked, persist=True)

    # ---- cloud -----------------------------------------------------------
    def _refresh_cloud_status(self, extra=None):
        info = self.app.cloud_status_info()
        available = info.get("available", False)
        connected = info.get("connected", False)
        email = info.get("email")
        if not available:
            text = info.get("detail") or (
                "Google Drive sync is unavailable. Install the cloud "
                "dependencies (see README) and restart.")
        elif connected:
            text = "Connected to Google Drive"
            if email:
                text += f" ({email})"
        else:
            text = "Not connected to Google Drive"
        if extra:
            text += "\n" + str(extra)
        self.cloud_status.setText(text)
        self.connect_btn.setEnabled(available and self._connect_thread is None)
        self.sync_btn.setEnabled(available and connected and self._connect_thread is None)
        self.disconnect_btn.setEnabled(available and connected and self._connect_thread is None)

    def _on_connect(self):
        client_id = self.cloud_id.text().strip()
        client_secret = self.cloud_secret.text().strip()
        if not client_id:
            QMessageBox.information(
                self, "Google Drive",
                "Enter your Google OAuth Client ID first.\n\nCreate a "
                "Desktop app OAuth client in Google Cloud Console and enable "
                "the Drive API.")
            return
        self.app.save_cloud_credentials(client_id, client_secret)
        self.cloud_status.setText(
            "Waiting for Google sign-in in your browser...")
        self._connect_thread = CloudConnectThread(client_id, client_secret, self)
        self._connect_thread.done.connect(self._connect_done)
        self._refresh_cloud_status()
        self.cloud_status.setText(
            "Waiting for Google sign-in in your browser...")
        self._connect_thread.start()

    def _connect_done(self, email, error):
        self._connect_thread = None
        if error is not None:
            self._refresh_cloud_status("Connection failed: " + str(error))
            QMessageBox.warning(self, "Google Drive",
                                "Could not connect Google Drive:\n" + str(error))
            return
        if email:
            self.app.save_cloud_email(email)
        ok, message, _conflict = self.app.cloud_sync_now(manual=False)
        if ok:
            self._refresh_cloud_status(message)
        else:
            self._refresh_cloud_status("Connected, but sync failed: " + message)

    def _on_sync_now(self):
        self.cloud_status.setText("Syncing with Google Drive...")
        QApplication.processEvents()
        ok, message, conflict = self.app.cloud_sync_now(manual=True)
        self._refresh_cloud_status(message)
        if ok:
            if conflict:
                message = message + "\n\nLocal copy saved to:\n" + conflict
            QMessageBox.information(self, "Google Drive sync", message)
        else:
            QMessageBox.warning(self, "Google Drive sync", message)

    def _on_disconnect(self):
        ans = QMessageBox.question(
            self, "Disconnect Google Drive",
            "Disconnect Google Drive? The local sign-in token will be deleted; "
            "your data stays on this computer.")
        if ans != QMessageBox.StandardButton.Yes:
            return
        ok, message = self.app.cloud_disconnect()
        self._refresh_cloud_status(message if ok else "Disconnect failed: " + message)

    # ---- accept / cancel -------------------------------------------------
    def accept(self):
        if self._connect_thread is not None and self._connect_thread.isRunning():
            QMessageBox.information(
                self, "Settings",
                "Google sign-in is still in progress. Finish it in your browser "
                "first.")
            return
        self.app.apply_settings(
            layout=self.layout_combo.currentData() or "classic",
            sound_enabled=self.sound_check.isChecked(),
            cloud_id=self.cloud_id.text().strip(),
            cloud_secret=self.cloud_secret.text().strip(),
            cloud_auto=self.cloud_auto.isChecked(),
        )
        super().accept()

    def reject(self):
        if self._connect_thread is not None and self._connect_thread.isRunning():
            QMessageBox.information(
                self, "Settings",
                "Google sign-in is still in progress. Finish it in your browser "
                "first.")
            return
        self.app.preview_layout(self._original_layout)
        self.app._set_sound_enabled(self._original_sound, persist=True)
        self.app._set_cloud_auto_sync(self._original_cloud_auto, persist=True)
        super().reject()
