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

    def test_newer_without_matching_asset_uses_installer_script(self):
        payload = release_json("0.7.0", assets=[asset("OpenAusBAS-Linux-arm64.tar.gz")])
        response = FakeResponse(json.dumps(payload).encode("utf-8"))
        with mock.patch("urllib.request.urlopen", return_value=response):
            result = updates.check_for_update(
                current_version="0.6.0", os_name="linux", arch="x86_64")
        self.assertTrue(result.available)
        self.assertIsNone(result.asset)
        self.assertIn("installer script", result.message)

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


class TestDeviceOsAndInstallerScripts(unittest.TestCase):
    def test_detect_os_and_unknown_platforms(self):
        self.assertEqual(updates.detect_os(platform_name="darwin", system=""), "macos")
        self.assertEqual(updates.detect_os(platform_name="win32", system=""), "windows")
        self.assertEqual(updates.detect_os(platform_name="cygwin", system=""), "windows")
        self.assertEqual(updates.detect_os(platform_name="linux", system=""), "linux")
        self.assertEqual(updates.detect_os(platform_name="freebsd14", system=""), "freebsd")
        self.assertEqual(updates.detect_os(platform_name="freebsd14", system="FreeBSD"), "freebsd")
        self.assertEqual(updates.detect_os(platform_name="sunos5", system="SunOS"), None)
        # sys.platform unrecognised but platform.system() known
        self.assertEqual(updates.detect_os(platform_name="unknown", system="Darwin"), "macos")

    def test_save_and_load_user_device_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "user-device.json")
            self.assertIsNone(updates.load_saved_os(path))
            saved = updates.save_device_os("macos", path=path, arch="x86_64")
            self.assertEqual(saved, path)
            with open(path, encoding="utf-8") as handle:
                data = json.load(handle)
            self.assertEqual(data["os"], "macos")
            self.assertEqual(data["os_label"], "macOS")
            self.assertEqual(data["arch"], "x86_64")
            self.assertEqual(data["source"], "user")
            self.assertEqual(updates.load_saved_os(path), "macos")
            self.assertEqual(updates.device_file(path), path)

    def test_invalid_device_json_and_selection(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "user-device.json")
            with self.assertRaises(updates.UpdateError):
                updates.save_device_os("beos", path=path)
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("not json")
            self.assertIsNone(updates.load_saved_os(path))
            with open(path, "w", encoding="utf-8") as handle:
                json.dump({"os": "plan9"}, handle)
            self.assertIsNone(updates.load_saved_os(path))

    def test_resolve_os_detects_then_uses_saved_choice(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "user-device.json")
            # Detection wins when it works.
            self.assertEqual(
                updates.resolve_os(platform_name="darwin", system="", path=path),
                "macos")
            # Unknown system without a saved choice.
            self.assertIsNone(
                updates.resolve_os(platform_name="sunos5", system="SunOS", path=path))
            # FreeBSD is detected now.
            self.assertEqual(
                updates.resolve_os(platform_name="freebsd14", system="FreeBSD", path=path),
                "freebsd")
            # Unknown system with a saved choice from an earlier popup.
            updates.save_device_os("windows", path=path)
            self.assertEqual(
                updates.resolve_os(platform_name="sunos5", system="SunOS", path=path),
                "windows")

    def test_installer_script_url_and_command(self):
        payload = release_json("0.10.0", assets=[
            asset("install-linux.sh", "https://example.test/install-linux.sh"),
            asset("install-macos.sh", "https://example.test/install-macos.sh"),
            asset("install-windows.ps1", "https://example.test/install-windows.ps1"),
            asset("OpenAusBAS-demo.qbs"),
        ])
        release = updates.Release.from_api(payload)
        self.assertEqual(
            updates.select_installer_asset(release, "macos")["name"],
            "install-macos.sh")
        # master first (installer fixes), the release asset as fallback
        self.assertEqual(
            updates.installer_downloads("windows", release),
            [(updates.INSTALL_SCRIPT_URLS["windows"], "install-windows.ps1"),
             ("https://example.test/install-windows.ps1", "install-windows.ps1")])
        self.assertEqual(
            updates.installer_download("windows", release),
            (updates.INSTALL_SCRIPT_URLS["windows"], "install-windows.ps1"))
        bare = updates.Release.from_api(release_json("0.10.0", assets=[]))
        self.assertIsNone(updates.select_installer_asset(bare, "macos"))
        self.assertEqual(
            updates.installer_download("linux", bare),
            (updates.INSTALL_SCRIPT_URLS["linux"], "install-linux.sh"))
        self.assertIsNone(updates.installer_download("beos", bare))
        self.assertEqual(
            updates.installer_command("macos", "/tmp/install-macos.sh"),
            ["/bin/sh", "/tmp/install-macos.sh"])
        ps = updates.installer_command("windows", "C:/tmp/install-windows.ps1")
        self.assertEqual(ps[0], "powershell")
        self.assertIn("-ExecutionPolicy", ps)
        self.assertEqual(ps[-1], "C:/tmp/install-windows.ps1")
        env = updates.installer_env(
            "macos", release=release, base_env={"PATH": "/usr/bin"})
        self.assertEqual(env["OPENBAS_VERSION"], "v0.10.0")
        self.assertNotIn("OPENBAS_VERSION", updates.installer_env("macos", base_env={}))

    def test_run_installer_runs_script_and_relaunches(self):
        release = updates.Release.from_api(release_json("0.10.0", assets=[
            asset("install-macos.sh", "https://example.test/install-macos.sh"),
        ]))

        def fake_download(url, dest, **kwargs):
            with open(dest, "w", encoding="utf-8") as handle:
                handle.write("#!/bin/sh\necho installing\n")
            return dest

        calls = {}

        def fake_run(command, **kwargs):
            calls["command"] = command
            calls["env"] = kwargs.get("env") or {}
            return mock.Mock(returncode=0, stdout="OpenAusBAS 0.10.0 installed from source.\n")

        with mock.patch("open_ausbas.updates.download_asset", side_effect=fake_download), \
             mock.patch("open_ausbas.updates.relaunch_command", return_value=["/home/u/.local/bin/OpenAusBAS"]):
            result = updates.run_installer("macos", release=release, run=fake_run)
        self.assertTrue(result.ok, result.message)
        self.assertEqual(result.action, "relaunch")
        self.assertEqual(result.command, ["/home/u/.local/bin/OpenAusBAS"])
        self.assertEqual(calls["command"][0], "/bin/sh")
        self.assertTrue(calls["command"][1].endswith("install-macos.sh"))
        self.assertEqual(calls["env"]["OPENBAS_VERSION"], "v0.10.0")

    def test_run_installer_failure_returns_output_and_fallback(self):
        release = updates.Release.from_api(release_json("0.10.0", assets=[
            asset("install-macos.sh", "https://example.test/install-macos.sh"),
        ]))

        def fake_download(url, dest, **kwargs):
            with open(dest, "w", encoding="utf-8") as handle:
                handle.write("#!/bin/sh\n")
            return dest

        def failing_run(command, **kwargs):
            return mock.Mock(
                returncode=1,
                stdout="Installing dependencies ...\n"
                       "OpenAusBAS installer: Installing the dependencies failed.\n",
            )

        with mock.patch("open_ausbas.updates.download_asset", side_effect=fake_download):
            result = updates.run_installer("macos", release=release, run=failing_run)
        self.assertFalse(result.ok)
        self.assertEqual(result.action, "fallback")
        self.assertEqual(result.url, release.html_url)
        self.assertIn("Installing the dependencies failed", result.message)
        self.assertIn(release.html_url, result.message)

    def test_run_installer_falls_back_to_release_script_asset(self):
        release = updates.Release.from_api(release_json("0.10.0", assets=[
            asset("install-macos.sh", "https://example.test/install-macos.sh"),
        ]))
        seen = []

        def fake_download(url, dest, **kwargs):
            seen.append(url)
            if url == updates.INSTALL_SCRIPT_URLS["macos"]:
                raise updates.UpdateError("raw branch unreachable")
            with open(dest, "w", encoding="utf-8") as handle:
                handle.write("#!/bin/sh\n")
            return dest

        def ok_run(command, **kwargs):
            return mock.Mock(returncode=0, stdout="installed\n")

        with mock.patch("open_ausbas.updates.download_asset", side_effect=fake_download), \
             mock.patch("open_ausbas.updates.relaunch_command", return_value=None):
            result = updates.run_installer("macos", release=release, run=ok_run)
        self.assertTrue(result.ok, result.message)
        self.assertEqual(result.action, "none")
        self.assertEqual(seen, [updates.INSTALL_SCRIPT_URLS["macos"],
                                "https://example.test/install-macos.sh"])

    def test_run_installer_download_error_and_unknown_os(self):
        with mock.patch(
            "open_ausbas.updates.download_asset",
            side_effect=updates.UpdateError("offline"),
        ):
            result = updates.run_installer("linux")
        self.assertFalse(result.ok)
        self.assertEqual(result.action, "fallback")
        self.assertIn("offline", result.message)
        bad = updates.run_installer("beos")
        self.assertFalse(bad.ok)
        self.assertEqual(bad.action, "fallback")

    def test_relaunch_command_finds_launcher(self):
        with tempfile.TemporaryDirectory() as tmp:
            bin_dir = os.path.join(tmp, ".local", "bin")
            os.makedirs(bin_dir)
            launcher = os.path.join(bin_dir, "OpenAusBAS")
            with open(launcher, "w", encoding="utf-8") as handle:
                handle.write("#!/bin/sh\n")
            os.chmod(launcher, 0o755)
            self.assertEqual(updates.relaunch_command("linux", home=tmp), [launcher])
            self.assertEqual(updates.relaunch_command("macos", home=tmp), [launcher])
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIsNone(updates.relaunch_command("linux", home=tmp))
            bundle = os.path.join(tmp, "Applications", "OpenAusBAS.app")
            os.makedirs(bundle)
            self.assertEqual(
                updates.relaunch_command("macos", home=tmp), ["open", bundle])

    def test_install_release_prefers_packaged_asset_then_script(self):
        payload = release_json("0.10.0", assets=[
            asset("OpenAusBAS-Linux-x86_64.tar.gz", "https://example.test/linux.tgz"),
            asset("install-linux.sh", "https://example.test/install-linux.sh"),
        ])
        release = updates.Release.from_api(payload)
        with mock.patch("open_ausbas.updates.download_and_install") as d_and_i:
            d_and_i.return_value = updates.InstallResult(True, "ok", action="relaunch")
            result = updates.install_release(release=release, os_name="linux", arch="x86_64")
        self.assertTrue(result.ok)
        self.assertEqual(d_and_i.call_args[0][0]["name"], "OpenAusBAS-Linux-x86_64.tar.gz")
        script_only = updates.Release.from_api(release_json("0.10.0", assets=[
            asset("install-macos.sh", "https://example.test/install-macos.sh"),
        ]))
        with mock.patch("open_ausbas.updates.run_installer") as run_installer:
            run_installer.return_value = updates.InstallResult(True, "ok", action="relaunch")
            result = updates.install_release(release=script_only, os_name="macos")
        self.assertTrue(result.ok)
        self.assertEqual(run_installer.call_args[0][0], "macos")
        self.assertIs(run_installer.call_args[1]["release"], script_only)
        with mock.patch.object(updates, "resolve_os", return_value=None):
            unknown = updates.install_release(release=script_only, os_name="")
        self.assertFalse(unknown.ok)
        self.assertEqual(unknown.action, "fallback")
        self.assertIn("operating system", unknown.message)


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

    class FakeInstallThread:
        started = []

        def __init__(self, check, os_name=None, parent=None):
            self.os_name = os_name
            self.progress = mock.Mock()
            self.done = mock.Mock()
            TestUpdateDialogOffscreen.FakeInstallThread.started.append(os_name)

        def start(self):
            pass

        def wait(self, *args):
            return True

        def deleteLater(self):
            pass

    def test_missing_asset_update_now_runs_installer_script(self):
        from open_ausbas import ui_update
        from open_ausbas.ui_update import UpdateDialog
        TestUpdateDialogOffscreen.FakeInstallThread.started = []
        dialog = UpdateDialog(self.make_check(with_asset=False))
        try:
            dialog.show()
            self.app.processEvents()
            with mock.patch.object(updates, "resolve_os", return_value="macos"), \
                 mock.patch.object(ui_update, "UpdateInstallThread",
                                   TestUpdateDialogOffscreen.FakeInstallThread):
                dialog.update_btn.click()
                self.app.processEvents()
            self.assertEqual(TestUpdateDialogOffscreen.FakeInstallThread.started,
                             ["macos"])
            self.assertIn("macOS", dialog.status.text())
            self.assertFalse(dialog.update_btn.isEnabled())
            self.assertFalse(dialog.progress.isHidden())
        finally:
            dialog.close()

    def test_unknown_os_prompts_and_uses_choice(self):
        from open_ausbas import ui_update
        from open_ausbas.ui_update import UpdateDialog
        TestUpdateDialogOffscreen.FakeInstallThread.started = []
        dialog = UpdateDialog(self.make_check(with_asset=False))
        try:
            dialog.show()
            self.app.processEvents()
            with mock.patch.object(updates, "resolve_os", return_value=None), \
                 mock.patch.object(ui_update, "ask_platform", return_value="windows") as ask, \
                 mock.patch.object(ui_update, "UpdateInstallThread",
                                   TestUpdateDialogOffscreen.FakeInstallThread):
                dialog.update_btn.click()
                self.app.processEvents()
            ask.assert_called_once()
            self.assertEqual(TestUpdateDialogOffscreen.FakeInstallThread.started,
                             ["windows"])
            self.assertIn("Windows", dialog.status.text())
        finally:
            dialog.close()

    def test_unknown_os_cancelled_prompt_changes_nothing(self):
        from open_ausbas import ui_update
        from open_ausbas.ui_update import UpdateDialog
        TestUpdateDialogOffscreen.FakeInstallThread.started = []
        dialog = UpdateDialog(self.make_check(with_asset=False))
        try:
            dialog.show()
            self.app.processEvents()
            with mock.patch.object(updates, "resolve_os", return_value=None), \
                 mock.patch.object(ui_update, "ask_platform", return_value=None), \
                 mock.patch.object(ui_update, "UpdateInstallThread",
                                   TestUpdateDialogOffscreen.FakeInstallThread):
                dialog.update_btn.click()
                self.app.processEvents()
            self.assertEqual(TestUpdateDialogOffscreen.FakeInstallThread.started, [])
            self.assertTrue(dialog.update_btn.isEnabled())
        finally:
            dialog.close()

    def test_platform_picker_and_user_device_json(self):
        from open_ausbas import ui_update
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(updates.paths, "config_dir", return_value=tmp):
                dialog = ui_update.PlatformPickerDialog()
                self.assertEqual(dialog.windowTitle(), "Choose your system")
                labels = [b.text() for b in dialog.findChildren(
                    ui_update.QPushButton)]
                self.assertIn("macOS", labels)
                self.assertIn("Windows", labels)
                self.assertIn("Linux", labels)
                self.assertIn("FreeBSD", labels)
                dialog._choose("macos")
                self.assertEqual(dialog.chosen, "macos")
                picker = mock.Mock()
                picker.exec.return_value = ui_update.QDialog.DialogCode.Accepted
                picker.chosen = "linux"
                with mock.patch.object(ui_update, "PlatformPickerDialog",
                                       return_value=picker):
                    chosen = ui_update.ask_platform()
                self.assertEqual(chosen, "linux")
                self.assertEqual(
                    updates.load_saved_os(os.path.join(tmp, "user-device.json")),
                    "linux")
                picker.exec.return_value = ui_update.QDialog.DialogCode.Rejected
                picker.chosen = None
                with mock.patch.object(ui_update, "PlatformPickerDialog",
                                       return_value=picker):
                    self.assertIsNone(ui_update.ask_platform())

    def test_install_thread_uses_install_release(self):
        from open_ausbas import ui_update
        check = self.make_check(with_asset=False)
        thread = ui_update.UpdateInstallThread(check, os_name="macos")
        results = []
        thread.done.connect(results.append)
        expected = updates.InstallResult(True, "done", action="relaunch",
                                         command=["/tmp/OpenAusBAS"])
        with mock.patch.object(updates, "install_release", return_value=expected) as ir:
            thread.run()
        self.assertEqual(results, [expected])
        self.assertEqual(ir.call_args[1]["os_name"], "macos")
        self.assertIs(ir.call_args[1]["release"], check.release)



