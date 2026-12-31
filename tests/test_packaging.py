"""Checks for the release pipeline: version handling, the asset manifest, checksums and workflows.

These run on every platform in CI. They do not build anything: they check the scripts that the
release workflow relies on, and they guard the rules the release must keep.
"""
import contextlib
import glob
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PACKAGING = os.path.join(ROOT, "packaging")
sys.path.insert(0, PACKAGING)

import release_assets  # noqa: E402
import version  # noqa: E402


def _bash():
    return shutil.which("bash")


# A shell timeout wrapper such as "timeout 600 make": the word "timeout" starts a command.
SHELL_TIMEOUT = re.compile(r"(^|[\s;&|(])timeout\s+[\w\"$./-]")


def _quiet_main(argv):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        return version.main(argv)


class VersionTests(unittest.TestCase):
    def test_desktop_version_comes_from_pyproject(self):
        self.assertRegex(version.desktop_version(), r"^\d+\.\d+\.\d+$")

    def test_mobile_version_has_no_build_number(self):
        mobile = version.mobile_version()
        self.assertRegex(mobile, r"^\d+\.\d+\.\d+$")
        self.assertNotIn("+", mobile)

    def test_matching_tag_is_accepted(self):
        current = version.desktop_version()
        self.assertEqual(_quiet_main(["--tag", f"v{current}"]), 0)

    def test_mismatched_tag_is_rejected(self):
        self.assertEqual(_quiet_main(["--tag", "v99.99.99"]), 1)

    def test_malformed_tag_is_rejected(self):
        self.assertEqual(_quiet_main(["--tag", "0.10.0"]), 1)
        self.assertEqual(_quiet_main(["--tag", "v1.2"]), 1)

    def _tag_with_pyproject_version(self, tag, pyproject_version):
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "pyproject.toml"), "w", encoding="utf-8") as fh:
                fh.write(f'[project]\nversion = "{pyproject_version}"\n')
            real = version.desktop_version
            with patch.object(version, "desktop_version",
                              lambda: real(root=tmp)), \
                 patch.object(version, "runtime_version",
                              lambda: pyproject_version):
                return _quiet_main(["--tag", tag])

    def test_prerelease_tag_is_accepted_for_matching_base_version(self):
        self.assertEqual(self._tag_with_pyproject_version("v0.11.0-rc1", "0.11.0"), 0)
        self.assertEqual(self._tag_with_pyproject_version("v0.11.0+build5", "0.11.0"), 0)

    def test_prerelease_tag_is_rejected_for_other_base_version(self):
        self.assertEqual(self._tag_with_pyproject_version("v0.11.0-rc1", "0.10.0"), 1)


