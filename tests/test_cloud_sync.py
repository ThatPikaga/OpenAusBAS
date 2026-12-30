from __future__ import annotations

import base64
import hashlib
import json
import os
import shutil
import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

from open_ausbas import cloud_sync
from open_ausbas.cloud_sync import (
    REMOTE_FILE_NAME,
    SCOPES,
    CloudDrive,
    CloudSyncError,
    DriveFile,
    GoogleDriveClient,
    GoogleOAuthConfig,
    SyncEngine,
    load_google_oauth_config,
)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def make_sqlite_bytes(rows=("one",), bas=True):
    tmp = tempfile.mkdtemp(prefix="openausbas-sqlite-test-")
    try:
        path = os.path.join(tmp, "sample.qbs")
        con = sqlite3.connect(path)
        try:
            con.execute("CREATE TABLE items (id INTEGER PRIMARY KEY, name TEXT)")
            for name in rows:
                con.execute("INSERT INTO items (name) VALUES (?)", (name,))
            if bas:
                con.execute("CREATE TABLE bas (id INTEGER PRIMARY KEY)")
            con.commit()
        finally:
            con.close()
        with open(path, "rb") as fh:
            return fh.read()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


class FakeDrive(CloudDrive):
    """In-memory CloudDrive that mimics the Drive appdata single-file model."""

    def __init__(self):
        self.remote = None
        self._next_id = 1
        self._upload_count = 0
        self._base = datetime(2024, 1, 1, tzinfo=timezone.utc)
        self.upload_calls = []

    def set_remote(self, data, modified_time, file_id="file-1"):
        self.remote = {
            "id": file_id,
            "data": data,
            "modified_time": modified_time,
        }

    def find_file(self):
        if self.remote is None:
            return None
        return DriveFile(
            id=self.remote["id"],
            name=REMOTE_FILE_NAME,
            modified_time=self.remote["modified_time"],
            md5=hashlib.md5(self.remote["data"]).hexdigest(),
            size=len(self.remote["data"]),
        )

    def download(self, file_id):
        if self.remote is None or self.remote["id"] != file_id:
            raise CloudSyncError("remote file not found")
        return self.remote["data"]

    def upload(self, data, file_id=None):
        self.upload_calls.append((data, file_id))
        if self.remote is None:
            if file_id is not None:
                raise CloudSyncError("no such file")
            new_id = f"file-{self._next_id}"
            self._next_id += 1
        else:
            if file_id is not None and file_id != self.remote["id"]:
                raise CloudSyncError("no such file")
            new_id = self.remote["id"]
        self._upload_count += 1
        modified_time = (
            self._base + timedelta(seconds=self._upload_count)
        ).strftime("%Y-%m-%dT%H:%M:%S.000Z")
        self.remote = {
            "id": new_id,
            "data": data,
            "modified_time": modified_time,
        }
        return DriveFile(
            id=new_id,
            name=REMOTE_FILE_NAME,
            modified_time=modified_time,
            md5=hashlib.md5(data).hexdigest(),
        )


class CloudSyncTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="openausbas-cloud-test-")
        self.local_path = os.path.join(self.tmp, "data", "OpenAusBAS.qbs")
        self.state_path = os.path.join(self.tmp, "state", "sync_state.json")
        self.backup_dir = os.path.join(self.tmp, "backups")
        self.drive = FakeDrive()
        self.engine = SyncEngine(
            self.drive,
            self.local_path,
            self.state_path,
            self.backup_dir,
        )

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write_local(self, data):
        os.makedirs(os.path.dirname(self.local_path), exist_ok=True)
        with open(self.local_path, "wb") as fh:
            fh.write(data)

    def read_local(self):
        with open(self.local_path, "rb") as fh:
            return fh.read()

    def set_local_mtime(self, dt):
        ts = dt.timestamp()
        os.utime(self.local_path, (ts, ts))

    def write_state(self, remote_time, local_hash):
        os.makedirs(os.path.dirname(self.state_path), exist_ok=True)
        with open(self.state_path, "w", encoding="utf-8") as fh:
            json.dump(
                {"remote_time": remote_time, "local_hash": local_hash}, fh
            )

    def backups(self):
        if not os.path.isdir(self.backup_dir):
            return []
        return sorted(os.listdir(self.backup_dir))