class TestChecksums(unittest.TestCase):
    def test_normalize_and_parse_sha256sums(self):
        good = "a" * 64
        good2 = "b" * 64
        good3 = "c" * 64
        text = (
            "# generated by CI\n"
            "\n"
            f"{good}  OpenAusBAS-0.11.0-linux-x86_64.deb\n"
            f"{good2} *OpenAusBAS-0.11.0-linux-x86_64.AppImage\n"
            f"{good3}  ./OpenAusBAS-0.11.0-windows-x64.msi\n"
            "not-a-hash  file.zip\n"
            f"{'d' * 64}  ../escape.zip\n"
            f"{'e' * 64}  too/many/parts.zip\n"
            f"{'f' * 63}  short.zip\n"
        )
        parsed = updates.parse_sha256sums(text)
        self.assertEqual(parsed["OpenAusBAS-0.11.0-linux-x86_64.deb"], good)
        self.assertEqual(parsed["OpenAusBAS-0.11.0-linux-x86_64.AppImage"], good2)
        self.assertEqual(parsed["OpenAusBAS-0.11.0-windows-x64.msi"], good3)
        self.assertEqual(len(parsed), 3)
        self.assertEqual(updates.normalize_sha256("sha256:" + good.upper()), good)
        self.assertEqual(updates.normalize_sha256(good), good)
        self.assertIsNone(updates.normalize_sha256("sha512:" + good))
        self.assertIsNone(updates.normalize_sha256("nope"))

    def test_fetch_release_checksums_parses_file_and_digest_fallback(self):
        deb_digest = "1" * 64
        rpm_digest = "2" * 64
        sums_text = f"{deb_digest}  OpenAusBAS-0.11.0-linux-x86_64.deb\n"
        release = updates.Release.from_api(release_json("0.11.0", assets=[
            asset("SHA256SUMS.txt", "https://example.test/SHA256SUMS.txt"),
            asset("OpenAusBAS-0.11.0-linux-x86_64.deb",
                  "https://example.test/app.deb"),
            asset("OpenAusBAS-0.11.0-linux-x86_64.rpm",
                  "https://example.test/app.rpm",
                  digest="sha256:" + rpm_digest),
        ]))
        response = FakeResponse(sums_text.encode("utf-8"))
        with mock.patch("urllib.request.urlopen", return_value=response):
            checksums = updates.fetch_release_checksums(release)
        self.assertEqual(checksums["OpenAusBAS-0.11.0-linux-x86_64.deb"], deb_digest)
        self.assertEqual(checksums["OpenAusBAS-0.11.0-linux-x86_64.rpm"], rpm_digest)

        digest_only = updates.Release.from_api(release_json("0.11.0", assets=[
            asset("OpenAusBAS-0.11.0-windows-x64.msi",
                  "https://example.test/app.msi",
                  digest="sha256:" + ("3" * 64)),
        ]))
        with mock.patch("urllib.request.urlopen",
                        side_effect=AssertionError("must not fetch sums")):
            checksums = updates.fetch_release_checksums(digest_only)
        self.assertEqual(checksums["OpenAusBAS-0.11.0-windows-x64.msi"], "3" * 64)

    def test_fetch_release_checksums_download_error_raises(self):
        release = updates.Release.from_api(release_json("0.11.0", assets=[
            asset("SHA256SUMS.txt", "https://example.test/SHA256SUMS.txt"),
        ]))
        with mock.patch(
            "open_ausbas.updates.download_asset",
            side_effect=updates.UpdateError("offline"),
        ):
            with self.assertRaises(updates.UpdateError):
                updates.fetch_release_checksums(release)

    def test_download_and_install_refuses_missing_manifest_for_new_package(self):
        release = updates.Release.from_api(release_json("0.11.0", assets=[
            asset("OpenAusBAS-0.11.0-linux-x86_64.deb",
                  "https://example.test/app.deb"),
        ]))
        chosen = release.assets[0]
        with mock.patch("open_ausbas.updates.download_asset") as download, \
             mock.patch("open_ausbas.updates.install_linux_package") as install:
            result = updates.download_and_install(
                chosen,
                platform_name="linux",
                frozen=True,
                release=release,
                fallback_url="https://example.test/releases",
            )
        self.assertFalse(result.ok)
        self.assertEqual(result.action, "fallback")
        self.assertEqual(result.url, "https://example.test/releases")
        self.assertIn("Could not verify", result.message)
        self.assertIn("Refusing", result.message)
        self.assertIn("https://example.test/releases", result.message)
        download.assert_not_called()
        install.assert_not_called()

        with mock.patch("open_ausbas.updates.download_asset") as download:
            direct = updates.download_and_install(
                chosen,
                platform_name="linux",
                frozen=True,
                fallback_url="https://example.test/releases",
            )
        self.assertFalse(direct.ok)
        self.assertIn("Refusing", direct.message)
        download.assert_not_called()

    def test_download_and_install_checksum_mismatch_refuses_to_install(self):
        chosen = asset(
            "OpenAusBAS-0.11.0-linux-x86_64.deb",
            "https://example.test/app.deb",
        )
        release = updates.Release.from_api(release_json("0.11.0", assets=[
            chosen,
            asset("SHA256SUMS.txt", "https://example.test/SHA256SUMS.txt"),
        ]))
        checksums = {
            "OpenAusBAS-0.11.0-linux-x86_64.deb": "0" * 64,
        }

        def fake_download(url, dest, **kwargs):
            with open(dest, "wb") as handle:
                handle.write(b"wrong bytes")
            return dest

        with mock.patch("open_ausbas.updates.fetch_release_checksums",
                        return_value=checksums), \
             mock.patch("open_ausbas.updates.download_asset",
                        side_effect=fake_download), \
             mock.patch("open_ausbas.updates.install_linux_package") as install:
            result = updates.download_and_install(
                chosen,
                platform_name="linux",
                frozen=True,
                release=release,
                fallback_url="https://example.test/releases",
            )
        self.assertFalse(result.ok)
        self.assertEqual(result.action, "fallback")
        self.assertEqual(result.url, "https://example.test/releases")
        self.assertIn("SHA-256 verification", result.message)
        self.assertIn("checksum mismatch", result.message)
        self.assertIn("https://example.test/releases", result.message)
        install.assert_not_called()

    def test_download_and_install_verifies_then_installs_with_status(self):
        body = b"verified deb bytes"
        digest = hashlib.sha256(body).hexdigest()
        chosen = asset(
            "OpenAusBAS-0.11.0-linux-x86_64.deb",
            "https://example.test/app.deb",
        )
        release = updates.Release.from_api(release_json("0.11.0", assets=[
            chosen,
            asset("SHA256SUMS.txt", "https://example.test/SHA256SUMS.txt"),
        ]))
        statuses = []

        def fake_download(url, dest, **kwargs):
            with open(dest, "wb") as handle:
                handle.write(body)
            return dest

        expected = updates.InstallResult(
            True, "installed", action="relaunch", command=["OpenAusBAS"]
        )
        with mock.patch("open_ausbas.updates.fetch_release_checksums",
                        return_value={chosen["name"]: digest}), \
             mock.patch("open_ausbas.updates.download_asset",
                        side_effect=fake_download), \
             mock.patch("open_ausbas.updates.install_linux_package",
                        return_value=expected) as install:
            result = updates.download_and_install(
                chosen,
                platform_name="linux",
                frozen=True,
                release=release,
                fallback_url="https://example.test/releases",
                on_status=statuses.append,
            )
        self.assertTrue(result.ok)
        install.assert_called_once()
        kwargs = install.call_args[1]
        self.assertEqual(kwargs["kind"], "deb")
        self.assertTrue(kwargs["frozen"])
        self.assertTrue(any("Verifying" in text for text in statuses))
        self.assertTrue(any("Installing" in text for text in statuses))

    def test_download_and_install_refuses_missing_sum_entry(self):
        chosen = asset(
            "OpenAusBAS-0.11.0-linux-x86_64.deb",
            "https://example.test/app.deb",
        )
        release = updates.Release.from_api(release_json("0.11.0", assets=[
            chosen,
            asset("SHA256SUMS.txt", "https://example.test/SHA256SUMS.txt"),
        ]))
        with mock.patch("open_ausbas.updates.fetch_release_checksums",
                        return_value={"other.deb": "1" * 64}), \
             mock.patch("open_ausbas.updates.download_asset") as download:
            result = updates.download_and_install(
                chosen, platform_name="linux", frozen=True, release=release,
                fallback_url="https://example.test/releases")
        self.assertFalse(result.ok)
        self.assertIn("no matching entry", result.message)
        download.assert_not_called()


