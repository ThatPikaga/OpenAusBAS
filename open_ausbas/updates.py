"""Update checking and self-installation for OpenAusBAS.

This module contains only pure Python logic (no Qt imports) so it can be
unit-tested without a display and reused by the CLI or UI.  It talks to the
public GitHub Releases API for ``ThatPikaga/OpenAusBAS``:

* ``check_for_update`` fetches the latest release, compares its tag with the
  running ``__version__`` and picks the asset for the current OS/architecture.
* ``download_asset`` downloads an asset with progress callbacks and optional
  size/SHA-256 verification; ``fetch_release_checksums`` reads the release's
  ``SHA256SUMS.txt`` (falling back to GitHub asset digests) and unverified new
  packages are refused.
* ``install_linux``/``install_linux_appimage``/``install_linux_package``/
  ``install_linux_flatpak``, ``install_windows``/``install_windows_msi``/
  ``install_windows_portable``, ``install_macos``/``install_macos_dmg`` and
  ``install_freebsd_pkg``/``install_freebsd_tar`` install the downloaded
  artifact and return an ``InstallResult`` describing how to relaunch (or a
  release-page fallback when self-replacement is not safe).
* ``detect_os``/``resolve_os``/``save_device_os`` work out the operating
  system (macOS, Windows, Linux or FreeBSD) and remember a user's manual choice
  in ``user-device.json`` next to ``config.json``.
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
import shlex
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

# Systems the updater knows about, in the order shown in the picker.
KNOWN_OSES = ("macos", "windows", "linux", "freebsd")
OS_LABELS = {
    "macos": "macOS",
    "windows": "Windows",
    "linux": "Linux",
    "freebsd": "FreeBSD",
}
DEVICE_FILE_NAME = "user-device.json"
SHA256SUMS_NAME = "SHA256SUMS.txt"
FLATPAK_APP_ID = "org.openausbas.OpenAusBAS"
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
    if value == "freebsd" or value.startswith("freebsd"):
        return "freebsd"
    return "linux"


def normalize_arch(machine: Optional[str] = None) -> str:
    value = (machine or platform.machine() or "").strip().lower().replace("-", "_")
    if value in ("x86_64", "amd64", "x64", "x86-64"):
        return "x86_64"
    if value in ("arm64", "aarch64", "armv8l", "arm64e", "armv8"):
        return "arm64"
    return value


def asset_name(os_name: str, arch: str) -> str:
    """Legacy (pre-versioned) asset name for a platform."""
    target_os = normalize_os(os_name)
    target_arch = normalize_arch(arch)
    if target_os == "windows":
        return f"{APP_NAME}-Windows-{target_arch}.exe"
    if target_os == "macos":
        return f"{APP_NAME}-macOS-{target_arch}.zip"
    if target_os == "freebsd":
        return f"{APP_NAME}-FreeBSD-{target_arch}.tar.gz"
    return f"{APP_NAME}-Linux-{target_arch}.tar.gz"


def expected_asset_names(os_name: str, arch: str) -> List[str]:
    """All legacy asset names for a platform, in preference order.

    macOS old releases self-update from the ``.zip`` (which contains
    ``OpenAusBAS.app``); the old unversioned ``.dmg`` is a manual download.
    """
    target_os = normalize_os(os_name)
    target_arch = normalize_arch(arch)
    if target_os == "macos":
        return [
            f"{APP_NAME}-macOS-{target_arch}.zip",
            f"{APP_NAME}-macOS-{target_arch}.dmg",
        ]
    return [asset_name(target_os, target_arch)]


# Modern release asset names:
#   OpenAusBAS-<version>-windows-x64.msi
#   OpenAusBAS-<version>-windows-arm64-portable.zip
#   OpenAusBAS-<version>-macos-aarch64.dmg
#   OpenAusBAS-<version>-linux-x86_64.AppImage / .deb / .rpm / .flatpak / .tar.gz
#   OpenAusBAS-<version>-freebsd-x86_64.pkg / .tar.gz
PACKAGE_KINDS = (
    "msi",
    "portable-zip",
    "exe",
    "dmg",
    "zip",
    "appimage",
    "deb",
    "rpm",
    "flatpak",
    "tar.gz",
    "pkg",
)

_KIND_ALIASES = {
    "appimage": "appimage",
    "deb": "deb",
    "rpm": "rpm",
    "flatpak": "flatpak",
    "tar.gz": "tar.gz",
    "tarball": "tar.gz",
    "tgz": "tar.gz",
    "msi": "msi",
    "portable-zip": "portable-zip",
    "portable_zip": "portable-zip",
    "portablezip": "portable-zip",
    "portable": "portable-zip",
    "exe": "exe",
    "dmg": "dmg",
    "zip": "zip",
    "pkg": "pkg",
    "freebsd-pkg": "pkg",
}

_MODERN_ASSET_RE = re.compile(
    r"^OpenAusBAS-(?P<version>.+?)-"
    r"(?P<os>windows|macos|linux|freebsd)-"
    r"(?P<arch>x64|arm64|x86_64|aarch64)"
    r"(?P<portable>-portable)?"
    r"(?P<ext>\.AppImage|\.tar\.gz|\.deb|\.rpm|\.flatpak|\.msi|\.dmg|\.zip|\.pkg|\.exe)$"
)

_EXT_KINDS = {
    ".AppImage": "appimage",
    ".deb": "deb",
    ".rpm": "rpm",
    ".flatpak": "flatpak",
    ".tar.gz": "tar.gz",
    ".tgz": "tar.gz",
    ".msi": "msi",
    ".dmg": "dmg",
    ".zip": "zip",
    ".pkg": "pkg",
    ".exe": "exe",
}


def normalize_package_kind(kind: Optional[str]) -> Optional[str]:
    if kind is None:
        return None
    value = str(kind).strip().lower()
    if value.endswith(".tar.gz"):
        return "tar.gz"
    return _KIND_ALIASES.get(value, value)


def _modern_arch(os_name: str, arch: str) -> str:
    target_os = normalize_os(os_name)
    value = normalize_arch(arch)
    if target_os == "windows":
        return "x64" if value == "x86_64" else value
    if value == "arm64":
        return "aarch64"
    return value


def _normalize_modern_arch(value: str) -> str:
    value = str(value or "").strip().lower()
    if value in ("x64", "x86_64", "amd64"):
        return "x86_64"
    if value in ("arm64", "aarch64"):
        return "arm64"
    return value


def _clean_version(version: Optional[str]) -> str:
    value = str(version or "").strip()
    if value[:1] in ("v", "V"):
        value = value[1:]
    return value


def build_asset_name(version: str, os_name: str, arch: str, kind: str) -> str:
    """Build the modern release asset name for a version/OS/arch/format."""
    target_os = normalize_os(os_name)
    target_kind = normalize_package_kind(kind) or str(kind)
    target_arch = _modern_arch(target_os, arch)
    ver = _clean_version(version)
    base = f"{APP_NAME}-{ver}-{target_os}-{target_arch}"
    if target_os == "windows" and target_kind == "portable-zip":
        return f"{base}-portable.zip"
    extensions = {
        "appimage": ".AppImage",
        "deb": ".deb",
        "rpm": ".rpm",
        "flatpak": ".flatpak",
        "tar.gz": ".tar.gz",
        "msi": ".msi",
        "dmg": ".dmg",
        "zip": ".zip",
        "pkg": ".pkg",
        "exe": ".exe",
    }
    if target_kind not in extensions:
        raise ValueError(f"unsupported package kind: {kind!r}")
    return f"{base}{extensions[target_kind]}"


def parse_modern_asset_name(name: str) -> Optional[dict]:
    """Parse a modern release asset name, or return None for legacy/other files."""
    match = _MODERN_ASSET_RE.match(str(name or ""))
    if not match:
        return None
    ext = match.group("ext")
    kind = _EXT_KINDS.get(ext)
    if kind is None:
        return None
    if kind == "zip" and (match.group("portable") or match.group("os") == "windows"):
        kind = "portable-zip"
    return {
        "name": str(name),
        "version": match.group("version"),
        "os": match.group("os"),
        "arch": _normalize_modern_arch(match.group("arch")),
        "kind": kind,
        "portable": bool(match.group("portable")),
    }


def is_modern_asset_name(name: str) -> bool:
    return parse_modern_asset_name(name) is not None


def asset_format(name: str) -> Optional[str]:
    """Return the package format inferred from an asset filename."""
    value = str(name or "")
    info = parse_modern_asset_name(value)
    if info is not None:
        return info["kind"]
    lower = value.lower()
    if lower.endswith(".tar.gz") or lower.endswith(".tgz"):
        return "tar.gz"
    if lower.endswith(".appimage"):
        return "appimage"
    if lower.endswith(".flatpak"):
        return "flatpak"
    if lower.endswith(".deb"):
        return "deb"
    if lower.endswith(".rpm"):
        return "rpm"
    if lower.endswith(".msi"):
        return "msi"
    if lower.endswith(".dmg"):
        return "dmg"
    if lower.endswith(".pkg"):
        return "pkg"
    if lower.endswith(".zip"):
        if "portable" in lower:
            return "portable-zip"
        return "zip"
    if lower.endswith(".exe"):
        return "exe"
    return None


def is_legacy_asset_name(name: str) -> bool:
    return asset_format(name) is not None and not is_modern_asset_name(name)


def _legacy_asset_names(os_name: str, arch: str) -> List[str]:
    target_os = normalize_os(os_name)
    target_arch = normalize_arch(arch)
    if target_os == "windows":
        variants = ["arm64", "aarch64"] if target_arch == "arm64" else [target_arch]
        return [f"{APP_NAME}-Windows-{value}.exe" for value in variants]
    if target_os == "macos":
        variants = ["arm64", "aarch64"] if target_arch == "arm64" else [target_arch]
        return [f"{APP_NAME}-macOS-{value}.zip" for value in variants]
    if target_os == "freebsd":
        variants = ["arm64", "aarch64"] if target_arch == "arm64" else [target_arch]
        return [f"{APP_NAME}-FreeBSD-{value}.tar.gz" for value in variants]
    variants = ["arm64", "aarch64"] if target_arch == "arm64" else [target_arch]
    return [f"{APP_NAME}-Linux-{value}.tar.gz" for value in variants]


def preferred_package_kinds(
    os_name: str, install_kind: Optional[str] = None
) -> List[str]:
    """Package kinds to try for an OS, best first, given a detected install kind."""
    target_os = normalize_os(os_name)
    defaults = {
        "windows": ["msi", "portable-zip", "exe"],
        "macos": ["dmg", "zip"],
        "linux": ["appimage", "deb", "rpm", "flatpak", "tar.gz"],
        "freebsd": ["pkg", "tar.gz"],
    }
    kinds = defaults.get(target_os, [])
    kind = normalize_package_kind(install_kind)
    if not kind:
        return list(kinds)
    if target_os == "linux":
        if kind == "flatpak":
            # A sandboxed Flatpak with no host Flatpak can still use a tarball.
            return ["flatpak", "tar.gz"]
        return [kind] if kind in kinds else list(kinds)
    if target_os == "macos":
        if kind in ("dmg", "zip"):
            return [kind] + [other for other in ("dmg", "zip") if other != kind]
        return list(kinds)
    if target_os == "windows":
        if kind == "msi":
            return ["msi", "portable-zip"]
        if kind == "portable-zip":
            return ["portable-zip", "exe"]
        if kind == "exe":
            return ["exe", "portable-zip", "msi"]
        return list(kinds)
    if target_os == "freebsd":
        if kind == "pkg":
            return ["pkg", "tar.gz"]
        if kind == "tar.gz":
            return ["tar.gz"]
        return list(kinds)
    return [kind] if kind in kinds else list(kinds)


def _assets_sequence(release_or_assets) -> list:
    if isinstance(release_or_assets, Release):
        return list(release_or_assets.assets or [])
    if isinstance(release_or_assets, Iterable):
        return [a for a in release_or_assets if isinstance(a, dict)]
    return []


def release_has_packages(release_or_assets, os_name: str) -> bool:
    """Whether the release publishes any packaged build for ``os_name``."""
    target_os = normalize_os(os_name)
    for item in _assets_sequence(release_or_assets):
        name = str(item.get("name") or "")
        info = parse_modern_asset_name(name)
        if info is not None:
            if info["os"] == target_os:
                return True
            continue
        lower = name.lower()
        if target_os == "windows" and lower.startswith("openausbas-windows-") and lower.endswith(".exe"):
            return True
        if target_os == "macos" and lower.startswith("openausbas-macos-") and lower.endswith((".zip", ".dmg")):
            return True
        if target_os == "linux" and lower.startswith("openausbas-linux-") and lower.endswith(".tar.gz"):
            return True
        if target_os == "freebsd" and lower.startswith("openausbas-freebsd-") and lower.endswith(".tar.gz"):
            return True
    return False


def select_asset(
    release_or_assets,
    os_name: Optional[str] = None,
    arch: Optional[str] = None,
    install_kind: Optional[str] = None,
    version: Optional[str] = None,
) -> Optional[dict]:
    """Pick the matching release asset dict, or None if there is no build.

    Modern versioned assets are preferred in the format for how this copy is
    installed.  Legacy asset names are used as a fallback for old releases.
    """
    if isinstance(release_or_assets, Release):
        assets = list(release_or_assets.assets or [])
        release_version = release_or_assets.version
    else:
        assets = _assets_sequence(release_or_assets)
        release_version = None
    if version is not None:
        release_version = version
    target_os = normalize_os(os_name)
    target_arch = normalize_arch(arch)
    by_name = {}
    for item in assets:
        name = str(item.get("name") or "")
        if name:
            by_name[name] = item

    modern_by_kind = {}
    modern_for_os = False
    wanted_version = _clean_version(release_version) if release_version else ""
    for item in assets:
        name = str(item.get("name") or "")
        info = parse_modern_asset_name(name)
        if info is None or info["os"] != target_os:
            continue
        if wanted_version and _clean_version(info["version"]) != wanted_version:
            continue
        modern_for_os = True
        if info["arch"] != target_arch:
            continue
        modern_by_kind.setdefault(info["kind"], item)

    if modern_for_os:
        for kind in preferred_package_kinds(target_os, install_kind):
            if kind in modern_by_kind:
                return modern_by_kind[kind]
        return None

    for name in _legacy_asset_names(target_os, target_arch):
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
    if plat == "freebsd" or plat.startswith("freebsd"):
        return "freebsd"
    sysname = str(system if system is not None else platform.system() or "")
    sysname = sysname.strip().lower()
    if sysname == "windows":
        return "windows"
    if sysname == "darwin":
        return "macos"
    if sysname == "linux":
        return "linux"
    if sysname == "freebsd":
        return "freebsd"
    return None


_DEBIAN_FAMILY = {
    "debian", "ubuntu", "linuxmint", "mint", "pop", "pop_os", "elementary",
    "kali", "raspbian", "devuan", "parrot", "zorin", "neon", "deepin", "mx",
    "antix", "pureos", "endeavouros-debian", "tails", "proxmox",
}
_RPM_FAMILY = {
    "fedora", "rhel", "centos", "rocky", "almalinux", "ol", "oracle",
    "opensuse", "opensuse-leap", "opensuse-tumbleweed", "suse", "sled", "sles",
    "mageia", "amazon", "amzn", "nobara", "bazzite", "qubes", "azurelinux",
}


def parse_os_release(text: str) -> dict:
    """Parse ``/etc/os-release`` style ``KEY=value`` lines."""
    data = {}
    for raw_line in str(text or "").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        if key:
            data[key] = value
    return data


def linux_package_format(
    os_release_text: Optional[str] = None,
    os_release_path: Optional[str] = None,
) -> Optional[str]:
    """Return ``"deb"`` or ``"rpm"`` for the Linux distribution, if known."""
    text = os_release_text
    if text is None:
        paths_to_try = []
        if os_release_path:
            paths_to_try.append(os_release_path)
        else:
            paths_to_try.extend(("/etc/os-release", "/usr/lib/os-release"))
        for candidate in paths_to_try:
            try:
                with open(candidate, encoding="utf-8", errors="replace") as handle:
                    text = handle.read()
                break
            except OSError:
                continue
    if not text:
        return None
    info = parse_os_release(text)
    identifiers = [info.get("ID", "").strip().lower()]
    identifiers.extend(
        token.strip().lower()
        for token in str(info.get("ID_LIKE") or "").split()
        if token.strip()
    )
    if any(value in _DEBIAN_FAMILY or value.startswith("debian") or value.startswith("ubuntu") for value in identifiers):
        return "deb"
    if any(value in _RPM_FAMILY or value.startswith("fedora") or value.startswith("rhel") for value in identifiers):
        return "rpm"
    return None


def is_flatpak_sandbox(
    environ: Optional[dict] = None,
    info_path: str = "/.flatpak-info",
) -> bool:
    """Whether this process runs inside a Flatpak sandbox."""
    env = os.environ if environ is None else environ
    if str(env.get("FLATPAK_ID") or "").strip():
        return True
    try:
        return os.path.exists(info_path)
    except OSError:
        return False


def detect_windows_per_user(
    executable_path: Optional[str] = None,
    environ: Optional[dict] = None,
) -> bool:
    """Best-effort per-user Windows install detection."""
    env = os.environ if environ is None else environ
    if str(env.get("OPENBAS_PER_USER") or "").strip().lower() in ("1", "true", "yes"):
        return True
    target = str(executable_path or sys.executable or "").replace("\\", "/").lower()
    local = str(env.get("LOCALAPPDATA") or "").replace("\\", "/").lower()
    if local and target.startswith(local):
        return True
    if "/appdata/local/" in target:
        return True
    return False


def detect_install_kind(
    os_name: Optional[str] = None,
    arch: Optional[str] = None,
    executable_path: Optional[str] = None,
    environ: Optional[dict] = None,
    os_release_text: Optional[str] = None,
    os_release_path: Optional[str] = None,
    flatpak_sandbox: Optional[bool] = None,
) -> str:
    """Best-effort detection of how the running OpenAusBAS copy was installed."""
    env = dict(os.environ if environ is None else environ)
    target_os = detect_os(platform_name=os_name, system=os_name) or normalize_os(
        os_name or sys.platform
    )
    exe = str(executable_path or sys.executable or "")
    exe_lower = exe.replace("\\", "/").lower()
    if target_os == "windows":
        if "portable" in exe_lower or env.get("PORTABLE_EXECUTABLE_DIR"):
            return "portable-zip"
        return "msi"
    if target_os == "macos":
        if find_app_bundle(exe):
            return "dmg"
        return "zip"
    if target_os == "freebsd":
        if "/home/" in exe_lower or "/usr/home/" in exe_lower or "/.local/" in exe_lower:
            return "tar.gz"
        return "pkg"
    # Linux (also the fallback for an unknown OS).
    sandboxed = (
        flatpak_sandbox
        if flatpak_sandbox is not None
        else is_flatpak_sandbox(environ=env)
    )
    if sandboxed:
        return "flatpak"
    if str(env.get("APPIMAGE") or "").strip() or exe_lower.endswith(".appimage"):
        return "appimage"
    if exe_lower.startswith("/tmp/.mount_") and env.get("APPDIR"):
        return "appimage"
    distro_kind = linux_package_format(
        os_release_text=os_release_text,
        os_release_path=os_release_path,
    )
    if distro_kind:
        return distro_kind
    return "tar.gz"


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
    if target_os == "freebsd":
        for launcher in ("/usr/local/bin/OpenAusBAS", "/usr/bin/OpenAusBAS"):
            if os.path.exists(launcher) and os.access(launcher, os.X_OK):
                return [launcher]
    return None


def run_installer(
    os_name: str,
    release: Optional[Release] = None,
    progress: Optional[Callable[[int, int], None]] = None,
    timeout: float = 1800,
    env: Optional[dict] = None,
    run: Optional[Callable[..., object]] = None,
    fallback_url: Optional[str] = None,
) -> InstallResult:
    """Download the official install script for ``os_name`` and run it.

    The script updates the source, virtual environment and launchers in place
    and keeps the user's data. Returns an ``InstallResult`` describing how to
    restart OpenAusBAS, or a release-page fallback when anything fails.
    """
    target_os = str(os_name or "").strip().lower()
    runner = subprocess.run if run is None else run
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
            completed = runner(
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
    install_kind: Optional[str] = None,
    on_status: Optional[Callable[[str], None]] = None,
    checksums: Optional[dict] = None,
    **kwargs,
) -> InstallResult:
    """Install an update for the running system.

    Uses a packaged build attached to the release when one exists, picking the
    format for how the running copy was installed and verifying it against the
    release's ``SHA256SUMS.txt`` (or GitHub asset digests).  When the release
    has no matching package (for example an old script-only release), downloads
    and runs the release's official install script for this OS.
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
    target_os = normalize_os(target_os)
    target_arch = arch or platform.machine()
    kind = install_kind
    if kind is None:
        kind = detect_install_kind(
            target_os,
            arch=target_arch,
            executable_path=kwargs.get("executable_path"),
            environ=kwargs.get("environ"),
        )
    if release is not None and asset is None:
        asset = select_asset(
            release, target_os, target_arch, install_kind=kind
        )
    if asset:
        call_kwargs = dict(kwargs)
        call_kwargs.setdefault("release", release)
        call_kwargs.setdefault("install_kind", kind)
        if checksums is not None:
            call_kwargs.setdefault("checksums", checksums)
        if on_status is not None:
            call_kwargs.setdefault("on_status", on_status)
        return download_and_install(
            asset, fallback_url=fallback, progress=progress, **call_kwargs
        )
    if release is not None and release_has_packages(release, target_os):
        return InstallResult(
            False,
            f"The {OS_LABELS.get(target_os, target_os)} build published in "
            f"this release does not match how OpenAusBAS is installed here. "
            f"Download it manually from {fallback}.",
            action="fallback",
            url=fallback,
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
    install_kind: Optional[str] = None,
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

    kind = install_kind or detect_install_kind(target_os, target_arch)
    asset = select_asset(release, target_os, target_arch, install_kind=kind)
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
# Checksums (SHA256SUMS.txt and GitHub asset digests)

_HEX64_RE = re.compile(r"^[0-9a-fA-F]{64}$")


def normalize_sha256(value) -> Optional[str]:
    """Return lowercase 64-char hex SHA-256 from ``sha256:<hex>`` or bare hex."""
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    if text.lower().startswith("sha256:"):
        text = text.split(":", 1)[1].strip()
    if _HEX64_RE.match(text):
        return text.lower()
    return None


def parse_sha256sums(text: str) -> dict:
    """Parse ``sha256sum`` output (``<hex>  <filename>`` / ``<hex> *<filename>``).

    Blank lines, comments and malformed lines are ignored.
    """
    checksums = {}
    for raw_line in str(text or "").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split(None, 1)
        if len(parts) != 2:
            continue
        digest, name = parts[0], parts[1].strip()
        if not _HEX64_RE.match(digest):
            continue
        if name.startswith("*"):
            name = name[1:]
        if name.startswith("./"):
            name = name[2:]
        if (
            not name
            or name in (".", "..")
            or "/" in name
            or "\\" in name
            or any(ch in name for ch in ("\x00", "\r", "\n"))
        ):
            continue
        checksums[name] = digest.lower()
    return checksums


def select_checksum_asset(release_or_assets) -> Optional[dict]:
    """The release's ``SHA256SUMS.txt`` asset dict, if attached."""
    for item in _assets_sequence(release_or_assets):
        name = str(item.get("name") or "")
        if name == SHA256SUMS_NAME or name.lower() == SHA256SUMS_NAME.lower():
            return item
    return None


def fetch_release_checksums(
    release_or_assets,
    timeout: float = 30,
) -> dict:
    """Fetch and parse ``SHA256SUMS.txt`` and fall back to asset digests.

    Returns a mapping of asset filename -> lowercase SHA-256 hex digest.
    Raises :class:`UpdateError` if a published ``SHA256SUMS.txt`` cannot be
    downloaded.
    """
    if release_or_assets is None:
        return {}
    assets = _assets_sequence(release_or_assets)
    checksums = {}
    sums_asset = select_checksum_asset(assets)
    if sums_asset is not None:
        url = str(sums_asset.get("browser_download_url") or "")
        if not url:
            raise UpdateError(
                f"{SHA256SUMS_NAME} has no download URL in this release."
            )
        tmpdir = tempfile.mkdtemp(prefix="openausbas-sums-")
        try:
            path = os.path.join(tmpdir, SHA256SUMS_NAME)
            try:
                download_asset(url, path, timeout=timeout)
            except UpdateError as exc:
                raise UpdateError(
                    f"Could not download {SHA256SUMS_NAME}: {exc}"
                ) from exc
            try:
                with open(path, encoding="utf-8", errors="replace") as handle:
                    text = handle.read()
            except OSError as exc:
                raise UpdateError(
                    f"Could not read {SHA256SUMS_NAME}: {exc}"
                ) from exc
            checksums.update(parse_sha256sums(text))
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)
    for item in assets:
        name = str(item.get("name") or "")
        digest = normalize_sha256(item.get("digest"))
        if name and digest:
            checksums.setdefault(name, digest)
    return checksums


