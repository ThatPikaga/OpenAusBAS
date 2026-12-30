"""Settings dialog: appearance, sound effects, cloud backup and About."""
from PySide6.QtCore import Qt, QThread, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from . import __app_name__, __version__, paths, theme, ui_common

GITHUB_URL = "https://github.com/ThatPikaga/OpenAusBAS"
BUYMEACOFFEE_URL = "https://www.buymeacoffee.com/pikaga"
CLOUD_CHOICES = [
    ("google", "Google Drive"),
    ("dropbox", "Dropbox"),
    ("nextcloud", "Nextcloud"),
]
ATO_BAS_URL = (
    "https://www.ato.gov.au/businesses-and-organisations/"
    "preparing-lodging-and-paying/business-activity-statements-bas"
)

THEME_CHOICES = [(key, theme.THEME_LABELS[key])
                 for key in theme.color_theme_names()]
LAYOUT_CHOICES = [(key, theme.LAYOUT_LABELS[key])
                  for key in theme.layout_names()]


def _link_label(handler):
    """A word-wrapped rich-text label that sends clicked links to handler."""
    label = QLabel("")
    label.setWordWrap(True)
    label.setTextFormat(Qt.TextFormat.RichText)
    label.setTextInteractionFlags(
        Qt.TextInteractionFlag.TextBrowserInteraction)
    label.setOpenExternalLinks(False)
    label.linkActivated.connect(handler)
    return label


class CloudConnectThread(QThread):
    """Run the interactive Google OAuth flow off the UI thread."""

    done = Signal(object, object)

    def __init__(self, oauth_config, parent=None):
        super().__init__(parent)
        self.oauth_config = oauth_config

    def run(self):
        try:
            from . import cloud_sync
            client = cloud_sync.GoogleDriveClient(paths.config_dir())
            email = client.connect(open_browser=True,
                                   oauth_config=self.oauth_config)
            self.done.emit(email, None)
        except Exception as exc:                                # noqa: BLE001
            self.done.emit(None, exc)


class DropboxFinishThread(QThread):
    """Exchange the Dropbox authorisation code off the UI thread."""

    done = Signal(object, object)

    def __init__(self, code, verifier, parent=None):
        super().__init__(parent)
        self.code = code
        self.verifier = verifier

    def run(self):
        try:
            from . import cloud_sync
            client = cloud_sync.DropboxClient(paths.config_dir())
            email = client.finish_connect(self.code, self.verifier)
            self.done.emit(email, None)
        except Exception as exc:                                # noqa: BLE001
            self.done.emit(None, exc)


class NextcloudConnectThread(QThread):
    """Verify Nextcloud WebDAV credentials off the UI thread."""

    done = Signal(object, object)

    def __init__(self, server_url, username, password, parent=None):
        super().__init__(parent)
        self.server_url = server_url
        self.username = username
        self.password = password

    def run(self):
        try:
            from . import cloud_sync
            client = cloud_sync.NextcloudClient(paths.config_dir())
            label = client.connect(
                self.server_url, self.username, self.password
            )
            self.done.emit(label, None)
        except Exception as exc:                                # noqa: BLE001
            self.done.emit(None, exc)


