import hashlib
import io
import json
import os
import shutil
import tarfile
import tempfile
import unittest
import urllib.error
import zipfile
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from open_ausbas import updates


def release_json(version, assets=(), notes="Release notes", prerelease=False):
    tag = version if version.startswith("v") else f"v{version}"
    return {
        "tag_name": tag,
        "name": f"OpenAusBAS {version}",
        "body": notes,
        "html_url": f"https://github.com/ThatPikaga/OpenAusBAS/releases/tag/{tag}",
        "prerelease": prerelease,
        "draft": False,
        "assets": list(assets),
    }


def asset(name, url="https://example.test/download", size=0, digest=None):
    data = {"name": name, "browser_download_url": url, "size": size}
    if digest:
        data["digest"] = digest
    return data


class FakeResponse:
    def __init__(self, body=b"", headers=None, fail_after=None):
        self.body = body if isinstance(body, bytes) else body.encode("utf-8")
        self.headers = headers or {}
        self.fail_after = fail_after
        self.pos = 0
        self.calls = 0

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def read(self, size=-1):
        self.calls += 1
        if self.fail_after is not None and self.calls > self.fail_after:
            raise OSError("connection reset")
        if size is None or size < 0:
            chunk = self.body[self.pos:]
            self.pos = len(self.body)
            return chunk
        if self.pos >= len(self.body):
            return b""
        end = min(len(self.body), self.pos + size)
        chunk = self.body[self.pos:end]
        self.pos = end
        return chunk


def make_tar(path, files):
    with tarfile.open(path, "w:gz") as tar:
        for name, content, mode in files:
            data = content.encode("utf-8") if isinstance(content, str) else content
            info = tarfile.TarInfo(name)
            info.size = len(data)
            info.mode = mode
            tar.addfile(info, io.BytesIO(data))


def make_zip(path, files):
    with zipfile.ZipFile(path, "w") as archive:
        for name, content, mode in files:
            info = zipfile.ZipInfo(name)
            info.external_attr = (mode & 0o777) << 16
            data = content.encode("utf-8") if isinstance(content, str) else content
            archive.writestr(info, data)


class TestVersionAndAssetSelection(unittest.TestCase):
    def test_semver_compare(self):
        self.assertEqual(updates.compare_versions("v0.6.0", "0.6.0"), 0)
        self.assertGreater(updates.compare_versions("0.7.0", "0.6.9"), 0)
        self.assertGreater(updates.compare_versions("0.10.0", "0.9.9"), 0)
        self.assertLess(updates.compare_versions("0.6.0", "0.6.1"), 0)
        self.assertLess(updates.compare_versions("0.7.0-rc.1", "0.7.0"), 0)
        self.assertGreater(updates.compare_versions("0.7.0", "0.7.0-rc.1"), 0)
        self.assertLess(updates.compare_versions("0.7.0-beta.2", "0.7.0-beta.10"), 0)
        self.assertTrue(updates.is_newer("v0.7.0", "0.6.0"))
        self.assertFalse(updates.is_newer("0.6.0", "0.6.0"))
        with self.assertRaises(ValueError):
            updates.compare_versions("not-a-version", "0.6.0")

    def test_asset_selection_per_os_and_arch(self):
        assets = [
            asset("OpenAusBAS-Windows-x86_64.exe"),
            asset("OpenAusBAS-Windows-arm64.exe"),
            asset("OpenAusBAS-Linux-x86_64.tar.gz"),
            asset("OpenAusBAS-Linux-arm64.tar.gz"),
            asset("OpenAusBAS-macOS-x86_64.zip"),
            asset("OpenAusBAS-macOS-arm64.zip"),
            asset("OpenAusBAS-macOS-arm64.dmg"),
        ]
        self.assertEqual(
            updates.select_asset(assets, "windows", "AMD64")["name"],
            "OpenAusBAS-Windows-x86_64.exe",
        )
        self.assertEqual(
            updates.select_asset(assets, "win32", "arm64")["name"],
            "OpenAusBAS-Windows-arm64.exe",
        )
        self.assertEqual(
            updates.select_asset(assets, "linux", "x86_64")["name"],
            "OpenAusBAS-Linux-x86_64.tar.gz",
        )
        self.assertEqual(
            updates.select_asset(assets, "darwin", "aarch64")["name"],
            "OpenAusBAS-macOS-arm64.zip",
        )
        self.assertEqual(
            updates.select_asset(assets, "macos", "x86_64")["name"],
            "OpenAusBAS-macOS-x86_64.zip",
        )
        self.assertIsNone(updates.select_asset(assets, "linux", "riscv64"))
        self.assertIsNone(
            updates.select_asset(
                [asset("OpenAusBAS-macOS-arm64.dmg")], "macos", "arm64"))
        self.assertEqual(
            updates.expected_asset_names("macos", "arm64"),
            ["OpenAusBAS-macOS-arm64.zip", "OpenAusBAS-macOS-arm64.dmg"],
        )


