"""Update checking and self-installation for OpenAusBAS.

This module contains only pure Python logic (no Qt imports) so it can be
unit-tested without a display and reused by the CLI or UI.  It talks to the
public GitHub Releases API for ``ThatPikaga/OpenAusBAS``:

* ``check_for_update`` fetches the latest release, compares its tag with the
  running ``__version__`` and picks the asset for the current OS/architecture.
* ``download_asset`` downloads an asset with progress callbacks and optional
  size/SHA-256 verification.
* ``install_linux``, ``install_windows`` and ``install_macos`` install the
  downloaded artifact and return an ``InstallResult`` describing how to
  relaunch (or a release-page fallback when self-replacement is not safe).

Nothing here touches user data: installs only replace files next to the
running executable / app bundle.  There is no telemetry.
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import shutil
import socket
import subprocess
import sys
import tarfile
import tempfile
import urllib.error
import urllib.request
import zipfile
from dataclasses import dataclass, field
from typing import Callable, Iterable, List, Optional, Sequence, Tuple

from . import __version__
from .certs import ssl_context

REPO = "ThatPikaga/OpenAusBAS"
LATEST_RELEASE_URL = f"https://api.github.com/repos/{REPO}/releases/latest"
RELEASES_URL = f"https://github.com/{REPO}/releases"
USER_AGENT = f"OpenAusBAS/{__version__}"

APP_NAME = "OpenAusBAS"
LEGACY_APP_NAME = "OpenAusBAS-Desktop"

_VERSION_RE = re.compile(
    r"^[vV]?(\d+)(?:\.(\d+))?(?:\.(\d+))?"
    r"(?:-([0-9A-Za-z.-]+))?(?:\+[0-9A-Za-z.-]+)?$"
)


class UpdateError(Exception):
    """A recoverable update failure (network, bad archive, permissions)."""


@dataclass
class Release:
    tag: str
    version: str
    name: str
    notes: str
    html_url: str
    published_at: str = ""
    prerelease: bool = False
    draft: bool = False
    assets: List[dict] = field(default_factory=list)

    @classmethod
    def from_api(cls, data: dict) -> "Release":
        if not isinstance(data, dict):
            raise ValueError("release response is not an object")
        tag = str(data.get("tag_name") or data.get("name") or "").strip()
        version = tag[1:] if tag[:1] in ("v", "V") else tag
        assets = [a for a in (data.get("assets") or []) if isinstance(a, dict)]
        html_url = str(data.get("html_url") or "")
        if not html_url and tag:
            html_url = f"{RELEASES_URL}/tag/{tag}"
        return cls(
            tag=tag,
            version=version,
            name=str(data.get("name") or tag),
            notes=str(data.get("body") or ""),
            html_url=html_url or RELEASES_URL,
            published_at=str(data.get("published_at") or ""),
            prerelease=bool(data.get("prerelease")),
            draft=bool(data.get("draft")),
            assets=assets,
        )


@dataclass
class UpdateCheck:
    """Outcome of checking GitHub releases.

    ``status`` is one of ``update_available``, ``up_to_date``, ``no_release``
    or ``error``.  ``release`` and ``asset`` are set when a newer release was
    found; ``asset`` is None when the release has no build for this platform.
    """

    status: str
    current_version: str
    latest_version: Optional[str] = None
    release: Optional[Release] = None
    asset: Optional[dict] = None
    message: str = ""

    @property
    def available(self) -> bool:
        return self.status == "update_available"


@dataclass
class InstallResult:
    """How the UI should finish an update.

    ``action`` is one of:
      * ``relaunch`` - launch ``command`` and quit the running app
      * ``helper`` - launch ``command`` detached (it waits for us to exit on
        Windows, swaps the executable and relaunches)
      * ``fallback`` - open ``url`` in a browser and keep the app running
      * ``none`` - nothing else to do
    """

    ok: bool
    message: str = ""
    action: str = "none"
    command: Optional[List[str]] = None
    url: Optional[str] = None


# ---------------------------------------------------------------------------
# Versions and asset names


def parse_version(text: str) -> Optional[Tuple[int, int, int, Optional[Tuple[str, ...]]]]:
    """Parse a semver-ish tag into ``(major, minor, patch, prerelease)``."""
    if not isinstance(text, str):
        return None
    match = _VERSION_RE.match(text.strip())
    if not match:
        return None
    major = int(match.group(1))
    minor = int(match.group(2) or 0)
    patch = int(match.group(3) or 0)
    pre = match.group(4)
    pre_parts = tuple(pre.split(".")) if pre else None
    return major, minor, patch, pre_parts


def _compare_prerelease(a: Tuple[str, ...], b: Tuple[str, ...]) -> int:
    for left, right in zip(a, b):
        if left == right:
            continue
        left_num = left.isdigit()
        right_num = right.isdigit()
        if left_num and right_num:
            return -1 if int(left) < int(right) else 1
        if left_num != right_num:
            # Numeric identifiers always have lower precedence than strings.
            return -1 if left_num else 1
        return -1 if left < right else 1
    if len(a) == len(b):
        return 0
    return -1 if len(a) < len(b) else 1


def compare_versions(left: str, right: str) -> int:
    """Return -1, 0 or 1 comparing two version tags. Raises ValueError."""
    a = parse_version(left)
    b = parse_version(right)
    if a is None:
        raise ValueError(f"invalid version: {left!r}")
    if b is None:
        raise ValueError(f"invalid version: {right!r}")
    if a[:3] != b[:3]:
        return -1 if a[:3] < b[:3] else 1
    pre_a, pre_b = a[3], b[3]
    if pre_a is None and pre_b is None:
        return 0
    if pre_a is None:
        return 1  # a release outranks a prerelease
    if pre_b is None:
        return -1
    return _compare_prerelease(pre_a, pre_b)


def is_newer(latest: str, current: str) -> bool:
    return compare_versions(latest, current) > 0


def normalize_os(name: Optional[str] = None) -> str:
    value = (name or sys.platform or "").strip().lower()
    if value.startswith("win") or value in ("nt", "cygwin", "msys"):
        return "windows"
    if value in ("darwin", "macos", "mac", "osx") or value.startswith("darwin"):
        return "macos"
    return "linux"


def normalize_arch(machine: Optional[str] = None) -> str:
    value = (machine or platform.machine() or "").strip().lower().replace("-", "_")
    if value in ("x86_64", "amd64", "x64"):
        return "x86_64"
    if value in ("arm64", "aarch64", "armv8l", "arm64e"):
        return "arm64"
    return value


def asset_name(os_name: str, arch: str) -> str:
    target_os = normalize_os(os_name)
    target_arch = normalize_arch(arch)
    if target_os == "windows":
        return f"{APP_NAME}-Windows-{target_arch}.exe"
    if target_os == "macos":
        return f"{APP_NAME}-macOS-{target_arch}.zip"
    return f"{APP_NAME}-Linux-{target_arch}.tar.gz"


def expected_asset_names(os_name: str, arch: str) -> List[str]:
    """All asset names for a platform, in preference order.

    macOS self-updates from the ``.zip`` (which contains ``OpenAusBAS.app``);
    the ``.dmg`` is offered for manual installation.
    """
    target_os = normalize_os(os_name)
    target_arch = normalize_arch(arch)
    if target_os == "macos":
        return [
            f"{APP_NAME}-macOS-{target_arch}.zip",
            f"{APP_NAME}-macOS-{target_arch}.dmg",
        ]
    return [asset_name(target_os, target_arch)]


def select_asset(
    release_or_assets,
    os_name: Optional[str] = None,
    arch: Optional[str] = None,
) -> Optional[dict]:
    """Pick the matching release asset dict, or None if there is no build."""
    assets = (
        release_or_assets.assets
        if isinstance(release_or_assets, Release)
        else release_or_assets
    )
    if not isinstance(assets, Iterable):
        return None
    by_name = {}
    for asset in assets:
        if not isinstance(asset, dict):
            continue
        name = str(asset.get("name") or "")
        if name:
            by_name[name] = asset
    target_os = normalize_os(os_name)
    target_arch = normalize_arch(arch)
    # The macOS self-updater only installs the .zip (which contains the .app
    # bundle); the .dmg is a manual download, so do not pick it here.
    if target_os == "macos":
        names = [f"{APP_NAME}-macOS-{target_arch}.zip"]
    else:
        names = [asset_name(target_os, target_arch)]
    for name in names:
        if name in by_name:
            return by_name[name]
    return None


# ---------------------------------------------------------------------------
# GitHub release check


def fetch_latest_release(timeout: float = 8, url: Optional[str] = None) -> Release:
    request_url = url or LATEST_RELEASE_URL
    req = urllib.request.Request(
        request_url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": USER_AGENT,
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    with urllib.request.urlopen(
        req, timeout=timeout, context=ssl_context()
    ) as resp:
        raw = resp.read()
    data = json.loads(raw.decode("utf-8") if isinstance(raw, bytes) else raw)
    return Release.from_api(data)


def _network_reason(exc: Exception) -> str:
    reason = getattr(exc, "reason", None)
    if reason is not None:
        return str(reason)
    return str(exc)


def check_for_update(
    current_version: Optional[str] = None,
    os_name: Optional[str] = None,
    arch: Optional[str] = None,
    timeout: float = 8,
    url: Optional[str] = None,
    include_prerelease: bool = False,
) -> UpdateCheck:
    """Check GitHub for a newer release without raising network errors."""
    current = current_version or __version__
    target_os = normalize_os(os_name or sys.platform)
    target_arch = normalize_arch(arch or platform.machine())
    try:
        release = fetch_latest_release(timeout=timeout, url=url)
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return UpdateCheck(
                "no_release", current,
                message="No published GitHub release was found.",
            )
        if exc.code in (403, 429):
            return UpdateCheck(
                "error", current,
                message=(
                    "GitHub refused the update check (HTTP "
                    f"{exc.code}, possibly offline/rate limited or a private "
                    "repository). You can update manually from the releases page."
                ),
            )
        return UpdateCheck(
            "error", current,
            message=f"GitHub returned HTTP {exc.code} while checking for updates.",
        )
    except (urllib.error.URLError, socket.timeout, TimeoutError, OSError) as exc:
        return UpdateCheck(
            "error", current,
            message=(
                "Could not check for updates (offline or network blocked: "
                f"{_network_reason(exc)})."
            ),
        )
    except (ValueError, TypeError, KeyError) as exc:
        return UpdateCheck(
            "error", current,
            message=f"The update check returned invalid data ({exc}).",
        )

    if release.draft or (release.prerelease and not include_prerelease):
        return UpdateCheck(
            "no_release", current,
            latest_version=release.version or None,
            release=release,
            message="No published stable GitHub release was found.",
        )
    try:
        newer = is_newer(release.version, current)
    except ValueError as exc:
        return UpdateCheck(
            "error", current,
            latest_version=release.version or None,
            release=release,
            message=f"Could not compare versions ({exc}).",
        )
    if not newer:
        return UpdateCheck(
            "up_to_date", current,
            latest_version=release.version,
            release=release,
            message=f"OpenAusBAS {current} is up to date.",
        )

    asset = select_asset(release, target_os, target_arch)
    message = f"OpenAusBAS {release.version} is available."
    if asset is None:
        message += (
            f" No build is published for {target_os}/{target_arch}; "
            "open the releases page to download one manually."
        )
    return UpdateCheck(
        "update_available", current,
        latest_version=release.version,
        release=release,
        asset=asset,
        message=message,
    )


# ---------------------------------------------------------------------------
# Download and archive helpers


def download_asset(
    url: str,
    destination: str,
    progress: Optional[Callable[[int, int], None]] = None,
    timeout: float = 30,
    expected_size: Optional[int] = None,
    digest: Optional[str] = None,
    chunk_size: int = 65536,
) -> str:
    """Download an asset atomically, verifying size/digest when supplied."""
    if not url:
        raise UpdateError("No download URL for this release asset.")
    dest = os.path.abspath(destination)
    parent = os.path.dirname(dest)
    try:
        os.makedirs(parent, exist_ok=True)
    except OSError as exc:
        raise UpdateError(f"Could not create download folder: {exc}") from exc
    part = dest + ".part"
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/octet-stream",
        },
    )
    total = int(expected_size or 0)
    hasher = hashlib.sha256()
    downloaded = 0
    try:
        with urllib.request.urlopen(
            request, timeout=timeout, context=ssl_context()
        ) as resp:
            headers = getattr(resp, "headers", None)
            if headers is not None:
                try:
                    content_length = int(headers.get("Content-Length") or 0)
                except (TypeError, ValueError):
                    content_length = 0
                if content_length > 0:
                    total = max(total, content_length)
            with open(part, "wb") as handle:
                while True:
                    chunk = resp.read(chunk_size)
                    if not chunk:
                        break
                    handle.write(chunk)
                    hasher.update(chunk)
                    downloaded += len(chunk)
                    if progress is not None:
                        try:
                            progress(downloaded, total)
                        except Exception:
                            pass
        if total > 0 and downloaded != total:
            raise UpdateError(
                f"Download was incomplete ({downloaded} of {total} bytes)."
            )
        if digest:
            algo, _, expected = str(digest).partition(":")
            if algo.lower() == "sha256" and expected:
                actual = hasher.hexdigest()
                if actual.lower() != expected.strip().lower():
                    raise UpdateError("Downloaded file failed SHA-256 verification.")
        os.replace(part, dest)
        if progress is not None:
            try:
                progress(downloaded, total)
            except Exception:
                pass
        return dest
    except UpdateError:
        _remove_quiet(part)
        raise
    except Exception as exc:
        _remove_quiet(part)
        raise UpdateError(f"Download failed: {_network_reason(exc)}") from exc


def _remove_quiet(path: str) -> None:
    try:
        if os.path.isdir(path) and not os.path.islink(path):
            shutil.rmtree(path, ignore_errors=True)
        elif os.path.exists(path) or os.path.islink(path):
            os.remove(path)
    except OSError:
        pass


def _safe_member_path(dest_dir: str, member_name: str) -> str:
    name = str(member_name or "").replace("\\", "/")
    if not name or name.startswith("/") or re.match(r"^[A-Za-z]:", name):
        raise UpdateError(f"Unsafe archive member: {member_name!r}")
    parts = [part for part in name.split("/") if part not in ("", ".")]
    if not parts or any(part == ".." for part in parts):
        raise UpdateError(f"Unsafe archive member: {member_name!r}")
    base = os.path.abspath(dest_dir)
    target = os.path.abspath(os.path.join(base, *parts))
    if os.path.commonpath([base, target]) != base:
        raise UpdateError(f"Unsafe archive member: {member_name!r}")
    return target


def _safe_extract_tar(tar: tarfile.TarFile, dest_dir: str) -> None:
    for member in tar.getmembers():
        target = _safe_member_path(dest_dir, member.name)
        if member.isdir():
            os.makedirs(target, exist_ok=True)
            continue
        if not member.isfile():
            raise UpdateError(
                f"Unsupported archive member type: {member.name!r}"
            )
        os.makedirs(os.path.dirname(target), exist_ok=True)
        source = tar.extractfile(member)
        if source is None:
            raise UpdateError(f"Could not read archive member: {member.name!r}")
        with source, open(target, "wb") as output:
            shutil.copyfileobj(source, output)
        mode = member.mode & 0o777
        if mode:
            os.chmod(target, mode)


def _safe_extract_zip(zip_file: zipfile.ZipFile, dest_dir: str) -> None:
    for info in zip_file.infolist():
        target = _safe_member_path(dest_dir, info.filename)
        mode = (info.external_attr >> 16) & 0o170000
        if info.is_dir() or info.filename.endswith("/"):
            os.makedirs(target, exist_ok=True)
            continue
        if mode == 0o120000:
            # macOS .app bundles can contain framework symlinks.  Only allow
            # relative links that stay inside the extraction directory.
            link_target = zip_file.read(info).decode("utf-8", errors="strict")
            if not link_target or link_target.startswith("/") or re.match(
                r"^[A-Za-z]:", link_target
            ):
                raise UpdateError(
                    f"Unsafe symlink in archive: {info.filename!r}"
                )
            base = os.path.abspath(dest_dir)
            resolved = os.path.abspath(
                os.path.join(os.path.dirname(target), link_target)
            )
            if os.path.commonpath([base, resolved]) != base:
                raise UpdateError(
                    f"Unsafe symlink in archive: {info.filename!r}"
                )
            os.makedirs(os.path.dirname(target), exist_ok=True)
            _remove_quiet(target)
            os.symlink(link_target, target)
            continue
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with zip_file.open(info, "r") as source, open(target, "wb") as output:
            shutil.copyfileobj(source, output)
        permissions = (info.external_attr >> 16) & 0o777
        if permissions:
            os.chmod(target, permissions)


# ---------------------------------------------------------------------------
# Linux


def _rollback_installed(installed: List[str], backups: dict) -> None:
    for dest in reversed(installed):
        backup = backups.get(dest)
        try:
            if backup and os.path.exists(backup):
                os.replace(backup, dest)
            elif os.path.exists(dest):
                os.remove(dest)
        except OSError:
            pass


def install_linux(
    archive_path: str,
    executable_path: Optional[str] = None,
    frozen: Optional[bool] = None,
    fallback_url: Optional[str] = None,
) -> InstallResult:
    """Extract the Linux tarball and atomically replace files in place."""
    exe = os.path.realpath(executable_path or sys.executable)
    if frozen is None:
        frozen = bool(getattr(sys, "frozen", False))
    if not frozen:
        return InstallResult(
            False,
            "OpenAusBAS is running from source; download the release instead.",
            action="fallback",
            url=fallback_url or RELEASES_URL,
        )
    install_dir = os.path.dirname(exe)
    if not os.path.isdir(install_dir) or not os.access(install_dir, os.W_OK):
        return InstallResult(
            False,
            "The install folder is not writable; download the update manually.",
            action="fallback",
            url=fallback_url or RELEASES_URL,
        )
    extract_dir = tempfile.mkdtemp(prefix="openausbas-extract-")
    installed: List[str] = []
    backups: dict = {}
    try:
        try:
            with tarfile.open(archive_path, "r:gz") as tar:
                _safe_extract_tar(tar, extract_dir)
        except (tarfile.TarError, OSError, ValueError) as exc:
            raise UpdateError(f"Could not extract the update archive: {exc}") from exc
        entries = {}
        for name in os.listdir(extract_dir):
            path = os.path.join(extract_dir, name)
            if os.path.isfile(path) and not name.startswith("."):
                entries[name] = path
        new_bin_name = None
        if APP_NAME in entries:
            new_bin_name = APP_NAME
        elif LEGACY_APP_NAME in entries:
            new_bin_name = LEGACY_APP_NAME
        if new_bin_name is None:
            raise UpdateError(
                f"The update archive does not contain {APP_NAME}."
            )
        files = dict(entries)
        # If upgrading an old OpenAusBAS-Desktop install, keep its launcher path
        # updated too.  The old binary can be atomically replaced on Linux.
        current_name = os.path.basename(exe)
        if current_name != new_bin_name and os.path.exists(exe):
            files.setdefault(current_name, entries[new_bin_name])
        pid = os.getpid()
        try:
            for name, source in files.items():
                dest = os.path.join(install_dir, name)
                staged = os.path.join(install_dir, f".{name}.new-{pid}")
                shutil.copy2(source, staged)
                if name in (APP_NAME, LEGACY_APP_NAME, "install-desktop.sh"):
                    os.chmod(staged, 0o755)
                if os.path.exists(dest):
                    backup = os.path.join(install_dir, f".{name}.bak-{pid}")
                    _remove_quiet(backup)
                    os.replace(dest, backup)
                    backups[dest] = backup
                os.replace(staged, dest)
                installed.append(dest)
        except OSError as exc:
            for name in files:
                _remove_quiet(os.path.join(install_dir, f".{name}.new-{pid}"))
            _rollback_installed(installed, backups)
            raise UpdateError(f"Could not replace the installed files: {exc}") from exc
        for backup in backups.values():
            _remove_quiet(backup)
        relaunch = os.path.join(install_dir, new_bin_name)
        return InstallResult(
            True,
            f"Updated {install_dir}. Restarting OpenAusBAS.",
            action="relaunch",
            command=[relaunch],
        )
    except UpdateError as exc:
        return InstallResult(
            False,
            str(exc),
            action="fallback",
            url=fallback_url or RELEASES_URL,
        )
    finally:
        shutil.rmtree(extract_dir, ignore_errors=True)


# ---------------------------------------------------------------------------
# macOS


def find_app_bundle(executable_path: str) -> Optional[str]:
    current = os.path.abspath(executable_path)
    while True:
        if current.endswith(".app") and os.path.isdir(current):
            return current
        parent = os.path.dirname(current)
        if parent == current:
            return None
        current = parent


def install_macos(
    zip_path: str,
    executable_path: Optional[str] = None,
    frozen: Optional[bool] = None,
    fallback_url: Optional[str] = None,
) -> InstallResult:
    """Replace the running .app bundle from a zip, or return a fallback."""
    exe = executable_path or sys.executable
    if frozen is None:
        frozen = bool(getattr(sys, "frozen", False))
    if not frozen:
        return InstallResult(
            False,
            "OpenAusBAS is running from source; download the release instead.",
            action="fallback",
            url=fallback_url or RELEASES_URL,
        )
    bundle = find_app_bundle(exe)
    if not bundle:
        return InstallResult(
            False,
            "Could not find the running OpenAusBAS.app bundle.",
            action="fallback",
            url=fallback_url or RELEASES_URL,
        )
    parent_dir = os.path.dirname(bundle)
    if not os.path.isdir(parent_dir) or not os.access(parent_dir, os.W_OK):
        return InstallResult(
            False,
            "The Applications folder is not writable; download and replace "
            "OpenAusBAS.app manually.",
            action="fallback",
            url=fallback_url or RELEASES_URL,
        )
    extract_dir = tempfile.mkdtemp(prefix="openausbas-extract-")
    staging = None
    backup = None
    try:
        try:
            with zipfile.ZipFile(zip_path) as archive:
                _safe_extract_zip(archive, extract_dir)
        except (zipfile.BadZipFile, OSError, ValueError) as exc:
            raise UpdateError(f"Could not extract the update zip: {exc}") from exc
        new_bundle = None
        for name in sorted(os.listdir(extract_dir)):
            candidate = os.path.join(extract_dir, name)
            if name.endswith(".app") and os.path.isdir(candidate):
                new_bundle = candidate
                break
        if new_bundle is None:
            raise UpdateError(
                f"The update zip does not contain {APP_NAME}.app."
            )
        macos_dir = os.path.join(new_bundle, "Contents", "MacOS")
        if not os.path.isdir(macos_dir):
            raise UpdateError("The update app bundle is malformed.")
        new_executable_name = APP_NAME
        if not os.path.isfile(os.path.join(macos_dir, new_executable_name)):
            candidates = [
                name for name in sorted(os.listdir(macos_dir))
                if os.path.isfile(os.path.join(macos_dir, name))
            ]
            if not candidates:
                raise UpdateError("The update app bundle has no executable.")
            new_executable_name = candidates[0]
        pid = os.getpid()
        staging = os.path.join(parent_dir, f".{os.path.basename(bundle)}.new-{pid}")
        backup = os.path.join(parent_dir, f".{os.path.basename(bundle)}.old-{pid}")
        _remove_quiet(staging)
        _remove_quiet(backup)
        shutil.copytree(new_bundle, staging, symlinks=True)
        try:
            os.replace(bundle, backup)
        except OSError as exc:
            raise UpdateError(f"Could not move the current app aside: {exc}") from exc
        try:
            os.replace(staging, bundle)
        except OSError as exc:
            try:
                os.replace(backup, bundle)
            except OSError:
                pass
            raise UpdateError(f"Could not install the new app bundle: {exc}") from exc
        shutil.rmtree(backup, ignore_errors=True)
        backup = None
        new_exe = os.path.join(bundle, "Contents", "MacOS", new_executable_name)
        return InstallResult(
            True,
            "Updated OpenAusBAS.app. Restarting OpenAusBAS.",
            action="relaunch",
            command=[new_exe],
        )
    except UpdateError as exc:
        return InstallResult(
            False,
            str(exc),
            action="fallback",
            url=fallback_url or RELEASES_URL,
        )
    finally:
        shutil.rmtree(extract_dir, ignore_errors=True)
        if staging:
            _remove_quiet(staging)
        if backup and os.path.exists(backup):
            # Only discard the backup once the replacement bundle is safely in
            # place; otherwise restore the original app.
            replaced_ok = (
                os.path.isdir(bundle)
                and os.path.exists(os.path.join(bundle, "Contents", "Info.plist"))
            )
            if replaced_ok:
                _remove_quiet(backup)
            else:
                try:
                    os.replace(backup, bundle)
                except OSError:
                    pass


# ---------------------------------------------------------------------------
# Windows


def _ps_quote(value: str) -> str:
    return "'" + str(value).replace("'", "''") + "'"


def build_windows_update_script(
    new_exe_path: str,
    target_exe_path: str,
    pid: int,
) -> str:
    """PowerShell helper that waits for exit, swaps the .exe and relaunches."""
    new_q = _ps_quote(os.path.abspath(new_exe_path))
    target_q = _ps_quote(os.path.abspath(target_exe_path))
    old_q = _ps_quote(os.path.abspath(target_exe_path) + ".old")
    pid_value = int(pid)
    return f"""$ErrorActionPreference = 'SilentlyContinue'
