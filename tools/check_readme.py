#!/usr/bin/env python3
"""Check every link and image in README.md.

    python3 tools/check_readme.py            # local paths + anchors + web URLs
    python3 tools/check_readme.py --offline  # skip the network checks

Verifies:
  * relative links and images resolve to real files in the repo
  * in-page anchors match a heading
  * screenshot images are all the size the README assumes (desktop 1400x820, mobile 786x1702)
  * external URLs (shields.io badges, GitHub) answer with 2xx/3xx

Exits non-zero if anything is broken. Links inside code fences are ignored.
"""
import re
import struct
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
README = ROOT / "README.md"
SHOT_SIZE = (1400, 820)
MOBILE_SHOT_SIZE = (786, 1702)
UA = {"User-Agent": "openausbas-readme-check/1.0"}


def strip_code_fences(text):
    lines, inside = [], False
    for line in text.splitlines():
        if line.strip().startswith("```"):
            inside = not inside
            lines.append("")
            continue
        lines.append("" if inside else line)
    return "\n".join(lines)


def github_slug(heading):
    slug = heading.strip().lower()
    slug = re.sub(r"[^\w\s-]", "", slug)
    return re.sub(r"\s+", "-", slug)


def headings(text):
    slugs = set()
    for line in text.splitlines():
        m = re.match(r"^(#{1,6})\s+(.*?)\s*$", line)
        if m:
            slugs.add(github_slug(m.group(2)))
    return slugs


def targets(text):
    """(kind, target) for every markdown/HTML link, in document order."""
    found = []
    for m in re.finditer(r"!\[[^\]]*\]\(([^)\s]+)", text):
        found.append(("image", m.group(1)))
    for m in re.finditer(r"(?<!\!)\[[^\]]*\]\(([^)\s]+)\)", text):
        found.append(("link", m.group(1)))
    for m in re.finditer(r'<img[^>]+src="([^"]+)"', text):
        found.append(("image", m.group(1)))
    for m in re.finditer(r'<a[^>]+href="([^"]+)"', text):
        found.append(("link", m.group(1)))
    return found


def expected_shot_size(path):
    rel = path.relative_to(ROOT).as_posix()
    if rel.startswith("mobile/docs/screenshots/"):
        return MOBILE_SHOT_SIZE
    return SHOT_SIZE


def png_size(path):
    with open(path, "rb") as f:
        head = f.read(24)
    if head[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    return struct.unpack(">II", head[16:24])


def check_web(url, attempts=3):
    """Badge services rate-limit, so retry a couple of times before failing."""
    detail = "not tried"
    for _ in range(attempts):
        req = urllib.request.Request(url, headers=UA, method="GET")
        try:
            with urllib.request.urlopen(req, timeout=25) as resp:
                return resp.status < 400, f"HTTP {resp.status}"
        except urllib.error.HTTPError as e:
            return False, f"HTTP {e.code}"
        except Exception as e:                          # noqa: BLE001
            detail = type(e).__name__
    return False, detail



def _pending_publication(url):
    """Links that only resolve after the first matrix release or Pages deploy."""
    return (
        url.startswith("https://github.com/ThatPikaga/OpenAusBAS/releases/latest/download/")
        or url.rstrip("/") == "https://thatpikaga.github.io/OpenAusBAS"
    )


def _bot_protected(url):
    """Donation/payment hosts that block command-line link checkers."""
    return url.startswith("https://www.buymeacoffee.com/") or url.startswith(
        "https://buymeacoffee.com/"
    )

def main():
    offline = "--offline" in sys.argv
    text = README.read_text(encoding="utf-8")
    body = strip_code_fences(text)
    slugs = headings(body)

    failures, notes, checked = [], [], set()

    for kind, target in targets(body):
        if (kind, target) in checked:
            continue
        checked.add((kind, target))

        if target.startswith("#"):
            if target[1:] not in slugs:
                failures.append(f"{kind} {target}: no such heading")
            continue

        if re.match(r"^https?://", target):
            if offline:
                notes.append(f"{kind} {target}: skipped (offline)")
                continue
            ok, detail = check_web(target)
            if not ok and _pending_publication(target):
                notes.append(f"{kind} {target}: {detail} (not published yet)")
                continue
            if not ok and detail == "HTTP 403" and _bot_protected(target):
                notes.append(f"{kind} {target}: {detail} (bot-protected)")
                continue
            (notes if ok else failures).append(f"{kind} {target}: {detail}")
            continue

        files_part, _, anchor = target.partition("#")
        if not files_part:
            failures.append(f"{kind} {target}: empty path")
            continue
        path = (ROOT / files_part).resolve()
        if not path.exists():
            if files_part.startswith("../"):
                notes.append(f"{kind} {target}: resolved on GitHub, not in checkout")
            else:
                failures.append(f"{kind} {target}: missing file")
            continue
        if anchor:
            sub = strip_code_fences(path.read_text(encoding="utf-8"))
            if anchor not in headings(sub):
                failures.append(f"{kind} {target}: no heading #{anchor} in {files_part}")
            else:
                notes.append(f"{kind} {target}: anchor ok")
        elif kind == "image" and path.suffix.lower() == ".png" \
                and path.parent.name == "screenshots":
            size = png_size(path)
            expected = expected_shot_size(path)
            if size != expected:
                failures.append(f"image {files_part}: {size}, expected {expected}")

    for line in notes:
        print("ok   ", line)
    for line in failures:
        print("FAIL ", line)

    print(f"\n{len(checked)} unique links/images checked, "
          f"{len(notes)} ok, {len(failures)} broken")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
