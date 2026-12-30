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
* ``detect_os``/``resolve_os``/``save_device_os`` work out the operating
  system (macOS, Windows or Linux) and remember a user's manual choice in
  ``user-device.json`` next to ``config.json``.
* ``run_installer`` downloads the official install script for that system
  (``install-macos.sh``, ``install-linux.sh``, ``install-windows.ps1``),
  runs it pinned to the release tag and returns how to restart; and
  ``install_release`` chooses a packaged build when a release publishes one,
  otherwise the install script.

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

from . import __version__, paths
from .certs import ssl_context

REPO = "ThatPikaga/OpenAusBAS"
LATEST_RELEASE_URL = f"https://api.github.com/repos/{REPO}/releases/latest"
RELEASES_URL = f"https://github.com/{REPO}/releases"
USER_AGENT = f"OpenAusBAS/{__version__}"

# Systems the source installers cover, in the order shown in the picker.
KNOWN_OSES = ("macos", "windows", "linux")
OS_LABELS = {"macos": "macOS", "windows": "Windows", "linux": "Linux"}
DEVICE_FILE_NAME = "user-device.json"
INSTALL_SCRIPTS = {
    "macos": "install-macos.sh",
    "windows": "install-windows.ps1",
    "linux": "install-linux.sh",
}
INSTALL_SCRIPT_URLS = {
    os_name: f"https://raw.githubusercontent.com/{REPO}/master/packaging/{name}"
    for os_name, name in INSTALL_SCRIPTS.items()
}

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
# Platform detection, user-device.json and the installer-script update path


def detect_os(platform_name: Optional[str] = None, system: Optional[str] = None) -> Optional[str]:
    """Best-effort OS detection; ``None`` when the platform is not recognised.

    Unlike :func:`normalize_os` this never guesses ``linux`` for an unknown
    system, so the caller can ask the user instead of running the wrong
    installer script.
    """
    plat = str(platform_name if platform_name is not None else sys.platform or "")
    plat = plat.strip().lower()
    if plat.startswith("win") or plat in ("nt", "cygwin", "msys"):
        return "windows"
    if plat in ("darwin", "macos", "mac", "osx") or plat.startswith("darwin"):
        return "macos"
    if plat.startswith("linux"):
        return "linux"
    sysname = str(system if system is not None else platform.system() or "")
    sysname = sysname.strip().lower()
    if sysname == "windows":
        return "windows"
    if sysname == "darwin":
        return "macos"
    if sysname == "linux":
        return "linux"
    return None


def device_file(path: Optional[str] = None) -> str:
    """Path of ``user-device.json`` inside the OpenAusBAS config folder."""
    return path or os.path.join(paths.config_dir(), DEVICE_FILE_NAME)


def load_saved_os(path: Optional[str] = None) -> Optional[str]:
    """The OS the user picked earlier, or ``None`` if there is no valid file."""
    try:
        with open(device_file(path), encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError, TypeError):
        return None
    if not isinstance(data, dict):
        return None
    value = str(data.get("os") or "").strip().lower()
    return value if value in KNOWN_OSES else None


def save_device_os(
    os_name: str,
    path: Optional[str] = None,
    arch: Optional[str] = None,
) -> str:
    """Remember the OS the user picked so later updates do not ask again."""
    value = str(os_name or "").strip().lower()
    if value not in KNOWN_OSES:
        raise UpdateError(f"Unsupported system: {os_name!r}")
    target = device_file(path)
    data = {
        "os": value,
        "os_label": OS_LABELS[value],
        "arch": normalize_arch(arch if arch is not None else platform.machine()),
        "source": "user",
        "app_version": __version__,
    }
    try:
        os.makedirs(os.path.dirname(target), exist_ok=True)
        tmp = target + ".tmp"
        with open(tmp, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2)
            handle.write("\n")
        os.replace(tmp, target)
    except OSError as exc:
        raise UpdateError(f"Could not save {target}: {exc}") from exc
    return target


