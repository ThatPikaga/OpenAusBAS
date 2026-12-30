"""Regression tests: sync markers, import, backups, journals and editor state."""
from __future__ import annotations

import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QMessageBox

from open_ausbas import gui_qt, paths
from open_ausbas.cloud_sync import CloudSyncError, DriveFile, SyncEngine
from open_ausbas.db import DataFile


class Drive:
    def __init__(self, data=None, identity="alice", file_id="file-1"):
        self.data = data
        self.identity = identity
        self.file_id = file_id
        self.version = 1
        self.uploads = 0
        self.on_find = None

    def _meta(self):
        return DriveFile(id=self.file_id, size=len(self.data),
                         modified_time=f"2024-01-01T00:00:{self.version:02d}Z")

    def find_file(self):
        if self.on_find:
            self.on_find()
        return None if self.data is None else self._meta()

    def download(self, file_id):
        return self.data

    def upload(self, data, file_id=None):
        self.data = data
        self.version += 1
        self.uploads += 1
        return self._meta()


def read(path):
    with open(path, "rb") as fh:
        return fh.read()


def write(path, data):
    with open(path, "wb") as fh:
        fh.write(data)


def add_income(db, ws, amount, category="Sales"):
    db.add_transaction(ws, "income", {
        "entry_date": "2024-08-01", "income_category": category,
        "income_type": "Sales", "amount": amount})


def make_ledger(path, name="Alpha", amounts=(110.0,)):
    with DataFile(path, read_only=False) as db:
        ws = db.create_worksheet(name, tax_year=2025)
        for amount in amounts:
            add_income(db, ws, amount)


class TempCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="openausbas-safety-")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        env = mock.patch.dict(os.environ, {
            "OPEN_AUS_BAS_HOME": self.tmp,
            "XDG_CONFIG_HOME": os.path.join(self.tmp, "config")})
        env.start()
        self.addCleanup(env.stop)
        self.ledger = os.path.join(self.tmp, "a.qbs")
        self.state = os.path.join(self.tmp, "sync_state.json")
        self.backups = os.path.join(self.tmp, "backups")

    def engine(self, drive, path=None):
        return SyncEngine(drive, path or self.ledger, self.state, self.backups)

    def backup_bytes(self):
        if not os.path.isdir(self.backups):
            return []
        return [read(os.path.join(self.backups, n))
                for n in os.listdir(self.backups)]


class TestSyncBinding(TempCase):
    def synced(self):
        make_ledger(self.ledger)
        drive = Drive()
        self.engine(drive).sync()
        return drive

    def test_another_ledger_conflicts_instead_of_overwriting(self):
        drive = self.synced()
        other = os.path.join(self.tmp, "b.qbs")
        make_ledger(other, "Beta")
        remote = drive.data
        result = self.engine(drive, other).sync(on_conflict="ask")
        self.assertEqual(result.action, "conflict")
        self.assertEqual(drive.data, remote)

    def test_another_account_or_file_conflicts(self):
        for attr, value in (("identity", "bob"), ("file_id", "file-2")):
            with self.subTest(attr):
                drive = self.synced()
                drive.version += 1
                setattr(drive, attr, value)
                before = read(self.ledger)
                result = self.engine(drive).sync(on_conflict="ask")
                self.assertEqual(result.action, "conflict")
                self.assertEqual(read(self.ledger), before)
                os.unlink(self.state)
                os.unlink(self.ledger)

    def test_legacy_state_is_adopted_only_when_nothing_changed(self):
        drive = self.synced()
        engine = self.engine(drive)
        legacy = {k: engine.state[k] for k in ("remote_time", "local_hash")}
        engine._state = dict(legacy)
        engine._save_state()
        self.assertEqual(self.engine(drive).sync(on_conflict="ask").action, "noop")
        self.assertIn("ledger", self.engine(drive).state)

        engine._state = dict(legacy)
        engine._save_state()
        with DataFile(self.ledger, read_only=False) as db:
            add_income(db, db.worksheets()[0], 5)
        self.assertEqual(
            self.engine(drive).sync(on_conflict="ask").action, "conflict")

    def test_overwriting_upload_keeps_the_remote_bytes(self):
        drive = self.synced()
        remote = drive.data
        with DataFile(self.ledger, read_only=False) as db:
            add_income(db, db.worksheets()[0], 5)
        shutil.rmtree(self.backups)
        self.assertEqual(self.engine(drive).sync().action, "uploaded")
        self.assertEqual(self.backup_bytes(), [remote])

    def test_edit_during_upload_is_uploaded_next_time(self):
        drive = self.synced()
        engine = self.engine(drive)
        snapshot = engine.make_snapshot()
        self.addCleanup(os.unlink, snapshot)

        def edit():
            drive.on_find = None
            with DataFile(self.ledger, read_only=False) as db:
                add_income(db, db.worksheets()[0], 7)

        drive.on_find = edit
        engine.sync(snapshot_path=snapshot)
        self.assertEqual(self.engine(drive).sync().action, "uploaded")

    def test_upload_only_never_replaces_the_ledger(self):
        drive = self.synced()
        other = os.path.join(self.tmp, "b.qbs")
        make_ledger(other, "Beta")
        drive.data = read(other)
        drive.version += 1
        before = read(self.ledger)
        result = self.engine(drive).sync(upload_only=True)
        self.assertEqual(result.action, "needs_download")
        self.assertEqual(read(self.ledger), before)


