# OpenAusBAS Privacy Policy

**Last updated: 30 December 2026**

OpenAusBAS is a local-first Australian BAS, GST and PAYG bookkeeping app for
desktop, Android and the web. This policy explains what the app does with your
information.

## Summary

- OpenAusBAS has **no account system, no developer-operated server, no
  analytics, no tracking and no telemetry**.
- Your books stay on your device unless you choose to export them or turn on
  optional Google Drive, Dropbox or Nextcloud backup/sync.
- If you use cloud backup/sync, your data goes directly between your device
  and **your own Google Drive, Dropbox or Nextcloud account**. The developer
  cannot read it.
- We do not sell, rent or share personal information, and we do not use Google
  user data for advertising or AI model training.

## Data stored by the app

OpenAusBAS stores your worksheets, records, categories, settings, backups and
any attached receipt photos locally on your device (or in your browser's local
storage on the web). Clearing app data, clearing browser site data or
uninstalling the app removes that local data.

Exports (PDF, CSV, TSV, `.qbs` backups) are created only when you ask for them
and are saved or shared only to the location you choose.

## Optional cloud backup and sync

Cloud sync is off by default and only runs after you explicitly connect a
provider (Google Drive, Dropbox or Nextcloud). You can switch providers in
Settings and disconnect at any time.

### Google Drive

When connected, OpenAusBAS requests these Google OAuth scopes:

- `https://www.googleapis.com/auth/drive.appdata` — create, read and update
  OpenAusBAS's own hidden configuration/backup file in your Google Drive's
  private `appDataFolder`.
- `https://www.googleapis.com/auth/userinfo.email` and `openid` — show which
  Google account is connected.

The synced workbook is stored as a single hidden file named
`openausbas-sync.qbs` in your Drive's private `appDataFolder`. It is not visible
to other Drive apps and is not sent to the developer. OpenAusBAS talks directly
to Google Drive from your device; there is no OpenAusBAS sync server.

Your Google sign-in token is stored locally on your device by the platform
Google Sign-In library (Android/web) or in an owner-only local file on desktop.
You can disconnect at any time in the app's Settings, or revoke access from your
Google Account's third-party permissions page.

OpenAusBAS's use and transfer to any other app of information received from
Google APIs will adhere to the
[Google API Services User Data Policy](https://developers.google.com/terms/api-services-user-data-policy),
including the Limited Use requirements.

### Dropbox

If you connect Dropbox, OpenAusBAS uses Dropbox OAuth (PKCE) to access only
its own app folder/file at `/OpenAusBAS/openausbas-sync.qbs`. The access and
refresh tokens are stored locally on your device. The file stays in your own
Dropbox account; it is not sent to the developer.

### Nextcloud

If you connect Nextcloud, OpenAusBAS uses the server URL, username and app
password you enter to access only `OpenAusBAS/openausbas-sync.qbs` over WebDAV
on your own Nextcloud server. Those credentials are stored locally on your
device, are never sent anywhere else, and are removed when you disconnect.

### Other providers

Any cloud provider you connect receives only the synced `.qbs` file and the
ordinary request metadata needed to authenticate and transfer it.

## Other network use

The app contacts the network only for:

- **ATO rate table checks** — downloads the public `rules.json` rate table from
  the OpenAusBAS GitHub repository; no personal data is sent.
- **Update/version checks** — downloads public version/release information from
  GitHub or the hosted web app; no personal data is sent.
- **Google Drive sync** — only when you turn it on as described above.

Like any internet request, these requests are visible to the hosting provider
(GitHub/Google) in the ordinary way.

## Receipt photos and OCR

Receipt text recognition runs on your device (ML Kit on Android, Tesseract in
the browser). Photos are stored locally with your books unless you export or
sync them. OpenAusBAS does not upload receipt photos to a developer service.

## Children and sensitive information

OpenAusBAS is a business bookkeeping tool and is not directed at children. Do
not enter information you are not authorised to keep.

## Changes

If this policy changes, the updated version will be published in the OpenAusBAS
repository and on the hosted web app.

## Contact

Questions or privacy requests: **openausbas@gmail.com** or open an issue at
<https://github.com/ThatPikaga/OpenAusBAS>.