def resolve_os(
    platform_name: Optional[str] = None,
    system: Optional[str] = None,
    path: Optional[str] = None,
) -> Optional[str]:
    """Detect the OS, falling back to the saved ``user-device.json`` choice."""
    detected = detect_os(platform_name=platform_name, system=system)
    if detected:
        return detected
    return load_saved_os(path)


def select_installer_asset(release_or_assets, os_name: str) -> Optional[dict]:
    """The install-script asset attached to a release for ``os_name``."""
    filename = INSTALL_SCRIPTS.get(str(os_name or "").strip().lower())
    if not filename:
        return None
    assets = (
        release_or_assets.assets
        if isinstance(release_or_assets, Release)
        else release_or_assets
    )
    if not isinstance(assets, Iterable):
        return None
    for asset in assets:
        if isinstance(asset, dict) and str(asset.get("name") or "") == filename:
            return asset
    return None


def installer_downloads(
    os_name: str, release: Optional[Release] = None
) -> List[Tuple[str, str]]:
    """``(url, filename)`` candidates for the install script of ``os_name``.

    The script from ``master`` comes first so installer fixes reach everyone
    (it still installs the exact release through ``OPENBAS_VERSION``); the
    copy attached to the release is the fallback when the branch URL is not
    reachable.
    """
    target_os = str(os_name or "").strip().lower()
    filename = INSTALL_SCRIPTS.get(target_os)
    if not filename:
        return []
    urls = [INSTALL_SCRIPT_URLS[target_os]]
    asset = select_installer_asset(release, target_os) if release is not None else None
    if asset and asset.get("browser_download_url"):
        asset_url = str(asset["browser_download_url"])
        if asset_url not in urls:
            urls.append(asset_url)
    return [(url, filename) for url in urls]


def installer_download(
    os_name: str, release: Optional[Release] = None
) -> Optional[Tuple[str, str]]:
    """Preferred ``(url, filename)`` of the install script for ``os_name``."""
    choices = installer_downloads(os_name, release)
    return choices[0] if choices else None


def installer_command(os_name: str, script_path: str) -> List[str]:
    """Command that runs the downloaded install script for ``os_name``."""
    target_os = str(os_name or "").strip().lower()
    if target_os == "windows":
        return [
            "powershell",
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            script_path,
        ]
    return ["/bin/sh", script_path]


def installer_env(
    os_name: str,
    release: Optional[Release] = None,
    base_env: Optional[dict] = None,
) -> dict:
    """Environment for the install script, pinned to the release tag if known."""
    env = dict(os.environ if base_env is None else base_env)
    tag = getattr(release, "tag", "") if release is not None else ""
    if tag:
        env["OPENBAS_VERSION"] = tag
    return env


def relaunch_command(os_name: str, home: Optional[str] = None) -> Optional[List[str]]:
    """Command that starts the freshly installed app again, when it is known."""
    target_os = str(os_name or "").strip().lower()
    home = home or os.path.expanduser("~")
    if target_os == "windows":
        base = os.environ.get("LOCALAPPDATA") or os.path.join(home, "AppData", "Local")
        launcher = os.path.join(base, "Programs", "OpenAusBAS", "OpenAusBAS.cmd")
        if os.path.exists(launcher):
            return ["cmd", "/c", launcher]
        return None
    launcher = os.path.join(home, ".local", "bin", APP_NAME)
    if os.path.exists(launcher) and os.access(launcher, os.X_OK):
        return [launcher]
    if target_os == "macos":
        bundle = os.path.join(home, "Applications", "OpenAusBAS.app")
        if os.path.isdir(bundle):
            return ["open", bundle]
    return None