def release_has_checksums(release_or_assets) -> bool:
    """Whether the release publishes SHA256SUMS.txt or any asset digest."""
    if release_or_assets is None:
        return False
    assets = _assets_sequence(release_or_assets)
    if select_checksum_asset(assets) is not None:
        return True
    return any(normalize_sha256(item.get("digest")) for item in assets)


def sha256_file(path: str, chunk_size: int = 65536) -> str:
    hasher = hashlib.sha256()
    with open(path, "rb") as handle:
        while True:
            chunk = handle.read(chunk_size)
            if not chunk:
                break
            hasher.update(chunk)
    return hasher.hexdigest()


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
            expected = normalize_sha256(digest)
            if expected is None:
                raise UpdateError("Unsupported or malformed SHA-256 digest.")
            actual = hasher.hexdigest()
            if actual.lower() != expected:
                raise UpdateError(
                    "Downloaded file failed SHA-256 verification "
                    "(checksum mismatch)."
                )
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


def _elevator_command(which_fn, names=("pkexec", "doas")) -> Optional[str]:
    for name in names:
        try:
            found = which_fn(name)
        except Exception:
            found = None
        if found:
            return str(found)
    return None


def _relaunch_for_package(
    executable_path: Optional[str],
    candidates: Sequence[str],
) -> List[str]:
    if executable_path:
        return [executable_path]
    for candidate in candidates:
        try:
            if (
                candidate
                and os.path.isfile(candidate)
                and os.access(candidate, os.X_OK)
            ):
                return [candidate]
        except OSError:
            continue
    return [APP_NAME]