class TestSyncEngine(CloudSyncTestCase):
    def test_constants(self):
        self.assertEqual(REMOTE_FILE_NAME, "openausbas-sync.qbs")
        self.assertEqual(
            SCOPES,
            [
                "openid",
                "https://www.googleapis.com/auth/userinfo.email",
                "https://www.googleapis.com/auth/drive.appdata",
            ],
        )

    def test_no_local_no_remote_is_noop(self):
        result = self.engine.sync()
        self.assertEqual(result.action, "noop")
        self.assertFalse(result.pulled)
        self.assertFalse(result.pushed)
        self.assertIsNone(self.drive.remote)
        self.assertFalse(os.path.exists(self.state_path))

    def test_local_only_first_upload(self):
        data = b"local-qbs-bytes"
        self.write_local(data)
        result = self.engine.sync()
        self.assertEqual(result.action, "uploaded")
        self.assertTrue(result.pushed)
        self.assertFalse(result.pulled)
        self.assertIsNone(result.conflict_path)
        self.assertEqual(self.drive.remote["data"], data)
        self.assertEqual(self.drive.upload_calls, [(data, None)])
        self.assertEqual(self.drive.remote["id"], "file-1")
        state = self.engine.state
        self.assertEqual(state["remote_time"], self.drive.remote["modified_time"])
        self.assertEqual(state["local_hash"], sha256(data))

    def test_remote_only_first_download(self):
        data = make_sqlite_bytes(("remote",))
        mt = "2024-02-01T01:02:03.000Z"
        self.drive.set_remote(data, mt)
        result = self.engine.sync()
        self.assertEqual(result.action, "downloaded")
        self.assertTrue(result.pulled)
        self.assertFalse(result.pushed)
        self.assertEqual(self.read_local(), data)
        self.assertEqual(self.engine.state["remote_time"], mt)
        self.assertEqual(self.engine.state["local_hash"], sha256(data))
        self.assertEqual(self.backups(), [])

    def test_both_unchanged_is_noop(self):
        data = b"same"
        self.write_local(data)
        self.engine.sync()
        self.drive.upload_calls.clear()
        result = self.engine.sync()
        self.assertEqual(result.action, "noop")
        self.assertEqual(self.drive.upload_calls, [])
        self.assertEqual(self.read_local(), data)

    def test_remote_changed_local_unchanged_downloads(self):
        old_local = b"old-local"
        new_remote = make_sqlite_bytes(("new-remote",))
        self.write_local(old_local)
        self.engine.sync()
        old_remote_time = self.drive.remote["modified_time"]

        self.drive.set_remote(
            new_remote, "2024-03-01T00:00:00.000Z", self.drive.remote["id"]
        )
        result = self.engine.sync()
        self.assertEqual(result.action, "downloaded")
        self.assertTrue(result.pulled)
        self.assertFalse(result.pushed)
        self.assertEqual(self.read_local(), new_remote)
        self.assertNotEqual(
            self.engine.state["remote_time"], old_remote_time
        )
        self.assertEqual(self.engine.state["local_hash"], sha256(new_remote))
        backup_names = self.backups()
        self.assertEqual(len(backup_names), 1)
        self.assertTrue(backup_names[0].startswith("openausbas-backup-"))
        with open(
            os.path.join(self.backup_dir, backup_names[0]), "rb"
        ) as fh:
            self.assertEqual(fh.read(), old_local)

    def test_local_changed_remote_unchanged_uploads(self):
        old_local = b"old-local"
        new_local = b"new-local"
        self.write_local(old_local)
        self.engine.sync()
        self.drive.upload_calls.clear()

        self.write_local(new_local)
        result = self.engine.sync()
        self.assertEqual(result.action, "uploaded")
        self.assertTrue(result.pushed)
        self.assertFalse(result.pulled)
        self.assertEqual(self.drive.remote["data"], new_local)
        self.assertEqual(len(self.drive.upload_calls), 1)
        self.assertEqual(self.drive.upload_calls[0][1], "file-1")
        self.assertEqual(self.engine.state["local_hash"], sha256(new_local))
        self.assertEqual(
            self.engine.state["remote_time"],
            self.drive.remote["modified_time"],
        )

    def test_conflict_remote_newer_downloads_and_backs_up_local(self):
        old_local = b"old-local"
        self.write_local(old_local)
        self.engine.sync()
        old_hash = self.engine.state["local_hash"]
        old_time = self.engine.state["remote_time"]

        changed_local = b"changed-local"
        changed_remote = make_sqlite_bytes(("changed-remote",))
        self.write_local(changed_local)
        local_dt = datetime(2024, 5, 1, tzinfo=timezone.utc)
        remote_dt = datetime(2024, 5, 2, tzinfo=timezone.utc)
        self.set_local_mtime(local_dt)
        remote_mt = remote_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        self.drive.set_remote(changed_remote, remote_mt, "file-1")

        result = self.engine.sync()
        self.assertEqual(result.action, "conflict_downloaded")
        self.assertTrue(result.pulled)
        self.assertFalse(result.pushed)
        self.assertIsNotNone(result.conflict_path)
        conflict_name = os.path.basename(result.conflict_path)
        self.assertTrue(conflict_name.startswith("openausbas-conflict-"))
        self.assertIn(conflict_name, self.backups())
        with open(result.conflict_path, "rb") as fh:
            self.assertEqual(fh.read(), changed_local)
        self.assertEqual(self.read_local(), changed_remote)
        self.assertEqual(self.engine.state["remote_time"], remote_mt)
        self.assertEqual(self.engine.state["local_hash"], sha256(changed_remote))
        self.assertNotEqual(old_hash, self.engine.state["local_hash"])
        self.assertNotEqual(old_time, self.engine.state["remote_time"])

    def test_conflict_local_newer_uploads_and_backs_up_remote(self):
        self.write_local(b"old-local")
        self.engine.sync()

        changed_local = b"changed-local"
        changed_remote = b"changed-remote"
        self.write_local(changed_local)
        remote_dt = datetime(2024, 5, 1, tzinfo=timezone.utc)
        local_dt = datetime(2024, 5, 2, tzinfo=timezone.utc)
        self.set_local_mtime(local_dt)
        remote_mt = remote_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        self.drive.set_remote(changed_remote, remote_mt, "file-1")

        result = self.engine.sync()
        self.assertEqual(result.action, "conflict_uploaded")
        self.assertTrue(result.pushed)
        self.assertFalse(result.pulled)
        self.assertIsNotNone(result.conflict_path)
        conflict_name = os.path.basename(result.conflict_path)
        self.assertTrue(
            conflict_name.startswith("openausbas-remote-conflict-")
        )
        with open(result.conflict_path, "rb") as fh:
            self.assertEqual(fh.read(), changed_remote)
        self.assertEqual(self.read_local(), changed_local)
        self.assertEqual(self.drive.remote["data"], changed_local)
        self.assertEqual(self.engine.state["local_hash"], sha256(changed_local))
        self.assertEqual(
            self.engine.state["remote_time"],
            self.drive.remote["modified_time"],
        )
        # Local copy was also preserved as a conflict backup.
        local_conflicts = [
            name
            for name in self.backups()
            if name.startswith("openausbas-conflict-")
        ]
        self.assertEqual(len(local_conflicts), 1)
        with open(
            os.path.join(self.backup_dir, local_conflicts[0]), "rb"
        ) as fh:
            self.assertEqual(fh.read(), changed_local)

    def test_first_connect_with_both_sides_is_conflict(self):
        local_data = b"fresh-local"
        remote_data = make_sqlite_bytes(("fresh-remote",))
        self.write_local(local_data)
        self.set_local_mtime(datetime(2024, 6, 1, tzinfo=timezone.utc))
        remote_mt = "2024-06-02T00:00:00.000Z"
        self.drive.set_remote(remote_data, remote_mt)
        self.assertFalse(os.path.exists(self.state_path))

        result = self.engine.sync()
        self.assertEqual(result.action, "conflict_downloaded")
        self.assertEqual(self.read_local(), remote_data)
        self.assertTrue(os.path.exists(result.conflict_path))
        with open(result.conflict_path, "rb") as fh:
            self.assertEqual(fh.read(), local_data)

    def test_atomic_replace_failure_keeps_old_local_and_state(self):
        self.write_local(b"local-1")
        self.engine.sync()
        old_state = self.engine.state

        self.write_local(b"local-2")
        self.engine.sync()
        saved_state = self.engine.state
        self.drive.set_remote(make_sqlite_bytes(("remote-2",)), "2024-07-01T00:00:00.000Z", "file-1")
        # Local is unchanged relative to saved_state; remote changed.
        self.assertNotEqual(old_state, saved_state)

        before = self.read_local()
        with mock.patch.object(
            cloud_sync.os, "replace", side_effect=OSError("disk full")
        ):
            with self.assertRaises(CloudSyncError):
                self.engine.sync()

        self.assertEqual(self.read_local(), before)
        self.assertEqual(self.engine.state, saved_state)
        with open(self.state_path, encoding="utf-8") as fh:
            on_disk = json.load(fh)
        self.assertEqual(on_disk, saved_state)
        local_dir = os.path.dirname(self.local_path)
        leftovers = [
            name
            for name in os.listdir(local_dir)
            if name.startswith(".openausbas-")
        ]
        self.assertEqual(leftovers, [])

    def test_download_uses_os_replace(self):
        data = make_sqlite_bytes(("remote",))
        self.drive.set_remote(data, "2024-08-01T00:00:00.000Z")
        with mock.patch.object(
            cloud_sync.os, "replace", wraps=os.replace
        ) as replace:
            result = self.engine.sync()
        self.assertEqual(result.action, "downloaded")
        self.assertTrue(replace.called)
        self.assertEqual(self.read_local(), data)

    def test_state_persistence_across_engines(self):
        data = b"persisted"
        self.write_local(data)
        first = self.engine.sync()
        self.assertEqual(first.action, "uploaded")
        expected = self.engine.state
        with open(self.state_path, encoding="utf-8") as fh:
            disk = json.load(fh)
        self.assertEqual(disk, expected)

        second_engine = SyncEngine(
            self.drive,
            self.local_path,
            self.state_path,
            self.backup_dir,
        )
        self.assertEqual(second_engine.state, expected)
        result = second_engine.sync()
        self.assertEqual(result.action, "noop")

    def test_corrupt_state_file_treated_as_empty(self):
        self.write_local(b"data")
        os.makedirs(os.path.dirname(self.state_path), exist_ok=True)
        with open(self.state_path, "w", encoding="utf-8") as fh:
            fh.write("not json")
        engine = SyncEngine(
            self.drive, self.local_path, self.state_path, self.backup_dir
        )
        self.assertEqual(
            engine.state, {"remote_time": None, "local_hash": None}
        )

    def test_upload_local_pushes_even_when_remote_unchanged(self):
        data = b"v1"
        self.write_local(data)
        self.engine.sync()
        self.drive.upload_calls.clear()

        result = self.engine.upload_local()
        self.assertEqual(result.action, "uploaded")
        self.assertTrue(result.pushed)
        self.assertEqual(len(self.drive.upload_calls), 1)
        self.assertEqual(self.drive.upload_calls[0][1], "file-1")
        self.assertEqual(self.drive.remote["data"], data)

    def test_upload_local_missing_local_raises(self):
        with self.assertRaises(CloudSyncError):
            self.engine.upload_local()

    def _create_pending_conflict(self, local_data, remote_data):
        self.write_local(b"old-local")
        self.engine.sync()
        old_state = self.engine.state
        self.drive.upload_calls.clear()

        self.write_local(local_data)
        local_dt = datetime(2024, 5, 1, 12, 0, tzinfo=timezone.utc)
        remote_dt = datetime(2024, 5, 2, 13, 30, tzinfo=timezone.utc)
        self.set_local_mtime(local_dt)
        remote_mt = remote_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        self.drive.set_remote(remote_data, remote_mt, "file-1")
        return old_state, remote_mt

    def test_sync_ask_conflict_returns_pending_without_mutation(self):
        changed_local = b"changed-local"
        changed_remote = b"changed-remote"
        old_state, remote_mt = self._create_pending_conflict(
            changed_local, changed_remote
        )
        with open(self.state_path, encoding="utf-8") as fh:
            state_before = fh.read()
        backups_before = self.backups()

        result = self.engine.sync(on_conflict="ask")

        self.assertEqual(result.action, "conflict")
        self.assertFalse(result.pulled)
        self.assertFalse(result.pushed)
        self.assertIsNone(result.conflict_path)
        self.assertEqual(
            result.message,
            "Both this device and Google Drive have changed since the last sync.",
        )
        self.assertEqual(result.local_size, len(changed_local))
        self.assertEqual(result.remote_size, len(changed_remote))
        self.assertEqual(
            result.local_modified_time, "2024-05-01T12:00:00Z"
        )
        self.assertEqual(result.remote_modified_time, remote_mt)
        self.assertEqual(self.read_local(), changed_local)
        self.assertEqual(self.drive.remote["data"], changed_remote)
        self.assertEqual(self.engine.state, old_state)
        self.assertEqual(self.drive.upload_calls, [])
        self.assertEqual(self.backups(), backups_before)
        with open(self.state_path, encoding="utf-8") as fh:
            self.assertEqual(fh.read(), state_before)

        # Asking again (as if the user chose "Not now") changes nothing.
        second = self.engine.sync(on_conflict="ask")
        self.assertEqual(second.action, "conflict")
        self.assertEqual(self.read_local(), changed_local)
        self.assertEqual(self.drive.remote["data"], changed_remote)
        self.assertEqual(self.engine.state, old_state)
        self.assertEqual(self.backups(), backups_before)

    def test_resolve_conflict_local_uploads_and_backs_up_remote(self):
        changed_local = b"changed-local"
        changed_remote = b"changed-remote"
        _old_state, remote_mt = self._create_pending_conflict(
            changed_local, changed_remote
        )
        pending = self.engine.sync(on_conflict="ask")
        self.assertEqual(pending.action, "conflict")

        result = self.engine.resolve_conflict("local")

        self.assertEqual(result.action, "conflict_uploaded")
        self.assertTrue(result.pushed)
        self.assertFalse(result.pulled)
        self.assertIsNotNone(result.conflict_path)
        self.assertTrue(
            os.path.basename(result.conflict_path).startswith(
                "openausbas-remote-conflict-"
            )
        )
        with open(result.conflict_path, "rb") as fh:
            self.assertEqual(fh.read(), changed_remote)
        self.assertEqual(self.read_local(), changed_local)
        self.assertEqual(self.drive.remote["data"], changed_local)
        self.assertEqual(self.engine.state["local_hash"], sha256(changed_local))
        self.assertEqual(
            self.engine.state["remote_time"],
            self.drive.remote["modified_time"],
        )
        self.assertIn(os.path.basename(result.conflict_path), self.backups())
        self.assertNotEqual(remote_mt, self.drive.remote["modified_time"])

    def test_resolve_conflict_remote_downloads_and_backs_up_local(self):
        old_local = make_sqlite_bytes(("old",))
        new_local = make_sqlite_bytes(("local",))
        new_remote = make_sqlite_bytes(("remote",))
        self.write_local(old_local)
        self.engine.sync()
        self.write_local(new_local)
        self.set_local_mtime(datetime(2024, 5, 1, 12, 0, tzinfo=timezone.utc))
        remote_mt = "2024-05-02T13:30:00.000Z"
        self.drive.set_remote(new_remote, remote_mt, "file-1")

        pending = self.engine.sync(on_conflict="ask")
        self.assertEqual(pending.action, "conflict")
        result = self.engine.resolve_conflict("remote")

        self.assertEqual(result.action, "conflict_downloaded")
        self.assertTrue(result.pulled)
        self.assertFalse(result.pushed)
        self.assertIsNotNone(result.conflict_path)
        self.assertTrue(
            os.path.basename(result.conflict_path).startswith(
                "openausbas-conflict-"
            )
        )
        with open(result.conflict_path, "rb") as fh:
            self.assertEqual(fh.read(), new_local)
        self.assertEqual(self.read_local(), new_remote)
        self.assertEqual(self.engine.state["remote_time"], remote_mt)
        self.assertEqual(self.engine.state["local_hash"], sha256(new_remote))
        self.assertIn(os.path.basename(result.conflict_path), self.backups())

    def test_resolve_conflict_remote_invalid_data_keeps_local_and_state(self):
        old_local = make_sqlite_bytes(("old",))
        new_local = make_sqlite_bytes(("local",))
        self.write_local(old_local)
        self.engine.sync()
        self.write_local(new_local)
        local_dt = datetime(2024, 5, 1, 12, 0, tzinfo=timezone.utc)
        remote_mt = "2024-05-02T13:30:00.000Z"
        self.set_local_mtime(local_dt)
        self.drive.set_remote(b"not-a-sqlite-database", remote_mt, "file-1")
        self.engine.sync(on_conflict="ask")
        state_before = self.engine.state

        with self.assertRaises(CloudSyncError):
            self.engine.resolve_conflict("remote")

        self.assertEqual(self.read_local(), new_local)
        self.assertEqual(self.engine.state, state_before)
        # The local copy was still backed up before validation failed.
        local_backups = [
            name
            for name in self.backups()
            if name.startswith("openausbas-conflict-")
        ]
        self.assertEqual(len(local_backups), 1)

    def test_resolve_conflict_invalid_choice_raises(self):
        with self.assertRaises(ValueError):
            self.engine.resolve_conflict("newest")
        with self.assertRaises(ValueError):
            self.engine.sync(on_conflict="newest")

    def test_remote_modified_time_with_z_suffix_parses(self):
        dt = cloud_sync._parse_remote_time("2024-09-01T12:34:56.789Z")
        self.assertIsNotNone(dt)
        self.assertEqual(dt.tzinfo, timezone.utc)
        self.assertEqual((dt.year, dt.month, dt.day), (2024, 9, 1))