def run_installer(
    os_name: str,
    release: Optional[Release] = None,
    progress: Optional[Callable[[int, int], None]] = None,
    timeout: float = 1800,
    env: Optional[dict] = None,
    run: Callable[..., object] = subprocess.run,
    fallback_url: Optional[str] = None,
) -> InstallResult:
    """Download the official install script for ``os_name`` and run it.

    The script updates the source, virtual environment and launchers in place
    and keeps the user's data. Returns an ``InstallResult`` describing how to
    restart OpenAusBAS, or a release-page fallback when anything fails.
    """
    target_os = str(os_name or "").strip().lower()
    fallback = fallback_url or (release.html_url if release else RELEASES_URL)
    if target_os not in KNOWN_OSES:
        return InstallResult(
            False,
            f"No OpenAusBAS installer is available for {os_name!r}.",
            action="fallback",
            url=fallback,
        )
    choices = installer_downloads(target_os, release)
    if not choices:
        return InstallResult(
            False,
            f"No OpenAusBAS installer script was found for {OS_LABELS[target_os]}.",
            action="fallback",
            url=fallback,
        )
    tmpdir = tempfile.mkdtemp(prefix="openausbas-installer-")
    try:
        script_path = None
        download_error = None
        for url, filename in choices:
            candidate = os.path.join(tmpdir, filename)
            try:
                download_asset(url, candidate, progress=progress, timeout=60)
            except UpdateError as exc:
                download_error = exc
                continue
            script_path = candidate
            break
        if script_path is None:
            return InstallResult(
                False,
                f"Could not download the OpenAusBAS installer script: {download_error}",
                action="fallback",
                url=fallback,
            )
        command = installer_command(target_os, script_path)
        try:
            completed = run(
                command,
                env=installer_env(target_os, release=release, base_env=env),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                timeout=timeout,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            return InstallResult(
                False,
                f"Could not run the OpenAusBAS installer: {exc}",
                action="fallback",
                url=fallback,
            )
        output = str(getattr(completed, "stdout", "") or "").strip()
        if getattr(completed, "returncode", 1) != 0:
            tail = "\n".join(output.splitlines()[-6:])
            message = "The OpenAusBAS installer did not finish successfully."
            if tail:
                message += f"\n\n{tail}"
            message += f"\n\nYou can also install manually from {fallback}"
            return InstallResult(False, message, action="fallback", url=fallback)
        relaunch = relaunch_command(target_os)
        if relaunch:
            return InstallResult(
                True,
                f"Updated OpenAusBAS for {OS_LABELS[target_os]}. Restarting OpenAusBAS.",
                action="relaunch",
                command=relaunch,
            )
        return InstallResult(
            True,
            "Update installed. Open OpenAusBAS again from your app menu.",
            action="none",
        )
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


def install_release(
    release: Optional[Release] = None,
    os_name: Optional[str] = None,
    arch: Optional[str] = None,
    progress: Optional[Callable[[int, int], None]] = None,
    platform_name: Optional[str] = None,
    fallback_url: Optional[str] = None,
    asset: Optional[dict] = None,
    **kwargs,
) -> InstallResult:
    """Install an update for the running system.

    Uses a packaged build attached to the release when one exists (the old
    binary self-update), otherwise downloads and runs the release's official
    install script for this OS (macOS ``install-macos.sh``, Linux
    ``install-linux.sh``, Windows ``install-windows.ps1``).
    """
    fallback = fallback_url or (release.html_url if release else RELEASES_URL)
    target_os = os_name or resolve_os(platform_name=platform_name)
    if not target_os:
        return InstallResult(
            False,
            "Could not tell which operating system this device runs.",
            action="fallback",
            url=fallback,
        )
    if release is not None and asset is None:
        asset = select_asset(release, target_os, arch or platform.machine())
    if asset:
        return download_and_install(
            asset, fallback_url=fallback, progress=progress, **kwargs
        )
    return run_installer(
        target_os, release=release, progress=progress, fallback_url=fallback
    )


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
            f" No packaged build is published for {target_os}/{target_arch}; "
            "the official installer script will update OpenAusBAS in place."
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