class TestCheckForUpdate(unittest.TestCase):
    def test_update_available_with_asset_and_headers(self):
        payload = release_json(
            "0.7.0",
            assets=[
                asset("OpenAusBAS-Linux-x86_64.tar.gz",
                      "https://example.test/OpenAusBAS-Linux-x86_64.tar.gz"),
            ],
            notes="Adds things",
        )
        response = FakeResponse(json.dumps(payload).encode("utf-8"))
        with mock.patch("urllib.request.urlopen", return_value=response) as opened:
            result = updates.check_for_update(
                current_version="0.6.0", os_name="linux", arch="x86_64")
        self.assertTrue(result.available)
        self.assertEqual(result.status, "update_available")
        self.assertEqual(result.latest_version, "0.7.0")
        self.assertEqual(result.asset["name"], "OpenAusBAS-Linux-x86_64.tar.gz")
        self.assertEqual(result.release.notes, "Adds things")
        request = opened.call_args[0][0]
        headers = {k.lower(): v for k, v in request.header_items()}
        self.assertIn("openausbas", headers["user-agent"].lower())
        self.assertEqual(headers["accept"], "application/vnd.github+json")

    def test_up_to_date_skips_update(self):
        payload = release_json("0.6.0", assets=[asset("OpenAusBAS-Linux-x86_64.tar.gz")])
        response = FakeResponse(json.dumps(payload).encode("utf-8"))
        with mock.patch("urllib.request.urlopen", return_value=response):
            result = updates.check_for_update(
                current_version="0.6.0", os_name="linux", arch="x86_64")
        self.assertFalse(result.available)
        self.assertEqual(result.status, "up_to_date")
        self.assertIsNone(result.asset)

    def test_newer_without_matching_asset_offers_release_page(self):
        payload = release_json("0.7.0", assets=[asset("OpenAusBAS-Linux-arm64.tar.gz")])
        response = FakeResponse(json.dumps(payload).encode("utf-8"))
        with mock.patch("urllib.request.urlopen", return_value=response):
            result = updates.check_for_update(
                current_version="0.6.0", os_name="linux", arch="x86_64")
        self.assertTrue(result.available)
        self.assertIsNone(result.asset)
        self.assertIn("releases page", result.message)

    def test_offline_or_timeout_is_handled_gracefully(self):
        with mock.patch(
            "urllib.request.urlopen",
            side_effect=urllib.error.URLError("Name or service not known"),
        ):
            offline = updates.check_for_update(current_version="0.6.0")
        self.assertEqual(offline.status, "error")
        self.assertFalse(offline.available)
        self.assertIn("offline", offline.message.lower())

        with mock.patch("urllib.request.urlopen", side_effect=TimeoutError("timed out")):
            timeout = updates.check_for_update(current_version="0.6.0")
        self.assertEqual(timeout.status, "error")
        self.assertFalse(timeout.available)

    def test_rate_limit_403_and_no_release_404(self):
        error_403 = urllib.error.HTTPError(
            updates.LATEST_RELEASE_URL, 403, "rate limit exceeded", {}, None)
        with mock.patch("urllib.request.urlopen", side_effect=error_403):
            limited = updates.check_for_update(current_version="0.6.0")
        self.assertEqual(limited.status, "error")
        self.assertIn("403", limited.message)
        self.assertIn("rate", limited.message.lower())

        error_404 = urllib.error.HTTPError(
            updates.LATEST_RELEASE_URL, 404, "Not Found", {}, None)
        with mock.patch("urllib.request.urlopen", side_effect=error_404):
            missing = updates.check_for_update(current_version="0.6.0")
        self.assertEqual(missing.status, "no_release")
        self.assertFalse(missing.available)
        self.assertIn("No published", missing.message)

    def test_invalid_json_is_graceful(self):
        response = FakeResponse(b"not json")
        with mock.patch("urllib.request.urlopen", return_value=response):
            result = updates.check_for_update(current_version="0.6.0")
        self.assertEqual(result.status, "error")