$new = {new_q}
$target = {target_q}
$old = {old_q}
$waitPid = {pid_value}
# Wait for the running OpenAusBAS process to exit (up to 90 seconds).
for ($i = 0; $i -lt 300; $i++) {{
    $proc = Get-Process -Id $waitPid -ErrorAction SilentlyContinue
    if (-not $proc) {{ break }}
    Start-Sleep -Milliseconds 300
}}
Start-Sleep -Milliseconds 400
$copied = $false
for ($i = 0; $i -lt 60; $i++) {{
    try {{
        if (Test-Path -LiteralPath $old) {{
            Remove-Item -LiteralPath $old -Force -ErrorAction SilentlyContinue
        }}
        if (Test-Path -LiteralPath $target) {{
            Move-Item -LiteralPath $target -Destination $old -Force -ErrorAction Stop
        }}
        Copy-Item -LiteralPath $new -Destination $target -Force -ErrorAction Stop
        $copied = $true
        break
    }} catch {{
        if (-not (Test-Path -LiteralPath $target) -and (Test-Path -LiteralPath $old)) {{
            Move-Item -LiteralPath $old -Destination $target -Force -ErrorAction SilentlyContinue
        }}
        Start-Sleep -Milliseconds 500
    }}
}}
if (-not (Test-Path -LiteralPath $target) -and (Test-Path -LiteralPath $old)) {{
    Move-Item -LiteralPath $old -Destination $target -Force -ErrorAction SilentlyContinue
}}
if (Test-Path -LiteralPath $target) {{
    Start-Process -FilePath $target
}}
if ($copied) {{
    Remove-Item -LiteralPath $new -Force -ErrorAction SilentlyContinue
    Remove-Item -LiteralPath $old -Force -ErrorAction SilentlyContinue
    $downloadDir = Split-Path -Parent $new
    if ($downloadDir -and (Test-Path -LiteralPath $downloadDir)) {{
        Remove-Item -LiteralPath $downloadDir -Recurse -Force -ErrorAction SilentlyContinue
    }}
}}
Remove-Item -LiteralPath $PSCommandPath -Force -ErrorAction SilentlyContinue
$dir = Split-Path -Parent $PSCommandPath
if ($dir -and (Test-Path -LiteralPath $dir)) {{
    Remove-Item -LiteralPath $dir -Recurse -Force -ErrorAction SilentlyContinue
}}
"""


def install_windows(
    new_exe_path: str,
    target_exe_path: Optional[str] = None,
    pid: Optional[int] = None,
    frozen: Optional[bool] = None,
    fallback_url: Optional[str] = None,
) -> InstallResult:
    """Prepare a PowerShell helper to swap the running .exe after exit."""
    if frozen is None:
        frozen = bool(getattr(sys, "frozen", False))
    if not frozen:
        return InstallResult(
            False,
            "OpenAusBAS is running from source; download the release instead.",
            action="fallback",
            url=fallback_url or RELEASES_URL,
        )
    target = os.path.abspath(target_exe_path or sys.executable)
    if not os.path.isfile(new_exe_path):
        return InstallResult(
            False,
            "The downloaded update executable is missing.",
            action="fallback",
            url=fallback_url or RELEASES_URL,
        )
    parent_dir = os.path.dirname(target)
    if not os.path.isdir(parent_dir) or not os.access(parent_dir, os.W_OK):
        return InstallResult(
            False,
            "The install folder is not writable; download the update manually.",
            action="fallback",
            url=fallback_url or RELEASES_URL,
        )
    script_dir = tempfile.mkdtemp(prefix="openausbas-update-")
    script_path = os.path.join(script_dir, "apply-update.ps1")
    script = build_windows_update_script(
        new_exe_path, target, pid if pid is not None else os.getpid()
    )
    try:
        with open(script_path, "w", encoding="utf-8-sig", newline="\r\n") as handle:
            handle.write(script)
    except OSError as exc:
        shutil.rmtree(script_dir, ignore_errors=True)
        return InstallResult(
            False,
            f"Could not prepare the Windows updater: {exc}",
            action="fallback",
            url=fallback_url or RELEASES_URL,
        )
    command = [
        "powershell",
        "-NoProfile",
        "-NonInteractive",
        "-ExecutionPolicy",
        "Bypass",
        "-WindowStyle",
        "Hidden",
        "-File",
        script_path,
    ]
    return InstallResult(
        True,
        "Update ready. OpenAusBAS will restart to finish installing.",
        action="helper",
        command=command,
    )


# ---------------------------------------------------------------------------
# Combined download + install and process launching


def download_and_install(
    asset: Optional[dict],
    fallback_url: Optional[str] = None,
    progress: Optional[Callable[[int, int], None]] = None,
    timeout: float = 60,
    frozen: Optional[bool] = None,
    executable_path: Optional[str] = None,
    target_executable: Optional[str] = None,
    platform_name: Optional[str] = None,
    pid: Optional[int] = None,
) -> InstallResult:
    """Download the chosen asset and run the platform installer."""
    fallback = fallback_url or RELEASES_URL
    if not isinstance(asset, dict) or not asset.get("browser_download_url"):
        return InstallResult(
            False,
            f"No downloadable build was found for this platform. "
            f"Open {fallback} to download one manually.",
            action="fallback",
            url=fallback,
        )
    target_os = normalize_os(platform_name or sys.platform)
    filename = os.path.basename(str(asset.get("name") or "OpenAusBAS-update"))
    if target_os == "macos" and filename.lower().endswith(".dmg"):
        return InstallResult(
            False,
            "The macOS disk image (.dmg) must be installed manually. "
            f"Open {fallback} to download OpenAusBAS.app.",
            action="fallback",
            url=fallback,
        )
    tmpdir = tempfile.mkdtemp(prefix="openausbas-download-")
    keep_tmpdir = False
    try:
        destination = os.path.join(tmpdir, filename)
        try:
            download_asset(
                str(asset.get("browser_download_url")),
                destination,
                progress=progress,
                timeout=timeout,
                expected_size=asset.get("size"),
                digest=asset.get("digest"),
            )
        except UpdateError as exc:
            return InstallResult(
                False,
                str(exc),
                action="fallback",
                url=fallback,
            )
        if target_os == "windows":
            result = install_windows(
                destination,
                target_exe_path=target_executable or executable_path,
                pid=pid,
                frozen=frozen,
                fallback_url=fallback,
            )
            keep_tmpdir = result.ok
        elif target_os == "macos":
            result = install_macos(
                destination,
                executable_path=executable_path,
                frozen=frozen,
                fallback_url=fallback,
            )
        else:
            result = install_linux(
                destination,
                executable_path=executable_path,
                frozen=frozen,
                fallback_url=fallback,
            )
        return result
    except Exception as exc:  # keep a failed update from crashing the app
        return InstallResult(
            False,
            f"Could not install the update: {exc}",
            action="fallback",
            url=fallback,
        )
    finally:
        if not keep_tmpdir:
            shutil.rmtree(tmpdir, ignore_errors=True)


def start_detached(command: Sequence[str]) -> subprocess.Popen:
    """Start a detached process (new session / no console window)."""
    if not command:
        raise ValueError("no command to start")
    kwargs = {}
    if sys.platform == "win32":
        kwargs["creationflags"] = (
            getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
            | getattr(subprocess, "CREATE_NO_WINDOW", 0)
        )
    else:
        kwargs["start_new_session"] = True
    return subprocess.Popen(list(command), **kwargs)
