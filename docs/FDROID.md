# Publishing OpenAusBAS Mobile on F-Droid

This is the readiness checklist for the Android app (`mobile/`, application ID
`au.openausbas.app`) based on the
[F-Droid Quick Start Guide](https://f-droid.org/en/docs/Submitting_to-F-Droid_Quick_Start_Guide/),
the [Build Metadata Reference](https://f-droid.org/en/docs/Build_Metadata_Reference/)
and the current `fdroiddata` Flutter template.

## Current status: F-Droid flavour implemented

An F-Droid-compatible flavour is now in the repo. It is **disconnected from
Google** and uses FOSS components:

- **No `google_sign_in` / Google Play Services and no Google Drive sync.**
  Google Drive is hidden in this flavour; **Dropbox** and **Nextcloud** sync
  remain available.
- **No `google_mlkit_text_recognition` / ML Kit.** Receipt OCR uses
  [Tesseract](https://github.com/tesseract-ocr/tesseract) on the device via
  [`tesseract_ocr`](https://pub.dev/packages/tesseract_ocr) (BSD-3-Clause,
  Tesseract4Android), with `assets/tessdata/eng.traineddata` bundled in the APK.
- `pubspec_fdroid.yaml` lists the F-Droid dependencies/assets; the FOSS auth
  and OCR implementations live in `mobile/fdroid/`.

Build and verify the F-Droid APKs locally with:

```bash
cd /path/to/OpenAusBAS
DROPBOX_APP_KEY=ol54y8dvh6egd27 bash packaging/android/package-fdroid.sh
```

This stages a copy of `mobile/` under `build/fdroid-mobile/`, swaps in the
F-Droid pubspec/overrides, runs `flutter pub get`, builds split release APKs,
and writes:

```text
dist/release/OpenAusBAS-mobile-<version>-fdroid-android-arm64.apk
dist/release/OpenAusBAS-mobile-<version>-fdroid-android-armv7.apk
dist/release/OpenAusBAS-mobile-<version>-fdroid-android-x86_64.apk
```

The release workflow has an **F-Droid Android APKs** job that builds these too.
The F-Droid GitHub APK is signed with the OpenAusBAS release key; F-Droid itself
will build and sign its own APK from source.

## Version and tag strategy

The desktop/root version (`pyproject.toml`, tags `vX.Y.Z`) and the Android app
version (`mobile/pubspec.yaml`, `version: X.Y.Z+code`) are independent. Current
root tags are `v0.2.0` through `v0.11.0`; for example
`git show v0.11.0:mobile/pubspec.yaml` is `0.9.0+10`. Earlier tags such as
`v0.9.0` have no `mobile/` tree at all.

Therefore **do not use plain `UpdateCheckMode: Tags` or a tag-derived version
name**: a root tag `v0.11.0` is not an app version and must never become
`CurrentVersion: 0.11.0`. Instead, use mobile-only release tags named
`mobile-vX.Y.Z` (for example `mobile-v0.9.1`) and tell F-Droid to read the
version from `mobile/pubspec.yaml`:

```yaml
AutoUpdateMode: Version
UpdateCheckMode: Tags ^mobile-v[0-9.]+$
VercodeOperation:
  - '%c * 10 + 1'
  - '%c * 10 + 2'
  - '%c * 10 + 3'
UpdateCheckData: mobile/pubspec.yaml|version:\s.+\+(\d+)|.|version:\s(.+)\+
```

With `UpdateCheckMode: Tags`, `UpdateCheckData` extracts:

- `versionCode`: the `+N` build number from `mobile/pubspec.yaml` (`10` at
  `v0.11.0`), then `VercodeOperation` turns it into the per-ABI codes
  `101`, `102`, `103`;
- `versionName`: the part before `+` (`0.9.0` at `v0.11.0`).

Only `mobile-vX.Y.Z` tags are considered; desktop root tags such as `v0.11.0`
are ignored. When a new `mobile-vX.Y.Z` tag is pushed, F-Droid uses it as the
commit for the next build and reads `versionName`/`versionCode` from
`mobile/pubspec.yaml` inside it. Run `fdroid checkupdates au.openausbas.app`
before submitting and confirm it reports `CurrentVersion: 0.9.0`, not `0.11.0`.

### Tag the F-Droid flavour before submitting

The existing desktop `v0.11.0` tag cannot build the F-Droid app because it
predates the F-Droid flavour and the application ID change to
`au.openausbas.app`. The F-Droid flavour (`mobile/pubspec_fdroid.yaml`,
`mobile/fdroid/`, root `fastlane/` metadata) and `docs/FDROID.md` are committed,
and the mobile release tag `mobile-v0.9.1` exists at
`7ecdbc8e8d549609a4c5c6db6d65bb15a59ddca2`. That full commit hash is used in
every `Builds[].commit` entry below.

For a future mobile release:

1. Commit the changes and make sure `mobile/pubspec.yaml` has the new
   version/build number.
2. Tag that commit with a mobile release tag: `git tag mobile-vX.Y.Z`
   (root `v*` tags trigger the desktop release workflow and are ignored by
   F-Droid's update check).
3. Put the **full commit hash** of that tag in every `Builds[].commit` entry
   (`git rev-parse mobile-vX.Y.Z`), as required by the Build Metadata Reference,
   and update `CurrentVersion`/`CurrentVersionCode`.

Every mobile release needs its own `mobile-vX.Y.Z` tag; F-Droid will then
ignore the desktop-only root tags.

## Submission checklist

**Status (2026-12-31):** the fdroiddata merge request for `au.openausbas.app` was
withdrawn (fdroid/fdroiddata !65106, closed) because the app is under 6 months old in
public. Resubmit after about 2027-06-28 with the MR template, using the current
`mobile-v0.9.1` (or newer) tag and build numbers 111-113 (or newer).

**Inclusion Policy timing:** Quality Control point 6 of the
[Inclusion Policy](https://f-droid.org/en/docs/Inclusion_Policy/) requires a
project to have been **actively developed in public for at least 6 months**
before inclusion, unless an exception applies (proven users, the author already
maintains other apps on F-Droid, or the app is developed only for an event).
OpenAusBAS's public history starts 2026-12-27/28, so the earliest regular
inclusion is around 2027-06-27/28; keep developing publicly and re-submit then
(or declare an applicable exception). Also follow the `fdroiddata` merge
request template `.gitlab/merge_request_templates/Default.md` (abstract,
screenshots, why/unique value, policy checklist, `Closes rfp#N`, label
`New App`).

Ready in this repo:

- Public source code and MIT licence (`LICENSE`, `pyproject.toml`, `mobile/`).
- Upstream metadata in `fastlane/metadata/android/en-US/`:
  - `short_description.txt`, `full_description.txt`, `changelogs/111.txt`–`113.txt`
    (F-Droid's version codes; `10.txt` is the build-number changelog)
  - `images/icon.png`, `images/phoneScreenshots/1.png`–`5.png`
- Donation link: `https://www.buymeacoffee.com/pikaga`.

## Submit to fdroiddata

Fork `fdroiddata`, create `metadata/au.openausbas.app.yml` on a branch, and
copy the metadata below. `Categories` must be one of the names in
[`fdroiddata/config/categories.yml`](https://gitlab.com/fdroid/fdroiddata/-/blob/master/config/categories.yml);
the valid F-Droid category for this app is **`Finance Manager`** (there is no
`Office` or `Finance` category).

The `commit` entries below are the full hash of `mobile-v0.9.1`; for a newer
release tag, replace them with `git rev-parse mobile-vX.Y.Z`.

```yaml
Categories:
  - Finance Manager
License: MIT
AuthorName: ThatPikaga
AuthorEmail: openausbas@gmail.com
AuthorWebSite: https://github.com/ThatPikaga/OpenAusBAS
WebSite: https://thatpikaga.github.io/OpenAusBAS/
SourceCode: https://github.com/ThatPikaga/OpenAusBAS
IssueTracker: https://github.com/ThatPikaga/OpenAusBAS/issues
AntiFeatures:
  - NonFreeNet
Changelog: https://github.com/ThatPikaga/OpenAusBAS/releases
Donate:
  - https://www.buymeacoffee.com/pikaga

RepoType: git
Repo: https://github.com/ThatPikaga/OpenAusBAS.git

Builds:
  - versionName: '0.9.1'
    versionCode: 111
    commit: 7ecdbc8e8d549609a4c5c6db6d65bb15a59ddca2
    subdir: mobile
    output: build/app/outputs/flutter-apk/app-armeabi-v7a-release.apk
    srclibs:
      - flutter@3.50.4
    ndk: 28.2.13676358
    rm:
      - mobile/linux
      - mobile/web
      - mobile/test
      - mobile/docs
    prebuild: |-
      cp pubspec_fdroid.yaml pubspec.yaml
      cp fdroid/google_drive_auth.dart lib/services/google_drive_auth.dart
      cp fdroid/ocr_android.dart lib/receipts/ocr/ocr_android.dart
      rm -f pubspec.lock
      export PUB_CACHE=$(pwd)/.pub-cache
      $$flutter$$/bin/flutter config --no-analytics
      $$flutter$$/bin/flutter pub get
    scandelete:
      - mobile/.pub-cache
    build: |-
      export PUB_CACHE=$(pwd)/.pub-cache
      $$flutter$$/bin/flutter build apk --release --split-per-abi --target-platform="android-arm" --build-number $$VERCODE$$ -P force-version-code-ignoring-abi=true --dart-define=FDROID_BUILD=true --dart-define=DROPBOX_APP_KEY=ol54y8dvh6egd27

  - versionName: '0.9.1'
    versionCode: 112
    commit: 7ecdbc8e8d549609a4c5c6db6d65bb15a59ddca2
    subdir: mobile
    output: build/app/outputs/flutter-apk/app-arm64-v8a-release.apk
    srclibs:
      - flutter@3.50.4
    ndk: 28.2.13676358
    rm:
      - mobile/linux
      - mobile/web
      - mobile/test
      - mobile/docs
    prebuild: |-
      cp pubspec_fdroid.yaml pubspec.yaml
      cp fdroid/google_drive_auth.dart lib/services/google_drive_auth.dart
      cp fdroid/ocr_android.dart lib/receipts/ocr/ocr_android.dart
      rm -f pubspec.lock
      export PUB_CACHE=$(pwd)/.pub-cache
      $$flutter$$/bin/flutter config --no-analytics
      $$flutter$$/bin/flutter pub get
    scandelete:
      - mobile/.pub-cache
    build: |-
      export PUB_CACHE=$(pwd)/.pub-cache
      $$flutter$$/bin/flutter build apk --release --split-per-abi --target-platform="android-arm64" --build-number $$VERCODE$$ -P force-version-code-ignoring-abi=true --dart-define=FDROID_BUILD=true --dart-define=DROPBOX_APP_KEY=ol54y8dvh6egd27

  - versionName: '0.9.1'
    versionCode: 113
    commit: 7ecdbc8e8d549609a4c5c6db6d65bb15a59ddca2
    subdir: mobile
    output: build/app/outputs/flutter-apk/app-x86_64-release.apk
    srclibs:
      - flutter@3.50.4
    ndk: 28.2.13676358
    rm:
      - mobile/linux
      - mobile/web
      - mobile/test
      - mobile/docs
    prebuild: |-
      cp pubspec_fdroid.yaml pubspec.yaml
      cp fdroid/google_drive_auth.dart lib/services/google_drive_auth.dart
      cp fdroid/ocr_android.dart lib/receipts/ocr/ocr_android.dart
      rm -f pubspec.lock
      export PUB_CACHE=$(pwd)/.pub-cache
      $$flutter$$/bin/flutter config --no-analytics
      $$flutter$$/bin/flutter pub get
    scandelete:
      - mobile/.pub-cache
    build: |-
      export PUB_CACHE=$(pwd)/.pub-cache
      $$flutter$$/bin/flutter build apk --release --split-per-abi --target-platform="android-x64" --build-number $$VERCODE$$ -P force-version-code-ignoring-abi=true --dart-define=FDROID_BUILD=true --dart-define=DROPBOX_APP_KEY=ol54y8dvh6egd27

AutoUpdateMode: Version
UpdateCheckMode: Tags ^mobile-v[0-9.]+$
VercodeOperation:
  - '%c * 10 + 1'
  - '%c * 10 + 2'
  - '%c * 10 + 3'
UpdateCheckData: mobile/pubspec.yaml|version:\s.+\+(\d+)|.|version:\s(.+)\+
CurrentVersion: '0.9.1'
CurrentVersionCode: 113
```

### Why the build recipe is written this way

- **Three split APKs = three build blocks.** F-Droid keeps one output APK per
  build block. The three blocks build `android-arm`, `android-arm64` and
  `android-x64` respectively, with the matching Flutter output paths
  `build/app/outputs/flutter-apk/app-armeabi-v7a-release.apk`,
  `app-arm64-v8a-release.apk` and `app-x86_64-release.apk`.
- **ABI digits go at the bottom of the version code.** `VercodeOperation` maps
  mobile build number `10` to `101` (armeabi-v7a), `102` (arm64-v8a) and `103`
  (x86_64): armeabi-v7a < arm64-v8a < x86_64. Flutter's default
  `--split-per-abi` numbering adds `abi * 1000` (`1000 + base`, `2000 + base`,
  `4000 + base`), which breaks F-Droid's "newest version codes must be highest"
  ordering. Flutter 3.50.4 supports
  `-P force-version-code-ignoring-abi=true` to disable that offset;
  `--build-number $$VERCODE$$` then makes each APK's `versionCode` exactly
  match its F-Droid build entry (and the value produced by `VercodeOperation`
  on future updates).
- **NDK version is pinned.** Flutter 3.50.4 defaults to NDK `28.2.13676358`
  (`r28c`), which `mobile/android/app/build.gradle.kts` inherits through
  `ndkVersion = flutter.ndkVersion`; `ndk: 28.2.13676358` tells the F-Droid
  buildserver to install it.
- **Flutter SDK version is pinned.** `srclibs: flutter@3.50.4` checks out the
  `3.50.4` tag directly (matching `FLUTTER_VERSION` in
  `.github/workflows/release.yml`), so no extra checkout step is needed. The
  build runs `flutter pub get` without `--enforce-lockfile` because
  `pubspec_fdroid.yaml` replaces the Google dependencies with Tesseract and
  removes the Google lockfile entries.
- **Universal APK alternative.** If you do not want split APKs, use one build
  block with `versionCode: 10`, `output: build/app/outputs/flutter-apk/app-release.apk`,
  build with `flutter build apk --release --dart-define=FDROID_BUILD=true --dart-define=DROPBOX_APP_KEY=ol54y8dvh6egd27`
  (no `--split-per-abi`, no `--build-number`/`force-version-code-ignoring-abi`),
  and omit `VercodeOperation`. The APK is larger and includes all three ABIs,
  and `CurrentVersionCode` is `10`.
- `AntiFeatures: NonFreeNet` is appropriate because optional Dropbox sync
  (a proprietary service) is still offered; Nextcloud sync and all core
  bookkeeping work offline. Remove it if you drop Dropbox from the F-Droid
  flavour.
- **No Play Core classes in the APK.** Flutter's embedding ships optional
  Google Play deferred-component helpers (`PlayStoreDeferredComponentManager`,
  `FlutterPlayStoreSplitApplication`) that reference `com.google.android.play.core`.
  `mobile/android/app/proguard-rules.pro` does not blanket-keep
  `io.flutter.embedding.**`, so R8 strips those unused helpers and the Play Core
  references; the F-Droid APK scanner rejects any remaining
  `com/google/android/play/core/` strings.
- F-Droid signs the APK with its own key. Users cannot switch between the GitHub
  APK and the F-Droid APK without uninstalling first; reproducible builds are
  worth setting up before the first F-Droid release.
- The F-Droid build must not include Google Drive, GMS or ML Kit. Verify the APK
  contains `libtesseract.so` and no `com.google.android.gms`/ML Kit classes.
- After the merge request is accepted, builds usually appear in the main
  repository after about 24–48 hours.