class TestModernAssetSelection(unittest.TestCase):
    VERSION = "0.11.0"

    def build_assets(self):
        names = [
            "OpenAusBAS-0.11.0-windows-x64.msi",
            "OpenAusBAS-0.11.0-windows-arm64.msi",
            "OpenAusBAS-0.11.0-windows-x64-portable.zip",
            "OpenAusBAS-0.11.0-windows-arm64-portable.zip",
            "OpenAusBAS-0.11.0-macos-aarch64.dmg",
            "OpenAusBAS-0.11.0-macos-x86_64.dmg",
            "OpenAusBAS-0.11.0-linux-x86_64.AppImage",
            "OpenAusBAS-0.11.0-linux-x86_64.deb",
            "OpenAusBAS-0.11.0-linux-x86_64.rpm",
            "OpenAusBAS-0.11.0-linux-x86_64.flatpak",
            "OpenAusBAS-0.11.0-linux-x86_64.tar.gz",
            "OpenAusBAS-0.11.0-linux-aarch64.AppImage",
            "OpenAusBAS-0.11.0-linux-aarch64.deb",
            "OpenAusBAS-0.11.0-linux-aarch64.rpm",
            "OpenAusBAS-0.11.0-linux-aarch64.flatpak",
            "OpenAusBAS-0.11.0-linux-aarch64.tar.gz",
            "OpenAusBAS-0.11.0-freebsd-x86_64.pkg",
            "OpenAusBAS-0.11.0-freebsd-x86_64.tar.gz",
            "OpenAusBAS-0.11.0-freebsd-aarch64.pkg",
            "OpenAusBAS-0.11.0-freebsd-aarch64.tar.gz",
            "SHA256SUMS.txt",
        ]
        return [asset(name, f"https://example.test/{name}") for name in names]

    def test_build_asset_names_match_matrix(self):
        self.assertEqual(
            updates.build_asset_name("v0.11.0", "windows", "x86_64", "msi"),
            "OpenAusBAS-0.11.0-windows-x64.msi")
        self.assertEqual(
            updates.build_asset_name("0.11.0", "windows", "arm64", "portable-zip"),
            "OpenAusBAS-0.11.0-windows-arm64-portable.zip")
        self.assertEqual(
            updates.build_asset_name("0.11.0", "macos", "arm64", "dmg"),
            "OpenAusBAS-0.11.0-macos-aarch64.dmg")
        self.assertEqual(
            updates.build_asset_name("0.11.0", "linux", "x86_64", "AppImage"),
            "OpenAusBAS-0.11.0-linux-x86_64.AppImage")
        self.assertEqual(
            updates.build_asset_name("0.11.0", "linux", "arm64", "deb"),
            "OpenAusBAS-0.11.0-linux-aarch64.deb")
        self.assertEqual(
            updates.build_asset_name("0.11.0", "freebsd", "arm64", "pkg"),
            "OpenAusBAS-0.11.0-freebsd-aarch64.pkg")

    def test_selects_by_os_arch_and_install_kind(self):
        assets = self.build_assets()
        release = updates.Release.from_api(release_json("0.11.0", assets=assets))
        def pick(os_name, arch, kind=None):
            return updates.select_asset(
                release, os_name, arch, install_kind=kind)["name"]

        self.assertEqual(pick("windows", "x86_64"),
                         "OpenAusBAS-0.11.0-windows-x64.msi")
        self.assertEqual(pick("windows", "AMD64", "portable-zip"),
                         "OpenAusBAS-0.11.0-windows-x64-portable.zip")
        self.assertEqual(pick("windows", "arm64"),
                         "OpenAusBAS-0.11.0-windows-arm64.msi")
        self.assertEqual(pick("macos", "arm64"),
                         "OpenAusBAS-0.11.0-macos-aarch64.dmg")
        self.assertEqual(pick("darwin", "x86_64", "dmg"),
                         "OpenAusBAS-0.11.0-macos-x86_64.dmg")
        self.assertEqual(pick("linux", "x86_64"),
                         "OpenAusBAS-0.11.0-linux-x86_64.AppImage")
        self.assertEqual(pick("linux", "x86_64", "appimage"),
                         "OpenAusBAS-0.11.0-linux-x86_64.AppImage")
        self.assertEqual(pick("linux", "x86_64", "deb"),
                         "OpenAusBAS-0.11.0-linux-x86_64.deb")
        self.assertEqual(pick("linux", "x86_64", "rpm"),
                         "OpenAusBAS-0.11.0-linux-x86_64.rpm")
        self.assertEqual(pick("linux", "x86_64", "flatpak"),
                         "OpenAusBAS-0.11.0-linux-x86_64.flatpak")
        self.assertEqual(pick("linux", "x86_64", "tar.gz"),
                         "OpenAusBAS-0.11.0-linux-x86_64.tar.gz")
        self.assertEqual(pick("linux", "aarch64", "deb"),
                         "OpenAusBAS-0.11.0-linux-aarch64.deb")
        self.assertEqual(pick("freebsd", "x86_64"),
                         "OpenAusBAS-0.11.0-freebsd-x86_64.pkg")
        self.assertEqual(pick("freebsd", "arm64", "tar.gz"),
                         "OpenAusBAS-0.11.0-freebsd-aarch64.tar.gz")
        self.assertIsNone(updates.select_asset(release, "linux", "riscv64"))

    def test_legacy_fallback_still_works_and_modern_mismatch_does_not(self):
        legacy = [
            asset("OpenAusBAS-Windows-x86_64.exe"),
            asset("OpenAusBAS-macOS-arm64.zip"),
            asset("OpenAusBAS-Linux-x86_64.tar.gz"),
        ]
        self.assertEqual(
            updates.select_asset(legacy, "windows", "x86_64")["name"],
            "OpenAusBAS-Windows-x86_64.exe")
        self.assertEqual(
            updates.select_asset(legacy, "macos", "arm64")["name"],
            "OpenAusBAS-macOS-arm64.zip")
        # Detected installed kind (deb) still falls back to the old tarball.
        self.assertEqual(
            updates.select_asset(legacy, "linux", "x86_64", install_kind="deb")["name"],
            "OpenAusBAS-Linux-x86_64.tar.gz")
        modern_only_msi = [
            asset("OpenAusBAS-0.11.0-windows-x64.msi"),
            asset("install-windows.ps1"),
        ]
        self.assertIsNone(updates.select_asset(
            modern_only_msi, "windows", "x86_64", install_kind="portable-zip",
            version="0.11.0"))
        self.assertIsNone(updates.select_asset(
            [asset("OpenAusBAS-0.11.0-linux-x86_64.deb")],
            "linux", "x86_64", install_kind="rpm", version="0.11.0"))


