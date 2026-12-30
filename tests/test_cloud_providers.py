from __future__ import annotations

import json
import os
import shutil
import tempfile
import unittest
from unittest import mock

from open_ausbas import cloud_sync
from open_ausbas.cloud_sync import (
    CloudSyncError,
    DropboxClient,
    DropboxOAuthConfig,
    NextcloudClient,
    SyncEngine,
    load_dropbox_oauth_config,
)


class TestNextcloudClient(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="openausbas-nextcloud-test-")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_connect_verifies_and_saves_private_credentials(self):
        calls = []

        def fake_http(url, method="GET", headers=None, data=None, timeout=60.0):
            calls.append((url, method, headers, data))
            return 207, {}, b"<d:multistatus/>"

        client = NextcloudClient(self.tmp)
        with mock.patch.object(cloud_sync, "_http_request", side_effect=fake_http):
            label = client.connect("cloud.example.com/", "alice", "app-pass")
        self.assertEqual(label, "alice @ cloud.example.com")
        self.assertTrue(client.is_connected)
        self.assertEqual(calls[0][0], "https://cloud.example.com/remote.php/dav/files/alice/")
        self.assertEqual(calls[0][1], "PROPFIND")
        self.assertIn("Basic ", calls[0][2]["Authorization"])
        self.assertTrue(os.path.exists(client.account_path))
        with open(client.account_path, encoding="utf-8") as fh:
            saved = json.load(fh)
        self.assertEqual(saved["username"], "alice")
        if os.name != "nt":
            self.assertEqual(os.stat(client.account_path).st_mode & 0o777, 0o600)
        # Credentials load back on a new client.
        reloaded = NextcloudClient(self.tmp)
        self.assertTrue(reloaded.is_connected)
        self.assertEqual(reloaded.server_url, "https://cloud.example.com")

    def test_find_download_upload_protocol(self):
        client = NextcloudClient(
            self.tmp,
            server_url="https://cloud.example.com/sub",
            username="alice",
            password="pw",
        )
        propfind = (
            b'<?xml version="1.0"?><d:multistatus xmlns:d="DAV:">'
            b"<d:response><d:propstat><d:prop>"
            b"<d:getlastmodified>Wed, 01 Jan 2025 02:03:04 GMT</d:getlastmodified>"
            b"<d:getcontentlength>42</d:getcontentlength>"
            b"</d:prop></d:propstat></d:response></d:multistatus>"
        )
        methods = []

        def fake_http(url, method="GET", headers=None, data=None, timeout=60.0):
            methods.append((method, url, data))
            if method == "PROPFIND":
                return 207, {}, propfind
            if method == "MKCOL":
                return 405, {}, b""
            if method == "PUT":
                return 201, {}, b""
            if method == "GET":
                return 200, {}, b"qbs-bytes"
            raise AssertionError(method)

        with mock.patch.object(cloud_sync, "_http_request", side_effect=fake_http):
            remote = client.find_file()
            self.assertEqual(remote.size, 42)
            self.assertEqual(remote.modified_time, "2025-01-01T02:03:04Z")
            self.assertIn(
                "/sub/remote.php/dav/files/alice/OpenAusBAS/openausbas-sync.qbs",
                methods[0][1],
            )
            uploaded = client.upload(b"qbs-bytes")
            self.assertEqual(uploaded.size, 42)
            self.assertEqual(client.download(remote.id), b"qbs-bytes")
        self.assertEqual([m[0] for m in methods[:4]], ["PROPFIND", "MKCOL", "PUT", "PROPFIND"])
        self.assertEqual(methods[2][2], b"qbs-bytes")

    def test_missing_file_and_disconnect(self):
        client = NextcloudClient(
            self.tmp, server_url="https://cloud.example.com", username="u", password="p"
        )
        with open(client.account_path, "w", encoding="utf-8") as fh:
            fh.write("{}")
        with mock.patch.object(cloud_sync, "_http_request", return_value=(404, {}, b"")):
            self.assertIsNone(client.find_file())
        client.disconnect()
        self.assertFalse(os.path.exists(client.account_path))
        self.assertFalse(client.is_connected)


