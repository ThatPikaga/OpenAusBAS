"""Non-blocking PySide6 update prompt and worker threads for OpenAusBAS.

The network check and install work run on QThreads so the UI never blocks.
The dialog shows the new version and release notes with **Update now** /
**Later** buttons and a progress bar. **Update now** installs in place: it uses
a packaged build attached to the release when there is one, otherwise it
downloads the official install script for this operating system and runs it
(macOS ``install-macos.sh``, Linux ``install-linux.sh``, Windows
``install-windows.ps1``). The OS is detected automatically; when it cannot be
detected a small picker asks the user and the answer is saved to
``user-device.json`` (in the OpenAusBAS config folder) for future updates.
Failures fall back to the **Open release page** button.

Startup hook for ``open_ausbas/gui_qt.py`` (one line, after the window is
created/shown)::

    from .ui_update import check_for_updates_on_startup
    ...
    QTimer.singleShot(2500, lambda: check_for_updates_on_startup(self))

``check_for_updates_on_startup`` returns a controller object kept alive on the
parent window (``parent._update_controller``); it ignores offline/rate-limit
errors silently and only opens the prompt when a newer release exists.
"""
from __future__ import annotations

from typing import Optional

from PySide6.QtCore import QObject, QThread, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
)

from . import __version__, updates


class UpdateCheckThread(QThread):
    """Check GitHub releases off the UI thread."""

    done = Signal(object)

    def __init__(self, parent=None, **options):
        super().__init__(parent)
        self._options = options

    def run(self):
        try:
            result = updates.check_for_update(**self._options)
        except Exception as exc:  # keep the app usable on any unexpected error
            result = updates.UpdateCheck(
                "error",
                __version__,
                message=f"Could not check for updates: {exc}",
            )
        self.done.emit(result)


class UpdateInstallThread(QThread):
    """Install the update off the UI thread (packaged asset or install script)."""

    progress = Signal(int, int)
    phase = Signal(str)
    done = Signal(object)

    def __init__(self, check: updates.UpdateCheck, os_name: Optional[str] = None,
                 parent=None):
        super().__init__(parent)
        self.check = check
        self.os_name = os_name
        self.fallback_url = (
            check.release.html_url if check.release else updates.RELEASES_URL
        )

    def run(self):
        try:
            result = updates.install_release(
                release=self.check.release,
                os_name=self.os_name,
                asset=self.check.asset,
                fallback_url=self.fallback_url,
                progress=lambda downloaded, total: self.progress.emit(
                    int(downloaded), int(total or 0)
                ),
                on_status=lambda text: self.phase.emit(str(text)),
            )
        except Exception as exc:  # keep the app usable on any install error
            result = updates.InstallResult(
                False,
                f"Could not install the update: {exc}",
                action="fallback",
                url=self.fallback_url,
            )
        self.done.emit(result)