class TestDownloadValidation(TempCase):
    def test_bad_downloads_are_not_written(self):
        no_bas = os.path.join(self.tmp, "nobas.db")
        con = sqlite3.connect(no_bas)
        con.execute("CREATE TABLE t (x)")
        con.close()
        for data in (b"", b"<html>Sign in</html>", read(no_bas)):
            with self.subTest(data[:10]):
                with self.assertRaises(CloudSyncError):
                    self.engine(Drive(data)).sync()
                self.assertFalse(os.path.exists(self.ledger))
                self.assertFalse(os.path.exists(self.state))

    def test_bad_remote_change_keeps_ledger(self):
        make_ledger(self.ledger)
        drive = Drive()
        self.engine(drive).sync()
        before = read(self.ledger)
        drive.data, drive.version = b"<html></html>", 30
        with self.assertRaises(CloudSyncError):
            self.engine(drive).sync()
        self.assertEqual(read(self.ledger), before)


class TestHotJournal(TempCase):
    def test_journal_is_recovered_before_upload(self):
        make_ledger(self.ledger)
        # Die mid-transaction after pages have spilled into the main file.
        code = (
            "import os, sqlite3, sys\n"
            "c = sqlite3.connect(sys.argv[1])\n"
            "c.execute('PRAGMA cache_size=1')\n"
            "c.execute('BEGIN')\n"
            "c.execute('CREATE TABLE junk (x)')\n"
            "c.executemany('INSERT INTO junk VALUES (?)', [('z' * 900,)] * 500)\n"
            "os._exit(0)\n")
        subprocess.run([sys.executable, "-c", code, self.ledger], check=True)
        self.assertTrue(os.path.exists(self.ledger + "-journal"))
        drive = Drive()
        self.engine(drive).sync()
        self.assertFalse(os.path.exists(self.ledger + "-journal"))
        self.assertNotIn(b"z" * 100, drive.data)


class TestImport(TempCase):
    def test_import_never_overwrites(self):
        dest = os.path.join(paths.data_dir(), "OpenAusBAS.qbs")
        make_ledger(dest)
        before = read(dest)
        src_dir = os.path.join(self.tmp, "usb")
        os.makedirs(src_dir)
        src = os.path.join(src_dir, "OpenAusBAS.qbs")
        make_ledger(src, "Beta")
        imported = paths.import_qbs(src)
        self.assertEqual(os.path.basename(imported), "OpenAusBAS (2).qbs")
        self.assertEqual(read(imported), read(src))
        self.assertEqual(read(dest), before)

    def test_invalid_source_is_rejected(self):
        dest = os.path.join(paths.data_dir(), "OpenAusBAS.qbs")
        make_ledger(dest)
        before = read(dest)
        src = os.path.join(self.tmp, "OpenAusBAS.qbs")
        write(src, b"<html></html>")
        with self.assertRaisesRegex(ValueError, "Nothing was imported"):
            paths.import_qbs(src)
        self.assertEqual(read(dest), before)
        self.assertEqual(os.listdir(paths.data_dir()), ["OpenAusBAS.qbs"])


