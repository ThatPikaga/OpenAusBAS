"""Load and update ATO rate tables from rules.json."""
import json
import os
import urllib.request
from datetime import date

from . import paths
from .certs import ssl_context

RULES_PATH = paths.resource_path("rules.json")
DEFAULT_URL = (
    "https://raw.githubusercontent.com/ThatPikaga/OpenAusBAS/master/rules.json"
)


def user_rules_path():
    return os.path.join(paths.root(), "rules.json")


def _valid(data):
    if not isinstance(data, dict):
        return False
    if "gst_rate" not in data or not isinstance(data.get("financial_years"), dict):
        return False
    try:
        rate = float(data["gst_rate"])
    except (TypeError, ValueError):
        return False
    return 0.0 < rate < 0.5


def _read(path):
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        return data if _valid(data) else None
    except (OSError, ValueError):
        return None


def load(path=None):
    """Prefer the newest valid table between the user override and the bundle."""
    candidates = [path] if path else [user_rules_path(), RULES_PATH]
    best = None
    for p in candidates:
        if not p or not os.path.exists(p):
            continue
        data = _read(p)
        if data and (best is None or
                     data.get("checked_on", "") > best.get("checked_on", "")):
            best = data
    if best is None:
        raise RuntimeError("no readable rules.json found")
    return best


def _content_length(resp):
    """Best-effort Content-Length from a response, or 0 when unknown."""
    headers = getattr(resp, "headers", None)
    value = None
    if headers is not None:
        try:
            value = headers.get("Content-Length")
        except AttributeError:
            value = None
    if value is None:
        try:
            value = resp.getheader("Content-Length")
        except AttributeError:
            value = None
    try:
        total = int(value)
    except (TypeError, ValueError):
        return 0
    return total if total > 0 else 0


def check_for_update(url=DEFAULT_URL, timeout=6, progress=None):
    """Fetch the project rules table. Returns the new path, or None if up to date.

    The response is streamed in chunks. When ``progress`` is given it is called
    as ``progress(downloaded_bytes, total_bytes_or_0)`` as data arrives; total
    is 0 when the server does not send a usable Content-Length.
    """
    req = urllib.request.Request(url, headers={"User-Agent": "OpenAusBAS"})
    with urllib.request.urlopen(
            req, timeout=timeout, context=ssl_context()
        ) as resp:
        total = _content_length(resp)
        chunks = []
        downloaded = 0
        while True:
            chunk = resp.read(8192)
            if not chunk:
                break
            chunks.append(chunk)
            downloaded += len(chunk)
            if progress is not None:
                progress(downloaded, total)
            if total and downloaded >= total:
                break
        raw = b"".join(chunks)
    remote = json.loads(raw)
    if not _valid(remote):
        raise ValueError("remote rules.json is malformed")
    local = load()
    if remote.get("checked_on", "") <= local.get("checked_on", ""):
        return None
    dest = user_rules_path()
    tmp = dest + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(remote, f, indent=2)
    os.replace(tmp, dest)
    return dest


def days_since_checked(rules=None):
    rules = rules or load()
    try:
        d = date.fromisoformat(rules["checked_on"])
    except (KeyError, ValueError):
        return None
    return (date.today() - d).days


def fy_label(fy_end):
    """tax_year 2024 -> '2023-24'"""
    return f"{fy_end - 1}-{str(fy_end)[2:]}"


def super_rate(fy_end, rules=None):
    rules = rules or load()
    return rules["financial_years"].get(fy_label(fy_end), {}).get("super_rate")


def gst_rate(rules=None):
    return (rules or load())["gst_rate"]