class ReleaseAssetTests(unittest.TestCase):
    VERSION = "1.2.3"
    MOBILE = "0.8.0"

    def names(self):
        return release_assets.expected_assets(self.VERSION, self.MOBILE)

    def test_names_are_unique(self):
        names = self.names()
        self.assertEqual(len(names), len(set(names)))

    def test_spec_names_are_listed(self):
        names = set(self.names())
        for expected in (
            "OpenAusBAS-1.2.3-windows-x64.msi",
            "OpenAusBAS-1.2.3-windows-arm64.msi",
            "OpenAusBAS-1.2.3-windows-x64-portable.zip",
            "OpenAusBAS-1.2.3-windows-arm64-portable.zip",
            "OpenAusBAS-1.2.3-macos-aarch64.dmg",
            "OpenAusBAS-1.2.3-macos-x86_64.dmg",
            "OpenAusBAS-1.2.3-linux-x86_64.AppImage",
            "OpenAusBAS-1.2.3-linux-x86_64.deb",
            "OpenAusBAS-1.2.3-linux-x86_64.rpm",
            "OpenAusBAS-1.2.3-linux-x86_64.flatpak",
            "OpenAusBAS-1.2.3-linux-x86_64.tar.gz",
            "OpenAusBAS-1.2.3-linux-aarch64.AppImage",
            "OpenAusBAS-1.2.3-freebsd-x86_64.pkg",
            "OpenAusBAS-1.2.3-freebsd-aarch64.tar.gz",
            "OpenAusBAS-1.2.3-web.zip",
            "OpenAusBAS-mobile-0.8.0-android-arm64.apk",
            "OpenAusBAS-demo.qbs",
            "install-linux.sh",
            "install-macos.sh",
            "install-windows.ps1",
            "install-freebsd.sh",
        ):
            self.assertIn(expected, names)

    def test_mobile_version_is_used_for_apks_only(self):
        for name in self.names():
            if "android" in name:
                self.assertIn("mobile-0.8.0", name)
            else:
                self.assertNotIn("0.8.0", name)

    def test_check_reports_missing_and_extra_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            names = self.names()
            for name in names[1:]:  # everything except the first file
                open(os.path.join(tmp, name), "wb").close()
            open(os.path.join(tmp, "stray.txt"), "wb").close()
            missing, extra = release_assets.check(tmp, self.VERSION, self.MOBILE)
            self.assertEqual(missing, [names[0]])
            self.assertEqual(extra, ["stray.txt"])

    def test_check_passes_with_full_set_and_ignores_sums(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name in self.names():
                open(os.path.join(tmp, name), "wb").close()
            open(os.path.join(tmp, "SHA256SUMS.txt"), "wb").close()
            missing, extra = release_assets.check(tmp, self.VERSION, self.MOBILE)
            self.assertEqual((missing, extra), ([], []))


@unittest.skipUnless(_bash(), "bash is required for checksums.sh")
class ChecksumTests(unittest.TestCase):
    SCRIPT = os.path.join(PACKAGING, "checksums.sh")

    def run_script(self, *args):
        return subprocess.run(
            [_bash(), self.SCRIPT, *args], capture_output=True, text=True, check=False
        )

    def test_generate_sorts_and_verify_round_trips(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name, body in (("b.bin", b"second"), ("a.bin", b"first")):
                with open(os.path.join(tmp, name), "wb") as fh:
                    fh.write(body)
            result = self.run_script("generate", tmp)
            self.assertEqual(result.returncode, 0, result.stderr)
            with open(os.path.join(tmp, "SHA256SUMS.txt"), encoding="utf-8") as fh:
                lines = fh.read().splitlines()
            self.assertEqual([line.split("  ")[1] for line in lines], ["a.bin", "b.bin"])
            self.assertTrue(all(len(line.split("  ")[0]) == 64 for line in lines))

            verify = self.run_script("verify", tmp)
            self.assertEqual(verify.returncode, 0, verify.stderr + verify.stdout)

    def test_verify_fails_on_a_changed_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "a.bin")
            with open(path, "wb") as fh:
                fh.write(b"original")
            self.assertEqual(self.run_script("generate", tmp).returncode, 0)
            with open(path, "wb") as fh:
                fh.write(b"tampered")
            self.assertNotEqual(self.run_script("verify", tmp).returncode, 0)

    def test_generate_does_not_list_itself(self):
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "a.bin"), "wb") as fh:
                fh.write(b"x")
            self.assertEqual(self.run_script("generate", tmp).returncode, 0)
            self.assertEqual(self.run_script("generate", tmp).returncode, 0)
            with open(os.path.join(tmp, "SHA256SUMS.txt"), encoding="utf-8") as fh:
                names = [line.split("  ")[1] for line in fh.read().splitlines()]
            self.assertEqual(names, ["a.bin"])


class WorkflowRulesTests(unittest.TestCase):
    """The release must never be cut off by a timeout, and tags must publish."""

    def workflow_files(self):
        return sorted(glob.glob(os.path.join(ROOT, ".github", "workflows", "*.yml")))

    def test_no_workflow_sets_timeout_minutes(self):
        for path in self.workflow_files():
            with open(path, encoding="utf-8") as fh:
                self.assertNotIn("timeout-minutes", fh.read(), os.path.basename(path))

    def test_no_packaging_script_wraps_a_build_in_timeout(self):
        for dirpath, _dirs, files in os.walk(PACKAGING):
            for name in files:
                if not name.endswith((".sh", ".ps1", ".bat")):
                    continue
                path = os.path.join(dirpath, name)
                with open(path, encoding="utf-8", errors="replace") as fh:
                    for lineno, line in enumerate(fh, 1):
                        if line.lstrip().startswith("#"):
                            continue
                        self.assertIsNone(
                            SHELL_TIMEOUT.search(line), f"{path}:{lineno} uses a shell timeout"
                        )

    def test_release_publishes_only_from_tags(self):
        with open(os.path.join(ROOT, ".github", "workflows", "release.yml"), encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn("if: startsWith(github.ref, 'refs/tags/v')", text)
        self.assertIn("cancel-in-progress: false", text)
        self.assertIn("fail-fast: false", text)
        self.assertIn("softprops/action-gh-release@v2", text)


if __name__ == "__main__":
    unittest.main()


class TestVersionAgreement(unittest.TestCase):
    def test_runtime_version_matches_pyproject(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "version_tool", os.path.join(ROOT, "packaging", "version.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        self.assertEqual(mod.runtime_version(), mod.desktop_version())