class SettingsDialog(QDialog):
    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self._original_theme = theme.color_theme_name()
        self._original_layout = theme.layout_name()
        self._original_ui_style = theme.ui_style_name()
        self._original_sound = bool(app.sound.enabled)
        self._original_cloud_auto = bool(getattr(app, "_cloud_auto_sync", True))
        self._connect_thread = None
        self.github_url = GITHUB_URL
        self.ato_url = ATO_BAS_URL
        self.setWindowTitle("Settings - " + __app_name__)
        self.setMinimumSize(580, 480)

        root = QVBoxLayout(self)
        self.tabs = QTabWidget()
        self.tabs.addTab(self._appearance_tab(), "Appearance")
        self.tabs.addTab(self._cloud_tab(), "Cloud Backup")
        self.tabs.addTab(self._about_tab(), "About")
        root.addWidget(self.tabs)

        footer = QHBoxLayout()
        self.tutorial_btn = QPushButton("Tutorial")
        self.tutorial_btn.setObjectName("settingsTutorial")
        self.tutorial_btn.setToolTip(
            "Replay the guided walkthrough and help tour of OpenAusBAS")
        self.tutorial_btn.clicked.connect(self._replay_tutorial)
        footer.addWidget(self.tutorial_btn)
        footer.addStretch(1)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok
                              | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        footer.addWidget(bb)
        root.addLayout(footer)
        self.tutorial_requested = False
        self._refresh_cloud_status()
        self._refresh_about_links()

    # ---- tabs ------------------------------------------------------------
    def _appearance_tab(self):
        page = QWidget()
        v = QVBoxLayout(page)
        form = QFormLayout()

        self.theme_combo = QComboBox()
        self.theme_combo.setObjectName("settingsTheme")
        for key, label in THEME_CHOICES:
            self.theme_combo.addItem(label, key)
        idx = self.theme_combo.findData(theme.color_theme_name())
        if idx >= 0:
            self.theme_combo.setCurrentIndex(idx)
        self.theme_combo.currentIndexChanged.connect(self._preview_theme)
        form.addRow("Theme", self.theme_combo)

        self.layout_combo = QComboBox()
        self.layout_combo.setObjectName("settingsLayout")
        for key, label in LAYOUT_CHOICES:
            self.layout_combo.addItem(label, key)
        idx = self.layout_combo.findData(theme.layout_name())
        if idx >= 0:
            self.layout_combo.setCurrentIndex(idx)
        self.layout_combo.currentIndexChanged.connect(self._preview_layout)
        form.addRow("Layout", self.layout_combo)

        self.ui_style_combo = QComboBox()
        self.ui_style_combo.setObjectName("settingsUiStyle")
        for key, spec in theme.UI_STYLES.items():
            label = spec.get("label", key) if isinstance(spec, dict) else str(spec)
            self.ui_style_combo.addItem(label, key)
        idx = self.ui_style_combo.findData(theme.ui_style_name())
        if idx >= 0:
            self.ui_style_combo.setCurrentIndex(idx)
        self.ui_style_combo.currentIndexChanged.connect(self._preview_ui_style)
        form.addRow("UI style", self.ui_style_combo)

        self.sound_check = QCheckBox("Sound effects")
        self.sound_check.setObjectName("settingsSound")
        self.sound_check.setChecked(self.app.sound.enabled)
        self.sound_check.toggled.connect(self._toggle_sound)
        form.addRow("", self.sound_check)

        v.addLayout(form)
        hint = ui_common.muted_label(
            "Theme chooses the colour scheme (Classic, Emerald, Ocean, Sunset, "
            "Violet, Rose, Forest, Nord, Amber or High Contrast), independent "
            "of Layout (Classic, Compact "
            "or Spacious) and UI style (Rounded, Flat, Sharp or Outlined). "
            "Theme and layout preview immediately; Cancel restores the "
            "previous look. The light/dark switch stays in the bottom bar. "
            "Sound effects play subtle click, success and delete sounds and "
            "stay silent when no audio device is available.")
        v.addWidget(hint)
        v.addStretch(1)
        return page

    def _about_tab(self):
        page = QWidget()
        v = QVBoxLayout(page)
        self.about_version = QLabel(f"{__app_name__} {__version__}")
        self.about_version.setObjectName("sectionTitle")
        self.about_version.setAccessibleName("About version")
        v.addWidget(self.about_version)

        self.github_link = _link_label(self._open_url)
        v.addWidget(self.github_link)

        self.donate_link = _link_label(self._open_url)
        v.addWidget(self.donate_link)

        self.ato_link = _link_label(self._open_url)
        v.addWidget(self.ato_link)

        self.about_legal = ui_common.muted_label(
            "Not tax advice, does not lodge. OpenAusBAS reads and edits your "
            "own .qbs workbook and applies ATO rules to calculate figures. It "
            "does not lodge your BAS, does not give tax advice and does not "
            "send your data anywhere. A stale rate table, wrong GST treatment "
            "or wrong quarter can mean an amended BAS and penalties, so check "
            "every figure with the ATO or your accountant. MIT licensed; not "
            "affiliated with the ATO or any BAS software vendor.")
        v.addWidget(self.about_legal)

        self.about_data = ui_common.muted_label(
            "Your data stays on this device. OpenAusBAS works offline and has "
            "no OpenAusBAS server or telemetry; nothing is uploaded unless you "
            "choose to enable Google Drive, Dropbox or Nextcloud sync.")
        v.addWidget(self.about_data)
        v.addStretch(1)
        return page

    def _refresh_about_links(self):
        c = theme.colors()
        link = c.get("accent_text", c["accent"])
        self.github_link.setText(
            "Open source under the MIT License. GitHub: "
            f'<a href="{GITHUB_URL}" style="color: {link};">{GITHUB_URL}</a>')
        self.donate_link.setText(
            "Support OpenAusBAS: "
            f'<a href="{BUYMEACOFFEE_URL}" style="color: {link};">'
            "Buy me a coffee</a>")
        self.ato_link.setText(
            "ATO BAS guidance: "
            f'<a href="{ATO_BAS_URL}" style="color: {link};">'
            "ato.gov.au \u2014 Business activity statements (BAS)</a>")

    @staticmethod
    def _open_url(url):
        QDesktopServices.openUrl(QUrl(str(url)))

    def _cloud_tab(self):
        page = QWidget()
        v = QVBoxLayout(page)
        info = self.app.cloud_status_info()
        provider = info.get("provider") or "google"

        provider_row = QHBoxLayout()
        provider_row.addWidget(QLabel("Provider"))
        self.cloud_provider_combo = QComboBox()
        self.cloud_provider_combo.setObjectName("settingsCloudProvider")
        for key, label in CLOUD_CHOICES:
            self.cloud_provider_combo.addItem(label, key)
        idx = self.cloud_provider_combo.findData(provider)
        if idx >= 0:
            self.cloud_provider_combo.setCurrentIndex(idx)
        provider_row.addWidget(self.cloud_provider_combo, 1)
        v.addLayout(provider_row)

        self.cloud_status = QLabel("")
        self.cloud_status.setWordWrap(True)
        self.cloud_status.setObjectName("sectionTitle")
        v.addWidget(self.cloud_status)

        self.cloud_provider_fields = QWidget()
        self.cloud_provider_layout = QVBoxLayout(self.cloud_provider_fields)
        self.cloud_provider_layout.setContentsMargins(0, 0, 0, 0)
        v.addWidget(self.cloud_provider_fields)
        self._build_cloud_provider_fields(provider)

        self.cloud_auto = QCheckBox("Sync automatically")
        self.cloud_auto.setChecked(bool(getattr(self.app, "_cloud_auto_sync", True)))
        self.cloud_auto.toggled.connect(self._toggle_cloud_auto)
        v.addWidget(self.cloud_auto)

        row = QHBoxLayout()
        self.connect_btn = QPushButton("Sign in with Google")
        self.connect_btn.setObjectName("settingsCloudConnect")
        self.connect_btn.clicked.connect(self._on_connect)
        row.addWidget(self.connect_btn)
        self.sync_btn = QPushButton("Sync now")
        self.sync_btn.setObjectName("settingsCloudSyncNow")
        self.sync_btn.clicked.connect(self._on_sync_now)
        row.addWidget(self.sync_btn)
        self.disconnect_btn = QPushButton("Disconnect")
        self.disconnect_btn.setObjectName("settingsCloudDisconnect")
        self.disconnect_btn.clicked.connect(self._on_disconnect)
        row.addWidget(self.disconnect_btn)
        row.addStretch(1)
        v.addLayout(row)

        self.cloud_provider_combo.currentIndexChanged.connect(
            self._on_provider_changed
        )
        v.addStretch(1)
        return page

    def _build_cloud_provider_fields(self, provider):
        layout = self.cloud_provider_layout
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        if provider == "dropbox":
            hint = ui_common.muted_label(
                "Click Connect Dropbox, approve OpenAusBAS in your browser, "
                "then paste the code Dropbox shows. The synced workbook lives "
                "at /OpenAusBAS/openausbas-sync.qbs in your own Dropbox "
                "(app folder or full Dropbox, depending on the app setup)."
            )
            layout.addWidget(hint)
        elif provider == "nextcloud":
            form = QFormLayout()
            self.nextcloud_url = QLineEdit()
            self.nextcloud_url.setObjectName("settingsNextcloudUrl")
            self.nextcloud_user = QLineEdit()
            self.nextcloud_user.setObjectName("settingsNextcloudUser")
            self.nextcloud_pass = QLineEdit()
            self.nextcloud_pass.setObjectName("settingsNextcloudPassword")
            self.nextcloud_pass.setEchoMode(QLineEdit.EchoMode.Password)
            try:
                from . import cloud_sync
                existing = cloud_sync.NextcloudClient(paths.config_dir())
                self.nextcloud_url.setText(existing.server_url)
                self.nextcloud_user.setText(existing.username)
            except Exception:
                pass
            form.addRow("Server URL", self.nextcloud_url)
            form.addRow("Username", self.nextcloud_user)
            form.addRow("App password", self.nextcloud_pass)
            layout.addLayout(form)
            layout.addWidget(ui_common.muted_label(
                "Use a Nextcloud app password (Settings \u2192 Security \u2192 "
                "Devices & sessions), not your main account password. Files "
                "sync to OpenAusBAS/openausbas-sync.qbs in your Nextcloud."
            ))
        else:
            layout.addWidget(ui_common.muted_label(
                "Click Sign in with Google to open Google sign-in and the "
                "account chooser in your browser, then approve Drive app data "
                "access. Your records are stored in your own Google Drive "
                "appdata folder; there is no OpenAusBAS server. The sign-in "
                "token stays in the local config folder with user-only "
                "permissions. Conflicts keep timestamped copies in the backups "
                "folder."
            ))

    def _provider_mode(self):
        combo = getattr(self, "cloud_provider_combo", None)
        if combo is None:
            return "google"
        return str(combo.currentData() or "google")

    def _provider_label(self, provider=None):
        key = provider or self._provider_mode()
        return dict(CLOUD_CHOICES).get(key, "Google Drive")

    def _on_provider_changed(self, *args):
        provider = self._provider_mode()
        setter = getattr(self.app, "set_cloud_provider", None)
        if callable(setter):
            setter(provider)
        self._build_cloud_provider_fields(provider)
        self._refresh_cloud_status()

    # ---- appearance ------------------------------------------------------
    def _preview_theme(self, *args):
        key = self.theme_combo.currentData()
        if key:
            self.app.preview_theme(key)
            self._refresh_about_links()

    def _preview_layout(self, *args):
        key = self.layout_combo.currentData()
        if key:
            self.app.preview_layout(key)

    def _preview_ui_style(self, *args):
        key = self.ui_style_combo.currentData()
        if key:
            self.app.preview_ui_style(key)

    def _toggle_sound(self, checked):
        self.app._set_sound_enabled(checked, persist=True)

    def _toggle_cloud_auto(self, checked):
        self.app._set_cloud_auto_sync(checked, persist=True)

    # ---- tutorial --------------------------------------------------------
    def _replay_tutorial(self):
        self.tutorial_requested = True
        self.reject()
        show = getattr(self.app, "show_tutorial", None)
        if callable(show):
            QTimer.singleShot(0, show)

    # ---- cloud -----------------------------------------------------------
    def _refresh_cloud_status(self, extra=None):
        info = self.app.cloud_status_info()
        provider = info.get("provider") or self._provider_mode()
        label = info.get("label") or self._provider_label(provider)
        available = info.get("available", False)
        configured = info.get("configured", False)
        connected = info.get("connected", False)
        email = info.get("email")
        if not available:
            text = info.get("detail") or (
                f"{label} sync is unavailable. Install the cloud "
                "dependencies (see README) and restart.")
        elif connected:
            text = f"Connected to {label}"
            if email:
                text += f" ({email})"
        elif not configured:
            if provider == "nextcloud":
                text = (
                    "Not connected \u2014 enter your Nextcloud server, "
                    "username and app password."
                )
            elif provider == "google":
                text = (
                    "Not connected \u2014 Sign in with Google is not "
                    "configured in this build."
                )
            else:
                text = (
                    f"Not connected \u2014 {label} is not configured in "
                    "this build."
                )
        else:
            text = f"Not connected to {label}"
        if extra:
            text += "\n" + str(extra)
        self.cloud_status.setText(text)
        busy = self._connect_thread is not None
        connect_labels = {
            "google": "Sign in with Google",
            "dropbox": "Connect Dropbox",
            "nextcloud": "Connect Nextcloud",
        }
        self.connect_btn.setText(connect_labels.get(provider, "Connect"))
        self.connect_btn.setEnabled(available and configured and not busy)
        self.sync_btn.setEnabled(available and connected and not busy)
        self.disconnect_btn.setEnabled(available and connected and not busy)

    def _on_connect(self):
        provider = self._provider_mode()
        label = self._provider_label(provider)
        if provider == "google":
            config = self.app.cloud_oauth_config()
            if not config.configured:
                QMessageBox.information(
                    self, "Sign in with Google",
                    "Sign in with Google is not configured in this build.\n\n"
                    "Release builds must provide app OAuth credentials (see "
                    "README: Publisher setup).")
                return
            self._connect_thread = CloudConnectThread(config, self)
            self._connect_thread.done.connect(self._connect_done)
            self._refresh_cloud_status()
            self.cloud_status.setText(
                "Waiting for Google sign-in in your browser...")
            self._connect_thread.start()
            return
        if provider == "dropbox":
            try:
                from . import cloud_sync
                client = cloud_sync.DropboxClient(paths.config_dir())
                _url, verifier = client.begin_connect(open_browser=True)
            except Exception as exc:                            # noqa: BLE001
                QMessageBox.warning(
                    self, label,
                    f"Could not start {label} sign-in:\n{exc}")
                self._refresh_cloud_status()
                return
            code, ok = QInputDialog.getText(
                self, "Connect Dropbox",
                "Approve OpenAusBAS in your browser, then paste the code "
                "Dropbox shows:")
            if not ok or not str(code).strip():
                self._refresh_cloud_status("Dropbox sign-in cancelled.")
                return
            self._connect_thread = DropboxFinishThread(
                str(code).strip(), verifier, self)
            self._connect_thread.done.connect(self._connect_done)
            self._refresh_cloud_status()
            self.cloud_status.setText("Finishing Dropbox sign-in...")
            self._connect_thread.start()
            return
        if provider == "nextcloud":
            server = self.nextcloud_url.text().strip()
            username = self.nextcloud_user.text().strip()
            password = self.nextcloud_pass.text()
            if not server or not username or not password:
                QMessageBox.information(
                    self, "Connect Nextcloud",
                    "Enter the Nextcloud server URL, username and app "
                    "password first.")
                return
            self._connect_thread = NextcloudConnectThread(
                server, username, password, self)
            self._connect_thread.done.connect(self._connect_done)
            self._refresh_cloud_status()
            self.cloud_status.setText("Connecting to Nextcloud...")
            self._connect_thread.start()

    def _connect_done(self, email, error):
        self._connect_thread = None
        label = self._provider_label()
        if error is not None:
            self._refresh_cloud_status("Connection failed: " + str(error))
            QMessageBox.warning(self, label,
                                f"Could not connect {label}:\n" + str(error))
            return
        if email and hasattr(self.app, "save_cloud_email"):
            self.app.save_cloud_email(email)
        ok, message, _conflict = self.app.cloud_sync_now(manual=False)
        if ok:
            self._refresh_cloud_status(message)
        else:
            self._refresh_cloud_status("Connected, but sync failed: " + message)

    def _on_sync_now(self):
        label = self._provider_label()
        self.cloud_status.setText(f"Syncing with {label}...")
        QApplication.processEvents()
        ok, message, conflict = self.app.cloud_sync_now(manual=True)
        self._refresh_cloud_status(message)
        if ok:
            if conflict:
                message = message + "\n\nLocal copy saved to:\n" + conflict
            QMessageBox.information(self, f"{label} sync", message)
        else:
            QMessageBox.warning(self, f"{label} sync", message)

    def _on_disconnect(self):
        label = self._provider_label()
        ans = QMessageBox.question(
            self, f"Disconnect {label}",
            f"Disconnect {label}? The local sign-in token will be deleted; "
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
                "A cloud sign-in is still in progress. Finish it in your "
                "browser first.")
            return
        self.app.apply_settings(
            theme_name=self.theme_combo.currentData() or "classic",
            layout=self.layout_combo.currentData() or "classic",
            ui_style=self.ui_style_combo.currentData() or "rounded",
            sound_enabled=self.sound_check.isChecked(),
            cloud_auto=self.cloud_auto.isChecked(),
        )
        super().accept()

    def reject(self):
        if self._connect_thread is not None and self._connect_thread.isRunning():
            QMessageBox.information(
                self, "Settings",
                "A cloud sign-in is still in progress. Finish it in your "
                "browser first.")
            return
        self.app.preview_theme(self._original_theme)
        self.app.preview_layout(self._original_layout)
        self.app.preview_ui_style(self._original_ui_style)
        self.app._set_sound_enabled(self._original_sound, persist=True)
        self.app._set_cloud_auto_sync(self._original_cloud_auto, persist=True)
        super().reject()