class PlatformPickerDialog(QDialog):
    """Ask which system the user is on when the OS could not be detected."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.chosen: Optional[str] = None
        self.setWindowTitle("Choose your system")
        self.setMinimumWidth(380)
        layout = QVBoxLayout(self)
        intro = QLabel(
            "OpenAusBAS could not tell which operating system this device is "
            "running. Choose your system so the right installer can be used. "
            "Your choice is saved to user-device.json for future updates."
        )
        intro.setWordWrap(True)
        layout.addWidget(intro)
        for os_name in updates.KNOWN_OSES:
            button = QPushButton(updates.OS_LABELS.get(os_name, os_name))
            button.setMinimumHeight(34)
            button.clicked.connect(
                lambda _checked=False, name=os_name: self._choose(name)
            )
            layout.addWidget(button)
        row = QHBoxLayout()
        row.addStretch(1)
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)
        row.addWidget(cancel)
        layout.addLayout(row)

    def _choose(self, os_name: str):
        self.chosen = os_name
        self.accept()


def ask_platform(parent=None) -> Optional[str]:
    """Show the OS picker and save the answer in ``user-device.json``."""
    dialog = PlatformPickerDialog(parent)
    if dialog.exec() != QDialog.DialogCode.Accepted or not dialog.chosen:
        return None
    try:
        updates.save_device_os(dialog.chosen)
    except Exception:  # the update still works; it will just ask again next time
        pass
    return dialog.chosen


class UpdateDialog(QDialog):
    """Prompt for an available update and drive download/install."""

    def __init__(self, check: updates.UpdateCheck, parent=None):
        super().__init__(parent)
        self.check = check
        self._install_thread: Optional[UpdateInstallThread] = None
        self._busy = False
        self.fallback_url = (
            check.release.html_url if check.release else updates.RELEASES_URL
        )

        self.setWindowTitle("Update OpenAusBAS")
        self.setMinimumWidth(460)
        layout = QVBoxLayout(self)

        latest = check.latest_version or (check.release.version if check.release else "")
        self.heading = QLabel(
            f"OpenAusBAS {latest} is available. You have {check.current_version}."
        )
        self.heading.setWordWrap(True)
        font = self.heading.font()
        font.setBold(True)
        self.heading.setFont(font)
        layout.addWidget(self.heading)

        notes = (check.release.notes if check.release else "") or ""
        notes_title = QLabel("Release notes")
        layout.addWidget(notes_title)
        self.notes = QPlainTextEdit()
        self.notes.setReadOnly(True)
        self.notes.setPlainText(notes.strip() or "No release notes were provided.")
        self.notes.setMaximumHeight(220)
        layout.addWidget(self.notes)

        self.status = QLabel(check.message or "")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.hide()
        layout.addWidget(self.progress)

        buttons = QHBoxLayout()
        self.open_btn = QPushButton("Open release page")
        self.open_btn.clicked.connect(self._open_release_page)
        self.open_btn.hide()
        buttons.addWidget(self.open_btn)
        buttons.addStretch(1)
        self.later_btn = QPushButton("Later")
        self.later_btn.clicked.connect(self.reject)
        buttons.addWidget(self.later_btn)
        self.update_btn = QPushButton("Update now")
        self.update_btn.setDefault(True)
        self.update_btn.clicked.connect(self.start_install)
        buttons.addWidget(self.update_btn)
        layout.addLayout(buttons)

    # -- actions -----------------------------------------------------------
    def start_install(self):
        if self._busy:
            return
        os_name = updates.resolve_os()
        if os_name is None:
            os_name = ask_platform(self)
            if os_name is None:
                return
        self._busy = True
        self._os_name = os_name
        self.update_btn.setEnabled(False)
        self.later_btn.setEnabled(False)
        self.open_btn.hide()
        self.progress.setRange(0, 0)
        self.progress.show()
        label = updates.OS_LABELS.get(os_name, os_name)
        self.status.setText(f"Updating OpenAusBAS for {label}...")
        thread = UpdateInstallThread(self.check, os_name=os_name, parent=self)
        thread.progress.connect(self._on_progress)
        if hasattr(thread, "phase"):
            thread.phase.connect(self._on_phase)
        thread.done.connect(self._on_install_done)
        self._install_thread = thread
        thread.start()

    def _on_phase(self, text: str):
        if not self._busy or not text:
            return
        self.status.setText(text)
        if "download" not in text.lower():
            self.progress.setRange(0, 0)

    def _on_progress(self, downloaded: int, total: int):
        if total >= 1048576:
            self.progress.setRange(0, 100)
            self.progress.setValue(min(100, int(downloaded * 100 / total)))
            self.status.setText(
                f"Downloading update... {downloaded / 1048576:.1f} of "
                f"{total / 1048576:.1f} MB"
            )
        else:
            # Small downloads (the install script itself) keep the status text
            # set by start_install and show an indeterminate bar.
            self.progress.setRange(0, 0)

    def _on_install_done(self, result: updates.InstallResult):
        thread = self._install_thread
        self._install_thread = None
        if thread is not None:
            try:
                thread.wait(2000)
            except Exception:
                pass
            thread.deleteLater()
        if result.ok and result.action in ("relaunch", "helper") and result.command:
            try:
                updates.start_detached(result.command)
            except Exception as exc:  # fall back rather than crashing on quit
                self._show_failure(
                    f"Update installed, but OpenAusBAS could not restart "
                    f"automatically ({exc}). Open it again from your app menu.",
                    updates.RELEASES_URL,
                )
                return
            self._busy = False
            self.progress.setRange(0, 100)
            self.progress.setValue(100)
            self.status.setText(result.message or "Update installed. Restarting...")
            self.accept()
            app = QApplication.instance()
            if app is not None:
                QTimer.singleShot(0, app.quit)
            return
        if result.ok and result.action == "none":
            self._busy = False
            self.progress.hide()
            if result.message:
                QMessageBox.information(self, "OpenAusBAS", result.message)
            self.accept()
            app = QApplication.instance()
            if app is not None:
                QTimer.singleShot(0, app.quit)
            return
        self._show_failure(
            result.message or "The update could not be installed.",
            result.url or self.fallback_url,
        )

    def _show_failure(self, message: str, url: Optional[str]):
        self._busy = False
        self.progress.hide()
        self.status.setText(message)
        self.update_btn.setText("Try again")
        self.update_btn.setEnabled(True)
        self.later_btn.setEnabled(True)
        if url:
            self.fallback_url = url
            self.open_btn.show()

    def _open_release_page(self):
        QDesktopServices.openUrl(QUrl(self.fallback_url))

    def reject(self):
        if self._busy:
            return
        super().reject()

    def closeEvent(self, event):
        if self._busy:
            event.ignore()
            return
        super().closeEvent(event)


class UpdateController(QObject):
    """Owns the check thread and its dialog for the lifetime of the window."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._check_thread: Optional[UpdateCheckThread] = None
        self.dialog: Optional[UpdateDialog] = None

    def check(self):
        if self._check_thread is not None:
            return
        thread = UpdateCheckThread(self)
        thread.done.connect(self._on_check_done)
        thread.finished.connect(self._on_check_finished)
        self._check_thread = thread
        thread.start()

    def _on_check_done(self, result):
        if isinstance(result, updates.UpdateCheck) and result.available:
            dialog = UpdateDialog(result, self.parent())
            self.dialog = dialog
            dialog.exec()

    def _on_check_finished(self):
        thread = self._check_thread
        self._check_thread = None
        if thread is not None:
            thread.deleteLater()


def check_for_updates_on_startup(parent=None) -> UpdateController:
    """Start a silent background update check; prompt only if newer exists.

    Add this to the GUI startup (e.g. from ``gui_qt.py``)::

        from .ui_update import check_for_updates_on_startup
        ...
        QTimer.singleShot(2500, lambda: check_for_updates_on_startup(self))
    """
    controller = UpdateController(parent)
    if parent is not None:
        try:
            parent._update_controller = controller
        except Exception:
            pass
    controller.check()
    return controller


__all__ = [
    "PlatformPickerDialog",
    "UpdateCheckThread",
    "UpdateController",
    "UpdateDialog",
    "UpdateInstallThread",
    "ask_platform",
    "check_for_updates_on_startup",
]

