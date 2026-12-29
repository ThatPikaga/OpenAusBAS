"""Portable TLS trust for the packaged app.

PyInstaller bundles its own Python/OpenSSL, which on Linux may not find the
system CA store, causing ``CERTIFICATE_VERIFY_FAILED`` on HTTPS requests.
Use certifi's bundled CA bundle when available, falling back to the platform
default context for source runs on unusual systems.
"""
from __future__ import annotations

import ssl


def ssl_context() -> ssl.SSLContext:
    """Return an SSL context trusting the bundled CA certificates."""
    try:
        import certifi
    except Exception:
        return ssl.create_default_context()
    try:
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return ssl.create_default_context()
