#!/usr/bin/env python3
"""Serve the OpenAusBAS web build to your phone over your home network.

OpenAusBAS is a Flutter app. The web build lives in ``build/web`` (make it with
``bash tools/build-web.sh``). This script is a small, dependency-free web server
with two jobs:

*   serve that folder to the phone, and
*   be honest about HTTPS. Service workers, offline caching and the "install to
    home screen" prompt only work in a *secure context*. ``localhost`` counts as
    secure, but ``http://192.168.x.x`` on a phone does not. So the default mode
    is HTTPS with a local certificate authority that you install on the phone
    once (see the printed instructions), while ``--http`` is available for a
    quick look on the same computer.

Examples
--------
    python3 tools/serve.py                  # HTTPS on port 8443, QR code
    python3 tools/serve.py --http           # plain HTTP on port 8080 (localhost only)
    python3 tools/serve.py --check          # validate build/web, no server
    python3 tools/serve.py --dir /tmp/fakeweb --http --port 8099 --check

The CA lives in ``certs/`` (git-ignored). It is generated once and kept, because
the phone only has to trust it once. The server certificate is re-signed
automatically whenever the computer's LAN IPv4 address changes.
"""

from __future__ import annotations

import argparse
import http.server
import ipaddress
import os
import posixpath
import re
import shutil
import signal
import socket
import socketserver
import ssl
import subprocess
import sys
import tempfile
import urllib.parse
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_WEB_DIR = REPO_ROOT / "build" / "web"
DEFAULT_CERT_DIR = REPO_ROOT / "certs"
DEFAULT_HTTPS_PORT = 8443
DEFAULT_HTTP_PORT = 8080
CERT_VALID_DAYS = 825

BRAND_GREEN = "#0A5A46"
BRAND_ACCENT = "#2E7D5B"
BRAND_SURFACE = "#EEF5F4"


# ---------------------------------------------------------------------------
# Pretty printing
# ---------------------------------------------------------------------------

def _tty() -> bool:
    return sys.stdout.isatty()


def _c(code: str) -> str:
    return code if _tty() else ""


BOLD = _c("\033[1m")
DIM = _c("\033[2m")
GREEN = _c("\033[32m")
YELLOW = _c("\033[33m")
RED = _c("\033[31m")
RESET = _c("\033[0m")


def say(text: str = "") -> None:
    print(text)


def rule(width: int = 68) -> None:
    say(DIM + "-" * width + RESET)


def heading(text: str) -> None:
    say()
    say(BOLD + text + RESET)


def note(text: str) -> None:
    say(text)


def human_size(num_bytes: int) -> str:
    size = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024.0 or unit == "GB":
            return f"{size:,.1f} {unit}" if unit != "B" else f"{int(size)} B"
        size /= 1024.0
    return f"{size:,.1f} GB"


def directory_size(path: Path) -> int:
    total = 0
    for root, _dirs, files in os.walk(path):
        for name in files:
            try:
                total += os.path.getsize(os.path.join(root, name))
            except OSError:
                pass
    return total


# ---------------------------------------------------------------------------
# Network helpers
# ---------------------------------------------------------------------------

def lan_ipv4_addresses() -> list[str]:
    """Every non-loopback IPv4 address this computer currently has.

    Uses three complementary tricks so it works on Linux, macOS and Windows
    without third-party packages: a connected UDP socket (which reveals the
    primary route without sending a packet), the hostname lookup, and - on
    POSIX - an ioctl over ``socket.if_nameindex()`` for the rest.
    """
    found: set[str] = set()

    def add(candidate: str) -> None:
        try:
            addr = ipaddress.IPv4Address(candidate)
        except (ipaddress.AddressValueError, ValueError):
            return
        if addr.is_loopback or addr.is_link_local or addr.is_unspecified:
            return
        found.add(str(addr))

    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        probe.connect(("8.8.8.8", 80))  # no packet is sent for UDP connect
        add(probe.getsockname()[0])
    except OSError:
        pass
    finally:
        probe.close()

    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            add(info[4][0])
    except OSError:
        pass

    try:
        import fcntl
        import struct

        for _index, ifname in socket.if_nameindex():
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            try:
                packed = struct.pack("256s", ifname[:15].encode("utf-8"))
                result = fcntl.ioctl(sock.fileno(), 0x8915, packed)  # SIOCGIFADDR
                add(socket.inet_ntoa(result[20:24]))
            except OSError:
                continue
            finally:
                sock.close()
    except (ImportError, AttributeError, OSError):
        pass

    return sorted(found, key=lambda value: tuple(int(part) for part in value.split(".")))


def primary_lan_ip(addresses: list[str]) -> str | None:
    if not addresses:
        return None
    private = [ip for ip in addresses
               if ipaddress.IPv4Address(ip).is_private]
    return (private or addresses)[0]


# ---------------------------------------------------------------------------
# Certificate authority + server certificate
# ---------------------------------------------------------------------------