class TestInstallKindDetection(unittest.TestCase):
    def test_linux_detection_flatpak_appimage_and_distro(self):
        self.assertEqual(
            updates.detect_install_kind(
                "linux", environ={"FLATPAK_ID": "org.openausbas.OpenAusBAS"}),
            "flatpak")
        self.assertEqual(
            updates.detect_install_kind(
                "linux", environ={}, flatpak_sandbox=True),
            "flatpak")
        self.assertEqual(
            updates.detect_install_kind(
                "linux",
                executable_path="/usr/bin/OpenAusBAS",
                environ={"APPIMAGE": "/home/u/Apps/OpenAusBAS.AppImage"}),
            "appimage")
        self.assertEqual(
            updates.detect_install_kind(
                "linux",
                executable_path="/home/u/Apps/OpenAusBAS.AppImage",
                environ={}, flatpak_sandbox=False),
            "appimage")
        self.assertEqual(
            updates.detect_install_kind(
                "linux", environ={}, flatpak_sandbox=False,
                os_release_text='ID=ubuntu\nID_LIKE=debian\n'),
            "deb")
        self.assertEqual(
            updates.detect_install_kind(
                "linux", environ={}, flatpak_sandbox=False,
                os_release_text='ID="fedora"\nID_LIKE="rhel centos"\n'),
            "rpm")
        self.assertEqual(
            updates.detect_install_kind(
                "linux", environ={}, flatpak_sandbox=False,
                os_release_text="ID=omarchy\nID_LIKE=arch\n"),
            "tar.gz")

    def test_windows_macos_freebsd_detection(self):
        self.assertEqual(
            updates.detect_install_kind("windows", executable_path=r"C:\Program Files\OpenAusBAS\OpenAusBAS.exe", environ={}),
            "msi")
        self.assertEqual(
            updates.detect_install_kind("windows", executable_path="/tmp/OpenAusBAS-portable/OpenAusBAS.exe", environ={}),
            "portable-zip")
        self.assertTrue(updates.detect_windows_per_user(
            executable_path=r"C:\Users\u\AppData\Local\Programs\OpenAusBAS\OpenAusBAS.exe",
            environ={}))
        with tempfile.TemporaryDirectory() as tmp:
            bundle = os.path.join(tmp, "OpenAusBAS.app")
            os.makedirs(os.path.join(bundle, "Contents", "MacOS"))
            exe = os.path.join(bundle, "Contents", "MacOS", "OpenAusBAS")
            self.assertEqual(updates.detect_install_kind(
                "macos", executable_path=exe, environ={}), "dmg")
            self.assertEqual(updates.detect_install_kind(
                "macos", executable_path=os.path.join(tmp, "OpenAusBAS"),
                environ={}), "zip")
        self.assertEqual(updates.detect_install_kind(
            "freebsd", executable_path="/usr/local/bin/OpenAusBAS", environ={}), "pkg")
        self.assertEqual(updates.detect_install_kind(
            "freebsd", executable_path="/home/u/.local/bin/OpenAusBAS", environ={}), "tar.gz")