def _install_command_result(
    completed,
    label: str,
    fallback: str,
    relaunch: List[str],
    success_message: str,
) -> InstallResult:
    output = str(getattr(completed, "stdout", "") or "").strip()
    code = getattr(completed, "returncode", 1)
    if code != 0:
        tail = "\n".join(output.splitlines()[-6:])
        if code == 126:
            reason = "permission was cancelled"
        elif code == 127:
            reason = (
                "permission was refused or no polkit authentication agent "
                "is available"
            )
        else:
            reason = f"the installer exited with code {code}"
        message = f"Could not install the {label}: {reason}."
        if tail:
            message += f"\n\n{tail}"
        message += f"\n\nYou can install it manually from {fallback}"
        return InstallResult(False, message, action="fallback", url=fallback)
    return InstallResult(
        True,
        success_message,
        action="relaunch",
        command=relaunch,
    )


def install_linux_appimage(
    appimage_path: str,
    executable_path: Optional[str] = None,
    frozen: Optional[bool] = None,
    fallback_url: Optional[str] = None,
    environ: Optional[dict] = None,
) -> InstallResult:
    """Atomically replace the running AppImage and keep it executable."""
    fallback = fallback_url or RELEASES_URL
    if frozen is None:
        frozen = bool(getattr(sys, "frozen", False))
    if not frozen:
        return InstallResult(
            False,
            "OpenAusBAS is running from source; download the release instead.",
            action="fallback",
            url=fallback,
        )
    env = os.environ if environ is None else environ
    explicit = str(executable_path or "")
    env_appimage = str(env.get("APPIMAGE") or "").strip()
    if explicit.lower().endswith(".appimage"):
        target = os.path.abspath(explicit)
    elif env_appimage:
        target = os.path.abspath(env_appimage)
    elif explicit:
        target = os.path.abspath(explicit)
    else:
        target = os.path.abspath(sys.executable)
    if not os.path.isfile(appimage_path):
        return InstallResult(
            False,
            "The downloaded AppImage is missing.",
            action="fallback",
            url=fallback,
        )
    parent = os.path.dirname(target)
    if not os.path.isdir(parent) or not os.access(parent, os.W_OK):
        return InstallResult(
            False,
            f"The folder containing {target} is not writable; download the "
            f"AppImage manually from {fallback}",
            action="fallback",
            url=fallback,
        )
    staged = os.path.join(parent, f".{os.path.basename(target)}.new-{os.getpid()}")
    try:
        _remove_quiet(staged)
        shutil.copy2(appimage_path, staged)
        os.chmod(staged, 0o755)
        os.replace(staged, target)
    except OSError as exc:
        _remove_quiet(staged)
        return InstallResult(
            False,
            f"Could not replace the AppImage: {exc}\n\nDownload it manually "
            f"from {fallback}",
            action="fallback",
            url=fallback,
        )
    return InstallResult(
        True,
        "Updated the OpenAusBAS AppImage. Restarting OpenAusBAS.",
        action="relaunch",
        command=[target],
    )