class ServeError(RuntimeError):
    """A fatal, user-facing problem: print the message and exit."""


def run_openssl(*args: str) -> str:
    if shutil.which("openssl") is None:
        raise ServeError(
            "openssl was not found on this computer.\n"
            "  Install OpenSSL (Linux: 'openssl' package, macOS: 'brew install openssl',\n"
            "  Windows: Git for Windows or Win64 OpenSSL), or run with --http and\n"
            "  accept that the phone will be online-only (no offline, no install)."
        )
    try:
        result = subprocess.run(
            ["openssl", *args], capture_output=True, text=True, check=False
        )
    except OSError as exc:  # pragma: no cover - openssl present but not runnable
        raise ServeError(f"could not run openssl: {exc}") from exc
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()
        raise ServeError(f"openssl {args[0]} failed:\n{detail}")
    return result.stdout


def cert_paths(cert_dir: Path) -> dict[str, Path]:
    return {
        "dir": cert_dir,
        "ca_crt": cert_dir / "bas-mate-ca.crt",
        "ca_key": cert_dir / "bas-mate-ca.key",
        "crt": cert_dir / "server.crt",
        "key": cert_dir / "server.key",
        "san": cert_dir / "server.sans",
    }


def _certificate_usable(path: Path, days: int = 7) -> bool:
    """True when the PEM certificate exists and is valid for another `days`."""
    if not path.is_file() or path.stat().st_size == 0:
        return False
    try:
        run_openssl("x509", "-checkend", str(days * 86400), "-noout", "-in", str(path))
    except ServeError:
        return False
    return True


def certificate_names() -> tuple[list[str], list[str]]:
    """DNS names and IP addresses the server certificate should cover."""
    dns = ["localhost", "*.local"]
    hostname = socket.gethostname().strip()
    if hostname and "." not in hostname:
        # A bare hostname resolves on some home networks (and via mDNS as
        # <name>.local); cover it so bookmarks keep working.
        dns.append(hostname.lower())
    ips = ["127.0.0.1", *lan_ipv4_addresses()]
    seen: set[str] = set()
    ips = [ip for ip in ips if not (ip in seen or seen.add(ip))]
    return dns, ips


def _write_ca_config(path: Path) -> None:
    path.write_text(
        "[req]\n"
        "distinguished_name = dn\n"
        "x509_extensions = v3_ca\n"
        "prompt = no\n"
        "default_md = sha256\n"
        "\n[dn]\n"
        "O = OpenAusBAS\n"
        "CN = OpenAusBAS Local CA\n"
        "\n[v3_ca]\n"
        "basicConstraints = critical,CA:TRUE,pathlen:0\n"
        "keyUsage = critical,keyCertSign,cRLSign\n"
        "subjectKeyIdentifier = hash\n",
        encoding="utf-8",
    )


