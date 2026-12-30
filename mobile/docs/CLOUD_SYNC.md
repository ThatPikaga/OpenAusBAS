# Cloud backup & sync (Google Drive, Dropbox and Nextcloud)

> **Monorepo note:** mobile commands and paths in this guide are relative to
> `mobile/` in the [OpenAusBAS repository](https://github.com/ThatPikaga/OpenAusBAS).
> Desktop paths are relative to the repository root.

OpenAusBAS is local and offline by default. **Cloud backup** is optional: choose
**Google Drive**, **Dropbox** or **Nextcloud** and the mobile app (Android or
web/PWA) and **OpenAusBAS Desktop** share one hidden `openausbas-sync.qbs` file
in **your own storage**, so you can move between your phone and computer
without exporting and importing `.qbs` files by hand.

Signing in is a single tap: **Sign in with Google**. The OAuth client is owned
and configured by the app's publisher at build time, so end users never need a
Google Cloud project or a Client ID. There is no OpenAusBAS cloud account or
server in the middle.

The sync protocol is shared:

- **Google Drive:** scopes `https://www.googleapis.com/auth/drive.appdata`,
  `https://www.googleapis.com/auth/userinfo.email`, `openid`; remote file is
  `openausbas-sync.qbs` (`application/octet-stream`) in Drive's private
  `appDataFolder`.
- **Dropbox:** OAuth PKCE with offline refresh tokens; remote file is
  `/OpenAusBAS/openausbas-sync.qbs` in your own Dropbox.
- **Nextcloud:** WebDAV with your server URL, username and a Nextcloud app
  password; remote file is `OpenAusBAS/openausbas-sync.qbs` in your own
  Nextcloud.
- In every case the file contains the raw SQLite `.qbs` bytes and stays in your
  own cloud storage; there is no OpenAusBAS server.

---

## 1. End user: connect and sync

1. Open **Settings → Cloud backup** and choose **Google Drive**, **Dropbox** or **Nextcloud**.
2. For **Google Drive**, tap **Sign in with Google** and approve Drive app-data access.
   For **Dropbox**, tap **Connect Dropbox**, approve in your browser, then paste the authorisation code Dropbox shows.
   For **Nextcloud**, enter the server URL, username and a Nextcloud app password, then tap **Connect Nextcloud**.
3. Done — the status card shows the connected account/label and last sync time.

Once connected:

- **Auto-pull on open** — when the app starts with Auto sync on, it checks Drive
  and pulls the remote copy when the remote is newer and local has not changed.
- **Debounced auto-upload after changes** — edits are uploaded a second or so
  after you stop changing things.
- **Manual sync** — **Sync now** runs a full check (pull if remote changed, push
  if local changed) whenever you want.
- **Auto sync switch** — turn automatic pulls/pushes on or off.
- **Disconnect** — removes the stored token on this device and stops all sync;
  your local books are untouched.
- **Conflicts** — if both sides changed since the last sync (or a first
  connection already has books on both sides), a **Sync conflict** dialog shows
  the local and Google Drive last-modified details and asks **Use this device**
  or **Use Google Drive**. The copy not kept is saved first as a timestamped
  conflict backup in the app's backups folder. **Not now** makes no changes and
  the next sync asks again.
- **Shared file** — all connected devices using the same Google account share
  `openausbas-sync.qbs` in Drive's hidden `appDataFolder`.
- **Local by default** — the app and your books stay local/offline unless you
  connect.

Where credentials and data live:

- Your Google account email is shown in **Settings → Cloud backup**.
- Tokens are stored by the platform Google Sign-In on mobile (Android/web); on
  desktop they are stored locally in `google_token.json` with 0600
  owner-only permissions.
- OpenAusBAS has no server and no account. Your data sits only in your own
  Google Drive app-data folder.
- You can revoke access at any time from your Google Account's third-party
  permissions page.

---

## 2. Publisher / release builder setup (one-time, NOT for end users)

Nextcloud needs no publisher credentials: users enter their own server URL and app password.

End users only ever tap **Sign in with Google**. The following is a one-time
setup for whoever builds and distributes OpenAusBAS (or the desktop companion).

### 2.1 Google Cloud project and consent screen

1. Go to the [Google Cloud Console](https://console.cloud.google.com/) and
   create (or select) a project for OpenAusBAS, e.g. `OpenAusBAS Sync`. No
   billing account is needed for personal Google Drive API use.
2. Open **APIs & Services → Library**, search for **Google Drive API**, open it
   and click **Enable**. Also enable the **People API** (your Google account →
   `people.googleapis.com`) — mobile Google Sign-In uses it to read the signed-in
   account's profile and email, and without it sign-in fails with a 403
   `PERMISSION_DENIED` / `SERVICE_DISABLED` error.
3. Open **APIs & Services → OAuth consent screen** (in newer consoles under
   **Google Auth Platform**). Choose **External** (or **Internal** for a
   Workspace-only app), fill in the app name `OpenAusBAS` and contact emails,
   and add the scopes `https://www.googleapis.com/auth/drive.appdata`
   (**Google Drive application data** / `drive.appdata`),
   `https://www.googleapis.com/auth/userinfo.email` and `openid`.
4. While the consent screen is in **Testing**, add your Google account(s) as
   **Test users**. Note that Google may expire refresh tokens for apps left in
   Testing after about 7 days — if users get signed out weekly, **Publish app**
   instead. An "unverified app" warning is expected for your own app; users
   click **Advanced → Go to OpenAusBAS** (or "Continue").

### 2.2 Mobile: Android APK

Create **two** OAuth clients in the same Google Cloud project:

1. **Android** client:
   - Package name: `au.openausbas.app`
   - SHA-1 certificate fingerprint: the fingerprint of the keystore that signs
     the APK. For a debug build:

     ```bash
     keytool -list -v \
       -keystore ~/.android/debug.keystore \
       -alias androiddebugkey -storepass android -keypass android
     ```

     Copy the **SHA1** line. For a release APK, add the SHA-1 of that keystore
     too (or create a second Android client).
2. **Web application** client: see the Web/PWA section below. Android uses this
   Web client ID as its Google Sign-In `serverClientId` while the Android client
   authorises the installed APK.

Put the Web client ID in one of these places:

- **Bundled asset (default):** edit `mobile/assets/google_auth.json` (or
  `assets/google_auth.json` from inside `mobile/`):

  ```json
  {
    "web_client_id": "<your-web-client-id>.apps.googleusercontent.com"
  }
  ```

  The committed file is an empty template; it is safe to fill in for your own
  release build but never commit a real client secret.
- **Build-time define:**

  ```bash
  flutter build apk --release --split-per-abi \
    --dart-define=GOOGLE_OAUTH_CLIENT_ID="<your-web-client-id>.apps.googleusercontent.com"
  ```

### 2.3 Mobile: Web / PWA

Create an OAuth client ID of type **Web application**:

- **Authorised JavaScript origins:** add each exact origin where the PWA is
  hosted, e.g. `https://localhost:8443` and `https://<lan-ip>:8443` for the
  local server, or your Cloudflare Pages / Netlify / web-server origin. Use the
  scheme, host and port exactly, with no path or trailing slash.
- **Authorised redirect URIs:** add the same origin with a trailing slash, e.g.
  `https://localhost:8443/` (and `http://localhost:8080/` only for plain-HTTP
  local testing).

Supply that same Web client ID via `assets/google_auth.json`
(`web_client_id`) or `--dart-define=GOOGLE_OAUTH_CLIENT_ID=...`.
In GitHub release builds, the optional repository secret `GOOGLE_WEB_CLIENT_ID`
overrides this for the web and Android jobs (the desktop jobs keep using
`GOOGLE_OAUTH_CLIENT_ID` / `GOOGLE_OAUTH_CLIENT_SECRET` for the Desktop client).
`tools/build-web.sh` passes the environment variable `GOOGLE_OAUTH_CLIENT_ID`
through to Flutter automatically:

```bash
GOOGLE_OAUTH_CLIENT_ID="<your-web-client-id>.apps.googleusercontent.com" \
  bash tools/build-web.sh
```

### 2.4 OpenAusBAS Desktop (Windows, macOS, Linux, FreeBSD)

Create an OAuth client ID of type **Desktop app**. No redirect URI setup is
needed — the desktop app uses Google's loopback (`http://localhost`) flow with
PKCE and opens the system browser to sign in.

Put the credentials in `open_ausbas/assets/google_oauth.json` in the desktop
app at the repository root (either the compact form below or Google's
downloaded installed-app JSON format):

```json
{
  "client_id": "<desktop-client-id>.apps.googleusercontent.com",
  "client_secret": "<desktop-client-secret>"
}
```

Alternatively, set the GitHub repository secrets `GOOGLE_OAUTH_CLIENT_ID` and
`GOOGLE_OAUTH_CLIENT_SECRET` for desktop release builds. Per Google's docs, an
installed-app client secret is public/non-confidential; it is never logged.

### 2.5 Dropbox publisher setup

Create a public PKCE app in the [Dropbox App Console](https://www.dropbox.com/developers/apps) with **App Folder** access and the scopes `files.content.read`, `files.content.write` and `account_info.read`. Put its **App key** in `mobile/assets/dropbox_auth.json` (`{"app_key":"..."}`), `open_ausbas/assets/dropbox_oauth.json`, or the build environment/repository secret `DROPBOX_APP_KEY` (desktop also accepts `OPENAUSBAS_DROPBOX_APP_KEY`). No client secret is needed. End users only click **Connect Dropbox**.

### 2.6 Building without credentials

`assets/google_auth.json` is committed as an empty template. A build made
without app-owned credentials still works; if the user taps **Sign in with
Google**, the app reports that Google Sign-In is not configured in this build.
Existing users who stored a legacy client ID keep it silently as a fallback;
the old Client ID field has been removed from Settings.

---

## 3. How sync works

- **Shared remote file:** `openausbas-sync.qbs` in the Drive
  `appDataFolder`. All devices connected with the same Google account use that
  one file.
- **Auto pull on open:** when the app starts and is connected with Auto sync
  on, it checks Drive and pulls the remote copy when the remote is newer and
  local has not changed. On the desktop this check runs before the database is
  opened; on mobile it runs quietly after startup.
- **Debounced auto upload after changes:** after you add/edit/delete
  transactions or categories, save extras, attach receipts, create/import a
  worksheet, or import/restore a file, the app waits briefly (about 1–1.5
  seconds) and uploads a consistent SQLite snapshot. Changing theme,
  appearance, sound effects, tutorial progress or the selected quarter does not
  trigger an upload.
- **Manual sync:** **Sync now** runs a full check (pull if remote changed,
  push if local changed) at any time.
- **No changes:** if neither side changed since the last sync, the check is a
  no-op.
- **Conflicts:** if both the local file and the remote file changed since the
  last sync (or on a first connection that already has files on both sides),
  sync returns a pending conflict without touching local files, remote files
  or sync state, and the app opens a **Sync conflict** dialog:
  - The dialog explains that both copies changed and shows each side's
    last-modified time and size when available. It offers **Use this device**
    (upload local), **Use Google Drive** (download remote), and **Not now**.
  - **Use this device** first downloads the current Google Drive copy and saves
    it in the app's backups folder as
    `openausbas-conflict-remote-YYYYmmdd-HHMMSS.qbs`, then uploads a consistent
    SQLite snapshot of local books.
  - **Use Google Drive** first saves the local copy in the backups folder as
    `openausbas-conflict-YYYYmmdd-HHMMSS.qbs`, then downloads, validates and
    atomically replaces the local file, closing and reopening the database so
    the UI reloads the chosen copy. A bad remote file never replaces local
    books.
  - **Not now** closes the dialog without changing either copy or the sync
    markers; the next sync detects the same conflict and asks again.
  - Auto-sync after edits checks whether the Drive copy also changed since the
    last sync and prompts instead of overwriting it.
- **State:** each device remembers the last remote modified time and a SHA-256
  hash of its local file (`config.json` fields on mobile, `sync_state.json` in
  the desktop config folder) so it can tell which side changed.
- **Offline/failed network:** sync failures never block the app or lose local
  data; the app keeps working locally and retries on a later sync/startup.

---

## 4. Security and privacy

- **No server or account in the middle:** OpenAusBAS has no cloud account and
  no server. The OAuth client is app-owned and configured at build time; your
  data stays between your device and your own Google Drive.
- **Tokens stay on your device:** the mobile app uses the platform Google
  Sign-In storage; the desktop app stores its OAuth token in
  `google_token.json` in its config folder with owner-only permissions (0600).
  Tokens are never sent to any OpenAusBAS server (there isn't one).
- **Desktop client secret:** the desktop app is an installed-app OAuth client;
  per Google's documentation its client secret is not a confidential secret,
  and it is never logged. No secret is shipped for mobile/web beyond the
  public client ID.
- **Data in your own Drive:** the synced `.qbs` file sits in your Google
  Drive's hidden application-data folder. Only OpenAusBAS / OpenAusBAS Desktop
  (with your Google sign-in) can read it.
- **Local by default:** the app still opens, edits and exports `.qbs` files
  with no network connection and no cloud connection. **Disconnect** removes
  the stored token and stops all sync; your local books are untouched.
- **Keep `.qbs` backups anyway:** Drive sync is convenience, not a substitute
  for tax-record backups. Keep local exports from **Settings → Data** and
  treat the Drive file like part of your Google account security. You can
  revoke the app's access at any time from your Google Account's third-party
  connections page.
- **Scope is minimal:** `drive.appdata` only reaches the app's own hidden
  folder; the app cannot read or list the rest of your Drive.

---

## 5. Troubleshooting

| Symptom | Likely cause | What to do |
| --- | --- | --- |
| "Google Sign-In is not configured in this build." | The build was made without app-owned OAuth credentials | Use a release build configured with `assets/google_auth.json` or `--dart-define=GOOGLE_OAUTH_CLIENT_ID=...`; see the publisher setup above. |
| "Google hasn't verified this app" warning | The app's OAuth consent screen is unverified | Click **Advanced → Go to OpenAusBAS** (or "Continue"). This is expected for an app-owned client. |
| `redirect_uri_mismatch` / `invalid_client` on the web PWA | Origin or redirect URI in the Web OAuth client does not exactly match the URL in the browser | Publisher: add the exact scheme + host + port to **Authorised JavaScript origins** and the same URL with `/` to **Authorised redirect URIs**. `localhost` is not the same as `127.0.0.1`, and `:8443` must match. |
| Android sign-in fails with `ApiException: 10` / `DEVELOPER_ERROR` | Package name or SHA-1 does not match the Android OAuth client | Publisher: confirm package name `au.openausbas.app` and add the SHA-1 of the exact keystore that signed the installed APK (debug vs release keys differ). Wait a few minutes after saving the client. |
| `access_denied` / account cannot consent | The Google account is not a test user on a Testing-mode consent screen | Publisher: add the account under **OAuth consent screen → Test users**, or publish the app. |
| Sync works for a week, then asks to reconnect | Refresh token expired because the OAuth app stayed in **Testing** | Sign in again, or (publisher) set the consent screen publishing status to **Production**. |
| `403` / "Google Drive API has not been used in project..." | Drive API not enabled, or wrong project selected | Publisher: enable **Google Drive API** in the same Cloud project that owns the OAuth client. |
| Nothing uploaded after edits | Not connected, Auto sync off, or no network | Open **Settings → Cloud backup**, check the status, turn on **Auto sync**, press **Sync now**. |
| A conflict backup appeared | Local and remote both changed between syncs | Nothing is lost: choose the copy to keep in the **Sync conflict** dialog. The copy not kept is saved as `openausbas-conflict-*.qbs` (local) or `openausbas-conflict-remote-*.qbs` (Google Drive) in the backups folder; open it in Backups if you need entries from it. |
| Phone and desktop do not share the same file | Different Google accounts, or devices built with different OAuth clients | Both devices must connect with the same Google account (and normally the same OAuth client/project). Check the connected email shown in each app. |
| "File is not a valid .qbs" / remote refused | Remote file corrupt or not an OpenAusBAS database | The app keeps your local file and does not replace it. Restore/keep a good local `.qbs` backup; if the remote copy stays unreadable, remove the hidden `openausbas-sync.qbs` from your Drive's `appDataFolder` and press **Sync now** to upload your local copy again. |
| Web/PWA sign-in popup blocked or origin not trusted | Browser blocks third-party/popup sign-in, or the PWA is on plain HTTP | Use the HTTPS address (`tools/serve.py`), trust the local CA on the device, and allow popups for that origin. |
| Desktop connect says cloud libraries are missing | `google-auth-oauthlib` not installed | Reinstall the desktop app's dependencies (`requirements.txt` / `pyproject.toml`). |
| Connection says Not connected after restart | Sign-in expired/revoked, or token removed | Tap **Sign in with Google** again. Local data is never removed by a disconnect. |

For the local web hosting/certificate side (HTTPS, service worker, backups),
see [`docs/WEB.md`](WEB.md) and [`docs/HOSTING.md`](HOSTING.md).