class TestSnapshot(CloudSyncTestCase):
    def make_sqlite(self, rows):
        os.makedirs(os.path.dirname(self.local_path), exist_ok=True)
        con = sqlite3.connect(self.local_path)
        try:
            con.execute("CREATE TABLE items (id INTEGER PRIMARY KEY, name TEXT)")
            for name in rows:
                con.execute("INSERT INTO items (name) VALUES (?)", (name,))
            con.commit()
        finally:
            con.close()

    def test_make_snapshot_is_consistent_sqlite_copy(self):
        self.make_sqlite(["one"])
        snap_path = self.engine.make_snapshot()
        try:
            self.assertTrue(os.path.exists(snap_path))
            con = sqlite3.connect(snap_path)
            try:
                self.assertEqual(
                    con.execute("PRAGMA quick_check").fetchone()[0], "ok"
                )
                rows = con.execute("SELECT name FROM items").fetchall()
                self.assertEqual(rows, [("one",)])
            finally:
                con.close()
        finally:
            os.unlink(snap_path)

    def test_make_snapshot_missing_local_raises(self):
        with self.assertRaises(CloudSyncError):
            self.engine.make_snapshot()

    def test_make_snapshot_non_sqlite_raises_and_cleans_temp(self):
        self.write_local(b"not a sqlite database")
        before = set(os.listdir(tempfile.gettempdir()))
        with self.assertRaises(CloudSyncError):
            self.engine.make_snapshot()
        after = set(os.listdir(tempfile.gettempdir()))
        new_snapshots = [
            name
            for name in after - before
            if name.startswith("openausbas-snapshot-")
        ]
        self.assertEqual(new_snapshots, [])

    def test_upload_local_with_snapshot_hashes_live_file(self):
        self.make_sqlite(["one"])
        # Keep live DB open with an uncommitted-ish later write to reflect a
        # real GUI session.
        live = sqlite3.connect(self.local_path)
        try:
            taken_bytes = self.read_local()
            snap_path = self.engine.make_snapshot()
            live.execute("INSERT INTO items (name) VALUES (?)", ("two",))
            live.commit()
            live_bytes = self.read_local()
            with open(snap_path, "rb") as fh:
                snap_bytes = fh.read()
            self.assertNotEqual(live_bytes, snap_bytes)

            result = self.engine.upload_local(snapshot_path=snap_path)
            self.assertEqual(result.action, "uploaded")
            self.assertTrue(result.pushed)
            self.assertEqual(self.drive.remote["data"], snap_bytes)
            # The later edit must still look unsynced.
            self.assertEqual(self.engine.state["local_hash"], sha256(taken_bytes))
            self.assertNotEqual(self.engine.state["local_hash"], sha256(live_bytes))
            self.assertNotEqual(
                self.engine.state["local_hash"], sha256(snap_bytes)
            )
            self.assertEqual(
                self.engine.state["remote_time"],
                self.drive.remote["modified_time"],
            )
            # Uploaded snapshot must itself be a valid SQLite database.
            copy_path = os.path.join(self.tmp, "uploaded.qbs")
            with open(copy_path, "wb") as fh:
                fh.write(self.drive.remote["data"])
            con = sqlite3.connect(copy_path)
            try:
                names = [
                    row[0]
                    for row in con.execute("SELECT name FROM items").fetchall()
                ]
                self.assertEqual(names, ["one"])
            finally:
                con.close()
        finally:
            live.close()
            os.unlink(snap_path)

    def test_upload_local_with_snapshot_when_local_missing_hashes_snapshot(self):
        self.make_sqlite(["one"])
        snap_path = self.engine.make_snapshot()
        try:
            with open(snap_path, "rb") as fh:
                snap_bytes = fh.read()
            os.unlink(self.local_path)
            result = self.engine.upload_local(snapshot_path=snap_path)
            self.assertEqual(result.action, "uploaded")
            self.assertEqual(self.drive.remote["data"], snap_bytes)
            self.assertEqual(
                self.engine.state["local_hash"], sha256(snap_bytes)
            )
        finally:
            os.unlink(snap_path)


