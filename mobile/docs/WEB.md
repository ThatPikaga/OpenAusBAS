# OpenAusBAS on the web (PWA) - a plain-English guide

> **Monorepo note:** these commands and paths are relative to `mobile/` in the
> [OpenAusBAS repository](https://github.com/ThatPikaga/OpenAusBAS). From the
> repository root, run `cd mobile` first, or prefix paths with `mobile/`.

This guide is for running OpenAusBAS as a **web app**: the same bookkeeping app you
have on your phone, opened in a browser and installed to the phone's home screen
so it looks and behaves like an app. A hosted copy is available at
**https://thatpikaga.github.io/OpenAusBAS/**; the rest of this guide also
covers hosting it yourself on a computer you own.

It assumes no technical background beyond "open a terminal and type a command".
If you have someone who helps with your computer, `docs/HOSTING.md` is the
shorter, more technical companion to this page.

---

## 1. What the web version is (and is not)

**What it is**

- The same OpenAusBAS: worksheets, GST, PAYG withholding, BAS summaries with
  the **My BAS Form** picker, GST reporting options 1–3 (including G21–G24),
  the July–June monthly summary, repeating entries, withheld types, online ATO
  rate checks with download progress and an **Up to Date** tick, reports,
  categories, records and desktop-style PDF, CSV and TSV exports.
- A full **30-step interactive guided tour** grouped into 7 chapters covering
  every screen and control. The non-blocking overlay lets you tap the real
  highlighted nav destinations, chips and buttons, with animated fake-tap
  indicators, tap-required steps, gentle wrong-tap hints, a scrollable card,
  Back/Skip/Next/Done, progress and chapter labels, accessible semantics and
  reduce-motion support. It auto-shows once and can be replayed from
  **Settings → Tutorial**.
- **Appearance** is limited to **System / Light / Dark** plus the **Sound
  effects** toggle; the classic layout and rounded style are used everywhere.
- Available at the hosted GitHub Pages address above, or **hosted yourself**:
  one computer on your home network hands the app to your phone. Nothing is
  uploaded anywhere unless you choose to connect the optional Google Drive sync
  with **Sign in with Google** (see [CLOUD_SYNC.md](CLOUD_SYNC.md)).
- An app that **keeps working offline** after the first successful visit, which
  is why it can be installed to the home screen and opened with no network.

**Where your data lives**

Your books live in the **browser's private storage on the device where you use
the app** - normally your phone. They are not on the computer that serves the
app, not in an OpenAusBAS account, and not on any company's server. There is no
account and no subscription. Google Drive backup/sync is opt-in: you tap
**Sign in with Google** and it only uses your own Google Drive, and you can
leave it disconnected.

Two consequences worth knowing:

- The web version and the Android app keep **separate** databases. Installing
  the web version does not move your phone app's data across. Use a `.qbs`
  backup to copy a file between them (see section 7), or connect the optional
  Google Drive sync on both to share one synced copy.
- Opening the web version on two devices (say your phone and your laptop) gives
  you **two separate sets of books** unless both are connected to the same
  Google Drive cloud backup. Pick one device to be your bookkeeping device, or
  move `.qbs` files between them deliberately.

**What it is not**

- There is no OpenAusBAS server or account: the hosted copy is static files on
  GitHub Pages, and self-hosted copies run only on your own machine.
- It does not sync by default. Optional Google Drive sync between OpenAusBAS
  and OpenAusBAS Desktop is available when you tap **Sign in with Google**; see
  [CLOUD_SYNC.md](CLOUD_SYNC.md).
- It is not a replacement for the Android app's file system access. On the web,
  backups are downloaded/uploaded through the browser rather than written to a
  folder you choose.

---

## 2. What you need

To **run** the web version (the normal case):

- A computer on your home Wi-Fi (Mac, Windows or Linux). It can be an old
  laptop; it only serves files.
- [Python 3](https://www.python.org/downloads/) on that computer. macOS and most
  Linux systems already have it. On Windows, install it from python.org and tick
  "Add Python to PATH".
- A phone on the **same Wi-Fi network** as that computer.
- A build of the app (either the included `build/web/` folder, or build it
  yourself - see section 3).

To **build** the web version yourself you also need:

- The [Flutter SDK](https://docs.flutter.dev/get-started/install), version 3.24
  or newer. OpenAusBAS is a Flutter app; the web build is compiled from the same
  source as the APK.

You do **not** need Node, npm, a web server product, or an internet connection
once the app has been built.

---

## 3. Build it once

In the project folder:

```bash
bash tools/build-web.sh
```

That runs the Flutter web build with the right settings and checks the result.
It prints the size of the build and the next command to run. The build lands in
`build/web/`.

If you were given a ready-made `build/web/` folder (or a `.zip` of one), unzip it
into the project so the path is `build/web/` and skip this step.

> Note: `bash tools/build-web.sh` needs `flutter` on your PATH. If you installed
> Flutter somewhere unusual, use:
> `FLUTTER=/path/to/flutter/bin/flutter bash tools/build-web.sh`

Check the build at any time with:

```bash
python3 tools/serve.py --check
```

It prints a PASS/FAIL table. All PASS means the folder has everything the app
needs.

---

## 4. Start the server and put it on your phone

```bash
python3 tools/serve.py
```

The first run creates a small certificate in `certs/` (this takes a few
seconds) and then prints:

- the address to open on this computer, e.g. `https://localhost:8443/`
- the address to open on the phone, e.g. `https://192.168.1.23:8443/`
- a **QR code** you can scan with the phone's camera
- the one-time certificate steps (next section)

Leave that window open while you use the app. Press `Ctrl+C` there when you are
done. Your books are not affected by stopping the server.

**On the phone:** scan the QR code, or type the `https://192.168.x.x:8443/`
address into the browser. The first screen may warn about the certificate - that
is expected, do the one-time step in section 6 first if you want to avoid it.

Stuck? See the troubleshooting table in section 8.

---

## 5. Install it to the home screen

Once the page has loaded successfully once (and the certificate is trusted, if
you want offline mode), install it:

**Android (Chrome, Edge, Samsung Internet)**

- Menu (three dots, or the share/menu button) → **Install app** or
  **Add to Home screen** → Install.
- Chrome may also show an "Install" banner or a small install icon in the
  address bar.
- It opens full screen, with its own icon, no address bar.

**iPhone / iPad (Safari)**

- Tap the **Share** button → **Add to Home Screen** → Add.
- iOS only offers this in Safari, not in Chrome or Firefox on iOS.

**On a computer** (optional): Chrome/Edge show an install icon in the address
bar; Firefox does not install PWAs but the site still works in a tab.

After installing, open OpenAusBAS from its icon. It will start without a network
connection as long as it has been opened successfully at least once (that is
when the offline cache is filled).

---

## 6. Why HTTPS, and the one-time certificate step

The app installs to the home screen and works offline through a browser feature
called a **service worker**. Browsers only allow service workers on a **secure**
connection (`https://`). `http://localhost` is treated as secure, but
`http://192.168.x.x` - a phone talking to your computer over Wi-Fi - is not.

So `tools/serve.py` runs over HTTPS and makes its **own** certificate authority
(CA), in `certs/`. You tell the phone to trust that CA once, and then every
`https://<your-computer>:8443/` address is trusted. Nothing is sent to a
certificate company.

**Android**

1. Download the CA from the running server: open
   `https://<your-computer>:8443/bas-mate-ca.crt` in the phone's browser (accept
   the warning once) - or copy `certs/bas-mate-ca.crt` to the phone by cable,
   email or USB.
2. **Settings → Security → Encryption & credentials → Install a certificate →
   CA certificate → Install anyway** and choose `bas-mate-ca.crt`.
   Samsung: **Settings → Security and privacy → More security settings →
   Install a certificate → CA certificate**.
3. Android shows "your data cannot be monitored" - normal for a private CA.
   Choose "Install anyway".

**iPhone / iPad**

1. Open the file and install the profile:
   **Settings → General → VPN & Device Management →** install the downloaded
   profile.
2. Turn on trust: **Settings → General → About → Certificate Trust Settings →
   Full trust for "OpenAusBAS Local CA"**.
   (An existing install whose `certs/` folder was created by an older build may
   still show the old "BAS Mate Local CA" name until the CA is regenerated.)
3. Then open the URL in Safari and **Share → Add to Home Screen**.

**You can skip all of this.** The app still works in a normal browser tab, and
your data is still saved. You just lose:

- offline mode (the app needs the computer reachable each time), and
- the "install as an app" behaviour with its own icon and full-screen window.

This is a reasonable choice for a quick look. It is not a reasonable choice for
week-to-week bookkeeping on a phone.

> The certificate only works while the computer keeps the same CA in `certs/`.
> Do not delete the `certs/` folder after installing it on the phone, unless you
> are happy to install the new CA again.

---

## 7. Backing up (please read this one)

**Clearing your browser data deletes your books.**

The web version stores its database inside the browser. If you (or a "clean up"
tool) clear the browser's site data, "clear storage", reset the app, uninstall
the browser, or use a private/incognito window, the database is gone. There is no
server copy to restore from.

Back up regularly, and before you change phones or browsers:

1. In OpenAusBAS: **Settings → Data**.
2. **Backups → Back up now** takes a SQLite-consistent snapshot inside the app.
3. **Share a copy of this file** (on the web build this downloads the `.qbs`
   file) and put it somewhere real: your computer's documents folder, a USB
   stick, your email to yourself, or cloud storage you already trust.
4. Keep more than one copy, in more than one place, and keep the most recent one
   somewhere you will find it.

To restore or move your books:

- **Settings → Data → Data files → Import a .qbs file**, choose the backup. It replaces the
  current data after importing.
- Or on the Android app, import the same `.qbs` file. The file format is
  identical; that is how you carry your books between the web and APK versions.

A `.qbs` file is a complete copy. Treat it like your tax records: keep it
somewhere safe, and keep it out of public cloud links you would not send to your
accountant.

Optional Google Drive backup/sync between OpenAusBAS and OpenAusBAS Desktop
(one tap: **Sign in with Google**) is covered separately in
[`docs/CLOUD_SYNC.md`](CLOUD_SYNC.md).

---

## 8. Troubleshooting

| Symptom | Likely cause | What to do |
| --- | --- | --- |
| Blank white screen, spinner forever | The browser could not load the app files | Wait a few seconds; if the loading bar never finishes, see "could not start" below. Check the computer is running `python3 tools/serve.py` and the phone is on the same Wi-Fi. |
| "OpenAusBAS could not start" panel | `flutter_bootstrap.js` or the app bundle did not download (server stopped, wrong address, Wi-Fi dropped) | Press **Reload**. If it repeats: on the computer check the server window is still open; re-run `python3 tools/serve.py --check`. |
| Install prompt never appears | Not a secure context, or the page was not reloaded after the first visit | Use the HTTPS address, install the CA (section 6), load the page once fully, then reload. On iOS only Safari can install; use Share → Add to Home Screen. |
| Phone cannot reach the computer | Firewall, different Wi-Fi, guest network, or "AP isolation" | See section 9 below. |
| Certificate warning on every visit | The CA was not installed, or was installed for the wrong profile (iOS needs the extra Trust step) | Re-do section 6. On iOS check **Certificate Trust Settings**, not just the profile. |
| Camera does not open for a receipt photo | Browser camera permission, or an insecure `http://` page | Allow camera for the site in the browser's site settings. Use the HTTPS address: browsers block the camera on plain `http://` LAN pages. |
| Receipt OCR is slow or wrong | Old phone, blurry photo, or unusual receipt font | Crop to the total line, use good light, and type the amount by hand if needed. OCR runs on the phone; a slow phone is slow, and nothing is uploaded. |
| Data disappeared after "clear browsing data" | Browser storage was wiped | Restore the most recent `.qbs` backup: **Settings → Data → Data files → Import a .qbs file**. This is why section 7 matters. |
| App still shows the old version after an update | The service worker is serving the cached shell | Close the app fully and reopen it, or reload twice. Restarting the server does not change the build; rebuild with `bash tools/build-web.sh` first. The hosted app also checks `version.json` and offers **New version available → Update**. |
| Tutorial shows again after every reload/PWA restart | An older build did not flush `config.json` before closing, or site data was cleared | Use 0.5.0+ where completing/skipping waits for the IndexedDB flush; complete or skip once, or restore a backup if site data was cleared. Replay it on demand from **Settings → Tutorial**. |
| Page works on the computer but not the phone | The address used is `localhost` or `127.0.0.1` | On the phone use the **LAN** address (`192.168.x.x`) or scan the QR code; `localhost` always means "this phone". |

---

## 9. When the phone cannot reach the computer

In order of likelihood:

1. **Different networks.** The phone must be on the same Wi-Fi as the computer,
   not on mobile data, and not on a "guest Wi-Fi" (guest networks usually block
   connections between devices).
2. **Firewall.** Allow incoming TCP on port 8443 (and 8080 if you use
   `--http`) on the computer. On Linux with ufw:
   `sudo ufw allow 8443/tcp`. On Windows, allow Python through Windows Defender
   Firewall for **Private** networks (or add an inbound rule for TCP 8443).
   macOS usually asks the first time - allow it.
3. **AP isolation / client isolation.** Many routers isolate wireless clients
   from each other by default. Turn it off for the main network (not the guest
   network), or connect the computer by cable to the same router.
4. **Wrong address.** Use the LAN URL that `tools/serve.py` prints, not the
   computer's name or `localhost`. If the computer's IP changed (new Wi-Fi,
   router restart), run the server again: it re-signs the certificate for the
   new address automatically, but the phone's bookmark/QR needs updating.
5. **VPN on the phone.** A VPN can route LAN traffic away. Disconnect it, or
   allow local network access in the VPN app.

Still stuck? On the phone, try opening `https://<computer-ip>:8443/` in a plain
browser tab. If that fails too, it is network/firewall, not the app.