def _write_leaf_ext(path: Path, dns: list[str], ips: list[str]) -> None:
    lines = [
        "basicConstraints = critical,CA:FALSE",
        "keyUsage = critical,digitalSignature,keyEncipherment",
        "extendedKeyUsage = serverAuth",
        "subjectAltName = @alt_names",
        "",
        "[alt_names]",
    ]
    for index, name in enumerate(dns, start=1):
        lines.append(f"DNS.{index} = {name}")
    for index, ip in enumerate(ips, start=1):
        lines.append(f"IP.{index} = {ip}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _make_ca(paths: dict[str, Path]) -> None:
    with tempfile.TemporaryDirectory(prefix="basmate-ca-") as tmp:
        config = Path(tmp) / "ca.cnf"
        _write_ca_config(config)
        run_openssl(
            "req", "-x509", "-newkey", "rsa:2048", "-sha256",
            "-days", str(CERT_VALID_DAYS), "-nodes",
            "-keyout", str(paths["ca_key"]), "-out", str(paths["ca_crt"]),
            "-config", str(config),
        )
    try:
        paths["ca_key"].chmod(0o600)
    except OSError:
        pass


def _make_leaf(paths: dict[str, Path], dns: list[str], ips: list[str]) -> None:
    with tempfile.TemporaryDirectory(prefix="basmate-leaf-") as tmp:
        csr = Path(tmp) / "server.csr"
        ext = Path(tmp) / "server.ext"
        _write_leaf_ext(ext, dns, ips)
        run_openssl(
            "req", "-new", "-newkey", "rsa:2048", "-sha256", "-nodes",
            "-keyout", str(paths["key"]), "-out", str(csr),
            "-subj", "/O=OpenAusBAS/CN=OpenAusBAS web server",
        )
        run_openssl(
            "x509", "-req", "-in", str(csr),
            "-CA", str(paths["ca_crt"]), "-CAkey", str(paths["ca_key"]),
            "-CAcreateserial",
            "-out", str(paths["crt"]),
            "-days", str(CERT_VALID_DAYS), "-sha256",
            "-extfile", str(ext),
        )
    try:
        paths["key"].chmod(0o600)
    except OSError:
        pass


def ensure_certificates(cert_dir: Path, announce=note) -> dict[str, Path]:
    """Create (or refresh) the local CA and the server certificate.

    The CA is stable forever: the phone trusts it once. The leaf certificate is
    re-signed when the LAN IPv4 address set changes or it is about to expire.
    """
    paths = cert_paths(cert_dir)
    paths["dir"].mkdir(parents=True, exist_ok=True)
    try:
        paths["dir"].chmod(0o700)
    except OSError:
        pass

    dns, ips = certificate_names()
    wanted_san = "\n".join([*(f"DNS:{name}" for name in dns),
                            *(f"IP:{ip}" for ip in ips)]) + "\n"
    current_san = paths["san"].read_text(encoding="utf-8") if paths["san"].is_file() else ""

    if not _certificate_usable(paths["ca_crt"], days=30):
        announce("Creating a local certificate authority in certs/ (one time)...")
        _make_ca(paths)
    if (not _certificate_usable(paths["crt"]) or current_san != wanted_san
            or not paths["key"].is_file()):
        reason = "LAN address changed" if current_san and current_san != wanted_san else "new or expiring"
        announce(f"Signing the server certificate ({reason})...")
        _make_leaf(paths, dns, ips)
        paths["san"].write_text(wanted_san, encoding="utf-8")
    return paths


# ---------------------------------------------------------------------------
# Cache-Control policy
# ---------------------------------------------------------------------------

# Always revalidate: the shell points at the current build.
NO_STORE_FILES = {"sw.js", "index.html", "manifest.json", "flutter_bootstrap.js", "version.json"}
REVALIDATE_FILES = {"flutter.js", "flutter_service_worker.js"}

# Flutter's optional content hash: "main.dart.<8 hex>.js" / "AssetManifest.<8 hex>.json"
_HASHED_NAME = re.compile(r"\.[0-9a-f]{8,}(\.[A-Za-z0-9]+)?$")


def cache_control_for(path: str) -> str:
    name = posixpath.basename(urllib.parse.urlsplit(path).path)
    if name in NO_STORE_FILES or name.endswith(".webmanifest"):
        return "no-store"
    if name in REVALIDATE_FILES:
        return "no-cache"
    if _HASHED_NAME.search(name):
        return "public, max-age=31536000, immutable"
    # Canvaskit is copied unhashed when building with --no-web-resources-cdn,
    # and engine assets change between Flutter upgrades: cache, but revalidate.
    return "public, max-age=3600"


# ---------------------------------------------------------------------------
# HTTP handler
# ---------------------------------------------------------------------------

class BasMateHandler(http.server.SimpleHTTPRequestHandler):
    """Simple static file handler with OpenAusBAS's headers and SPA fallback."""

    server_version = "BasMateServe/1.0"
    protocol_version = "HTTP/1.1"

    # Explicit types: WebAssembly streaming needs application/wasm, and some
    # systems have no mime entry for it (Windows registry, minimal containers).
    extensions_map = {
        **http.server.SimpleHTTPRequestHandler.extensions_map,
        ".html": "text/html",
        ".js": "text/javascript",
        ".mjs": "text/javascript",
        ".json": "application/json",
        ".webmanifest": "application/manifest+json",
        ".wasm": "application/wasm",
        ".png": "image/png",
        ".svg": "image/svg+xml",
        ".ico": "image/x-icon",
        ".ttf": "font/ttf",
        ".otf": "font/otf",
        ".woff": "font/woff",
        ".woff2": "font/woff2",
        ".gz": "application/gzip",
        ".qbs": "application/octet-stream",
        ".data": "application/octet-stream",
        ".traineddata": "application/octet-stream",
        ".crt": "application/x-x509-ca-cert",
        ".map": "application/json",
        ".symbols": "text/plain",
    }

    # Filled in by main(); when set, GET /bas-mate-ca.crt downloads the CA.
    ca_cert_file: str | None = None

    def __init__(self, *args, directory: str | None = None, **kwargs):
        super().__init__(*args, directory=directory, **kwargs)

    # -- routing ----------------------------------------------------------

    def do_GET(self):  # noqa: N802 - http.server API
        if self.ca_cert_file and urllib.parse.urlsplit(self.path).path in (
            "/bas-mate-ca.crt", "/certs/bas-mate-ca.crt"
        ):
            self._serve_ca()
            return
        try:
            super().do_GET()
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_HEAD(self):  # noqa: N802 - http.server API
        if self.ca_cert_file and urllib.parse.urlsplit(self.path).path in (
            "/bas-mate-ca.crt", "/certs/bas-mate-ca.crt"
        ):
            self._serve_ca(head_only=True)
            return
        try:
            super().do_HEAD()
        except (BrokenPipeError, ConnectionResetError):
            pass

    def send_head(self):
        # Single-page-app fallback: "/?screen=bas" and "/#/records" style deep
        # links all land on index.html. Real files (with an extension) 404.
        target = self.translate_path(self.path)
        if not os.path.exists(target):
            name = posixpath.basename(urllib.parse.urlsplit(self.path).path)
            if not name or "." not in name:
                self.path = "/index.html"
        return super().send_head()

    def guess_type(self, path):
        content_type = super().guess_type(path)
        if content_type.startswith("text/") or content_type in (
            "application/json", "application/manifest+json",
        ):
            return content_type + "; charset=utf-8"
        return content_type

    def _serve_ca(self, head_only: bool = False) -> None:
        try:
            data = Path(self.ca_cert_file).read_bytes()
        except OSError:
            self.send_error(404, "CA certificate not available")
            return
        self.send_response(200)
        self.send_header("Content-Type", "application/x-x509-ca-cert")
        self.send_header("Content-Disposition", 'attachment; filename="bas-mate-ca.crt"')
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if not head_only:
            try:
                self.wfile.write(data)
            except (BrokenPipeError, ConnectionResetError):
                pass

    # -- headers ----------------------------------------------------------

    def end_headers(self):
        self.send_header("Cache-Control", cache_control_for(self.path))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")

        # Deliberately NO Cross-Origin-Opener-Policy / Cross-Origin-Embedder-
        # Policy: this app does not need SharedArrayBuffer, and COEP breaks some
        # mobile Safari standalone/PWA and camera flows. Leave them off.
        super().end_headers()

    def log_message(self, fmt: str, *args):
        sys.stderr.write(f"  {DIM}{self.address_string()}{RESET} {fmt % args}\n")


class ThreadingHTTPServer(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def server_bind(self):
        # http.server's server_bind() calls socket.getfqdn(), a reverse DNS
        # lookup that can stall startup for seconds on a home network. The
        # FQDN is only used in directory listings, so skip it.
        socketserver.TCPServer.server_bind(self)
        host, port = self.server_address[:2]
        self.server_name = host
        self.server_port = port

    def handle_error(self, request, client_address):
        # A phone that hits http:// on the HTTPS port, or an interrupted
        # download, is normal noise - not a server bug worth a traceback.
        exc = sys.exc_info()[1]
        if isinstance(exc, (ssl.SSLError, ConnectionResetError, BrokenPipeError, OSError)):
            return
        super().handle_error(request, client_address)


# ---------------------------------------------------------------------------
# --check: validate the build tree (our test harness, and a user-facing check)
# ---------------------------------------------------------------------------

CHECK_ENTRIES = [
    ("index.html", "file", "the page Flutter loads"),
    ("main.dart.js", "file", "the compiled app"),
    ("manifest.json", "file", "installable web app manifest"),
    ("sw.js", "file", "offline service worker"),
    ("sqlite3.wasm", "file", "the SQLite database engine"),
    ("tesseract/", "dir", "self-hosted receipt OCR"),
]


def run_checks(web_dir: Path) -> int:
    heading(f"Checking {web_dir}")
    if not web_dir.is_dir():
        say(f"{RED}FAIL{RESET}  the folder does not exist.")
        say()
        say("Build it first:  bash tools/build-web.sh")
        return 1

    failures = 0
    for relative, kind, why in CHECK_ENTRIES:
        target = web_dir / relative
        if kind == "dir":
            ok = target.is_dir()
            detail = "" if not ok else human_size(directory_size(target))
        else:
            ok = target.is_file() and target.stat().st_size > 0
            detail = "" if not ok else human_size(target.stat().st_size)
        if ok:
            say(f"  {GREEN}PASS{RESET}  {relative:<18} {detail:>10}  {DIM}{why}{RESET}")
        else:
            failures += 1
            say(f"  {RED}FAIL{RESET}  {relative:<18} {'missing':>10}  {DIM}{why}{RESET}")

    say()
    if failures:
        say(f"{RED}{failures} check(s) failed.{RESET}  Run: bash tools/build-web.sh")
        say(f"{DIM}Then: python3 tools/serve.py{RESET}")
        return 1

    say(f"{GREEN}All checks passed.{RESET}  {human_size(directory_size(web_dir))} in {web_dir}")
    return 0


# ---------------------------------------------------------------------------
# QR code in the terminal
#
# Prefers the `qrcode` package, then `segno`, then a tiny built-in byte-mode QR
# encoder (EC level M, versions 1-10, about 120 lines below). The built-in one
# exists so the server never depends on anything outside the Python standard
# library; it is only used for the LAN URL, which is always short.
# ---------------------------------------------------------------------------

def _print_qr(text: str) -> bool:
    try:
        import qrcode  # type: ignore

        qr = qrcode.QRCode(border=2)
        qr.add_data(text)
        qr.make(fit=True)
        qr.print_ascii(invert=True)
        return True
    except Exception:
        pass

    try:
        import segno  # type: ignore

        segno.make(text, error="m").terminal(compact=True, border=2)
        return True
    except Exception:
        pass

    matrix = _qr_matrix_or_none(text)
    if matrix is None:
        return False
    _print_qr_matrix(matrix)
    return True


def _print_qr_matrix(matrix: list[list[int]], quiet: int = 2) -> None:
    size = len(matrix)
    pad = "  " * (size + 2 * quiet)

    def module(row: int, col: int) -> int:
        if 0 <= row < size and 0 <= col < size:
            return matrix[row][col]
        return 0

    rows = []
    for row in range(-quiet, size + quiet, 2):
        line = []
        for col in range(-quiet, size + quiet):
            top = module(row, col)
            bottom = module(row + 1, col)
            line.append("██" if top and bottom else "▀▀" if top else "▄▄" if bottom else "  ")
        rows.append("".join(line))
    say(pad)
    for line in rows:
        say(line)
    say(pad)


# -- built-in QR encoder -----------------------------------------------------

_QR_EXP = [0] * 512
_QR_LOG = [0] * 256
_qx = 1
for _qi in range(255):
    _QR_EXP[_qi] = _qx
    _QR_LOG[_qx] = _qi
    _qx <<= 1
    if _qx & 0x100:
        _qx ^= 0x11D
for _qi in range(255, 512):
    _QR_EXP[_qi] = _QR_EXP[_qi - 255]

_QR_TOTAL = {1: 26, 2: 44, 3: 70, 4: 100, 5: 134, 6: 172, 7: 196, 8: 242, 9: 292, 10: 346}
_QR_EC = {1: 10, 2: 16, 3: 26, 4: 18, 5: 24, 6: 16, 7: 18, 8: 22, 9: 22, 10: 26}
_QR_BLOCKS = {1: 1, 2: 1, 3: 1, 4: 2, 5: 2, 6: 4, 7: 4, 8: 4, 9: 5, 10: 5}
_QR_ALIGN = {1: [], 2: [6, 18], 3: [6, 22], 4: [6, 26], 5: [6, 30], 6: [6, 34],
             7: [6, 22, 38], 8: [6, 24, 42], 9: [6, 26, 46], 10: [6, 28, 50]}
_QR_MASKS = (
    lambda r, c: (r + c) % 2 == 0,
    lambda r, c: r % 2 == 0,
    lambda r, c: c % 3 == 0,
    lambda r, c: (r + c) % 3 == 0,
    lambda r, c: (r // 2 + c // 3) % 2 == 0,
    lambda r, c: (r * c) % 2 + (r * c) % 3 == 0,
    lambda r, c: ((r * c) % 2 + (r * c) % 3) % 2 == 0,
    lambda r, c: ((r + c) % 2 + (r * c) % 3) % 2 == 0,
)


def _qr_mul(a: int, b: int) -> int:
    return 0 if a == 0 or b == 0 else _QR_EXP[_QR_LOG[a] + _QR_LOG[b]]


def _qr_rs(data: list[int], ec_count: int) -> list[int]:
    gen = [1]
    for i in range(ec_count):
        factor = [1, _QR_EXP[i]]
        product = [0] * (len(gen) + 1)
        for a, ga in enumerate(gen):
            for b, gb in enumerate(factor):
                product[a + b] ^= _qr_mul(ga, gb)
        gen = product
    work = list(data) + [0] * ec_count
    for i in range(len(data)):
        coefficient = work[i]
        if coefficient:
            for j, gj in enumerate(gen):
                work[i + j] ^= _qr_mul(coefficient, gj)
    return work[len(data):]


def _qr_bch(version_or_format: int, bits: int, poly: int) -> int:
    remainder = version_or_format
    for _ in range(bits):
        remainder = (remainder << 1) ^ ((remainder >> (bits - 1)) * poly)
    return remainder


def _qr_codewords(data: bytes, version: int) -> list[int]:
    ec_count = _QR_EC[version]
    data_cw = _QR_TOTAL[version] - ec_count * _QR_BLOCKS[version]
    bits: list[int] = []

    def put(value: int, width: int) -> None:
        for shift in range(width - 1, -1, -1):
            bits.append((value >> shift) & 1)

    put(0b0100, 4)  # byte mode
    put(len(data), 8 if version < 10 else 16)
    for byte in data:
        put(byte, 8)
    bits += [0] * min(4, data_cw * 8 - len(bits))
    while len(bits) % 8:
        bits.append(0)
    codewords = [int("".join(map(str, bits[i:i + 8])), 2) for i in range(0, len(bits), 8)]
    pad = 0
    while len(codewords) < data_cw:
        codewords.append(0xEC if pad % 2 == 0 else 0x11)
        pad += 1

    block_count = _QR_BLOCKS[version]
    short_len, long_count = divmod(data_cw, block_count)
    blocks, offset = [], 0
    for index in range(block_count):
        length = short_len + (1 if index >= block_count - long_count else 0)
        blocks.append(codewords[offset:offset + length])
        offset += length
    ec_blocks = [_qr_rs(block, ec_count) for block in blocks]

    out: list[int] = []
    for index in range(max(len(block) for block in blocks)):
        for block in blocks:
            if index < len(block):
                out.append(block[index])
    for index in range(ec_count):
        for block in ec_blocks:
            out.append(block[index])
    return out


def _qr_matrix_or_none(text: str, mask: int = 2) -> list[list[int]] | None:
    data = text.encode("utf-8")
    version = None
    for candidate in range(1, 11):
        data_cw = _QR_TOTAL[candidate] - _QR_EC[candidate] * _QR_BLOCKS[candidate]
        overhead = 2 if candidate < 10 else 3
        if len(data) <= data_cw - overhead:
            version = candidate
            break
    if version is None:
        return None

    size = 17 + 4 * version
    modules = [[0] * size for _ in range(size)]
    is_function = [[False] * size for _ in range(size)]

    def put(row: int, col: int, value: int) -> None:
        modules[row][col] = value
        is_function[row][col] = True

    def finder(row0: int, col0: int) -> None:
        for dr in range(-1, 8):
            for dc in range(-1, 8):
                row, col = row0 + dr, col0 + dc
                if 0 <= row < size and 0 <= col < size:
                    ring = (0 <= dr <= 6 and 0 <= dc <= 6 and
                            (dr in (0, 6) or dc in (0, 6) or
                             2 <= dr <= 4 and 2 <= dc <= 4))
                    put(row, col, 1 if ring else 0)

    finder(0, 0)
    finder(0, size - 7)
    finder(size - 7, 0)
    for i in range(8, size - 8):
        put(6, i, int(i % 2 == 0))
        put(i, 6, int(i % 2 == 0))
    for row in _QR_ALIGN[version]:
        for col in _QR_ALIGN[version]:
            if ((row <= 8 and col <= 8) or (row <= 8 and col >= size - 9) or
                    (row >= size - 9 and col <= 8)):
                continue
            for dr in range(-2, 3):
                for dc in range(-2, 3):
                    put(row + dr, col + dc, int(max(abs(dr), abs(dc)) != 1))
    put(size - 8, 8, 1)  # dark module

    def reserve(row: int, col: int) -> None:
        if not is_function[row][col]:
            put(row, col, 0)

    for i in range(9):  # reserve the two format-info areas
        reserve(8, i)
        reserve(i, 8)
    for i in range(8):
        reserve(8, size - 1 - i)
        reserve(size - 1 - i, 8)

    if version >= 7:  # version information (18 bits, twice)
        version_bits = (version << 12) | _qr_bch(version, 12, 0x1F25)
        for i in range(18):
            row, col = size - 11 + i % 3, i // 3
            put(col, row, (version_bits >> i) & 1)
            put(row, col, (version_bits >> i) & 1)

    codewords = _qr_codewords(data, version)
    mask_fn = _QR_MASKS[mask]
    bit_index = 0
    col, upward = size - 1, True
    while col > 0:
        if col == 6:
            col = 5
        rows = range(size - 1, -1, -1) if upward else range(size)
        for row in rows:
            for current in (col, col - 1):
                if not is_function[row][current]:
                    bit = 0
                    if bit_index < len(codewords) * 8:
                        bit = (codewords[bit_index >> 3] >> (7 - (bit_index & 7))) & 1
                    modules[row][current] = bit ^ int(mask_fn(row, current))
                    bit_index += 1
        upward = not upward
        col -= 2

    format_bits = ((mask << 10) | _qr_bch(mask, 10, 0x537)) ^ 0x5412  # EC level M
    for i in range(6):
        put(i, 8, (format_bits >> i) & 1)
    put(7, 8, (format_bits >> 6) & 1)
    put(8, 8, (format_bits >> 7) & 1)
    put(8, 7, (format_bits >> 8) & 1)
    for i in range(9, 15):
        put(8, 14 - i, (format_bits >> i) & 1)
    for i in range(8):
        put(8, size - 1 - i, (format_bits >> i) & 1)
    for i in range(8, 15):
        put(size - 15 + i, 8, (format_bits >> i) & 1)
    put(size - 8, 8, 1)
    return modules


# ---------------------------------------------------------------------------
# Startup output
# ---------------------------------------------------------------------------

def print_banner(scheme: str, web_dir: Path, port: int, urls: list[tuple[str, str]]):
    say()
    say(BOLD + "  OpenAusBAS" + RESET + DIM + "  -  web server" + RESET)
    say(DIM + "  Australian BAS, GST and PAYG bookkeeping that stays on your device." + RESET)
    rule()
    say(f"  Serving  {web_dir}")
    say(f"  Size     {human_size(directory_size(web_dir))}")
    say(f"  Mode     {scheme.upper()} on port {port}")
    say()
    say(BOLD + "  Open on this computer" + RESET)
    for label, url in urls:
        if label == "local":
            say(f"    {url}")
    say()
    say(BOLD + "  Open on your phone (same Wi-Fi network)" + RESET)
    lan_urls = [url for label, url in urls if label == "lan"]
    if lan_urls:
        for url in lan_urls:
            say(f"    {GREEN}{url}{RESET}")
    else:
        say(f"    {YELLOW}No LAN IPv4 address found.{RESET} Check that Wi-Fi is connected.")
    say()


def print_https_explainer(scheme: str):
    heading("Why HTTPS matters")
    if scheme == "https":
        say("  HTTPS is what makes OpenAusBAS a real app on the phone:")
        say("    - offline mode (the service worker) only runs in a secure context;")
        say("    - Chrome/Safari only offer \"Install app\" / \"Add to Home screen\"")
        say("      behaviour with offline support in a secure context;")
        say("    - the receipt camera works the same either way.")
        say()
        say("  \"localhost\" is exempt from that rule, but your phone reaching")
        say("  http://192.168.x.x is not. That is why this server makes its own")
        say("  certificate: you install the CA on the phone once, then every")
        say("  https://<your-ip>:<port> address is trusted.")
    else:
        say(f"  {YELLOW}HTTP mode is for a quick look on this computer only.{RESET}")
        say("  A phone opening http://<your-ip>:8080 is NOT a secure context, so:")
        say("    - no offline mode (no service worker),")
        say("    - no install prompt / add to home screen with offline support,")
        say("    - the camera may be blocked.")
        say("  Run without --http for the real thing.")


def print_cert_steps(cert_dir: Path, lan_url: str | None):
    ca_file = cert_dir / "bas-mate-ca.crt"
    heading("Install the certificate on your phone (one time)")
    say(f"  The file is: {ca_file}")
    if lan_url:
        parsed = urllib.parse.urlsplit(lan_url)
        say(f"  Or download it on the phone from this server (accept the warning once):")
        say(f"    {parsed.scheme}://{parsed.netloc}/bas-mate-ca.crt")
    say()
    say("  Android")
    say("    Settings > Security > Encryption & credentials > Install a certificate")
    say("    > CA certificate > Install anyway > choose bas-mate-ca.crt")
    say("    (Samsung: Settings > Security and privacy > More security settings >")
    say("     Install a certificate > CA certificate. Android shows a warning")
    say("     that your data cannot be monitored; that is expected for a local CA.)")
    say()
    say("  iPhone / iPad")
    say("    1. Open bas-mate-ca.crt and install the profile:")
    say("       Settings > General > VPN & Device Management > install the profile.")
    say("    2. Then enable it for HTTPS:")
    say("       Settings > General > About > Certificate Trust Settings >")
    say("       turn on full trust for \"OpenAusBAS Local CA\".")
    say("    3. Open the URL in Safari, then Share > Add to Home Screen.")
    say()
    say("  You can skip this: the site still works in a normal browser tab.")
    say("  You only lose offline mode and the \"install as an app\" behaviour.")
    say()


def print_install_steps():
    heading("Install to the home screen")
    say("  Android (Chrome): menu (three dots) > \"Install app\" / \"Add to Home screen\".")
    say("  iPhone (Safari): Share button > \"Add to Home Screen\".")
    say("  Once installed it opens full screen and works with no network, as long as")
    say("  the app was opened successfully once while connected.")
    say()
    say("  Careful: OpenAusBAS stores its database in this browser's storage.")
    say("  Clearing browser data / \"Clear storage\" for the site deletes your books.")
    say("  Export a .qbs backup from Settings > Data before you do that.")


def print_next_steps():
    heading("Next")
    say("  - Scan the QR code above with the phone camera (or type the LAN URL).")
    say("  - Keep this window open while you use the app on the phone.")
    say("  - Stop the server with Ctrl+C.")
    say()


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="serve.py",
        description=(
            "Serve the OpenAusBAS web build to your phone over the home network.\n"
            "Default mode is HTTPS on port 8443, with a local certificate authority\n"
            "in certs/ so the phone can install the app and work offline."
        ),
        epilog=(
            "Examples:\n"
            "  python3 tools/serve.py                     HTTPS on :8443 with a QR code\n"
            "  python3 tools/serve.py --http              HTTP on :8080 (localhost only)\n"
            "  python3 tools/serve.py --http --port 9000  HTTP on :9000\n"
            "  python3 tools/serve.py --check             check build/web and exit\n"
            "  python3 tools/serve.py --dir build/web --no-qr\n"
            "\nFiles:\n"
            "  build/web/   the compiled app (bash tools/build-web.sh)\n"
            "  certs/       generated local CA + server certificate (git-ignored)\n"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--dir", default=str(DEFAULT_WEB_DIR),
        help=f"folder to serve (default: {DEFAULT_WEB_DIR})",
    )
    parser.add_argument(
        "--http", action="store_true",
        help=f"plain HTTP instead of HTTPS (default port {DEFAULT_HTTP_PORT})",
    )
    parser.add_argument(
        "--port", type=int, default=None,
        help=f"port to listen on (default: {DEFAULT_HTTPS_PORT} HTTPS, {DEFAULT_HTTP_PORT} HTTP)",
    )
    parser.add_argument(
        "--bind", default="0.0.0.0",
        help="address to bind (default: 0.0.0.0, all interfaces; use 127.0.0.1 for this computer only)",
    )
    parser.add_argument(
        "--cert-dir", default=str(DEFAULT_CERT_DIR),
        help=f"where the local CA and server certificate live (default: {DEFAULT_CERT_DIR})",
    )
    parser.add_argument(
        "--check", action="store_true",
        help="only validate that the build folder is complete, then exit",
    )
    parser.add_argument(
        "--no-qr", action="store_true",
        help="do not print a QR code",
    )
    return parser


def _install_signal_handlers(server: ThreadingHTTPServer) -> None:
    def stop(_signum, _frame):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, stop)
    try:
        signal.signal(signal.SIGHUP, stop)
    except (AttributeError, ValueError):
        pass


def serve(args: argparse.Namespace) -> int:
    web_dir = Path(args.dir).expanduser().resolve()
    if not web_dir.is_dir():
        say(f"{RED}No web build at {web_dir}{RESET}")
        say()
        say("Build it first:")
        say("  bash tools/build-web.sh")
        return 2

    scheme = "http" if args.http else "https"
    port = args.port or (DEFAULT_HTTP_PORT if args.http else DEFAULT_HTTPS_PORT)

    cert_file = None
    cert_dir = Path(args.cert_dir).expanduser().resolve()
    ca_crt = cert_dir / "bas-mate-ca.crt"
    if scheme == "https":
        paths = ensure_certificates(cert_dir)
        cert_file = paths["crt"]
        key_file = paths["key"]
        ca_crt = paths["ca_crt"]
    elif ca_crt.is_file():
        # HTTP mode can still hand the phone the CA file for a later HTTPS run.
        pass

    lan_ips = lan_ipv4_addresses()
    urls: list[tuple[str, str]] = [
        ("local", f"{scheme}://localhost:{port}/"),
        ("local", f"{scheme}://127.0.0.1:{port}/"),
    ]
    urls += [("lan", f"{scheme}://{ip}:{port}/") for ip in lan_ips]
    primary = primary_lan_ip(lan_ips)
    primary_url = f"{scheme}://{primary}:{port}/" if primary else None

    handler = type("BoundBasMateHandler", (BasMateHandler,), {
        "ca_cert_file": str(ca_crt) if ca_crt.is_file() else None,
    })

    try:
        server = ThreadingHTTPServer(
            (args.bind, port), lambda *a, **kw: handler(*a, directory=str(web_dir), **kw)
        )
    except OSError as exc:
        say(f"{RED}Could not listen on {args.bind}:{port}: {exc}{RESET}")
        say("Is another copy of serve.py already running? Try --port 8444.")
        return 2

    if scheme == "https":
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        try:
            context.load_cert_chain(str(cert_file), str(key_file))
        except ssl.SSLError as exc:
            say(f"{RED}Could not load the certificate: {exc}{RESET}")
            say(f"Delete {cert_dir} and run again to regenerate it.")
            return 2
        server.socket = context.wrap_socket(server.socket, server_side=True)

    _install_signal_handlers(server)

    print_banner(scheme, web_dir, port, urls)
    print_https_explainer(scheme)

    if not args.no_qr and primary_url:
        heading("Scan this with your phone camera")
        printed = False
        try:
            printed = _print_qr(primary_url)
        except (UnicodeEncodeError, OSError):
            printed = False
        if not printed:
            say(f"  {YELLOW}(No QR code: install the 'qrcode' Python package for one.){RESET}")
            say(f"  Type this URL on the phone: {GREEN}{primary_url}{RESET}")
        else:
            say(f"  {GREEN}{primary_url}{RESET}")
        say()

    if scheme == "https":
        print_cert_steps(cert_dir, primary_url)
    else:
        heading("Certificate")
        say("  HTTP mode does not use a certificate (and therefore cannot install")
        say("  the app or work offline on a phone). Use the default HTTPS mode for")
        say("  that; the instructions are printed there.")
        say()

    print_install_steps()

    print_next_steps()
    rule()
    try:
        server.serve_forever(poll_interval=0.5)
    except KeyboardInterrupt:
        say()
        say("Stopping OpenAusBAS server. Your data is safe on the device.")
    finally:
        try:
            server.shutdown()
        except Exception:
            pass
        server.server_close()
        say("Server stopped.")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.check:
        return run_checks(Path(args.dir).expanduser().resolve())
    try:
        return serve(args)
    except ServeError as exc:
        say(f"{RED}{exc}{RESET}")
        return 2
    except KeyboardInterrupt:
        say()
        return 130


if __name__ == "__main__":
    sys.exit(main())
