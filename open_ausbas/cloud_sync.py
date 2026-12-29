"""Google Drive sync for OpenAusBAS data files.

The sync protocol matches the mobile app: a single hidden file in the Drive
``appDataFolder`` called ``openausbas-sync.qbs`` containing the raw SQLite
``.qbs`` bytes. Google OAuth/Drive dependencies are imported lazily so the rest
of the app (and the tests) can run without them installed.

Sync state is kept in a small JSON file::

    {"remote_time": "2024-01-01T00:00:00.000Z", "local_hash": "<sha256 hex>"}

Hash values always refer to the bytes of the live ``local_path`` file (or, if
that file does not exist, the snapshot bytes being uploaded). Uploading a
snapshot never changes the hash basis when the live file is present.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import sqlite3
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from .certs import ssl_context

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


class CloudSyncError(Exception):
    """Raised when Google Drive auth, network or local sync fails."""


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


def _validate_qbs_bytes(data: bytes) -> None:
    """Ensure downloaded bytes are a readable SQLite .qbs database."""
    if not data:
        raise CloudSyncError("Downloaded Google Drive copy is empty.")
    try:
        fd, tmp_path = tempfile.mkstemp(
            prefix="openausbas-validate-", suffix=".qbs"
        )
    except OSError as exc:
        raise CloudSyncError(
            f"Could not prepare validation file: {exc}"
        ) from exc
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
        try:
            con = sqlite3.connect(tmp_path)
            try:
                row = con.execute("PRAGMA quick_check").fetchone()
            finally:
                con.close()
        except sqlite3.Error as exc:
            raise CloudSyncError(
                "Downloaded Google Drive copy is not a valid .qbs database: "
                f"{exc}"
            ) from exc
        if not row or str(row[0]).lower() != "ok":
            raise CloudSyncError(
                "Downloaded Google Drive copy failed database validation."
            )
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass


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
    ):
        self.drive = drive
        self.local_path = os.path.abspath(os.path.expanduser(local_path))
        self.state_path = os.path.abspath(os.path.expanduser(state_path))
        if backup_dir is None:
            backup_dir = os.path.join(
                os.path.dirname(self.local_path) or ".", "backups"
            )
        self.backup_dir = os.path.abspath(os.path.expanduser(backup_dir))
        self._state = self._load_state()

    # ----------------------------------------------------------------- state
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
            remote_time = data.get("remote_time")
            local_hash = data.get("local_hash")
            state["remote_time"] = (
                remote_time if isinstance(remote_time, str) else None
            )
            state["local_hash"] = (
                local_hash if isinstance(local_hash, str) else None
            )
        return state

    def _save_state(self) -> None:
        data = json.dumps(
            {
                "remote_time": self._state.get("remote_time"),
                "local_hash": self._state.get("local_hash"),
            },
            indent=2,
        ).encode("utf-8")
        _write_atomic(self.state_path, data)

    @property
    def state(self) -> dict:
        return {
            "remote_time": self._state.get("remote_time"),
            "local_hash": self._state.get("local_hash"),
        }

    def _set_state(
        self, remote_time: Optional[str], local_hash: Optional[str]
    ) -> None:
        self._state = {
            "remote_time": remote_time,
            "local_hash": local_hash,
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
        _write_atomic(self.local_path, data)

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
            src = sqlite3.connect(self.local_path)
            dst = sqlite3.connect(snap_path)
            src.backup(dst)
            dst.commit()
        except (sqlite3.Error, OSError) as exc:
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

    def upload_local(self, snapshot_path: Optional[str] = None) -> SyncResult:
        """Push local data (or a snapshot) regardless of remote state."""
        if snapshot_path:
            data = _read_bytes(snapshot_path)
        elif os.path.exists(self.local_path):
            data = _read_bytes(self.local_path)
        else:
            raise CloudSyncError(
                f"Local data file not found: {self.local_path}"
            )

        if os.path.exists(self.local_path):
            local_hash = _sha256_file(self.local_path)
        else:
            local_hash = _sha256_bytes(data)

        remote = self.drive.find_file()
        uploaded = self.drive.upload(data, remote.id if remote else None)
        self._set_state(uploaded.modified_time, local_hash)
        return SyncResult(
            action="uploaded",
            message="Uploaded local data to Google Drive.",
            pushed=True,
        )

    def sync(
        self,
        on_conflict: str = "auto",
        snapshot_path: Optional[str] = None,
    ) -> SyncResult:
        """Run a full startup/manual sync against Drive.

        ``on_conflict="auto"`` preserves the legacy behaviour of picking the
        newer copy by modified time and backing up the losing side. With
        ``on_conflict="ask"`` a conflict returns a pending ``conflict`` result
        without modifying the local file, remote file or sync state; call
        :meth:`resolve_conflict` once the user has chosen.
        """
        if on_conflict not in ("auto", "ask"):
            raise ValueError("on_conflict must be 'auto' or 'ask'")
        remote = self.drive.find_file()
        local_exists = os.path.exists(self.local_path)
        local_bytes = _read_bytes(self.local_path) if local_exists else None
        local_hash = _sha256_bytes(local_bytes) if local_bytes is not None else None
        if snapshot_path:
            upload_bytes = _read_bytes(snapshot_path)
            if not local_exists:
                local_hash = _sha256_bytes(upload_bytes)
        else:
            upload_bytes = local_bytes

        if remote is None:
            if not local_exists and upload_bytes is None:
                return SyncResult(
                    action="noop", message="Nothing to sync yet."
                )
            uploaded = self.drive.upload(upload_bytes)
            self._set_state(uploaded.modified_time, local_hash)
            return SyncResult(
                action="uploaded",
                message="Uploaded local data to Google Drive.",
                pushed=True,
            )

        if not local_exists and upload_bytes is None:
            data = self.drive.download(remote.id)
            self._write_local(data)
            self._set_state(remote.modified_time, _sha256_bytes(data))
            return SyncResult(
                action="downloaded",
                message="Downloaded data from Google Drive.",
                pulled=True,
            )

        saved_remote_time = self._state.get("remote_time")
        saved_local_hash = self._state.get("local_hash")
        remote_changed = saved_remote_time != remote.modified_time
        local_changed = saved_local_hash != local_hash

        if not remote_changed and not local_changed:
            return SyncResult(
                action="noop", message="Already up to date."
            )

        if remote_changed and not local_changed:
            self._write_backup(local_bytes, "openausbas-backup")
            data = self.drive.download(remote.id)
            self._write_local(data)
            self._set_state(remote.modified_time, _sha256_bytes(data))
            return SyncResult(
                action="downloaded",
                message="Downloaded newer data from Google Drive.",
                pulled=True,
            )

        if local_changed and not remote_changed:
            uploaded = self.drive.upload(upload_bytes, remote.id)
            self._set_state(uploaded.modified_time, local_hash)
            return SyncResult(
                action="uploaded",
                message="Uploaded local changes to Google Drive.",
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
                    "Both this device and Google Drive have changed since "
                    "the last sync."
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
            data = self.drive.download(remote.id)
            self._write_local(data)
            self._set_state(remote.modified_time, _sha256_bytes(data))
            return SyncResult(
                action="conflict_downloaded",
                message=(
                    "Conflict resolved by keeping the newer Google Drive copy; "
                    "your local copy was backed up."
                ),
                pulled=True,
                conflict_path=local_conflict_path,
            )

        # Local is newer: preserve remote bytes, then upload local.
        remote_bytes = self.drive.download(remote.id)
        remote_conflict_path = self._write_backup(
            remote_bytes, "openausbas-remote-conflict"
        )
        uploaded = self.drive.upload(upload_bytes, remote.id)
        self._set_state(uploaded.modified_time, local_hash)
        return SyncResult(
            action="conflict_uploaded",
            message=(
                "Conflict resolved by keeping the newer local copy; "
                "the Google Drive copy was backed up."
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
            backup_path = None
            if remote is not None:
                remote_bytes = self.drive.download(remote.id)
                backup_path = self._write_backup(
                    remote_bytes, "openausbas-remote-conflict"
                )
            self.upload_local(snapshot_path)
            return SyncResult(
                action="conflict_uploaded",
                message=(
                    "Kept this device's copy and uploaded it to Google Drive; "
                    "the Google Drive copy was backed up."
                ),
                pushed=True,
                conflict_path=backup_path,
            )

        if remote is None:
            raise CloudSyncError("No Google Drive copy to download.")
        backup_path = None
        if os.path.exists(self.local_path):
            local_bytes = _read_bytes(self.local_path)
            backup_path = self._write_backup(
                local_bytes, "openausbas-conflict"
            )
        data = self.drive.download(remote.id)
        _validate_qbs_bytes(data)
        self._write_local(data)
        self._set_state(remote.modified_time, _sha256_bytes(data))
        return SyncResult(
            action="conflict_downloaded",
            message=(
                "Kept the Google Drive copy and replaced this device's copy; "
                "your previous local copy was backed up."
            ),
            pulled=True,
            conflict_path=backup_path,
        )
