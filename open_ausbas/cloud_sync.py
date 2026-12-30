"""Cloud backup/sync for OpenAusBAS data files.

Supports Google Drive (hidden ``appDataFolder`` file), Dropbox (OAuth PKCE,
``/OpenAusBAS/openausbas-sync.qbs``) and Nextcloud (WebDAV, same path). The
mobile app speaks the same provider protocols.

Sync state is kept in a small JSON file::

    {"remote_time": "2024-01-01T00:00:00.000Z", "local_hash": "<sha256 hex>",
     "ledger": "/path/to/ledger.qbs", "provider": "...", "account": "...",
     "file_id": "..."}

The markers only count for the same ledger, provider, account and remote file;
otherwise they are ignored, which raises the conflict prompt instead of
overwriting anything.

Hash values refer to the bytes of the live ``local_path`` file (or, if that
file does not exist, the snapshot bytes being uploaded). For a snapshot upload
it is the live file's hash from when the snapshot was taken, so a later edit
is seen by the next sync.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import secrets
import sqlite3
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import webbrowser
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any, Dict, Optional, Tuple

from .certs import ssl_context
from .db import check_qbs, journal_pending, recover_journal

REMOTE_FILE_NAME = "openausbas-sync.qbs"
REMOTE_MIME_TYPE = "application/octet-stream"
SCOPES = [
    "openid",
    "https://www.googleapis.com/auth/userinfo.email",
    "https://www.googleapis.com/auth/drive.appdata",
]

_DRIVE_FILES_URL = "https://www.googleapis.com/drive/v3/files"
_DRIVE_UPLOAD_URL = "https://www.googleapis.com/upload/drive/v3/files"
_USERINFO_URL = "https://www.googleapis.com/oauth2/v2/userinfo"


CLOUD_PROVIDERS = ("google", "dropbox", "nextcloud")
CLOUD_PROVIDER_LABELS = {
    "google": "Google Drive",
    "dropbox": "Dropbox",
    "nextcloud": "Nextcloud",
}
NEXTCLOUD_REMOTE_FOLDER = "OpenAusBAS"
NEXTCLOUD_REMOTE_PATH = f"{NEXTCLOUD_REMOTE_FOLDER}/{REMOTE_FILE_NAME}"
DROPBOX_REMOTE_FOLDER = "/OpenAusBAS"
DROPBOX_REMOTE_PATH = f"{DROPBOX_REMOTE_FOLDER}/{REMOTE_FILE_NAME}"


class CloudSyncError(Exception):
    """Raised when cloud auth, network or local sync fails."""


@dataclass
class DropboxOAuthConfig:
    """App-owned Dropbox app key (PKCE: no secret is needed)."""

    app_key: str = ""

    @property
    def configured(self) -> bool:
        return bool(self.app_key.strip())

    @classmethod
    def from_dict(cls, data: Any) -> "DropboxOAuthConfig":
        if not isinstance(data, dict):
            return cls()
        source = data.get("installed") if isinstance(data.get("installed"), dict) else data
        if not isinstance(source, dict):
            return cls()
        value = source.get("app_key") or source.get("client_id")
        return cls(app_key=value.strip() if isinstance(value, str) else "")


def load_dropbox_oauth_config(
    asset_path: Optional[str] = None,
) -> DropboxOAuthConfig:
    """Load the Dropbox app key from env vars or bundled JSON."""
    app_key = (os.environ.get("OPENAUSBAS_DROPBOX_APP_KEY") or "").strip()
    if not app_key:
        app_key = (os.environ.get("DROPBOX_APP_KEY") or "").strip()
    if app_key:
        return DropboxOAuthConfig(app_key=app_key)
    if asset_path is None:
        from . import paths

        asset_path = paths.resource_path(
            "open_ausbas", "assets", "dropbox_oauth.json"
        )
    try:
        with open(asset_path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return DropboxOAuthConfig()
    return DropboxOAuthConfig.from_dict(data)


@dataclass
class GoogleOAuthConfig:
    """App-owned Google OAuth desktop client credentials."""

    client_id: str = ""
    client_secret: str = ""

    @property
    def configured(self) -> bool:
        return bool(self.client_id.strip())

    @classmethod
    def from_dict(cls, data: Any) -> "GoogleOAuthConfig":
        if not isinstance(data, dict):
            return cls()
        source = data.get("installed") if isinstance(data.get("installed"), dict) else data
        if not isinstance(source, dict):
            return cls()
        client_id = source.get("client_id")
        client_secret = source.get("client_secret")
        client_id = client_id.strip() if isinstance(client_id, str) else ""
        client_secret = (
            client_secret.strip() if isinstance(client_secret, str) else ""
        )
        return cls(client_id=client_id, client_secret=client_secret)


def load_google_oauth_config(
    asset_path: Optional[str] = None,
) -> GoogleOAuthConfig:
    """Load app-owned OAuth credentials from env vars or bundled JSON."""
    client_id = (os.environ.get("OPENAUSBAS_GOOGLE_CLIENT_ID") or "").strip()
    if not client_id:
        client_id = (os.environ.get("GOOGLE_OAUTH_CLIENT_ID") or "").strip()
    client_secret = (os.environ.get("OPENAUSBAS_GOOGLE_CLIENT_SECRET") or "").strip()
    if not client_secret:
        client_secret = (os.environ.get("GOOGLE_OAUTH_CLIENT_SECRET") or "").strip()
    if client_id:
        return GoogleOAuthConfig(client_id=client_id, client_secret=client_secret)

    if asset_path is None:
        from . import paths

        asset_path = paths.resource_path(
            "open_ausbas", "assets", "google_oauth.json"
        )
    try:
        with open(asset_path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return GoogleOAuthConfig()
    return GoogleOAuthConfig.from_dict(data)


@dataclass
class DriveFile:
    id: str
    name: str = REMOTE_FILE_NAME
    modified_time: str = ""  # RFC3339
    md5: str = ""
    size: int = 0


@dataclass
class SyncResult:
    action: str  # noop | uploaded | downloaded | conflict | conflict_uploaded | conflict_downloaded
    message: str
    pulled: bool = False
    pushed: bool = False
    conflict_path: Optional[str] = None
    local_modified_time: Optional[str] = None
    local_size: Optional[int] = None
    remote_modified_time: Optional[str] = None
    remote_size: Optional[int] = None


class CloudDrive:
    """Duck-typed Drive interface; tests implement this without network."""

    #: Which account/server is signed in. Empty when the remote file id is
    #: already unique per account (Google Drive).
    identity = ""

    def find_file(self) -> Optional[DriveFile]:
        raise NotImplementedError

    def download(self, file_id: str) -> bytes:
        raise NotImplementedError

    def upload(self, data: bytes, file_id: Optional[str] = None) -> DriveFile:
        raise NotImplementedError


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: str) -> str:
    digest = hashlib.sha256()
    try:
        with open(path, "rb") as fh:
            for chunk in iter(lambda: fh.read(1024 * 1024), b""):
                digest.update(chunk)
    except OSError as exc:
        raise CloudSyncError(f"Could not read {path}: {exc}") from exc
    return digest.hexdigest()


def _read_bytes(path: str) -> bytes:
    try:
        with open(path, "rb") as fh:
            return fh.read()
    except OSError as exc:
        raise CloudSyncError(f"Could not read {path}: {exc}") from exc


def _write_atomic(path: str, data: bytes) -> None:
    """Write via a temp file in the same directory and os.replace."""
    directory = os.path.dirname(os.path.abspath(path)) or "."
    try:
        os.makedirs(directory, exist_ok=True)
        fd, tmp_path = tempfile.mkstemp(
            dir=directory, prefix=".openausbas-", suffix=".tmp"
        )
    except OSError as exc:
        raise CloudSyncError(f"Could not prepare write for {path}: {exc}") from exc
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_path, path)
    except OSError as exc:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise CloudSyncError(f"Could not write {path}: {exc}") from exc
    except Exception:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise


def _parse_remote_time(value: str) -> Optional[datetime]:
    if not value:
        return None
    text = value.strip()
    if text.endswith("Z") or text.endswith("z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


class GoogleDriveClient(CloudDrive):
    """Google Drive appdata sync client using urllib and google-auth."""

    def __init__(
        self,
        config_dir: str,
        oauth_config: Optional[GoogleOAuthConfig] = None,
    ):
        self.config_dir = os.path.abspath(os.path.expanduser(config_dir))
        self.token_path = os.path.join(self.config_dir, "google_token.json")
        self._oauth_config = oauth_config
        self._creds: Any = None
        self._email_cache: Optional[str] = None
        self._load_token()

    # ------------------------------------------------------------------ auth
    @staticmethod
    def _import_credentials():
        try:
            from google.auth.transport.requests import Request
            from google.oauth2.credentials import Credentials
        except ImportError as exc:  # pragma: no cover - depends on env
            raise CloudSyncError(
                "Google Drive sync requires google-auth-oauthlib. "
                "Install with: pip install google-auth-oauthlib"
            ) from exc
        return Credentials, Request

    @staticmethod
    def _import_flow():
        try:
            from google_auth_oauthlib.flow import InstalledAppFlow
        except ImportError as exc:  # pragma: no cover - depends on env
            raise CloudSyncError(
                "Google Drive sync requires google-auth-oauthlib. "
                "Install with: pip install google-auth-oauthlib"
            ) from exc
        return InstalledAppFlow

    def _load_token(self) -> None:
        if not os.path.exists(self.token_path):
            return
        try:
            Credentials, _ = self._import_credentials()
        except CloudSyncError:
            return
        try:
            with open(self.token_path, encoding="utf-8") as fh:
                info = json.load(fh)
            if not isinstance(info, dict):
                return
            self._creds = Credentials.from_authorized_user_info(info, SCOPES)
        except Exception:
            self._creds = None

    def _save_token(self) -> None:
        if self._creds is None:
            return
        try:
            os.makedirs(self.config_dir, exist_ok=True)
            data = self._creds.to_json()
            fd, tmp_path = tempfile.mkstemp(
                dir=self.config_dir, prefix=".google-token-", suffix=".tmp"
            )
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as fh:
                    fh.write(data)
                os.chmod(tmp_path, 0o600)
                os.replace(tmp_path, self.token_path)
                try:
                    os.chmod(self.token_path, 0o600)
                except OSError:
                    pass
            except Exception:
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass
                raise
        except OSError as exc:
            raise CloudSyncError(f"Could not save Google token: {exc}") from exc

    def _ensure_credentials(self) -> None:
        if self._creds is None:
            self._load_token()
        if self._creds is None:
            raise CloudSyncError("Google Drive is not connected. Connect first.")

        creds = self._creds
        if getattr(creds, "valid", False):
            return
        if getattr(creds, "expired", False) and getattr(creds, "refresh_token", None):
            _, Request = self._import_credentials()
            try:
                creds.refresh(Request())
            except Exception as exc:
                raise CloudSyncError(f"Google token refresh failed: {exc}") from exc
            self._save_token()
            return
        raise CloudSyncError("Google Drive session expired. Please reconnect.")

    @property
    def is_connected(self) -> bool:
        creds = self._creds
        if creds is None:
            return False
        return bool(
            getattr(creds, "valid", False) or getattr(creds, "refresh_token", None)
        )

    @property
    def email(self) -> Optional[str]:
        if self._email_cache:
            return self._email_cache
        creds = self._creds
        if creds is None:
            return None

        id_token = getattr(creds, "id_token", None)
        if isinstance(id_token, str) and id_token.count(".") >= 2:
            try:
                payload = id_token.split(".")[1]
                payload += "=" * (-len(payload) % 4)
                decoded = json.loads(base64.urlsafe_b64decode(payload).decode("utf-8"))
                email = decoded.get("email")
                if isinstance(email, str) and email:
                    self._email_cache = email
                    return email
            except Exception:
                pass

        try:
            raw = self._request(_USERINFO_URL)
            parsed = json.loads(raw.decode("utf-8"))
            email = parsed.get("email") if isinstance(parsed, dict) else None
            if isinstance(email, str) and email:
                self._email_cache = email
                return email
        except Exception:
            return None
        return None

    def connect(
        self,
        open_browser: bool = True,
        oauth_config: Optional[GoogleOAuthConfig] = None,
    ) -> Optional[str]:
        """Run the loopback PKCE OAuth flow, save token, return email."""
        config_source = oauth_config or self._oauth_config
        if config_source is None:
            config_source = load_google_oauth_config()
        if not config_source.configured:
            raise CloudSyncError(
                "Sign in with Google is not configured in this build."
            )
        InstalledAppFlow = self._import_flow()
        self._import_credentials()
        config = {
            "installed": {
                "client_id": config_source.client_id.strip(),
                "client_secret": (config_source.client_secret or "").strip(),
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": "https://oauth2.googleapis.com/token",
                "redirect_uris": ["http://localhost"],
            }
        }
        try:
            flow = InstalledAppFlow.from_client_config(config, SCOPES)
            creds = flow.run_local_server(
                port=0,
                open_browser=open_browser,
                autogenerate_code_verifier=True,
                prompt="select_account",
                timeout_seconds=300,
            )
        except Exception as exc:
            raise CloudSyncError(f"Google sign-in failed: {exc}") from exc
        self._creds = creds
        self._email_cache = None
        self._save_token()
        return self.email

    def disconnect(self) -> None:
        self._creds = None
        self._email_cache = None
        try:
            if os.path.exists(self.token_path):
                os.unlink(self.token_path)
        except OSError as exc:
            raise CloudSyncError(f"Could not remove Google token: {exc}") from exc

    # ------------------------------------------------------------------ HTTP
    def _request(
        self,
        url: str,
        method: str = "GET",
        data: Optional[bytes] = None,
        headers: Optional[Dict[str, str]] = None,
        timeout: float = 60.0,
    ) -> bytes:
        self._ensure_credentials()
        request_headers = {
            "Authorization": f"Bearer {self._creds.token}",
        }
        if headers:
            request_headers.update(headers)
        request = urllib.request.Request(
            url, data=data, headers=request_headers, method=method
        )
        try:
            with urllib.request.urlopen(
                request, timeout=timeout, context=ssl_context()
            ) as response:
                return response.read()
        except urllib.error.HTTPError as exc:
            detail = ""
            try:
                detail = exc.read().decode("utf-8", "replace")[:300]
            except Exception:
                detail = str(exc)
            raise CloudSyncError(
                f"Google Drive request failed ({exc.code}): {detail}"
            ) from exc
        except urllib.error.URLError as exc:
            raise CloudSyncError(
                f"Google Drive request failed: {exc.reason}"
            ) from exc
        except OSError as exc:
            raise CloudSyncError(f"Google Drive request failed: {exc}") from exc

    @staticmethod
    def _parse_file(payload: Any) -> DriveFile:
        if not isinstance(payload, dict) or not payload.get("id"):
            raise CloudSyncError("Unexpected response from Google Drive.")
        raw_size = payload.get("size")
        try:
            size = int(raw_size) if raw_size not in (None, "") else 0
        except (TypeError, ValueError):
            size = 0
        return DriveFile(
            id=str(payload["id"]),
            name=str(payload.get("name") or REMOTE_FILE_NAME),
            modified_time=str(payload.get("modifiedTime") or ""),
            md5=str(payload.get("md5Checksum") or ""),
            size=size,
        )

    def find_file(self) -> Optional[DriveFile]:
        query = urllib.parse.quote(REMOTE_FILE_NAME, safe="")
        url = (
            f"{_DRIVE_FILES_URL}?spaces=appDataFolder"
            f"&q=name%3D%27{query}%27"
            "&fields=files(id,name,modifiedTime,md5Checksum,size)"
            "&pageSize=10"
        )
        raw = self._request(url)
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError) as exc:
            raise CloudSyncError("Could not parse Google Drive response.") from exc
        files = payload.get("files") if isinstance(payload, dict) else None
        if not files:
            return None
        if not isinstance(files, list):
            raise CloudSyncError("Unexpected response from Google Drive.")
        return self._parse_file(files[0])

    def download(self, file_id: str) -> bytes:
        quoted = urllib.parse.quote(str(file_id), safe="")
        url = f"{_DRIVE_FILES_URL}/{quoted}?alt=media"
        return self._request(url)

    def upload(self, data: bytes, file_id: Optional[str] = None) -> DriveFile:
        fields = "id,name,modifiedTime,md5Checksum"
        if file_id:
            quoted = urllib.parse.quote(str(file_id), safe="")
            url = (
                f"{_DRIVE_UPLOAD_URL}/{quoted}"
                f"?uploadType=media&fields={fields}"
            )
            raw = self._request(
                url,
                method="PATCH",
                data=data,
                headers={"Content-Type": REMOTE_MIME_TYPE},
            )
        else:
            boundary = f"openausbas-{uuid.uuid4().hex}"
            metadata = json.dumps(
                {
                    "name": REMOTE_FILE_NAME,
                    "parents": ["appDataFolder"],
                },
                separators=(",", ":"),
            ).encode("utf-8")
            boundary_bytes = boundary.encode("ascii")
            body = (
                b"--" + boundary_bytes + b"\r\n"
                b"Content-Type: application/json; charset=UTF-8\r\n\r\n"
                + metadata
                + b"\r\n--" + boundary_bytes + b"\r\n"
                b"Content-Type: " + REMOTE_MIME_TYPE.encode("ascii") + b"\r\n\r\n"
                + data
                + b"\r\n--" + boundary_bytes + b"--\r\n"
            )
            url = (
                f"{_DRIVE_UPLOAD_URL}"
                f"?uploadType=multipart&fields={fields}"
            )
            raw = self._request(
                url,
                method="POST",
                data=body,
                headers={
                    "Content-Type": f"multipart/related; boundary={boundary}",
                },
            )
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError) as exc:
            raise CloudSyncError("Could not parse Google Drive response.") from exc
        return self._parse_file(payload)


def _body_preview(body: bytes) -> str:
    try:
        return body.decode("utf-8", "replace").strip()[:300]
    except Exception:
        return ""


def _xml_tag(text: str, tag: str) -> str:
    match = re.search(
        rf"<[A-Za-z0-9_-]+:{re.escape(tag)}[^>]*>([^<]+)</[A-Za-z0-9_-]+:{re.escape(tag)}>"
        rf"|(?:^|>)\s*<{re.escape(tag)}[^>]*>([^<]+)</{re.escape(tag)}>",
        text,
        re.IGNORECASE,
    )
    if not match:
        return ""
    return (match.group(1) or match.group(2) or "").strip()


def _http_date_to_iso(value: str) -> str:
    text = (value or "").strip()
    if not text:
        return ""
    try:
        parsed = parsedate_to_datetime(text)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except (TypeError, ValueError):
        pass
    return text


def _http_request(
    url: str,
    method: str = "GET",
    headers: Optional[Dict[str, str]] = None,
    data: Optional[bytes] = None,
    timeout: float = 60.0,
) -> Tuple[int, Dict[str, str], bytes]:
    request = urllib.request.Request(
        url, data=data, headers=headers or {}, method=method
    )
    try:
        with urllib.request.urlopen(
            request, timeout=timeout, context=ssl_context()
        ) as response:
            return response.getcode(), dict(response.headers.items()), response.read()
    except urllib.error.HTTPError as exc:
        detail = b""
        try:
            detail = exc.read()
        except Exception:
            detail = b""
        return exc.code, dict(exc.headers.items()) if exc.headers else {}, detail
    except urllib.error.URLError as exc:
        raise CloudSyncError(f"Network request failed: {exc.reason}") from exc
    except OSError as exc:
        raise CloudSyncError(f"Network request failed: {exc}") from exc


def _write_private_json(path: str, data: Dict[str, Any]) -> None:
    directory = os.path.dirname(os.path.abspath(path)) or "."
    try:
        os.makedirs(directory, exist_ok=True)
        fd, tmp_path = tempfile.mkstemp(
            dir=directory, prefix=".openausbas-", suffix=".tmp"
        )
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2)
        try:
            os.chmod(tmp_path, 0o600)
        except OSError:
            pass
        os.replace(tmp_path, path)
    except OSError as exc:
        raise CloudSyncError(f"Could not save credentials file: {exc}") from exc


def _read_json(path: str) -> Dict[str, Any]:
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


class NextcloudClient(CloudDrive):
    """Nextcloud/WebDAV sync client using an app password."""

    def __init__(
        self,
        config_dir: str,
        server_url: Optional[str] = None,
        username: Optional[str] = None,
        password: Optional[str] = None,
        timeout: float = 30.0,
    ):
        self.config_dir = os.path.abspath(os.path.expanduser(config_dir))
        self.account_path = os.path.join(self.config_dir, "nextcloud_account.json")
        self.timeout = timeout
        saved = _read_json(self.account_path)
        self.server_url = self._normalize_server(
            server_url if server_url is not None else str(saved.get("server_url") or "")
        )
        self.username = (
            username if username is not None else str(saved.get("username") or "")
        ).strip()
        self.password = (
            password if password is not None else str(saved.get("password") or "")
        )

    @staticmethod
    def _normalize_server(value: str) -> str:
        text = (value or "").strip().rstrip("/")
        if text and "://" not in text:
            text = "https://" + text
        return text

    @property
    def is_connected(self) -> bool:
        return bool(self.server_url and self.username and self.password)

    @property
    def identity(self) -> str:
        return f"{self.server_url}\n{self.username}"

    @property
    def display_name(self) -> Optional[str]:
        if not self.is_connected:
            return None
        host = urllib.parse.urlsplit(self.server_url).netloc or self.server_url
        return f"{self.username} @ {host}"

    @property
    def email(self) -> Optional[str]:
        return self.display_name

    def _auth_header(self) -> str:
        raw = f"{self.username}:{self.password}".encode("utf-8")
        return "Basic " + base64.b64encode(raw).decode("ascii")

    def _dav_url(self, relative: str) -> str:
        user = urllib.parse.quote(self.username, safe="")
        rel = urllib.parse.quote(relative.strip("/"), safe="/")
        return f"{self.server_url}/remote.php/dav/files/{user}/{rel}"

    def _dav(
        self,
        url: str,
        method: str = "GET",
        data: Optional[bytes] = None,
        headers: Optional[Dict[str, str]] = None,
    ) -> Tuple[int, Dict[str, str], bytes]:
        merged = {"Authorization": self._auth_header()}
        if headers:
            merged.update(headers)
        return _http_request(url, method, merged, data, timeout=self.timeout)

    def _verify(self) -> None:
        status, _headers, body = self._dav(
            self._dav_url(""),
            "PROPFIND",
            b'<?xml version="1.0"?><d:propfind xmlns:d="DAV:"><d:prop>'
            b"<d:resourcetype/></d:prop></d:propfind>",
            {"Depth": "0", "Content-Type": "application/xml; charset=utf-8"},
        )
        if status not in (200, 207):
            raise CloudSyncError(
                f"Nextcloud sign-in failed ({status}): {_body_preview(body)}"
            )

    def connect(self, server_url: str, username: str, password: str) -> str:
        self.server_url = self._normalize_server(server_url)
        self.username = (username or "").strip()
        self.password = password or ""
        if not self.is_connected:
            raise CloudSyncError(
                "Enter the Nextcloud server URL, username and app password."
            )
        self._verify()
        _write_private_json(
            self.account_path,
            {
                "server_url": self.server_url,
                "username": self.username,
                "password": self.password,
            },
        )
        return self.display_name or self.username

    def disconnect(self) -> None:
        self.password = ""
        try:
            if os.path.exists(self.account_path):
                os.unlink(self.account_path)
        except OSError as exc:
            raise CloudSyncError(
                f"Could not remove Nextcloud credentials: {exc}"
            ) from exc

    def find_file(self) -> Optional[DriveFile]:
        if not self.is_connected:
            raise CloudSyncError("Nextcloud is not connected. Connect first.")
        status, _headers, body = self._dav(
            self._dav_url(NEXTCLOUD_REMOTE_PATH),
            "PROPFIND",
            b'<?xml version="1.0"?><d:propfind xmlns:d="DAV:"><d:prop>'
            b"<d:getlastmodified/><d:getcontentlength/></d:prop></d:propfind>",
            {"Depth": "0", "Content-Type": "application/xml; charset=utf-8"},
        )
        if status == 404:
            return None
        if status not in (200, 207):
            raise CloudSyncError(
                f"Nextcloud request failed ({status}): {_body_preview(body)}"
            )
        text = body.decode("utf-8", "replace")
        modified = _xml_tag(text, "getlastmodified")
        size_text = _xml_tag(text, "getcontentlength")
        try:
            size = int(size_text) if size_text else 0
        except ValueError:
            size = 0
        return DriveFile(
            id=NEXTCLOUD_REMOTE_PATH,
            name=REMOTE_FILE_NAME,
            modified_time=_http_date_to_iso(modified),
            size=size,
        )

    def download(self, file_id: str) -> bytes:
        if not self.is_connected:
            raise CloudSyncError("Nextcloud is not connected. Connect first.")
        status, _headers, body = self._dav(self._dav_url(NEXTCLOUD_REMOTE_PATH))
        if status != 200:
            raise CloudSyncError(
                f"Nextcloud download failed ({status}): {_body_preview(body)}"
            )
        return body

    def upload(self, data: bytes, file_id: Optional[str] = None) -> DriveFile:
        if not self.is_connected:
            raise CloudSyncError("Nextcloud is not connected. Connect first.")
        status, _headers, body = self._dav(
            self._dav_url(NEXTCLOUD_REMOTE_FOLDER), "MKCOL"
        )
        if status not in (200, 201, 204, 405, 409):
            raise CloudSyncError(
                f"Nextcloud folder creation failed ({status}): {_body_preview(body)}"
            )
        status, _headers, body = self._dav(
            self._dav_url(NEXTCLOUD_REMOTE_PATH),
            "PUT",
            data,
            {"Content-Type": REMOTE_MIME_TYPE},
        )
        if status not in (200, 201, 204):
            raise CloudSyncError(
                f"Nextcloud upload failed ({status}): {_body_preview(body)}"
            )
        remote = self.find_file()
        if remote is not None:
            return remote
        return DriveFile(
            id=NEXTCLOUD_REMOTE_PATH,
            name=REMOTE_FILE_NAME,
            modified_time=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            size=len(data),
        )


class DropboxClient(CloudDrive):
    """Dropbox API v2 sync client with PKCE OAuth and refresh tokens."""

    TOKEN_URL = "https://api.dropboxapi.com/oauth2/token"
    API_URL = "https://api.dropboxapi.com/2"
    CONTENT_URL = "https://content.dropboxapi.com/2"

    def __init__(
        self,
        config_dir: str,
        oauth_config: Optional[DropboxOAuthConfig] = None,
        timeout: float = 60.0,
    ):
        self.config_dir = os.path.abspath(os.path.expanduser(config_dir))
        self.token_path = os.path.join(self.config_dir, "dropbox_token.json")
        self._oauth_config = oauth_config
        self.timeout = timeout
        self._token = _read_json(self.token_path)

    @property
    def identity(self) -> str:
        return str(self._token.get("account_id")
                   or self._token.get("email") or "")

    @property
    def is_connected(self) -> bool:
        return bool(
            self._token.get("refresh_token") or self._token.get("access_token")
        )

    @property
    def display_name(self) -> Optional[str]:
        value = (
            self._token.get("email")
            or self._token.get("account_name")
            or self._token.get("account_id")
        )
        return str(value) if value else None

    @property
    def email(self) -> Optional[str]:
        return self.display_name

    def _save_token(self) -> None:
        _write_private_json(self.token_path, self._token)

    def _config(
        self, oauth_config: Optional[DropboxOAuthConfig]
    ) -> DropboxOAuthConfig:
        cfg = oauth_config or self._oauth_config or load_dropbox_oauth_config()
        if not cfg.configured:
            stored = str(self._token.get("app_key") or "").strip()
            if stored:
                return DropboxOAuthConfig(app_key=stored)
        return cfg

    @staticmethod
    def _token_error(body: bytes, status: int) -> str:
        try:
            data = json.loads(body.decode("utf-8"))
            if isinstance(data, dict):
                detail = (
                    data.get("error_description")
                    or data.get("error_summary")
                    or data.get("error")
                )
                if isinstance(detail, dict):
                    detail = detail.get("summary") or json.dumps(detail)
                if detail:
                    return str(detail)
        except (ValueError, UnicodeDecodeError):
            pass
        return _body_preview(body) or f"HTTP {status}"

    def begin_connect(
        self,
        open_browser: bool = True,
        oauth_config: Optional[DropboxOAuthConfig] = None,
    ) -> Tuple[str, str]:
        cfg = self._config(oauth_config)
        if not cfg.configured:
            raise CloudSyncError(
                "Dropbox sync is not configured in this build. "
                "Set OPENAUSBAS_DROPBOX_APP_KEY or add a Dropbox app key."
            )
        verifier = secrets.token_urlsafe(64)
        challenge = (
            base64.urlsafe_b64encode(
                hashlib.sha256(verifier.encode("ascii")).digest()
            )
            .decode("ascii")
            .rstrip("=")
        )
        params = {
            "client_id": cfg.app_key,
            "response_type": "code",
            "token_access_type": "offline",
            "code_challenge": challenge,
            "code_challenge_method": "S256",
        }
        url = "https://www.dropbox.com/oauth2/authorize?" + urllib.parse.urlencode(
            params
        )
        if open_browser:
            try:
                webbrowser.open(url)
            except Exception:
                pass
        return url, verifier

    def finish_connect(
        self,
        code: str,
        verifier: str,
        oauth_config: Optional[DropboxOAuthConfig] = None,
    ) -> Optional[str]:
        cfg = self._config(oauth_config)
        if not cfg.configured:
            raise CloudSyncError(
                "Dropbox sync is not configured in this build. "
                "Set OPENAUSBAS_DROPBOX_APP_KEY or add a Dropbox app key."
            )
        cleaned = (code or "").strip()
        if not cleaned:
            raise CloudSyncError("Dropbox sign-in was cancelled.")
        payload = urllib.parse.urlencode(
            {
                "client_id": cfg.app_key,
                "code": cleaned,
                "code_verifier": verifier,
                "grant_type": "authorization_code",
            }
        ).encode("utf-8")
        status, _headers, body = _http_request(
            self.TOKEN_URL,
            "POST",
            {"Content-Type": "application/x-www-form-urlencoded"},
            payload,
            timeout=self.timeout,
        )
        if status != 200:
            raise CloudSyncError(
                "Dropbox sign-in failed: " + self._token_error(body, status)
            )
        try:
            token = json.loads(body.decode("utf-8"))
        except (ValueError, UnicodeDecodeError) as exc:
            raise CloudSyncError("Could not parse Dropbox sign-in response.") from exc
        if not isinstance(token, dict) or not token.get("access_token"):
            raise CloudSyncError("Dropbox sign-in did not return a token.")
        expires_in = token.get("expires_in")
        try:
            expires_at = time.time() + int(expires_in) if expires_in else 0
        except (TypeError, ValueError):
            expires_at = 0
        self._token = {
            "access_token": str(token.get("access_token") or ""),
            "refresh_token": str(token.get("refresh_token") or ""),
            "expires_at": expires_at,
            "account_id": str(token.get("account_id") or ""),
            "app_key": cfg.app_key,
        }
        self._save_token()
        self._load_account_info()
        self._save_token()
        return self.display_name

    def connect(
        self,
        open_browser: bool = True,
        oauth_config: Optional[DropboxOAuthConfig] = None,
        code_prompt: Optional[Any] = None,
    ) -> Optional[str]:
        url, verifier = self.begin_connect(open_browser, oauth_config)
        if code_prompt is None:
            raise CloudSyncError(
                "Approve OpenAusBAS in Dropbox, then paste the authorisation code."
            )
        code = code_prompt(url)
        return self.finish_connect(str(code or ""), verifier, oauth_config)

    def _load_account_info(self) -> None:
        try:
            status, _headers, body = self._dropbox(
                "/users/get_current_account",
                "POST",
                data=b"null",
                content_type="application/json",
            )
            if status != 200:
                return
            data = json.loads(body.decode("utf-8"))
            if not isinstance(data, dict):
                return
            email = data.get("email")
            name = data.get("name") if isinstance(data.get("name"), dict) else {}
            display = name.get("display_name") or name.get("given_name")
            if isinstance(email, str) and email:
                self._token["email"] = email
            if isinstance(display, str) and display:
                self._token["account_name"] = display
            if not self._token.get("account_id") and isinstance(
                data.get("account_id"), str
            ):
                self._token["account_id"] = data["account_id"]
        except Exception:
            pass

    def _refresh_token(self) -> None:
        refresh = str(self._token.get("refresh_token") or "").strip()
        cfg = self._config(None)
        if not refresh or not cfg.configured:
            raise CloudSyncError("Dropbox session expired. Please reconnect.")
        payload = urllib.parse.urlencode(
            {
                "client_id": cfg.app_key,
                "refresh_token": refresh,
                "grant_type": "refresh_token",
            }
        ).encode("utf-8")
        status, _headers, body = _http_request(
            self.TOKEN_URL,
            "POST",
            {"Content-Type": "application/x-www-form-urlencoded"},
            payload,
            timeout=self.timeout,
        )
        if status != 200:
            raise CloudSyncError("Dropbox session expired. Please reconnect.")
        try:
            token = json.loads(body.decode("utf-8"))
        except (ValueError, UnicodeDecodeError) as exc:
            raise CloudSyncError("Could not parse Dropbox token refresh response.") from exc
        if not isinstance(token, dict) or not token.get("access_token"):
            raise CloudSyncError("Dropbox session expired. Please reconnect.")
        self._token["access_token"] = str(token.get("access_token") or "")
        if token.get("refresh_token"):
            self._token["refresh_token"] = str(token["refresh_token"])
        expires_in = token.get("expires_in")
        try:
            self._token["expires_at"] = (
                time.time() + int(expires_in) if expires_in else 0
            )
        except (TypeError, ValueError):
            self._token["expires_at"] = 0
        self._save_token()

    def _ensure_token(self) -> None:
        access = str(self._token.get("access_token") or "").strip()
        expires_at = float(self._token.get("expires_at") or 0)
        if access and (expires_at == 0 or expires_at > time.time() + 60):
            return
        if self._token.get("refresh_token"):
            self._refresh_token()
            return
        raise CloudSyncError("Dropbox is not connected. Connect first.")

    def _dropbox(
        self,
        path: str,
        method: str = "POST",
        data: Optional[bytes] = None,
        content_type: str = "application/json",
        headers: Optional[Dict[str, str]] = None,
        content: bool = False,
        retry: bool = True,
    ) -> Tuple[int, Dict[str, str], bytes]:
        if not self.is_connected:
            raise CloudSyncError("Dropbox is not connected. Connect first.")
        self._ensure_token()
        base = self.CONTENT_URL if content else self.API_URL
        merged = {
            "Authorization": "Bearer "
            + str(self._token.get("access_token") or ""),
        }
        if content_type:
            merged["Content-Type"] = content_type
        if headers:
            merged.update(headers)
        status, resp_headers, body = _http_request(
            base + path, method, merged, data, timeout=self.timeout
        )
        if status == 401 and retry:
            self._refresh_token()
            return self._dropbox(
                path, method, data, content_type, headers, content, retry=False
            )
        return status, resp_headers, body

    def find_file(self) -> Optional[DriveFile]:
        body = json.dumps({"path": DROPBOX_REMOTE_PATH}).encode("utf-8")
        status, _headers, raw = self._dropbox(
            "/files/get_metadata", "POST", body, "application/json"
        )
        if status == 409 and b"path/not_found" in raw:
            return None
        if status != 200:
            raise CloudSyncError(
                f"Dropbox request failed ({status}): {_body_preview(raw)}"
            )
        try:
            meta = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError) as exc:
            raise CloudSyncError("Could not parse Dropbox response.") from exc
        if not isinstance(meta, dict):
            raise CloudSyncError("Unexpected response from Dropbox.")
        return DriveFile(
            id=DROPBOX_REMOTE_PATH,
            name=REMOTE_FILE_NAME,
            modified_time=str(
                meta.get("server_modified") or meta.get("client_modified") or ""
            ),
            md5=str(meta.get("content_hash") or ""),
            size=int(meta.get("size") or 0),
        )

    def download(self, file_id: str) -> bytes:
        path = (
            file_id
            if file_id and str(file_id).startswith("/")
            else DROPBOX_REMOTE_PATH
        )
        arg = json.dumps({"path": path}, separators=(",", ":"))
        status, _headers, body = self._dropbox(
            "/files/download",
            "POST",
            None,
            None,
            {"Dropbox-API-Arg": arg},
            content=True,
        )
        if status != 200:
            raise CloudSyncError(
                f"Dropbox download failed ({status}): {_body_preview(body)}"
            )
        return body

    def upload(self, data: bytes, file_id: Optional[str] = None) -> DriveFile:
        folder_body = json.dumps(
            {"path": DROPBOX_REMOTE_FOLDER, "autorename": False}
        ).encode("utf-8")
        status, _headers, body = self._dropbox(
            "/files/create_folder_v2", "POST", folder_body, "application/json"
        )
        if status not in (200, 409):
            raise CloudSyncError(
                f"Dropbox folder creation failed ({status}): {_body_preview(body)}"
            )
        arg = json.dumps(
            {
                "path": DROPBOX_REMOTE_PATH,
                "mode": "overwrite",
                "autorename": False,
                "mute": True,
            },
            separators=(",", ":"),
        )
        status, _headers, body = self._dropbox(
            "/files/upload",
            "POST",
            data,
            REMOTE_MIME_TYPE,
            {"Dropbox-API-Arg": arg},
            content=True,
        )
        if status != 200:
            raise CloudSyncError(
                f"Dropbox upload failed ({status}): {_body_preview(body)}"
            )
        try:
            meta = json.loads(body.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            meta = {}
        modified = ""
        size = len(data)
        if isinstance(meta, dict):
            modified = str(
                meta.get("server_modified") or meta.get("client_modified") or ""
            )
            try:
                size = int(meta.get("size") or len(data))
            except (TypeError, ValueError):
                size = len(data)
        if not modified:
            modified = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        return DriveFile(
            id=DROPBOX_REMOTE_PATH,
            name=REMOTE_FILE_NAME,
            modified_time=modified,
            size=size,
        )

    def disconnect(self) -> None:
        try:
            if self.is_connected and self._token.get("access_token"):
                self._dropbox(
                    "/auth/token/revoke",
                    "POST",
                    b"null",
                    "application/json",
                    retry=False,
                )
        except Exception:
            pass
        self._token = {}
        try:
            if os.path.exists(self.token_path):
                os.unlink(self.token_path)
        except OSError as exc:
            raise CloudSyncError(f"Could not remove Dropbox token: {exc}") from exc


def _validate_qbs_bytes(
    data: bytes, provider_name: str = "Google Drive"
) -> None:
    """Ensure downloaded bytes are a sound .qbs with a ``bas`` table."""
    if not data:
        raise CloudSyncError(f"Downloaded {provider_name} copy is empty.")
    try:
        with tempfile.TemporaryDirectory(prefix="openausbas-validate-") as tmp:
            path = os.path.join(tmp, "download.qbs")
            with open(path, "wb") as fh:
                fh.write(data)
            check_qbs(path)
    except ValueError as exc:
        raise CloudSyncError(
            f"Downloaded {provider_name} copy is not a valid .qbs database: "
            f"{exc}"
        ) from exc
    except OSError as exc:
        raise CloudSyncError(
            f"Could not prepare validation file: {exc}"
        ) from exc


def _recover(path: str) -> None:
    try:
        recover_journal(path)
    except ValueError as exc:
        raise CloudSyncError(str(exc)) from exc


def _format_local_time(timestamp: float) -> str:
    return datetime.fromtimestamp(timestamp, tz=timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )


class SyncEngine:
    """Two-way sync between a local .qbs file and a CloudDrive."""

    def __init__(
        self,
        drive: CloudDrive,
        local_path: str,
        state_path: str,
        backup_dir: Optional[str] = None,
        provider_name: str = "Google Drive",
    ):
        self.drive = drive
        self.provider_name = provider_name
        self.local_path = os.path.abspath(os.path.expanduser(local_path))
        self.state_path = os.path.abspath(os.path.expanduser(state_path))
        if backup_dir is None:
            backup_dir = os.path.join(
                os.path.dirname(self.local_path) or ".", "backups"
            )
        self.backup_dir = os.path.abspath(os.path.expanduser(backup_dir))
        self._state = self._load_state()
        # snapshot path -> live file hash at the moment it was taken
        self._snapshot_hashes: Dict[str, str] = {}

    # ----------------------------------------------------------------- state
    _BINDING_KEYS = ("ledger", "provider", "account", "file_id")

    def _load_state(self) -> Dict[str, Optional[str]]:
        state: Dict[str, Optional[str]] = {
            "remote_time": None,
            "local_hash": None,
        }
        try:
            with open(self.state_path, encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError):
            return state
        if isinstance(data, dict):
            for key in ("remote_time", "local_hash") + self._BINDING_KEYS:
                if isinstance(data.get(key), str):
                    state[key] = data[key]
        return state

    def _save_state(self) -> None:
        data = json.dumps(self._state, indent=2).encode("utf-8")
        _write_atomic(self.state_path, data)

    @property
    def state(self) -> dict:
        return dict(self._state)

    def _binding(self, file_id: str) -> Dict[str, str]:
        return {
            "ledger": os.path.normcase(os.path.realpath(self.local_path)),
            "provider": self.provider_name,
            "account": str(getattr(self.drive, "identity", "") or ""),
            "file_id": str(file_id),
        }

    def _markers(
        self, remote: DriveFile, local_hash: Optional[str]
    ) -> Tuple[Optional[str], Optional[str]]:
        """Saved (remote_time, local_hash), if they describe this pairing."""
        saved = (self._state.get("remote_time"), self._state.get("local_hash"))
        binding = self._binding(remote.id)
        if all(self._state.get(k) == v for k, v in binding.items()):
            return saved
        # State from an older version has no binding. Adopt it only when
        # neither side changed, so nothing gets written on its say-so.
        if (not any(k in self._state for k in self._BINDING_KEYS)
                and saved == (remote.modified_time, local_hash)):
            self._set_state(remote.modified_time, local_hash, remote.id)
            return saved
        return (None, None)

    def _set_state(
        self,
        remote_time: Optional[str],
        local_hash: Optional[str],
        file_id: str,
    ) -> None:
        self._state = {
            "remote_time": remote_time,
            "local_hash": local_hash,
            **self._binding(file_id),
        }
        self._save_state()

    # --------------------------------------------------------------- helpers
    def _ensure_backup_dir(self) -> None:
        try:
            os.makedirs(self.backup_dir, exist_ok=True)
        except OSError as exc:
            raise CloudSyncError(
                f"Could not create backup directory {self.backup_dir}: {exc}"
            ) from exc

    def _unique_backup_path(self, prefix: str) -> str:
        self._ensure_backup_dir()
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        base = os.path.join(self.backup_dir, f"{prefix}-{stamp}.qbs")
        if not os.path.exists(base):
            return base
        index = 2
        while True:
            candidate = os.path.join(
                self.backup_dir, f"{prefix}-{stamp}-{index}.qbs"
            )
            if not os.path.exists(candidate):
                return candidate
            index += 1

    def _write_backup(self, data: bytes, prefix: str) -> str:
        path = self._unique_backup_path(prefix)
        try:
            with open(path, "wb") as fh:
                fh.write(data)
                fh.flush()
                os.fsync(fh.fileno())
        except OSError as exc:
            raise CloudSyncError(f"Could not write backup {path}: {exc}") from exc
        return path

    def _write_local(self, data: bytes) -> None:
        _recover(self.local_path)
        if journal_pending(self.local_path):
            raise CloudSyncError(
                f"{self.local_path} still has an unfinished SQLite journal; "
                "it was not replaced."
            )
        _write_atomic(self.local_path, data)

    def _download_valid(self, remote: DriveFile) -> bytes:
        data = self.drive.download(remote.id)
        _validate_qbs_bytes(data, self.provider_name)
        return data

    def _push(
        self,
        data: bytes,
        local_hash: str,
        remote: Optional[DriveFile],
        backup_prefix: str = "openausbas-remote-backup",
    ) -> Optional[str]:
        """Upload, first saving the remote bytes being replaced (if any)."""
        backup_path = None
        if remote is not None:
            backup_path = self._write_backup(
                self.drive.download(remote.id), backup_prefix
            )
        uploaded = self.drive.upload(data, remote.id if remote else None)
        self._set_state(uploaded.modified_time, local_hash, uploaded.id)
        return backup_path

    # ------------------------------------------------------------------ API
    def make_snapshot(self) -> str:
        """Return a temp path containing a consistent SQLite backup."""
        if not os.path.exists(self.local_path):
            raise CloudSyncError(f"Local data file not found: {self.local_path}")
        try:
            fd, snap_path = tempfile.mkstemp(
                prefix="openausbas-snapshot-", suffix=".qbs"
            )
            os.close(fd)
        except OSError as exc:
            raise CloudSyncError(f"Could not create snapshot temp file: {exc}") from exc

        src = None
        dst = None
        try:
            _recover(self.local_path)
            # Hashed before copying: an edit racing the copy then shows up as
            # a change on the next sync instead of being marked as uploaded.
            self._snapshot_hashes[snap_path] = _sha256_file(self.local_path)
            src = sqlite3.connect(self.local_path)
            dst = sqlite3.connect(snap_path)
            src.backup(dst)
            dst.commit()
        except (sqlite3.Error, OSError, CloudSyncError) as exc:
            try:
                if dst is not None:
                    dst.close()
                dst = None
                if src is not None:
                    src.close()
                src = None
                os.unlink(snap_path)
            except OSError:
                pass
            raise CloudSyncError(
                f"Could not snapshot {self.local_path}: {exc}"
            ) from exc
        finally:
            if dst is not None:
                dst.close()
            if src is not None:
                src.close()
        return snap_path

    def _upload_source(
        self, snapshot_path: Optional[str]
    ) -> Tuple[bytes, str]:
        """The bytes to upload and the hash to record for them."""
        if snapshot_path:
            data = _read_bytes(snapshot_path)
            taken = self._snapshot_hashes.get(snapshot_path)
            if taken is None or not os.path.exists(self.local_path):
                taken = _sha256_bytes(data)
            return data, taken
        if not os.path.exists(self.local_path):
            raise CloudSyncError(
                f"Local data file not found: {self.local_path}"
            )
        _recover(self.local_path)
        data = _read_bytes(self.local_path)
        return data, _sha256_bytes(data)

    def upload_local(self, snapshot_path: Optional[str] = None) -> SyncResult:
        """Push local data (or a snapshot) regardless of remote state."""
        data, local_hash = self._upload_source(snapshot_path)
        backup_path = self._push(data, local_hash, self.drive.find_file())
        return SyncResult(
            action="uploaded",
            message=f"Uploaded local data to {self.provider_name}.",
            pushed=True,
            conflict_path=backup_path,
        )

    def sync(
        self,
        on_conflict: str = "auto",
        snapshot_path: Optional[str] = None,
        upload_only: bool = False,
    ) -> SyncResult:
        """Run a full startup/manual sync against Drive.

        ``on_conflict="auto"`` preserves the legacy behaviour of picking the
        newer copy by modified time and backing up the losing side. With
        ``on_conflict="ask"`` a conflict returns a pending ``conflict`` result
        without modifying the local file, remote file or sync state; call
        :meth:`resolve_conflict` once the user has chosen.

        ``upload_only=True`` never touches the local file: when a download is
        due it returns ``needs_download`` instead (for background threads
        while the ledger is open).
        """
        if on_conflict not in ("auto", "ask"):
            raise ValueError("on_conflict must be 'auto' or 'ask'")
        remote = self.drive.find_file()
        _recover(self.local_path)
        local_exists = os.path.exists(self.local_path)
        local_bytes = _read_bytes(self.local_path) if local_exists else None
        local_hash = _sha256_bytes(local_bytes) if local_bytes is not None else None
        upload_bytes = local_bytes
        if snapshot_path:
            upload_bytes, local_hash = self._upload_source(snapshot_path)

        if remote is None:
            if upload_bytes is None:
                return SyncResult(
                    action="noop", message="Nothing to sync yet."
                )
            self._push(upload_bytes, local_hash, None)
            return SyncResult(
                action="uploaded",
                message=f"Uploaded local data to {self.provider_name}.",
                pushed=True,
            )

        needs_download = SyncResult(
            action="needs_download",
            message=f"Newer data is waiting on {self.provider_name}.",
        )
        if upload_bytes is None:
            if upload_only:
                return needs_download
            data = self._download_valid(remote)
            self._write_local(data)
            self._set_state(
                remote.modified_time, _sha256_bytes(data), remote.id
            )
            return SyncResult(
                action="downloaded",
                message=f"Downloaded data from {self.provider_name}.",
                pulled=True,
            )

        saved_remote_time, saved_local_hash = self._markers(remote, local_hash)
        remote_changed = saved_remote_time != remote.modified_time
        local_changed = saved_local_hash != local_hash

        if not remote_changed and not local_changed:
            return SyncResult(
                action="noop", message="Already up to date."
            )

        if remote_changed and not local_changed:
            if upload_only:
                return needs_download
            data = self._download_valid(remote)
            self._write_backup(local_bytes, "openausbas-backup")
            self._write_local(data)
            self._set_state(
                remote.modified_time, _sha256_bytes(data), remote.id
            )
            return SyncResult(
                action="downloaded",
                message=f"Downloaded newer data from {self.provider_name}.",
                pulled=True,
            )

        if local_changed and not remote_changed:
            self._push(upload_bytes, local_hash, remote)
            return SyncResult(
                action="uploaded",
                message=f"Uploaded local changes to {self.provider_name}.",
                pushed=True,
            )

        # Both sides changed (or first connect with no state): conflict.
        local_mtime = os.path.getmtime(self.local_path)
        local_dt = datetime.fromtimestamp(local_mtime, tz=timezone.utc)
        remote_dt = _parse_remote_time(remote.modified_time)
        local_time_text = _format_local_time(local_mtime)
        local_size = os.path.getsize(self.local_path)
        remote_size = remote.size if remote.size else None

        if on_conflict == "ask":
            return SyncResult(
                action="conflict",
                message=(
                    f"Both this device and {self.provider_name} have changed "
                    "since the last sync."
                ),
                local_modified_time=local_time_text,
                local_size=local_size,
                remote_modified_time=remote.modified_time or None,
                remote_size=remote_size,
            )

        local_conflict_path = self._write_backup(
            local_bytes, "openausbas-conflict"
        )

        if remote_dt is not None and remote_dt > local_dt:
            # Backup exists above as the local conflict copy.
            if upload_only:
                return needs_download
            data = self._download_valid(remote)
            self._write_local(data)
            self._set_state(
                remote.modified_time, _sha256_bytes(data), remote.id
            )
            return SyncResult(
                action="conflict_downloaded",
                message=(
                    f"Conflict resolved by keeping the newer {self.provider_name} "
                    "copy; your local copy was backed up."
                ),
                pulled=True,
                conflict_path=local_conflict_path,
            )

        # Local is newer: preserve remote bytes, then upload local.
        remote_conflict_path = self._push(
            upload_bytes, local_hash, remote, "openausbas-remote-conflict"
        )
        return SyncResult(
            action="conflict_uploaded",
            message=(
                "Conflict resolved by keeping the newer local copy; "
                f"the {self.provider_name} copy was backed up."
            ),
            pushed=True,
            conflict_path=remote_conflict_path,
        )

    def resolve_conflict(
        self,
        choice: str,
        snapshot_path: Optional[str] = None,
    ) -> SyncResult:
        """Apply the user's choice for a pending conflict.

        The losing copy is always written as a timestamped backup in
        ``backups/`` before anything is uploaded or replaced.
        """
        if choice not in ("local", "remote"):
            raise ValueError("choice must be 'local' or 'remote'")
        remote = self.drive.find_file()

        if choice == "local":
            if not os.path.exists(self.local_path) and not snapshot_path:
                raise CloudSyncError(
                    f"Local data file not found: {self.local_path}"
                )
            data, local_hash = self._upload_source(snapshot_path)
            backup_path = self._push(
                data, local_hash, remote, "openausbas-remote-conflict"
            )
            return SyncResult(
                action="conflict_uploaded",
                message=(
                    "Kept this device's copy and uploaded it to "
                    f"{self.provider_name}; the {self.provider_name} copy was backed up."
                ),
                pushed=True,
                conflict_path=backup_path,
            )

        if remote is None:
            raise CloudSyncError(f"No {self.provider_name} copy to download.")
        backup_path = None
        if os.path.exists(self.local_path):
            _recover(self.local_path)
            local_bytes = _read_bytes(self.local_path)
            backup_path = self._write_backup(
                local_bytes, "openausbas-conflict"
            )
        data = self._download_valid(remote)
        self._write_local(data)
        self._set_state(remote.modified_time, _sha256_bytes(data), remote.id)
        return SyncResult(
            action="conflict_downloaded",
            message=(
                f"Kept the {self.provider_name} copy and replaced this device's "
                "copy; your previous local copy was backed up."
            ),
            pulled=True,
            conflict_path=backup_path,
        )