def build_linux_package_command(
    package_path: str,
    kind: Optional[str] = None,
    elevator: str = "pkexec",
) -> List[str]:
    """Build the single-elevation shell command that installs a .deb or .rpm."""
    target_kind = normalize_package_kind(kind) or asset_format(package_path)
    quoted = shlex.quote(os.path.abspath(package_path))
    if target_kind == "deb":
        script = (
            "DEBIAN_FRONTEND=noninteractive apt-get install -y "
            f"--allow-downgrades --reinstall {quoted} || dpkg -i {quoted}"
        )
    elif target_kind == "rpm":
        script = (
            f"dnf install -y {quoted} || rpm -Uvh --replacepkgs {quoted}"
        )
    else:
        raise ValueError(f"not a Linux system package: {kind!r}")
    return [elevator, "/bin/sh", "-c", script]


def install_linux_package(
    package_path: str,
    kind: Optional[str] = None,
    executable_path: Optional[str] = None,
    frozen: Optional[bool] = None,
    fallback_url: Optional[str] = None,
    run: Optional[Callable[..., object]] = None,
    which: Optional[Callable[[str], Optional[str]]] = None,
    timeout: float = 1800,
) -> InstallResult:
    """Install a downloaded .deb or .rpm through one pkexec prompt."""
    fallback = fallback_url or RELEASES_URL
    if frozen is None:
        frozen = bool(getattr(sys, "frozen", False))
    if not frozen:
        return InstallResult(
            False,
            "OpenAusBAS is running from source; download the release instead.",
            action="fallback",
            url=fallback,
        )
    target_kind = normalize_package_kind(kind) or asset_format(package_path)
    if target_kind not in ("deb", "rpm"):
        return InstallResult(
            False,
            f"Unsupported Linux package format: {package_path}",
            action="fallback",
            url=fallback,
        )
    if not os.path.isfile(package_path):
        return InstallResult(
            False,
            "The downloaded Linux package is missing.",
            action="fallback",
            url=fallback,
        )
    runner = subprocess.run if run is None else run
    which_fn = shutil.which if which is None else which
    elevator = _elevator_command(which_fn, ("pkexec",))
    if elevator is None:
        return InstallResult(
            False,
            "Installing the system package needs polkit (pkexec), which was "
            f"not found. Download and install it manually from {fallback}",
            action="fallback",
            url=fallback,
        )
    command = build_linux_package_command(
        package_path, target_kind, elevator=elevator
    )
    try:
        completed = runner(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=timeout,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return InstallResult(
            False,
            f"Could not run the system package installer: {exc}\n\n"
            f"You can install it manually from {fallback}",
            action="fallback",
            url=fallback,
        )
    relaunch = _relaunch_for_package(
        executable_path,
        (
            "/usr/bin/OpenAusBAS",
            "/usr/local/bin/OpenAusBAS",
            "/opt/openausbas/OpenAusBAS",
            "/opt/OpenAusBAS/OpenAusBAS",
            os.path.join(os.path.expanduser("~"), ".local", "bin", APP_NAME),
        ),
    )
    return _install_command_result(
        completed,
        f".{target_kind} package",
        fallback,
        relaunch,
        f"Installed the OpenAusBAS .{target_kind} package. "
        "Restarting OpenAusBAS.",
    )


def build_flatpak_install_command(
    bundle_path: str,
    flatpak_program: str = "flatpak",
    sandboxed: bool = False,
) -> List[str]:
    """Build the flatpak command that installs a local bundle per user."""
    prefix = (
        ["flatpak-spawn", "--host", "flatpak"]
        if sandboxed
        else [flatpak_program]
    )
    return prefix + [
        "install",
        "--user",
        "--reinstall",
        "-y",
        "--bundle",
        os.path.abspath(bundle_path),
    ]


def flatpak_relaunch_command(
    app_id: str = FLATPAK_APP_ID, sandboxed: bool = False
) -> List[str]:
    if sandboxed:
        return ["flatpak-spawn", "--host", "flatpak", "run", app_id]
    return ["flatpak", "run", app_id]


def install_linux_flatpak(
    bundle_path: str,
    executable_path: Optional[str] = None,
    frozen: Optional[bool] = None,
    fallback_url: Optional[str] = None,
    run: Optional[Callable[..., object]] = None,
    which: Optional[Callable[[str], Optional[str]]] = None,
    environ: Optional[dict] = None,
    sandboxed: Optional[bool] = None,
    timeout: float = 1800,
) -> InstallResult:
    """Install a downloaded .flatpak bundle (per-user) and relaunch it."""
    fallback = fallback_url or RELEASES_URL
    if frozen is None:
        frozen = bool(getattr(sys, "frozen", False))
    if not frozen:
        return InstallResult(
            False,
            "OpenAusBAS is running from source; download the release instead.",
            action="fallback",
            url=fallback,
        )
    env = os.environ if environ is None else environ
    runner = subprocess.run if run is None else run
    which_fn = shutil.which if which is None else which
    in_sandbox = (
        bool(sandboxed) if sandboxed is not None else is_flatpak_sandbox(environ=env)
    )
    if not os.path.isfile(bundle_path):
        return InstallResult(
            False,
            "The downloaded Flatpak bundle is missing.",
            action="fallback",
            url=fallback,
        )
    if in_sandbox:
        if which_fn("flatpak-spawn") is None:
            return InstallResult(
                False,
                "Could not reach Flatpak on the host (flatpak-spawn is not "
                f"available). Download the bundle manually from {fallback}",
                action="fallback",
                url=fallback,
            )
    elif which_fn("flatpak") is None:
        return InstallResult(
            False,
            f"Flatpak is not installed. Download the bundle manually from {fallback}",
            action="fallback",
            url=fallback,
        )
    command = build_flatpak_install_command(bundle_path, sandboxed=in_sandbox)
    try:
        completed = runner(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=timeout,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return InstallResult(
            False,
            f"Could not run Flatpak: {exc}\n\nYou can install it manually "
            f"from {fallback}",
            action="fallback",
            url=fallback,
        )
    relaunch = flatpak_relaunch_command(sandboxed=in_sandbox)
    return _install_command_result(
        completed,
        "Flatpak bundle",
        fallback,
        relaunch,
        "Installed the OpenAusBAS Flatpak bundle. Restarting OpenAusBAS.",
    )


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


def _swap_app_bundle(new_bundle: str, bundle: str, parent_dir: str) -> str:
    """Copy and atomically swap a new .app bundle into place."""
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
    try:
        try:
            shutil.copytree(new_bundle, staging, symlinks=True)
        except OSError as exc:
            raise UpdateError(f"Could not copy the new app bundle: {exc}") from exc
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
        return os.path.join(bundle, "Contents", "MacOS", new_executable_name)
    finally:
        _remove_quiet(staging)
        if backup and os.path.exists(backup):
            if os.path.isdir(bundle):
                _remove_quiet(backup)
            else:
                try:
                    os.replace(backup, bundle)
                except OSError:
                    pass


def install_macos_dmg(
    dmg_path: str,
    executable_path: Optional[str] = None,
    frozen: Optional[bool] = None,
    fallback_url: Optional[str] = None,
    run: Optional[Callable[..., object]] = None,
    timeout: float = 600,
) -> InstallResult:
    """Mount a .dmg, atomically replace the .app bundle, detach and relaunch."""
    fallback = fallback_url or RELEASES_URL
    runner = subprocess.run if run is None else run
    exe = executable_path or sys.executable
    if frozen is None:
        frozen = bool(getattr(sys, "frozen", False))
    if not frozen:
        return InstallResult(
            False,
            "OpenAusBAS is running from source; download the release instead.",
            action="fallback",
            url=fallback,
        )
    bundle = find_app_bundle(exe)
    if not bundle:
        return InstallResult(
            False,
            "Could not find the running OpenAusBAS.app bundle.",
            action="fallback",
            url=fallback,
        )
    parent_dir = os.path.dirname(bundle)
    if not os.path.isdir(parent_dir) or not os.access(parent_dir, os.W_OK):
        return InstallResult(
            False,
            "The Applications folder is not writable; download and replace "
            f"OpenAusBAS.app manually from {fallback}",
            action="fallback",
            url=fallback,
        )
    if not os.path.isfile(dmg_path):
        return InstallResult(
            False,
            "The downloaded disk image is missing.",
            action="fallback",
            url=fallback,
        )
    mount_dir = tempfile.mkdtemp(prefix="openausbas-dmg-")
    attached = False
    try:
        attach = [
            "hdiutil", "attach", "-nobrowse", "-readonly", "-noautoopen",
            "-noverify", "-mountpoint", mount_dir, os.path.abspath(dmg_path),
        ]
        try:
            completed = runner(
                attach,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                timeout=timeout,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            return InstallResult(
                False,
                f"Could not open the disk image: {exc}\n\nDownload it "
                f"manually from {fallback}",
                action="fallback",
                url=fallback,
            )
        if getattr(completed, "returncode", 1) != 0:
            output = str(getattr(completed, "stdout", "") or "").strip()
            tail = "\n".join(output.splitlines()[-4:])
            message = "Could not mount the OpenAusBAS disk image."
            if tail:
                message += f"\n\n{tail}"
            message += f"\n\nYou can install it manually from {fallback}"
            return InstallResult(False, message, action="fallback", url=fallback)
        attached = True
        new_bundle = None
        try:
            for name in sorted(os.listdir(mount_dir)):
                candidate = os.path.join(mount_dir, name)
                if name.endswith(".app") and os.path.isdir(candidate):
                    new_bundle = candidate
                    break
        except OSError as exc:
            return InstallResult(
                False,
                f"Could not read the mounted disk image: {exc}",
                action="fallback",
                url=fallback,
            )
        if new_bundle is None:
            return InstallResult(
                False,
                f"The disk image does not contain {APP_NAME}.app.\n\n"
                f"Download it manually from {fallback}",
                action="fallback",
                url=fallback,
            )
        try:
            new_exe = _swap_app_bundle(new_bundle, bundle, parent_dir)
        except UpdateError as exc:
            return InstallResult(
                False,
                f"{exc}\n\nYou can install it manually from {fallback}",
                action="fallback",
                url=fallback,
            )
        return InstallResult(
            True,
            "Updated OpenAusBAS.app from the disk image. Restarting OpenAusBAS.",
            action="relaunch",
            command=[new_exe],
        )
    finally:
        if attached:
            try:
                runner(
                    ["hdiutil", "detach", mount_dir],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    timeout=120,
                )
            except Exception:
                pass
        shutil.rmtree(mount_dir, ignore_errors=True)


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


def windows_msi_launcher_candidates(
    environ: Optional[dict] = None, home: Optional[str] = None
) -> List[str]:
    env = os.environ if environ is None else environ
    home = home or env.get("USERPROFILE") or os.path.expanduser("~")
    local = env.get("LOCALAPPDATA") or os.path.join(home, "AppData", "Local")
    program_files = env.get("ProgramFiles") or r"C:\Program Files"
    program_files_x86 = env.get("ProgramFiles(x86)") or r"C:\Program Files (x86)"
    return [
        os.path.join(local, "Programs", "OpenAusBAS", "OpenAusBAS.exe"),
        os.path.join(program_files, "OpenAusBAS", "OpenAusBAS.exe"),
        os.path.join(program_files_x86, "OpenAusBAS", "OpenAusBAS.exe"),
        os.path.join(local, "Programs", "OpenAusBAS", "OpenAusBAS-Desktop.exe"),
    ]


def build_windows_msi_script(
    msi_path: str,
    pid: int,
    launcher_path: Optional[str] = None,
    per_user: bool = False,
) -> str:
    """PowerShell helper that waits for exit, runs msiexec and relaunches."""
    msi_q = _ps_quote(os.path.abspath(msi_path))
    launcher_q = _ps_quote(os.path.abspath(launcher_path)) if launcher_path else "''"
    pid_value = int(pid)
    candidates = windows_msi_launcher_candidates()
    candidate_lines = ",\n    ".join(_ps_quote(path) for path in candidates)
    if per_user:
        msi_args = "@('/i', ('\"' + $msi + '\"'), '/qn', '/norestart')"
        start_line = (
            "$installer = Start-Process -FilePath 'msiexec.exe' "
            "-ArgumentList $msiArgs -Wait -PassThru"
        )
    else:
        msi_args = "@('/i', ('\"' + $msi + '\"'), '/passive', '/norestart')"
        start_line = (
            "$installer = Start-Process -FilePath 'msiexec.exe' "
            "-ArgumentList $msiArgs -Verb RunAs -Wait -PassThru"
        )
    return f"""$ErrorActionPreference = 'SilentlyContinue'
$msi = {msi_q}
$waitPid = {pid_value}
$launcher = {launcher_q}
# Wait for the running OpenAusBAS process to exit (up to 90 seconds).
for ($i = 0; $i -lt 300; $i++) {{
    $proc = Get-Process -Id $waitPid -ErrorAction SilentlyContinue
    if (-not $proc) {{ break }}
    Start-Sleep -Milliseconds 300
}}
Start-Sleep -Milliseconds 400
$msiArgs = {msi_args}
{start_line}
Start-Sleep -Milliseconds 500
if (-not $launcher -or -not (Test-Path -LiteralPath $launcher)) {{
    $candidates = @(
    {candidate_lines}
    )
    foreach ($candidate in $candidates) {{
        if (Test-Path -LiteralPath $candidate) {{
            $launcher = $candidate
            break
        }}
    }}
}}
if ($launcher -and (Test-Path -LiteralPath $launcher)) {{
    Start-Process -FilePath $launcher
}}
Remove-Item -LiteralPath $msi -Force -ErrorAction SilentlyContinue
$msiDir = Split-Path -Parent $msi
if ($msiDir -and (Test-Path -LiteralPath $msiDir)) {{
    Remove-Item -LiteralPath $msiDir -Recurse -Force -ErrorAction SilentlyContinue
}}
Remove-Item -LiteralPath $PSCommandPath -Force -ErrorAction SilentlyContinue
$dir = Split-Path -Parent $PSCommandPath
if ($dir -and (Test-Path -LiteralPath $dir)) {{
    Remove-Item -LiteralPath $dir -Recurse -Force -ErrorAction SilentlyContinue
}}
"""


def install_windows_msi(
    msi_path: str,
    target_executable: Optional[str] = None,
    pid: Optional[int] = None,
    per_user: Optional[bool] = None,
    frozen: Optional[bool] = None,
    fallback_url: Optional[str] = None,
    launcher_path: Optional[str] = None,
    environ: Optional[dict] = None,
) -> InstallResult:
    """Prepare a PowerShell helper that runs msiexec after OpenAusBAS exits."""
    fallback = fallback_url or RELEASES_URL
    if frozen is None:
        frozen = bool(getattr(sys, "frozen", False))
    if not frozen:
        return InstallResult(
            False,
            "OpenAusBAS is running from source; download the release instead.",
            action="fallback",
            url=fallback,
        )
    if not os.path.isfile(msi_path):
        return InstallResult(
            False,
            "The downloaded MSI package is missing.",
            action="fallback",
            url=fallback,
        )
    if per_user is None:
        per_user = detect_windows_per_user(target_executable, environ=environ)
    launcher = launcher_path or target_executable
    script_dir = tempfile.mkdtemp(prefix="openausbas-update-")
    script_path = os.path.join(script_dir, "apply-msi-update.ps1")
    script = build_windows_msi_script(
        msi_path,
        pid if pid is not None else os.getpid(),
        launcher_path=launcher,
        per_user=bool(per_user),
    )
    try:
        with open(script_path, "w", encoding="utf-8-sig", newline="\r\n") as handle:
            handle.write(script)
    except OSError as exc:
        shutil.rmtree(script_dir, ignore_errors=True)
        return InstallResult(
            False,
            f"Could not prepare the Windows Installer helper: {exc}",
            action="fallback",
            url=fallback,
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
        "Update ready. Windows Installer will finish installing OpenAusBAS "
        "after it closes.",
        action="helper",
        command=command,
    )


def install_windows_portable(
    zip_path: str,
    target_exe_path: Optional[str] = None,
    pid: Optional[int] = None,
    frozen: Optional[bool] = None,
    fallback_url: Optional[str] = None,
) -> InstallResult:
    """Extract a portable zip and swap its OpenAusBAS.exe into place."""
    fallback = fallback_url or RELEASES_URL
    if frozen is None:
        frozen = bool(getattr(sys, "frozen", False))
    if not frozen:
        return InstallResult(
            False,
            "OpenAusBAS is running from source; download the release instead.",
            action="fallback",
            url=fallback,
        )
    if not os.path.isfile(zip_path):
        return InstallResult(
            False,
            "The downloaded portable zip is missing.",
            action="fallback",
            url=fallback,
        )
    extract_dir = tempfile.mkdtemp(prefix="openausbas-portable-")
    try:
        try:
            with zipfile.ZipFile(zip_path) as archive:
                _safe_extract_zip(archive, extract_dir)
        except (zipfile.BadZipFile, OSError, ValueError) as exc:
            shutil.rmtree(extract_dir, ignore_errors=True)
            return InstallResult(
                False,
                f"Could not extract the portable zip: {exc}",
                action="fallback",
                url=fallback,
            )
        found = None
        for root, _dirs, files in os.walk(extract_dir):
            if f"{APP_NAME}.exe" in files:
                found = os.path.join(root, f"{APP_NAME}.exe")
                break
        if found is None:
            for root, _dirs, files in os.walk(extract_dir):
                exes = sorted(name for name in files if name.lower().endswith(".exe"))
                if exes:
                    found = os.path.join(root, exes[0])
                    break
        if found is None:
            shutil.rmtree(extract_dir, ignore_errors=True)
            return InstallResult(
                False,
                f"The portable zip does not contain {APP_NAME}.exe.",
                action="fallback",
                url=fallback,
            )
        result = install_windows(
            found,
            target_exe_path=target_exe_path,
            pid=pid,
            frozen=True,
            fallback_url=fallback,
        )
        if result.ok and result.action == "helper":
            # The helper removes the extracted folder once the swap is done.
            return result
        shutil.rmtree(extract_dir, ignore_errors=True)
        return result
    except Exception as exc:
        shutil.rmtree(extract_dir, ignore_errors=True)
        return InstallResult(
            False,
            f"Could not install the portable update: {exc}",
            action="fallback",
            url=fallback,
        )


# ---------------------------------------------------------------------------
# FreeBSD


def build_freebsd_pkg_command(
    package_path: str,
    elevator: str = "pkexec",
    pkg_program: Optional[str] = None,
) -> List[str]:
    """Build the single-elevation command installing a FreeBSD .pkg."""
    if pkg_program is None:
        pkg_program = (
            "/usr/local/sbin/pkg"
            if os.path.isfile("/usr/local/sbin/pkg")
            else "pkg"
        )
    quoted_pkg = shlex.quote(pkg_program)
    quoted_file = shlex.quote(os.path.abspath(package_path))
    script = (
        f"{quoted_pkg} add -f {quoted_file} || "
        f"{quoted_pkg} install -y -f {quoted_file}"
    )
    return [elevator, "/bin/sh", "-c", script]


def install_freebsd_pkg(
    package_path: str,
    executable_path: Optional[str] = None,
    frozen: Optional[bool] = None,
    fallback_url: Optional[str] = None,
    run: Optional[Callable[..., object]] = None,
    which: Optional[Callable[[str], Optional[str]]] = None,
    timeout: float = 1800,
) -> InstallResult:
    """Install a FreeBSD .pkg through one pkexec/doas prompt and relaunch."""
    fallback = fallback_url or RELEASES_URL
    if frozen is None:
        frozen = bool(getattr(sys, "frozen", False))
    if not frozen:
        return InstallResult(
            False,
            "OpenAusBAS is running from source; download the release instead.",
            action="fallback",
            url=fallback,
        )
    if not os.path.isfile(package_path):
        return InstallResult(
            False,
            "The downloaded FreeBSD package is missing.",
            action="fallback",
            url=fallback,
        )
    runner = subprocess.run if run is None else run
    which_fn = shutil.which if which is None else which
    elevator = _elevator_command(which_fn, ("pkexec", "doas"))
    if elevator is None:
        return InstallResult(
            False,
            "Installing the FreeBSD package needs pkexec or doas, which was "
            f"not found. Download and install it manually from {fallback}",
            action="fallback",
            url=fallback,
        )
    command = build_freebsd_pkg_command(package_path, elevator=elevator)
    try:
        completed = runner(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=timeout,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return InstallResult(
            False,
            f"Could not run the FreeBSD package installer: {exc}\n\n"
            f"You can install it manually from {fallback}",
            action="fallback",
            url=fallback,
        )
    relaunch = _relaunch_for_package(
        executable_path,
        (
            "/usr/local/bin/OpenAusBAS",
            "/usr/bin/OpenAusBAS",
            os.path.join(os.path.expanduser("~"), ".local", "bin", APP_NAME),
        ),
    )
    return _install_command_result(
        completed,
        "FreeBSD .pkg package",
        fallback,
        relaunch,
        "Installed the OpenAusBAS FreeBSD package. Restarting OpenAusBAS.",
    )


def install_freebsd_tar(
    archive_path: str,
    executable_path: Optional[str] = None,
    frozen: Optional[bool] = None,
    fallback_url: Optional[str] = None,
) -> InstallResult:
    """Install a FreeBSD tarball using the existing tree extraction path."""
    return install_linux(
        archive_path,
        executable_path=executable_path,
        frozen=frozen,
        fallback_url=fallback_url,
    )


# ---------------------------------------------------------------------------
# Combined download + install and process launching


def _checksum_failure(message: str, fallback: str) -> InstallResult:
    if fallback and fallback not in message:
        message += f"\n\nDownload it manually from {fallback}"
    return InstallResult(False, message, action="fallback", url=fallback)


def _resolve_asset_checksum(
    asset: dict,
    filename: str,
    release: Optional[Release],
    checksums: Optional[dict],
    timeout: float,
) -> Tuple[Optional[str], bool, Optional[str]]:
    """Return ``(expected_sha256, must_verify, fetch_error)`` for an asset."""
    asset_digest = normalize_sha256(asset.get("digest"))
    if checksums is None:
        if release is not None:
            try:
                checksums = fetch_release_checksums(release, timeout=timeout)
            except UpdateError as exc:
                return None, True, str(exc)
        else:
            checksums = {}
    expected = asset_digest
    if expected is None and isinstance(checksums, dict):
        for key in (filename, filename.lower()):
            if key in checksums:
                expected = normalize_sha256(checksums.get(key))
                if expected:
                    break
    published = bool(checksums) or (
        release is not None and release_has_checksums(release)
    )
    must_verify = bool(is_modern_asset_name(filename) or published)
    return expected, must_verify, None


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
    release: Optional[Release] = None,
    install_kind: Optional[str] = None,
    checksums: Optional[dict] = None,
    require_checksum: Optional[bool] = None,
    on_status: Optional[Callable[[str], None]] = None,
    run: Optional[Callable[..., object]] = None,
    which: Optional[Callable[[str], Optional[str]]] = None,
    environ: Optional[dict] = None,
    per_user: Optional[bool] = None,
) -> InstallResult:
    """Verify, download the chosen asset and run the platform installer.

    New versioned packages must carry a matching SHA-256 checksum from the
    release's ``SHA256SUMS.txt`` (or GitHub's asset ``digest`` field); unverified
    bytes are never handed to an installer.  Legacy unversioned assets from old
    releases keep working when no checksum manifest exists.
    """
    fallback = fallback_url or RELEASES_URL
    runner = subprocess.run if run is None else run
    which_fn = shutil.which if which is None else which

    def status(text: str) -> None:
        if on_status is not None:
            try:
                on_status(text)
            except Exception:
                pass

    if not isinstance(asset, dict) or not asset.get("browser_download_url"):
        return InstallResult(
            False,
            f"No downloadable build was found for this platform. "
            f"Open {fallback} to download one manually.",
            action="fallback",
            url=fallback,
        )
    target_os = normalize_os(platform_name or sys.platform)
    raw_name = str(asset.get("name") or "OpenAusBAS-update")
    filename = os.path.basename(raw_name).strip() or "OpenAusBAS-update"
    if filename in (".", ".."):
        filename = "OpenAusBAS-update"
    fmt = asset_format(filename)

    expected, must_verify, fetch_error = _resolve_asset_checksum(
        asset, filename, release, checksums, timeout
    )
    if fetch_error is not None:
        if require_checksum is False:
            expected, must_verify = None, False
        else:
            return _checksum_failure(
                f"Could not verify {filename}: {fetch_error}. "
                "Refusing to install an unverified update.",
                fallback,
            )
    if require_checksum is not None:
        must_verify = bool(require_checksum)
    if must_verify and not expected:
        if release_has_checksums(release) or checksums:
            reason = (
                f"no matching entry for {filename} was found in "
                f"{SHA256SUMS_NAME}"
            )
        elif is_modern_asset_name(filename):
            reason = (
                f"this release did not publish a SHA-256 checksum for {filename}"
            )
        else:
            reason = f"no SHA-256 checksum was available for {filename}"
        return _checksum_failure(
            f"Could not verify {filename}: {reason}. "
            "Refusing to install an unverified update.",
            fallback,
        )

    tmpdir = tempfile.mkdtemp(prefix="openausbas-download-")
    keep_tmpdir = False
    try:
        destination = os.path.join(tmpdir, filename)
        status("Downloading update...")
        try:
            download_asset(
                str(asset.get("browser_download_url")),
                destination,
                progress=progress,
                timeout=timeout,
                expected_size=asset.get("size"),
                digest=("sha256:" + expected) if expected else None,
            )
        except UpdateError as exc:
            return _checksum_failure(str(exc), fallback)
        if expected:
            status("Verifying checksum...")
            try:
                actual = sha256_file(destination)
            except OSError as exc:
                return _checksum_failure(
                    f"Could not verify the downloaded file: {exc}", fallback
                )
            if actual.lower() != expected:
                return _checksum_failure(
                    f"Downloaded file failed SHA-256 verification for "
                    f"{filename} (checksum mismatch). Refusing to install "
                    "unverified bytes.",
                    fallback,
                )
        status("Installing update...")
        if target_os == "windows":
            target = target_executable or executable_path
            if fmt == "msi":
                result = install_windows_msi(
                    destination,
                    target_executable=target,
                    pid=pid,
                    per_user=per_user,
                    frozen=frozen,
                    fallback_url=fallback,
                    launcher_path=target,
                    environ=environ,
                )
            elif fmt in ("portable-zip", "zip"):
                result = install_windows_portable(
                    destination,
                    target_exe_path=target,
                    pid=pid,
                    frozen=frozen,
                    fallback_url=fallback,
                )
            else:
                result = install_windows(
                    destination,
                    target_exe_path=target,
                    pid=pid,
                    frozen=frozen,
                    fallback_url=fallback,
                )
            keep_tmpdir = result.ok and result.action == "helper"
        elif target_os == "macos":
            if fmt == "dmg":
                result = install_macos_dmg(
                    destination,
                    executable_path=executable_path,
                    frozen=frozen,
                    fallback_url=fallback,
                    run=runner,
                )
            else:
                result = install_macos(
                    destination,
                    executable_path=executable_path,
                    frozen=frozen,
                    fallback_url=fallback,
                )
        elif target_os == "freebsd":
            if fmt == "pkg":
                result = install_freebsd_pkg(
                    destination,
                    executable_path=executable_path,
                    frozen=frozen,
                    fallback_url=fallback,
                    run=runner,
                    which=which_fn,
                )
            else:
                result = install_freebsd_tar(
                    destination,
                    executable_path=executable_path,
                    frozen=frozen,
                    fallback_url=fallback,
                )
        else:
            if fmt == "appimage":
                result = install_linux_appimage(
                    destination,
                    executable_path=executable_path,
                    frozen=frozen,
                    fallback_url=fallback,
                    environ=environ,
                )
            elif fmt in ("deb", "rpm"):
                result = install_linux_package(
                    destination,
                    kind=fmt,
                    executable_path=executable_path,
                    frozen=frozen,
                    fallback_url=fallback,
                    run=runner,
                    which=which_fn,
                )
            elif fmt == "flatpak":
                result = install_linux_flatpak(
                    destination,
                    executable_path=executable_path,
                    frozen=frozen,
                    fallback_url=fallback,
                    run=runner,
                    which=which_fn,
                    environ=environ,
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