class TestLinuxSystemInstallers(unittest.TestCase):
    def test_linux_package_command_uses_one_pkexec(self):
        deb_cmd = updates.build_linux_package_command("/tmp/app dir/OpenAusBAS.deb", "deb")
        self.assertEqual(deb_cmd[0], "pkexec")
        self.assertEqual(deb_cmd[1], "/bin/sh")
        self.assertEqual(deb_cmd[2], "-c")
        self.assertIn("apt-get", deb_cmd[3])
        self.assertIn("dpkg -i", deb_cmd[3])
        self.assertIn("OpenAusBAS.deb", deb_cmd[3])
        rpm_cmd = updates.build_linux_package_command("/tmp/OpenAusBAS.rpm", "rpm")
        self.assertEqual(rpm_cmd[0], "pkexec")
        self.assertIn("dnf install", rpm_cmd[3])
        self.assertIn("rpm -Uvh", rpm_cmd[3])

    def test_install_linux_package_deb_rpm_and_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            deb = os.path.join(tmp, "OpenAusBAS.deb")
            with open(deb, "wb") as handle:
                handle.write(b"deb")
            exe = os.path.join(tmp, "OpenAusBAS")
            with open(exe, "wb") as handle:
                handle.write(b"binary")
            os.chmod(exe, 0o755)
            calls = []

            def fake_run(command, **kwargs):
                calls.append(command)
                return mock.Mock(returncode=0, stdout="installed\n")

            result = updates.install_linux_package(
                deb, kind="deb", executable_path=exe, frozen=True,
                run=fake_run,
                which=lambda name: "/usr/bin/pkexec" if name == "pkexec" else None,
                fallback_url="https://example.test/releases",
            )
            self.assertTrue(result.ok, result.message)
            self.assertEqual(result.action, "relaunch")
            self.assertEqual(result.command, [exe])
            self.assertEqual(len(calls), 1)
            self.assertEqual(calls[0][0], "/usr/bin/pkexec")
            self.assertIn("apt-get", calls[0][3])

            rpm = os.path.join(tmp, "OpenAusBAS.rpm")
            with open(rpm, "wb") as handle:
                handle.write(b"rpm")
            rpm_result = updates.install_linux_package(
                rpm, kind="rpm", executable_path=exe, frozen=True,
                run=fake_run,
                which=lambda name: "/usr/bin/pkexec" if name == "pkexec" else None,
                fallback_url="https://example.test/releases",
            )
            self.assertTrue(rpm_result.ok)
            self.assertIn("dnf install", calls[-1][3])

            cancelled = updates.install_linux_package(
                deb, kind="deb", executable_path=exe, frozen=True,
                run=lambda command, **kwargs: mock.Mock(returncode=126, stdout=""),
                which=lambda name: "/usr/bin/pkexec" if name == "pkexec" else None,
                fallback_url="https://example.test/releases",
            )
            self.assertFalse(cancelled.ok)
            self.assertEqual(cancelled.action, "fallback")
            self.assertIn("cancelled", cancelled.message.lower())
            self.assertEqual(cancelled.url, "https://example.test/releases")

            no_pkexec = updates.install_linux_package(
                deb, kind="deb", frozen=True, fallback_url="https://example.test/releases",
                which=lambda name: None)
            self.assertFalse(no_pkexec.ok)
            self.assertIn("pkexec", no_pkexec.message)
            self.assertEqual(no_pkexec.url, "https://example.test/releases")

            source = updates.install_linux_package(deb, kind="deb", frozen=False)
            self.assertFalse(source.ok)
            self.assertEqual(source.action, "fallback")

    def test_linux_appimage_replace_atomic_via_env_and_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = os.path.join(tmp, "OpenAusBAS.AppImage")
            with open(target, "wb") as handle:
                handle.write(b"old")
            os.chmod(target, 0o755)
            downloaded = os.path.join(tmp, "new.AppImage")
            with open(downloaded, "wb") as handle:
                handle.write(b"new-appimage")
            result = updates.install_linux_appimage(
                downloaded, executable_path=target, frozen=True,
                fallback_url="https://example.test/releases", environ={})
            self.assertTrue(result.ok, result.message)
            self.assertEqual(result.action, "relaunch")
            self.assertEqual(result.command, [target])
            with open(target, "rb") as handle:
                self.assertEqual(handle.read(), b"new-appimage")
            self.assertTrue(os.access(target, os.X_OK))
            self.assertEqual(
                [n for n in os.listdir(tmp) if ".new-" in n], [])

            env_result = updates.install_linux_appimage(
                downloaded,
                executable_path="/tmp/.mount_abc/usr/bin/OpenAusBAS",
                frozen=True, fallback_url="https://example.test/releases",
                environ={"APPIMAGE": target},
            )
            self.assertTrue(env_result.ok, env_result.message)
            self.assertEqual(env_result.command, [target])

            with mock.patch("os.access", return_value=False):
                readonly = updates.install_linux_appimage(
                    downloaded, executable_path=target, frozen=True,
                    fallback_url="https://example.test/releases", environ={})
            self.assertFalse(readonly.ok)
            self.assertEqual(readonly.url, "https://example.test/releases")

    def test_linux_flatpak_commands_sandbox_and_failures(self):
        with tempfile.TemporaryDirectory() as tmp:
            bundle = os.path.join(tmp, "OpenAusBAS.flatpak")
            with open(bundle, "wb") as handle:
                handle.write(b"bundle")
            calls = []

            def fake_run(command, **kwargs):
                calls.append(command)
                return mock.Mock(returncode=0, stdout="")

            result = updates.install_linux_flatpak(
                bundle, frozen=True, run=fake_run,
                which=lambda name: "/usr/bin/" + name,
                environ={}, sandboxed=False,
                fallback_url="https://example.test/releases",
            )
            self.assertTrue(result.ok, result.message)
            self.assertEqual(calls[-1], [
                "flatpak", "install", "--user", "--reinstall", "-y",
                "--bundle", os.path.abspath(bundle)])
            self.assertEqual(result.action, "relaunch")
            self.assertEqual(result.command, ["flatpak", "run", updates.FLATPAK_APP_ID])

            sandboxed = updates.install_linux_flatpak(
                bundle, frozen=True, run=fake_run,
                which=lambda name: "/usr/bin/" + name,
                environ={"FLATPAK_ID": updates.FLATPAK_APP_ID},
                fallback_url="https://example.test/releases",
            )
            self.assertTrue(sandboxed.ok, sandboxed.message)
            self.assertEqual(calls[-1][:5], [
                "flatpak-spawn", "--host", "flatpak", "install", "--user"])
            self.assertEqual(sandboxed.command, [
                "flatpak-spawn", "--host", "flatpak", "run", updates.FLATPAK_APP_ID])

            failed = updates.install_linux_flatpak(
                bundle, frozen=True,
                run=lambda command, **kwargs: mock.Mock(returncode=1, stdout="no runtime"),
                which=lambda name: "/usr/bin/" + name,
                environ={}, sandboxed=False,
                fallback_url="https://example.test/releases",
            )
            self.assertFalse(failed.ok)
            self.assertIn("no runtime", failed.message)
            self.assertIn("https://example.test/releases", failed.message)

            missing = updates.install_linux_flatpak(
                bundle, frozen=True, environ={}, sandboxed=False,
                which=lambda name: None,
                fallback_url="https://example.test/releases",
            )
            self.assertFalse(missing.ok)
            self.assertIn("Flatpak", missing.message)

    def test_freebsd_pkg_command_and_install(self):
        with tempfile.TemporaryDirectory() as tmp:
            pkg = os.path.join(tmp, "OpenAusBAS.pkg")
            with open(pkg, "wb") as handle:
                handle.write(b"pkg")
            cmd = updates.build_freebsd_pkg_command(pkg, elevator="doas")
            self.assertEqual(cmd[0], "doas")
            self.assertEqual(cmd[1], "/bin/sh")
            self.assertIn("pkg add -f", cmd[3])
            self.assertIn("pkg install -y -f", cmd[3])
            calls = []

            def fake_run(command, **kwargs):
                calls.append(command)
                return mock.Mock(returncode=0, stdout="")

            result = updates.install_freebsd_pkg(
                pkg, frozen=True, run=fake_run,
                which=lambda name: "/usr/bin/doas" if name == "doas" else None,
                fallback_url="https://example.test/releases",
            )
            self.assertTrue(result.ok, result.message)
            self.assertEqual(result.action, "relaunch")
            self.assertTrue(result.command)
            self.assertEqual(calls[0][0], "/usr/bin/doas")
            self.assertIn("pkg add", calls[0][3])

            missing = updates.install_freebsd_pkg(
                pkg, frozen=True, which=lambda name: None,
                fallback_url="https://example.test/releases")
            self.assertFalse(missing.ok)
            self.assertIn("pkexec", missing.message)
            self.assertIn("doas", missing.message)
            self.assertEqual(missing.url, "https://example.test/releases")