class TestGoogleOAuthConfig(unittest.TestCase):
    def test_from_dict_simple(self):
        cfg = GoogleOAuthConfig.from_dict(
            {"client_id": "  app-id  ", "client_secret": "  app-secret "}
        )
        self.assertTrue(cfg.configured)
        self.assertEqual(cfg.client_id, "app-id")
        self.assertEqual(cfg.client_secret, "app-secret")

    def test_from_dict_installed_app_format(self):
        cfg = GoogleOAuthConfig.from_dict(
            {
                "installed": {
                    "client_id": " installed-id ",
                    "client_secret": " installed-secret ",
                    "redirect_uris": ["http://localhost"],
                }
            }
        )
        self.assertTrue(cfg.configured)
        self.assertEqual(cfg.client_id, "installed-id")
        self.assertEqual(cfg.client_secret, "installed-secret")

    def test_from_dict_invalid_or_missing_is_unconfigured(self):
        for data in (
            None,
            [],
            {},
            {"client_id": "   ", "client_secret": "secret"},
            {"client_id": 123, "client_secret": 456},
            {"installed": "not-a-dict"},
        ):
            cfg = GoogleOAuthConfig.from_dict(data)
            self.assertFalse(cfg.configured, data)
        empty = GoogleOAuthConfig()
        self.assertFalse(empty.configured)

    def test_load_env_precedence(self):
        env = {
            "OPENAUSBAS_GOOGLE_CLIENT_ID": "  new-id ",
            "OPENAUSBAS_GOOGLE_CLIENT_SECRET": " new-secret ",
            "GOOGLE_OAUTH_CLIENT_ID": "old-id",
            "GOOGLE_OAUTH_CLIENT_SECRET": "old-secret",
        }
        with mock.patch.dict(os.environ, env, clear=True):
            cfg = load_google_oauth_config(asset_path="/does/not/exist.json")
        self.assertEqual(cfg.client_id, "new-id")
        self.assertEqual(cfg.client_secret, "new-secret")

    def test_load_env_falls_back_to_google_oauth_vars(self):
        env = {
            "GOOGLE_OAUTH_CLIENT_ID": " fallback-id ",
            "GOOGLE_OAUTH_CLIENT_SECRET": " fallback-secret ",
        }
        with mock.patch.dict(os.environ, env, clear=True):
            cfg = load_google_oauth_config(asset_path="/does/not/exist.json")
        self.assertEqual(cfg.client_id, "fallback-id")
        self.assertEqual(cfg.client_secret, "fallback-secret")

    def test_load_from_asset_file(self):
        tmp = tempfile.mkdtemp(prefix="openausbas-oauth-test-")
        try:
            asset = os.path.join(tmp, "google_oauth.json")
            with open(asset, "w", encoding="utf-8") as fh:
                json.dump(
                    {"client_id": "asset-id", "client_secret": "asset-secret"}, fh
                )
            with mock.patch.dict(os.environ, {}, clear=True):
                cfg = load_google_oauth_config(asset_path=asset)
            self.assertTrue(cfg.configured)
            self.assertEqual(cfg.client_id, "asset-id")
            self.assertEqual(cfg.client_secret, "asset-secret")

            with open(asset, "w", encoding="utf-8") as fh:
                json.dump(
                    {
                        "installed": {
                            "client_id": "asset-installed-id",
                            "client_secret": "s",
                        }
                    },
                    fh,
                )
            with mock.patch.dict(os.environ, {}, clear=True):
                cfg = load_google_oauth_config(asset_path=asset)
            self.assertEqual(cfg.client_id, "asset-installed-id")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_load_missing_or_invalid_asset_is_unconfigured(self):
        tmp = tempfile.mkdtemp(prefix="openausbas-oauth-test-")
        try:
            bad = os.path.join(tmp, "bad.json")
            with open(bad, "w", encoding="utf-8") as fh:
                fh.write("not json")
            with mock.patch.dict(os.environ, {}, clear=True):
                self.assertFalse(load_google_oauth_config(asset_path=bad).configured)
                missing = os.path.join(tmp, "missing.json")
                self.assertFalse(
                    load_google_oauth_config(asset_path=missing).configured
                )
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class TestGoogleDriveClientOffline(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="openausbas-gdrive-test-")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_not_connected_offline(self):
        client = GoogleDriveClient(self.tmp)
        self.assertFalse(client.is_connected)
        self.assertIsNone(client.email)
        with self.assertRaises(CloudSyncError):
            client.find_file()
        client.disconnect()
        self.assertFalse(os.path.exists(client.token_path))

    def test_disconnect_removes_token_file(self):
        client = GoogleDriveClient(self.tmp)
        with open(client.token_path, "w", encoding="utf-8") as fh:
            fh.write("{}")
        client.disconnect()
        self.assertFalse(os.path.exists(client.token_path))

    def test_connect_unconfigured_raises_without_opening_browser(self):
        client = GoogleDriveClient(self.tmp)
        with mock.patch.object(client, "_import_flow") as import_flow:
            with self.assertRaisesRegex(
                CloudSyncError,
                "Sign in with Google is not configured in this build\\.",
            ):
                client.connect(oauth_config=GoogleOAuthConfig())
        self.assertFalse(import_flow.called)

    def test_connect_uses_app_oauth_config_and_saves_token(self):
        payload = base64.urlsafe_b64encode(
            json.dumps({"email": "user@example.com"}).encode("utf-8")
        ).decode("ascii").rstrip("=")

        class FakeCreds:
            token = "tok"
            valid = True
            expired = False
            refresh_token = "refresh"
            id_token = "x." + payload + ".y"

            def to_json(self):
                return json.dumps(
                    {"token": self.token, "refresh_token": self.refresh_token}
                )

        calls = {}
        creds = FakeCreds()

        class FakeFlow:
            @classmethod
            def from_client_config(cls, config, scopes):
                calls["config"] = config
                calls["scopes"] = scopes
                return cls()

            def run_local_server(self, **kwargs):
                calls["run"] = kwargs
                return creds

        config = GoogleOAuthConfig("app-id", "app-secret")
        client = GoogleDriveClient(self.tmp)
        client._import_flow = lambda: FakeFlow
        client._import_credentials = lambda: (object, object)
        email = client.connect(open_browser=False, oauth_config=config)
        self.assertEqual(email, "user@example.com")
        installed = calls["config"]["installed"]
        self.assertEqual(installed["client_id"], "app-id")
        self.assertEqual(installed["client_secret"], "app-secret")
        self.assertEqual(installed["redirect_uris"], ["http://localhost"])
        self.assertEqual(calls["scopes"], SCOPES)
        self.assertEqual(calls["run"]["port"], 0)
        self.assertIs(calls["run"]["open_browser"], False)
        self.assertIs(calls["run"]["autogenerate_code_verifier"], True)
        self.assertTrue(os.path.exists(client.token_path))
        with open(client.token_path, encoding="utf-8") as fh:
            self.assertEqual(json.load(fh)["token"], "tok")

    def test_connect_uses_stored_oauth_config(self):
        calls = {}

        class FakeCreds:
            token = "tok"
            valid = True
            expired = False
            refresh_token = "refresh"
            id_token = None

            def to_json(self):
                return json.dumps({"token": self.token})

        class FakeFlow:
            @classmethod
            def from_client_config(cls, config, scopes):
                calls["config"] = config
                return cls()

            def run_local_server(self, **kwargs):
                return FakeCreds()

        client = GoogleDriveClient(
            self.tmp, oauth_config=GoogleOAuthConfig("stored-id", "stored-secret")
        )
        client._import_flow = lambda: FakeFlow
        client._import_credentials = lambda: (object, object)
        with mock.patch.object(
            client, "_request", side_effect=CloudSyncError("offline")
        ):
            email = client.connect(open_browser=False)
        self.assertIsNone(email)
        self.assertEqual(
            calls["config"]["installed"]["client_id"], "stored-id"
        )

    def test_connect_uses_env_config_by_default(self):
        calls = {}

        class FakeFlow:
            @classmethod
            def from_client_config(cls, config, scopes):
                calls["config"] = config
                return cls()

            def run_local_server(self, **kwargs):
                raise RuntimeError("cancelled")

        client = GoogleDriveClient(self.tmp)
        client._import_flow = lambda: FakeFlow
        client._import_credentials = lambda: (object, object)
        env = {
            "OPENAUSBAS_GOOGLE_CLIENT_ID": "env-id",
            "OPENAUSBAS_GOOGLE_CLIENT_SECRET": "env-secret",
        }
        with mock.patch.dict(os.environ, env, clear=True):
            with self.assertRaises(CloudSyncError):
                client.connect(open_browser=False)
        self.assertEqual(calls["config"]["installed"]["client_id"], "env-id")

    def test_token_saved_with_0600_permissions(self):
        class FakeCreds:
            token = "tok"
            valid = True
            expired = False
            refresh_token = "refresh"
            id_token = None

            def to_json(self):
                return json.dumps(
                    {"token": self.token, "refresh_token": self.refresh_token}
                )

        client = GoogleDriveClient(self.tmp)
        client._creds = FakeCreds()
        client._save_token()
        self.assertTrue(os.path.exists(client.token_path))
        with open(client.token_path, encoding="utf-8") as fh:
            self.assertEqual(json.load(fh)["token"], "tok")
        if os.name != "nt":
            mode = os.stat(client.token_path).st_mode & 0o777
            self.assertEqual(mode, 0o600)

    def test_drive_rest_requests_match_protocol(self):
        class FakeCreds:
            token = "tok"
            valid = True
            expired = False
            refresh_token = "refresh"
            id_token = None

        client = GoogleDriveClient(self.tmp)
        client._creds = FakeCreds()

        found = (
            b'{"files":[{"id":"abc","name":"openausbas-sync.qbs",'
            b'"modifiedTime":"2024-01-01T00:00:00.000Z","md5Checksum":"d",'
            b'"size":"2"}]}'
        )
        with mock.patch.object(
            client, "_request", return_value=found
        ) as request:
            file_obj = client.find_file()
        self.assertEqual(file_obj.id, "abc")
        self.assertEqual(
            file_obj.modified_time, "2024-01-01T00:00:00.000Z"
        )
        self.assertEqual(file_obj.size, 2)
        url = request.call_args[0][0]
        self.assertEqual(
            url,
            "https://www.googleapis.com/drive/v3/files?spaces=appDataFolder"
            "&q=name%3D%27openausbas-sync.qbs%27"
            "&fields=files(id,name,modifiedTime,md5Checksum,size)"
            "&pageSize=10",
        )

        with mock.patch.object(
            client, "_request", return_value=b"raw-bytes"
        ) as request:
            data = client.download("abc/def")
        self.assertEqual(data, b"raw-bytes")
        self.assertEqual(
            request.call_args[0][0],
            "https://www.googleapis.com/drive/v3/files/abc%2Fdef?alt=media",
        )

        metadata = (
            b'{"id":"new-id","name":"openausbas-sync.qbs",'
            b'"modifiedTime":"2024-01-02T00:00:00.000Z"}'
        )
        with mock.patch.object(
            client, "_request", return_value=metadata
        ) as request:
            created = client.upload(b"\x00\x01data")
        self.assertEqual(created.id, "new-id")
        args, kwargs = request.call_args
        self.assertEqual(
            args[0],
            "https://www.googleapis.com/upload/drive/v3/files"
            "?uploadType=multipart"
            "&fields=id,name,modifiedTime,md5Checksum",
        )
        self.assertEqual(kwargs["method"], "POST")
        content_type = kwargs["headers"]["Content-Type"]
        self.assertTrue(content_type.startswith("multipart/related; boundary="))
        boundary = content_type.split("boundary=", 1)[1].encode("ascii")
        body = kwargs["data"]
        self.assertTrue(body.startswith(b"--" + boundary + b"\r\n"))
        self.assertIn(b'"name":"openausbas-sync.qbs"', body)
        self.assertIn(b'"parents":["appDataFolder"]', body)
        self.assertIn(b"\x00\x01data", body)

        with mock.patch.object(
            client, "_request", return_value=metadata
        ) as request:
            updated = client.upload(b"updated", file_id="abc")
        self.assertEqual(updated.id, "new-id")
        args, kwargs = request.call_args
        self.assertEqual(
            args[0],
            "https://www.googleapis.com/upload/drive/v3/files/abc"
            "?uploadType=media"
            "&fields=id,name,modifiedTime,md5Checksum",
        )
        self.assertEqual(kwargs["method"], "PATCH")
        self.assertEqual(kwargs["data"], b"updated")
        self.assertEqual(
            kwargs["headers"]["Content-Type"], "application/octet-stream"
        )


if __name__ == "__main__":
    unittest.main()