class TestDatabaseSafety(TempCase):
    def open(self, amounts=(1, 2, 3)):
        make_ledger(self.ledger, amounts=amounts)
        db = DataFile(self.ledger, read_only=False)
        self.addCleanup(db.close)
        return db, db.worksheets()[0]

    def test_bulk_delete_keeps_one_complete_backup(self):
        db, ws = self.open()
        ids = [r["id"] for r in db.transactions(ws, "income")]
        db.delete_transactions(ws, "income", ids)
        names = os.listdir(paths.backups_dir())
        self.assertEqual(len(names), 1)
        with DataFile(os.path.join(paths.backups_dir(), names[0])) as saved:
            self.assertEqual(len(saved.transactions(ws, "income")), 3)

    def test_backups_in_the_same_second_are_distinct(self):
        db, _ws = self.open()
        self.assertEqual(len({db.backup() for _ in range(3)}), 3)

    def test_failed_category_rename_rolls_back(self):
        db, ws = self.open()
        rowid = db.add_category(ws, {"category": "Sales", "category_type": "INCOME"})
        db.con.execute(
            f'CREATE TRIGGER no_rename BEFORE UPDATE ON "{ws.bas_name}_income" '
            "BEGIN SELECT RAISE(ABORT, 'boom'); END")
        with self.assertRaises(sqlite3.DatabaseError):
            db.update_category(ws, rowid, {"category": "Renamed"})
        self.assertEqual(
            db.transactions(ws, "categories")[-1]["category"], "Sales")

    def test_failed_delete_worksheet_and_create_roll_back(self):
        db, ws = self.open()
        db.con.execute("CREATE TRIGGER keep BEFORE DELETE ON bas "
                       "BEGIN SELECT RAISE(ABORT, 'boom'); END")
        with self.assertRaises(sqlite3.DatabaseError):
            db.delete_worksheet(ws)
        self.assertEqual(len(db.transactions(ws, "income")), 3)
        db.con.execute("CREATE TRIGGER nope BEFORE INSERT ON bas "
                       "BEGIN SELECT RAISE(ABORT, 'boom'); END")
        tables = "SELECT count(*) FROM sqlite_master WHERE type='table'"
        count = db.con.execute(tables).fetchone()[0]
        with self.assertRaises(sqlite3.DatabaseError):
            db.create_worksheet("Beta", tax_year=2025)
        self.assertEqual(db.con.execute(tables).fetchone()[0], count)

    def test_transaction_rolls_back_a_batch(self):
        db, ws = self.open()
        with self.assertRaises(RuntimeError):
            with db.transaction():
                add_income(db, ws, 9)
                raise RuntimeError("stop")
        self.assertEqual(len(db.transactions(ws, "income")), 3)


class TestWindow(TempCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def window(self):
        make_ledger(self.ledger)
        with DataFile(self.ledger, read_only=False) as db:
            db.create_worksheet("Beta", tax_year=2025, copy_categories=False)
            for ws, name in zip(sorted(db.worksheets(),
                                       key=lambda w: w.business_name),
                                ("SalesA", "SalesB")):
                db.add_category(ws, {"category": name, "category_type": "INCOME"})
        settings = gui_qt.QSettings(os.path.join(self.tmp, "s.ini"),
                                    gui_qt.QSettings.Format.IniFormat)
        with mock.patch.object(gui_qt, "_make_settings", return_value=settings):
            win = gui_qt.App(self.ledger)
        win._mark_data_changed = lambda: None
        self.addCleanup(win.close)
        self.alpha, self.beta = sorted(win.ws_list, key=lambda w: w.business_name)
        return win

    def test_switching_worksheet_clears_category_editor(self):
        win = self.window()
        win.set_active_worksheet(self.alpha.bas_name)
        win.cat_tables["INCOME"].setCurrentCell(0, 0)
        self.assertIsNotNone(win.cat_edit_id)
        win.set_active_worksheet(self.beta.bas_name)
        self.assertIsNone(win.cat_edit_id)
        before = win.db.transactions(self.beta, "categories")
        with mock.patch.object(QMessageBox, "information"):
            win._cat_save()
        self.assertEqual(win.db.transactions(self.beta, "categories"), before)

    def test_wages_choices_include_employee_categories(self):
        win = self.window()
        win.db.add_category(win.ws, {"category": "Jo", "category_type": "EMPLOYEE"})
        with mock.patch.object(win.entry_panels["wages"], "set_choices") as choices:
            win._refresh_entry_categories()
        self.assertIn("Jo", choices.call_args[0][0])

    def test_html_exports_get_an_extension(self):
        win = self.window()
        target = os.path.join(self.tmp, "out")
        win._asksave = lambda *a: target
        win._export_bas_html()
        self.assertTrue(os.path.exists(target + ".html"))
        os.unlink(target + ".html")
        win._export_report_html()
        self.assertTrue(os.path.exists(target + ".html"))

    def test_failed_open_keeps_the_current_ledger(self):
        win = self.window()
        bad = os.path.join(self.tmp, "bad.qbs")
        write(bad, b"not a database" * 100)
        with mock.patch.object(QMessageBox, "warning"):
            win.open_path(bad)
        self.assertEqual(win.path, self.ledger)
        self.assertEqual(len(win.db.worksheets()), 2)

    def test_background_needs_download_syncs_on_the_main_thread(self):
        win = self.window()
        with mock.patch.object(win, "cloud_sync_now") as sync:
            win._cloud_upload_finished(
                mock.Mock(action="needs_download"), None)
        sync.assert_called_once_with(manual=False)

    def test_conflict_box_is_a_parented_dialog(self):
        win = self.window()
        seen = []
        with mock.patch.object(
                QMessageBox, "exec",
                lambda box: seen.append((box.isWindow(), box.parent()))):
            gui_qt._ask_cloud_conflict(win, object())
        self.assertEqual(seen, [(True, win)])


if __name__ == "__main__":
    unittest.main()