class TestMacDmgAndWindowsMsi(unittest.TestCase):
    def test_install_macos_dmg_mounts_swaps_and_detaches(self):
        with tempfile.TemporaryDirectory() as tmp:
            bundle = os.path.join(tmp, "OpenAusBAS.app")
            os.makedirs(os.path.join(bundle, "Contents", "MacOS"))
            old_exe = os.path.join(bundle, "Contents", "MacOS", "OpenAusBAS")
            with open(old_exe, "w", encoding="utf-8") as handle:
                handle.write("old-app")
            with open(os.path.join(bundle, "Contents", "Info.plist"), "w",
                      encoding="utf-8") as handle:
                handle.write("<plist/>")
            dmg = os.path.join(tmp, "OpenAusBAS-0.11.0-macos-aarch64.dmg")
            with open(dmg, "wb") as handle:
                handle.write(b"dmg")
            calls = []

            def fake_run(command, **kwargs):
                calls.append(command)
                if command[:2] == ["hdiutil", "attach"]:
                    mount = command[command.index("-mountpoint") + 1]
                    app = os.path.join(mount, "OpenAusBAS.app")
                    os.makedirs(os.path.join(app, "Contents", "MacOS"))
                    with open(os.path.join(app, "Contents", "Info.plist"), "w",
                              encoding="utf-8") as handle:
                        handle.write("<plist/>")
                    with open(os.path.join(app, "Contents", "MacOS", "OpenAusBAS"),
                              "w", encoding="utf-8") as handle:
                        handle.write("new-app")
                    return mock.Mock(returncode=0, stdout="attached")
                return mock.Mock(returncode=0, stdout="detached")

            result = updates.install_macos_dmg(
                dmg, executable_path=old_exe, frozen=True, run=fake_run,
                fallback_url="https://example.test/releases")
            self.assertTrue(result.ok, result.message)
            self.assertEqual(result.action, "relaunch")
            self.assertEqual(result.command, [old_exe])
            with open(old_exe, encoding="utf-8") as handle:
                self.assertEqual(handle.read(), "new-app")
            attach = calls[0]
            self.assertEqual(attach[:3], ["hdiutil", "attach", "-nobrowse"])
            self.assertIn("-readonly", attach)
            self.assertIn(os.path.abspath(dmg), attach)
            self.assertEqual(calls[1][:2], ["hdiutil", "detach"])
            leftovers = [n for n in os.listdir(tmp)
                         if ".new-" in n or ".old-" in n or n.startswith("openausbas-dmg-")]
            self.assertEqual(leftovers, [])

    def test_install_macos_dmg_mount_failure_and_source_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            bundle = os.path.join(tmp, "OpenAusBAS.app")
            os.makedirs(os.path.join(bundle, "Contents", "MacOS"))
            old_exe = os.path.join(bundle, "Contents", "MacOS", "OpenAusBAS")
            dmg = os.path.join(tmp, "update.dmg")
            with open(dmg, "wb") as handle:
                handle.write(b"dmg")
            failed = updates.install_macos_dmg(
                dmg, executable_path=old_exe, frozen=True,
                run=lambda command, **kwargs: mock.Mock(returncode=1, stdout="bad image"),
                fallback_url="https://example.test/releases")
            self.assertFalse(failed.ok)
            self.assertEqual(failed.action, "fallback")
            self.assertEqual(failed.url, "https://example.test/releases")
            self.assertIn("bad image", failed.message)
            source = updates.install_macos_dmg(
                dmg, executable_path=old_exe, frozen=False)
            self.assertFalse(source.ok)
            self.assertEqual(source.action, "fallback")

    def test_windows_msi_helper_script_per_machine_and_per_user(self):
        with tempfile.TemporaryDirectory() as tmp:
            msi = os.path.join(tmp, "OpenAusBAS-0.11.0-windows-x64.msi")
            with open(msi, "wb") as handle:
                handle.write(b"msi")
            target = os.path.join(tmp, "OpenAusBAS.exe")
            result = updates.install_windows_msi(
                msi, target_executable=target, pid=4242, per_user=False,
                frozen=True, environ={},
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
                self.assertIn("msiexec.exe", script)
                self.assertIn("/i", script)
                self.assertIn("/passive", script)
                self.assertIn("/norestart", script)
                self.assertIn("-Verb RunAs", script)
                self.assertIn("Start-Process", script)
                self.assertIn(os.path.abspath(msi), script)
                self.assertIn(os.path.abspath(target), script)
            finally:
                shutil.rmtree(os.path.dirname(script_path), ignore_errors=True)

            per_user = updates.install_windows_msi(
                msi, target_executable=target, pid=7, per_user=True,
                frozen=True, environ={})
            self.assertTrue(per_user.ok)
            script_path = per_user.command[-1]
            try:
                with open(script_path, encoding="utf-8-sig") as handle:
                    script = handle.read()
                self.assertIn("/qn", script)
                self.assertIn("/norestart", script)
                self.assertNotIn("-Verb RunAs", script)
            finally:
                shutil.rmtree(os.path.dirname(script_path), ignore_errors=True)
            source = updates.install_windows_msi(msi, frozen=False)
            self.assertFalse(source.ok)
            self.assertEqual(source.action, "fallback")

    def test_windows_portable_zip_swaps_exe(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = os.path.join(tmp, "OpenAusBAS.exe")
            with open(target, "wb") as handle:
                handle.write(b"old")
            archive = os.path.join(
                tmp, "OpenAusBAS-0.11.0-windows-x64-portable.zip")
            make_zip(archive, [("OpenAusBAS.exe", "new-exe", 0o755)])
            result = updates.install_windows_portable(
                archive, target_exe_path=target, pid=9, frozen=True,
                fallback_url="https://example.test/releases")
            self.assertTrue(result.ok, result.message)
            self.assertEqual(result.action, "helper")
            script_path = result.command[-1]
            try:
                with open(script_path, encoding="utf-8-sig") as handle:
                    script = handle.read()
                self.assertIn("$waitPid = 9", script)
                self.assertIn(os.path.abspath(target), script)
                self.assertIn("OpenAusBAS.exe", script)
                new_line = [line for line in script.splitlines()
                            if line.startswith("$new = ")]
                self.assertTrue(new_line)
                new_path = new_line[0].split("'")[1]
                extract_dir = os.path.dirname(new_path)
                self.assertTrue(os.path.isfile(new_path))
            finally:
                shutil.rmtree(os.path.dirname(script_path), ignore_errors=True)
                if "extract_dir" in locals():
                    shutil.rmtree(extract_dir, ignore_errors=True)


class TestModernDispatch(unittest.TestCase):
    def dispatch(self, asset_name, os_name, installer_attr, extra_platform=""):
        body = b"package-bytes"
        digest = hashlib.sha256(body).hexdigest()
        chosen = asset(asset_name, "https://example.test/download",
                       digest="sha256:" + digest)

        def fake_download(url, dest, **kwargs):
            with open(dest, "wb") as handle:
                handle.write(body)
            return dest

        expected = updates.InstallResult(True, "ok", action="none")
        with mock.patch("open_ausbas.updates.download_asset",
                        side_effect=fake_download), \
             mock.patch.object(updates, installer_attr,
                               return_value=expected) as installer:
            result = updates.download_and_install(
                chosen, platform_name=os_name, frozen=True,
                fallback_url="https://example.test/releases")
        self.assertTrue(result.ok, result.message)
        installer.assert_called_once()
        return installer.call_args

    def test_dispatches_each_package_format(self):
        cases = [
            ("OpenAusBAS-0.11.0-linux-x86_64.deb", "linux", "install_linux_package"),
            ("OpenAusBAS-0.11.0-linux-x86_64.rpm", "linux", "install_linux_package"),
            ("OpenAusBAS-0.11.0-linux-x86_64.AppImage", "linux", "install_linux_appimage"),
            ("OpenAusBAS-0.11.0-linux-x86_64.flatpak", "linux", "install_linux_flatpak"),
            ("OpenAusBAS-0.11.0-freebsd-x86_64.pkg", "freebsd", "install_freebsd_pkg"),
            ("OpenAusBAS-0.11.0-macos-aarch64.dmg", "macos", "install_macos_dmg"),
            ("OpenAusBAS-0.11.0-windows-x64.msi", "windows", "install_windows_msi"),
            ("OpenAusBAS-0.11.0-windows-x64-portable.zip", "windows", "install_windows_portable"),
        ]
        for asset_name, os_name, installer in cases:
            with self.subTest(asset=asset_name):
                self.dispatch(asset_name, os_name, installer)

    def test_install_release_uses_install_kind_and_falls_back_for_mismatch(self):
        release = updates.Release.from_api(release_json("0.11.0", assets=[
            asset("OpenAusBAS-0.11.0-linux-x86_64.deb",
                  "https://example.test/app.deb"),
            asset("OpenAusBAS-0.11.0-linux-x86_64.rpm",
                  "https://example.test/app.rpm"),
            asset("install-linux.sh", "https://example.test/install-linux.sh"),
        ]))
        expected = updates.InstallResult(True, "ok", action="relaunch")
        with mock.patch("open_ausbas.updates.download_and_install",
                        return_value=expected) as d_and_i:
            result = updates.install_release(
                release=release, os_name="linux", arch="x86_64",
                install_kind="deb")
        self.assertTrue(result.ok)
        self.assertEqual(d_and_i.call_args[0][0]["name"],
                         "OpenAusBAS-0.11.0-linux-x86_64.deb")
        self.assertEqual(d_and_i.call_args[1]["install_kind"], "deb")

        # A release with packages for this OS but not for the installed format
        # offers the release page instead of running a source installer.
        with mock.patch("open_ausbas.updates.run_installer") as run_installer:
            result = updates.install_release(
                release=release, os_name="linux", arch="riscv64",
                install_kind="deb")
        self.assertFalse(result.ok)
        self.assertEqual(result.action, "fallback")
        self.assertEqual(result.url, release.html_url)
        run_installer.assert_not_called()

    def test_freebsd_without_package_or_script_offers_release_page(self):
        release = updates.Release.from_api(release_json("0.11.0", assets=[
            asset("install-linux.sh", "https://example.test/install-linux.sh"),
        ]))
        result = updates.install_release(
            release=release, os_name="freebsd", arch="x86_64")
        self.assertFalse(result.ok)
        self.assertEqual(result.action, "fallback")
        self.assertEqual(result.url, release.html_url)
        self.assertIn("FreeBSD", result.message)


class TestUpdateDialogPhaseStatus(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_phase_callback_updates_status_and_progress(self):
        from open_ausbas.ui_update import UpdateDialog
        release = updates.Release.from_api(release_json(
            "0.11.0",
            assets=[asset("OpenAusBAS-0.11.0-linux-x86_64.deb")],
            notes="Notes",
        ))
        check = updates.UpdateCheck(
            "update_available", "0.10.0", latest_version="0.11.0",
            release=release, asset=release.assets[0])
        dialog = UpdateDialog(check)
        try:
            dialog._busy = True
            dialog.progress.setRange(0, 100)
            dialog.progress.setValue(50)
            dialog._on_phase("Verifying checksum...")
            self.assertEqual(dialog.status.text(), "Verifying checksum...")
            self.assertEqual(dialog.progress.minimum(), 0)
            self.assertEqual(dialog.progress.maximum(), 0)
            dialog._on_phase("Installing update...")
            self.assertEqual(dialog.status.text(), "Installing update...")
        finally:
            dialog.close()

    def test_install_thread_forwards_status_from_install_release(self):
        from open_ausbas import ui_update
        release = updates.Release.from_api(release_json("0.11.0", assets=[]))
        check = updates.UpdateCheck(
            "update_available", "0.10.0", latest_version="0.11.0",
            release=release, asset=None)
        thread = ui_update.UpdateInstallThread(check, os_name="linux")
        phases = []
        thread.phase.connect(phases.append)
        expected = updates.InstallResult(True, "done", action="none")
        captured = {}

        def fake_install_release(**kwargs):
            captured.update(kwargs)
            kwargs["on_status"]("Verifying checksum...")
            return expected

        with mock.patch.object(updates, "install_release",
                               side_effect=fake_install_release):
            thread.run()
        self.assertIs(captured["on_status"] is not None, True)
        self.assertEqual(phases, ["Verifying checksum..."])


if __name__ == "__main__":
    unittest.main()
