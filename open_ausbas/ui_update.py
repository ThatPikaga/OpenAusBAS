"""Non-blocking PySide6 update prompt and worker threads for OpenAusBAS.

The network check, download and install work all run on QThreads so the UI
never blocks.  The dialog shows the new version and release notes with
**Update now** / **Later** buttons, a progress bar once downloading, and falls
back to opening the release page when self-installation is not safe (running
from source, read-only install folder, missing asset or failed download).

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
    """Download and install the selected release asset off the UI thread."""

    progress = Signal(int, int)
    done = Signal(object)

    def __init__(self, check: updates.UpdateCheck, parent=None):
        super().__init__(parent)
        self.check = check
        self.fallback_url = (
            check.release.html_url if check.release else updates.RELEASES_URL
        )

    def run(self):
        try:
            result = updates.download_and_install(
                self.check.asset,
                fallback_url=self.fallback_url,
                progress=lambda downloaded, total: self.progress.emit(
                    int(downloaded), int(total or 0)
                ),
            )
        except Exception as exc:  # keep the app usable on any install error
            result = updates.InstallResult(
                False,
                f"Could not install the update: {exc}",
                action="fallback",
                url=self.fallback_url,
            )
        self.done.emit(result)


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
        if not self.check.asset:
            self._open_release_page()
            return
        self._busy = True
        self.update_btn.setEnabled(False)
        self.later_btn.setEnabled(False)
        self.open_btn.hide()
        self.progress.setRange(0, 0)
        self.progress.show()
        self.status.setText("Starting download...")
        thread = UpdateInstallThread(self.check, self)
        thread.progress.connect(self._on_progress)
        thread.done.connect(self._on_install_done)
        self._install_thread = thread
        thread.start()

    def _on_progress(self, downloaded: int, total: int):
        if total > 0:
            self.progress.setRange(0, 100)
            self.progress.setValue(min(100, int(downloaded * 100 / total)))
            self.status.setText(
                f"Downloading update... {downloaded / 1048576:.1f} of "
                f"{total / 1048576:.1f} MB"
            )
        else:
            self.progress.setRange(0, 0)
            self.status.setText(
                f"Downloading update... {downloaded / 1048576:.1f} MB"
            )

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
            self.accept()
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
    "UpdateCheckThread",
    "UpdateController",
    "UpdateDialog",
    "UpdateInstallThread",
    "check_for_updates_on_startup",
]