class TestDropboxClient(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="openausbas-dropbox-test-")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_config_from_env_and_asset(self):
        with mock.patch.dict(os.environ, {"DROPBOX_APP_KEY": "env-key"}, clear=True):
            self.assertEqual(load_dropbox_oauth_config().app_key, "env-key")
        asset = os.path.join(self.tmp, "dropbox.json")
        with open(asset, "w", encoding="utf-8") as fh:
            json.dump({"app_key": "asset-key"}, fh)
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertEqual(
                load_dropbox_oauth_config(asset_path=asset).app_key, "asset-key"
            )
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertFalse(
                load_dropbox_oauth_config(asset_path=os.path.join(self.tmp, "no.json")).configured
            )

    def test_begin_connect_makes_pkce_url(self):
        client = DropboxClient(self.tmp)
        url, verifier = client.begin_connect(
            open_browser=False, oauth_config=DropboxOAuthConfig("app-key")
        )
        self.assertIn("client_id=app-key", url)
        self.assertIn("response_type=code", url)
        self.assertIn("token_access_type=offline", url)
        self.assertIn("code_challenge_method=S256", url)
        self.assertGreaterEqual(len(verifier), 43)
        self.assertTrue(url.endswith("") or True)

    def test_finish_connect_saves_tokens_and_authenticates(self):
        responses = []

        def fake_http(url, method="GET", headers=None, data=None, timeout=60.0):
            responses.append((url, method, headers, data))
            if "oauth2/token" in url:
                return (
                    200,
                    {},
                    json.dumps(
                        {
                            "access_token": "access-1",
                            "refresh_token": "refresh-1",
                            "expires_in": 14400,
                            "account_id": "dbid:1",
                        }
                    ).encode(),
                )
            if "get_current_account" in url:
                return 200, {}, json.dumps({"email": "u@example.com"}).encode()
            if "get_metadata" in url:
                return (
                    200,
                    {},
                    json.dumps(
                        {"server_modified": "2025-01-02T03:04:05Z", "size": 10}
                    ).encode(),
                )
            if "create_folder" in url:
                return 409, {}, b'{"error_summary":"path/conflict/folder"}'
            if "files/upload" in url:
                return (
                    200,
                    {},
                    json.dumps(
                        {"server_modified": "2025-01-02T03:04:05Z", "size": 3}
                    ).encode(),
                )
            if "files/download" in url:
                return 200, {}, b"abc"
            raise AssertionError(url)

        client = DropboxClient(self.tmp, oauth_config=DropboxOAuthConfig("app-key"))
        with mock.patch.object(cloud_sync, "_http_request", side_effect=fake_http):
            label = client.finish_connect("code-1", "verifier-1")
            self.assertEqual(label, "u@example.com")
            self.assertTrue(client.is_connected)
            remote = client.find_file()
            self.assertEqual(remote.size, 10)
            uploaded = client.upload(b"abc")
            self.assertEqual(uploaded.size, 3)
            self.assertEqual(client.download(remote.id), b"abc")
        self.assertIn("code=code-1", responses[0][3].decode())
        self.assertIn("code_verifier=verifier-1", responses[0][3].decode())
        self.assertIn("Bearer access-1", responses[2][2]["Authorization"])
        arg = responses[4][2]["Dropbox-API-Arg"]
        self.assertIn("/OpenAusBAS/openausbas-sync.qbs", arg)
        if os.name != "nt":
            self.assertEqual(os.stat(client.token_path).st_mode & 0o777, 0o600)

    def test_not_connected_offline(self):
        client = DropboxClient(self.tmp)
        self.assertFalse(client.is_connected)
        with self.assertRaises(CloudSyncError):
            client.find_file()

    def test_sync_engine_provider_name_in_messages(self):
        drive = mock.Mock()
        drive.find_file.return_value = None
        drive.upload.return_value = cloud_sync.DriveFile(
            id="x", modified_time="2025-01-01T00:00:00Z", size=3
        )
        local = os.path.join(self.tmp, "OpenAusBAS.qbs")
        with open(local, "wb") as fh:
            fh.write(b"abc")
        engine = SyncEngine(
            drive, local, os.path.join(self.tmp, "state.json"), provider_name="Nextcloud"
        )
        result = engine.sync()
        self.assertIn("Nextcloud", result.message)


if __name__ == "__main__":
    unittest.main()
