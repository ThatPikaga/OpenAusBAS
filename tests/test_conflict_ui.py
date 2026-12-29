import os
import shutil
import sqlite3
import tempfile
import unittest
from datetime import datetime, timezone
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from open_ausbas import cloud_sync, gui_qt
from open_ausbas.cloud_sync import CloudDrive, DriveFile, SyncEngine, SyncResult


def sqlite_bytes(rows):
    tmp = tempfile.mkdtemp(prefix="openausbas-ui-sqlite-")
    try:
        path = os.path.join(tmp, "sample.qbs")
        con = sqlite3.connect(path)
        try:
            con.execute("CREATE TABLE items (id INTEGER PRIMARY KEY, name TEXT)")
            for name in rows:
                con.execute("INSERT INTO items (name) VALUES (?)", (name,))
            con.commit()
        finally:
            con.close()
        with open(path, "rb") as fh:
            return fh.read()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


class FakeDrive(CloudDrive):
    def __init__(self, data=None, modified_time="2024-01-01T00:00:00.000Z"):
        self.data = data
        self.modified_time = modified_time
        self.uploads = []
        self.is_connected = True

    def find_file(self):
        if self.data is None:
            return None
        return DriveFile(
            id="file-1",
            modified_time=self.modified_time,
            size=len(self.data),
        )

    def download(self, file_id):
        return self.data

    def upload(self, data, file_id=None):
        self.uploads.append(data)
        self.data = data
        self.modified_time = "2024-06-01T00:00:00.000Z"
        return DriveFile(
            id="file-1",
            modified_time=self.modified_time,
            size=len(data),
        )


class FakeSettings:
    def value(self, key, default=None):
        return default


class TestConflictPromptUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_conflict_prompt_explains_both_copies_and_defaults_to_cancel(self):
        result = SyncResult(
            action="conflict",
            message=(
                "Both this device and Google Drive have changed since the "
                "last sync."
            ),
            local_modified_time="2024-05-01T12:00:00Z",
            local_size=1234,
            remote_modified_time="2024-05-02T13:30:00.000Z",
            remote_size=2048,
        )
        box, local_btn, remote_btn, cancel_btn = (
            gui_qt._conflict_prompt_box(result)
        )
        try:
            self.assertEqual(
                box.text(),
                "Both this device and Google Drive have changed since the "
                "last sync.",
            )
            info = box.informativeText()
            self.assertIn("01 May 2024 12:00 UTC", info)
            self.assertIn("1,234 bytes", info)
            self.assertIn("02 May 2024 13:30 UTC", info)
            self.assertIn("2,048 bytes", info)
            self.assertIn("backups folder", info)
            self.assertEqual(local_btn.text(), "Use this device (upload)")
            self.assertEqual(
                remote_btn.text(), "Use Google Drive (download)"
            )
            self.assertEqual(cancel_btn.text(), "Not now")
            self.assertEqual(box.defaultButton(), cancel_btn)
            self.assertEqual(box.escapeButton(), cancel_btn)
            self.assertEqual(
                gui_qt._conflict_choice_from_clicked(
                    local_btn, local_btn, remote_btn
                ),
                "local",
            )
            self.assertEqual(
                gui_qt._conflict_choice_from_clicked(
                    remote_btn, local_btn, remote_btn
                ),
                "remote",
            )
            self.assertIsNone(
                gui_qt._conflict_choice_from_clicked(
                    cancel_btn, local_btn, remote_btn
                )
            )
            self.assertIsNone(
                gui_qt._conflict_choice_from_clicked(
                    None, local_btn, remote_btn
                )
            )
        finally:
            box.close()
            box.deleteLater()

    def test_startup_cancel_leaves_both_copies_and_state_unchanged(self):
        tmp = tempfile.mkdtemp(prefix="openausbas-startup-conflict-")
        try:
            local_path = os.path.join(tmp, "data", "OpenAusBAS.qbs")
            state_path = os.path.join(tmp, "sync_state.json")
            backup_dir = os.path.join(tmp, "backups")
            os.makedirs(os.path.dirname(local_path), exist_ok=True)
            old_local = sqlite_bytes(("old",))
            with open(local_path, "wb") as fh:
                fh.write(old_local)
            drive = FakeDrive()
            SyncEngine(drive, local_path, state_path, backup_dir).sync()
            with open(state_path, encoding="utf-8") as fh:
                state_before = fh.read()

            changed_local = sqlite_bytes(("local",))
            changed_remote = sqlite_bytes(("remote",))
            with open(local_path, "wb") as fh:
                fh.write(changed_local)
            ts = datetime(2024, 5, 1, tzinfo=timezone.utc).timestamp()
            os.utime(local_path, (ts, ts))
            drive.data = changed_remote
            drive.modified_time = "2024-05-02T00:00:00.000Z"

            patches = [
                mock.patch.object(gui_qt, "_make_settings", return_value=FakeSettings()),
                mock.patch.object(gui_qt, "_cloud_state_path", return_value=state_path),
                mock.patch.object(gui_qt.paths, "config_dir", return_value=tmp),
                mock.patch.object(gui_qt.paths, "backups_dir", return_value=backup_dir),
                mock.patch.object(
                    cloud_sync, "GoogleDriveClient", return_value=drive
                ),
                mock.patch.object(gui_qt, "_ask_cloud_conflict", return_value=None),
            ]
            for patcher in patches:
                patcher.start()
            try:
                message = gui_qt._cloud_startup_sync(local_path)
            finally:
                for patcher in reversed(patches):
                    patcher.stop()

            self.assertIn("sync postponed", message)
            with open(local_path, "rb") as fh:
                self.assertEqual(fh.read(), changed_local)
            self.assertEqual(drive.data, changed_remote)
            with open(state_path, encoding="utf-8") as fh:
                self.assertEqual(fh.read(), state_before)
            self.assertFalse(os.path.isdir(backup_dir))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_startup_local_choice_uploads_and_backs_up_remote(self):
        tmp = tempfile.mkdtemp(prefix="openausbas-startup-conflict-")
        try:
            local_path = os.path.join(tmp, "data", "OpenAusBAS.qbs")
            state_path = os.path.join(tmp, "sync_state.json")
            backup_dir = os.path.join(tmp, "backups")
            os.makedirs(os.path.dirname(local_path), exist_ok=True)
            old_local = sqlite_bytes(("old",))
            with open(local_path, "wb") as fh:
                fh.write(old_local)
            drive = FakeDrive()
            SyncEngine(drive, local_path, state_path, backup_dir).sync()

            changed_local = sqlite_bytes(("local",))
            changed_remote = sqlite_bytes(("remote",))
            with open(local_path, "wb") as fh:
                fh.write(changed_local)
            ts = datetime(2024, 5, 1, tzinfo=timezone.utc).timestamp()
            os.utime(local_path, (ts, ts))
            drive.data = changed_remote
            drive.modified_time = "2024-05-02T00:00:00.000Z"

            patches = [
                mock.patch.object(gui_qt, "_make_settings", return_value=FakeSettings()),
                mock.patch.object(gui_qt, "_cloud_state_path", return_value=state_path),
                mock.patch.object(gui_qt.paths, "config_dir", return_value=tmp),
                mock.patch.object(gui_qt.paths, "backups_dir", return_value=backup_dir),
                mock.patch.object(
                    cloud_sync, "GoogleDriveClient", return_value=drive
                ),
                mock.patch.object(gui_qt, "_ask_cloud_conflict", return_value="local"),
            ]
            for patcher in patches:
                patcher.start()
            try:
                message = gui_qt._cloud_startup_sync(local_path)
            finally:
                for patcher in reversed(patches):
                    patcher.stop()

            self.assertIn("Google Drive:", message)
            self.assertEqual(drive.data, changed_local)
            backups = sorted(os.listdir(backup_dir))
            self.assertEqual(len(backups), 1)
            self.assertTrue(backups[0].startswith("openausbas-remote-conflict-"))
            with open(os.path.join(backup_dir, backups[0]), "rb") as fh:
                self.assertEqual(fh.read(), changed_remote)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