class TestDownloadAsset(unittest.TestCase):
    def test_download_progress_and_digest(self):
        body = b"hello openausbas update" * 20
        digest = "sha256:" + hashlib.sha256(body).hexdigest()
        progress = []
        with tempfile.TemporaryDirectory() as tmp:
            dest = os.path.join(tmp, "asset.bin")
            response = FakeResponse(body, headers={"Content-Length": str(len(body))})
            with mock.patch("urllib.request.urlopen", return_value=response):
                result = updates.download_asset(
                    "https://example.test/asset.bin",
                    dest,
                    progress=lambda done, total: progress.append((done, total)),
                    expected_size=len(body),
                    digest=digest,
                    chunk_size=17,
                )
            self.assertEqual(result, dest)
            with open(dest, "rb") as handle:
                self.assertEqual(handle.read(), body)
            self.assertFalse(os.path.exists(dest + ".part"))
            self.assertEqual(progress[-1], (len(body), len(body)))
            self.assertGreater(len(progress), 1)

    def test_download_failure_removes_partial(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = os.path.join(tmp, "asset.bin")
            response = FakeResponse(b"abcdef", fail_after=1)
            with mock.patch("urllib.request.urlopen", return_value=response):
                with self.assertRaises(updates.UpdateError):
                    updates.download_asset(
                        "https://example.test/asset.bin", dest, chunk_size=2)
            self.assertFalse(os.path.exists(dest))
            self.assertFalse(os.path.exists(dest + ".part"))

    def test_size_and_digest_mismatch_raise(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = os.path.join(tmp, "asset.bin")
            response = FakeResponse(
                b"short", headers={"Content-Length": "100"})
            with mock.patch("urllib.request.urlopen", return_value=response):
                with self.assertRaises(updates.UpdateError):
                    updates.download_asset(
                        "https://example.test/asset.bin",
                        dest,
                        expected_size=100,
                    )
            self.assertFalse(os.path.exists(dest))

            response = FakeResponse(b"data")
            with mock.patch("urllib.request.urlopen", return_value=response):
                with self.assertRaises(updates.UpdateError):
                    updates.download_asset(
                        "https://example.test/asset.bin",
                        dest,
                        expected_size=4,
                        digest="sha256:" + "0" * 64,
                    )
            self.assertFalse(os.path.exists(dest))


class TestInstallers(unittest.TestCase):
    def test_linux_install_replaces_files_atomically_and_keeps_user_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            install_dir = os.path.join(tmp, "openausbas")
            os.makedirs(install_dir)
            exe = os.path.join(install_dir, "OpenAusBAS")
            with open(exe, "w", encoding="utf-8") as handle:
                handle.write("old-binary")
            with open(os.path.join(install_dir, "notes.txt"), "w",
                      encoding="utf-8") as handle:
                handle.write("keep me")
            archive = os.path.join(tmp, "OpenAusBAS-Linux-x86_64.tar.gz")
            make_tar(archive, [
                ("OpenAusBAS", "new-binary", 0o755),
                ("OpenAusBAS.png", "png-data", 0o644),
                ("install-desktop.sh", "#!/bin/sh\n", 0o755),
                ("README.txt", "readme", 0o644),
            ])
            result = updates.install_linux(
                archive, executable_path=exe, frozen=True,
                fallback_url="https://example.test/releases")
            self.assertTrue(result.ok, result.message)
            self.assertEqual(result.action, "relaunch")
            self.assertEqual(result.command, [exe])
            with open(exe, encoding="utf-8") as handle:
                self.assertEqual(handle.read(), "new-binary")
            self.assertTrue(os.access(exe, os.X_OK))
            with open(os.path.join(install_dir, "notes.txt"), encoding="utf-8") as handle:
                self.assertEqual(handle.read(), "keep me")
            self.assertFalse(os.path.exists(exe + ".bak"))
            leftovers = [name for name in os.listdir(install_dir) if ".bak-" in name]
            self.assertEqual(leftovers, [])

    def test_linux_install_from_legacy_name_updates_old_launcher_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            install_dir = os.path.join(tmp, "legacy")
            os.makedirs(install_dir)
            old_exe = os.path.join(install_dir, "OpenAusBAS-Desktop")
            with open(old_exe, "w", encoding="utf-8") as handle:
                handle.write("old-binary")
            archive = os.path.join(tmp, "update.tar.gz")
            make_tar(archive, [("OpenAusBAS", "new-binary", 0o755)])
            result = updates.install_linux(
                archive, executable_path=old_exe, frozen=True)
            self.assertTrue(result.ok, result.message)
            self.assertEqual(os.path.join(install_dir, "OpenAusBAS"), result.command[0])
            with open(os.path.join(install_dir, "OpenAusBAS"), encoding="utf-8") as handle:
                self.assertEqual(handle.read(), "new-binary")
            with open(old_exe, encoding="utf-8") as handle:
                self.assertEqual(handle.read(), "new-binary")

    def test_linux_source_build_and_bad_archive_fall_back(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = os.path.join(tmp, "bad.tar.gz")
            with open(archive, "wb") as handle:
                handle.write(b"not a tar")
            result = updates.install_linux(
                archive, executable_path=os.path.join(tmp, "OpenAusBAS"),
                frozen=True, fallback_url="https://example.test/releases")
            self.assertFalse(result.ok)
            self.assertEqual(result.action, "fallback")
            self.assertEqual(result.url, "https://example.test/releases")

            source = updates.install_linux(
                archive, executable_path=os.path.join(tmp, "OpenAusBAS"),
                frozen=False, fallback_url="https://example.test/releases")
            self.assertFalse(source.ok)
            self.assertEqual(source.action, "fallback")

    def test_macos_install_replaces_bundle_and_relaunches(self):
        with tempfile.TemporaryDirectory() as tmp:
            bundle = os.path.join(tmp, "OpenAusBAS.app")
            os.makedirs(os.path.join(bundle, "Contents", "MacOS"))
            old_exe = os.path.join(bundle, "Contents", "MacOS", "OpenAusBAS")
            with open(old_exe, "w", encoding="utf-8") as handle:
                handle.write("old-app")
            plist = os.path.join(bundle, "Contents", "Info.plist")
            with open(plist, "w", encoding="utf-8") as handle:
                handle.write("<plist/>")
            archive = os.path.join(tmp, "OpenAusBAS-macOS-arm64.zip")
            make_zip(archive, [
                ("OpenAusBAS.app/Contents/Info.plist", "<plist/>", 0o644),
                ("OpenAusBAS.app/Contents/MacOS/OpenAusBAS", "new-app", 0o755),
            ])
            result = updates.install_macos(
                archive, executable_path=old_exe, frozen=True,
                fallback_url="https://example.test/releases")
            self.assertTrue(result.ok, result.message)
            self.assertEqual(result.action, "relaunch")
            self.assertEqual(result.command, [old_exe])
            with open(old_exe, encoding="utf-8") as handle:
                self.assertEqual(handle.read(), "new-app")
            backups = [n for n in os.listdir(tmp) if ".old-" in n or ".new-" in n]
            self.assertEqual(backups, [])

            source = updates.install_macos(
                archive, executable_path=old_exe, frozen=False)
            self.assertFalse(source.ok)
            self.assertEqual(source.action, "fallback")

            with mock.patch("os.access", return_value=False):
                readonly = updates.install_macos(
                    archive, executable_path=old_exe, frozen=True,
                    fallback_url="https://example.test/releases")
            self.assertFalse(readonly.ok)
            self.assertEqual(readonly.action, "fallback")

    def test_windows_helper_script_and_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            target_dir = os.path.join(tmp, "Programs")
            os.makedirs(target_dir)
            target = os.path.join(target_dir, "OpenAusBAS.exe")
            with open(target, "wb") as handle:
                handle.write(b"old")
            downloaded = os.path.join(tmp, "OpenAusBAS-Windows-x86_64.exe")
            with open(downloaded, "wb") as handle:
                handle.write(b"new")
            result = updates.install_windows(
                downloaded, target_exe_path=target, pid=4242, frozen=True,
                fallback_url="https://example.test/releases")
            self.assertTrue(result.ok, result.message)
            self.assertEqual(result.action, "helper")
            self.assertEqual(result.command[0], "powershell")
            script_path = result.command[-1]
            try:
                self.assertTrue(os.path.isfile(script_path))
                with open(script_path, encoding="utf-8-sig") as handle:
                    script = handle.read()
                self.assertIn("$waitPid = 4242", script)
                self.assertIn("Move-Item", script)
                self.assertIn("Copy-Item", script)
                self.assertIn("Start-Process", script)
                self.assertIn("OpenAusBAS.exe.old", script)
            finally:
                shutil.rmtree(os.path.dirname(script_path), ignore_errors=True)

            source = updates.install_windows(
                downloaded, target_exe_path=target, pid=1, frozen=False)
            self.assertFalse(source.ok)
            self.assertEqual(source.action, "fallback")

    def test_download_and_install_failure_keeps_app_usable(self):
        asset_data = asset("OpenAusBAS-Linux-x86_64.tar.gz",
                           "https://example.test/OpenAusBAS-Linux-x86_64.tar.gz")
        with mock.patch(
            "open_ausbas.updates.download_asset",
            side_effect=updates.UpdateError("network went away"),
        ):
            result = updates.download_and_install(
                asset_data, fallback_url="https://example.test/releases",
                platform_name="linux", frozen=True)
        self.assertFalse(result.ok)
        self.assertEqual(result.action, "fallback")
        self.assertEqual(result.url, "https://example.test/releases")
        self.assertIn("network went away", result.message)

    def test_download_and_install_dispatch_linux(self):
        with tempfile.TemporaryDirectory() as tmp:
            install_dir = os.path.join(tmp, "openausbas")
            os.makedirs(install_dir)
            exe = os.path.join(install_dir, "OpenAusBAS")
            with open(exe, "w", encoding="utf-8") as handle:
                handle.write("old")
            archive = os.path.join(tmp, "OpenAusBAS-Linux-x86_64.tar.gz")
            make_tar(archive, [("OpenAusBAS", "new", 0o755)])

            def fake_download(url, dest, **kwargs):
                shutil.copy2(archive, dest)
                return dest

            with mock.patch("open_ausbas.updates.download_asset",
                            side_effect=fake_download):
                result = updates.download_and_install(
                    asset("OpenAusBAS-Linux-x86_64.tar.gz",
                          "https://example.test/OpenAusBAS-Linux-x86_64.tar.gz"),
                    platform_name="linux",
                    frozen=True,
                    executable_path=exe,
                    fallback_url="https://example.test/releases",
                )
            self.assertTrue(result.ok, result.message)
            self.assertEqual(result.action, "relaunch")
            with open(exe, encoding="utf-8") as handle:
                self.assertEqual(handle.read(), "new")


class TestUpdateDialogOffscreen(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def make_check(self, with_asset=True):
        release = updates.Release.from_api(release_json(
            "0.7.0",
            assets=[asset("OpenAusBAS-Linux-x86_64.tar.gz")],
            notes="Fixes a crash and improves imports.",
        ))
        chosen = release.assets[0] if with_asset else None
        return updates.UpdateCheck(
            "update_available",
            "0.6.0",
            latest_version="0.7.0",
            release=release,
            asset=chosen,
            message="OpenAusBAS 0.7.0 is available.",
        )

    def test_dialog_shows_version_notes_and_buttons(self):
        from open_ausbas.ui_update import UpdateDialog
        dialog = UpdateDialog(self.make_check())
        try:
            dialog.show()
            self.app.processEvents()
            self.assertIn("0.7.0", dialog.heading.text())
            self.assertIn("0.6.0", dialog.heading.text())
            self.assertIn("Fixes a crash", dialog.notes.toPlainText())
            self.assertEqual(dialog.update_btn.text(), "Update now")
            self.assertEqual(dialog.later_btn.text(), "Later")
            self.assertTrue(dialog.progress.isHidden())
        finally:
            dialog.close()

    def test_failure_shows_status_and_release_page_button(self):
        from open_ausbas.ui_update import UpdateDialog
        dialog = UpdateDialog(self.make_check())
        try:
            dialog.show()
            self.app.processEvents()
            dialog._on_install_done(updates.InstallResult(
                False,
                "Download failed: offline",
                action="fallback",
                url="https://example.test/releases",
            ))
            self.app.processEvents()
            self.assertIn("Download failed", dialog.status.text())
            self.assertEqual(dialog.update_btn.text(), "Try again")
            self.assertTrue(dialog.update_btn.isEnabled())
            self.assertFalse(dialog.open_btn.isHidden())
            self.assertTrue(dialog.later_btn.isEnabled())
        finally:
            dialog.close()

    def test_missing_asset_update_now_opens_release_page(self):
        from open_ausbas.ui_update import UpdateDialog
        dialog = UpdateDialog(self.make_check(with_asset=False))
        try:
            dialog.show()
            self.app.processEvents()
            with mock.patch(
                "open_ausbas.ui_update.QDesktopServices.openUrl"
            ) as open_url:
                dialog.update_btn.click()
                self.app.processEvents()
            self.assertTrue(open_url.called)
            self.assertTrue(dialog.isVisible())
        finally:
            dialog.close()


if __name__ == "__main__":
    unittest.main()
