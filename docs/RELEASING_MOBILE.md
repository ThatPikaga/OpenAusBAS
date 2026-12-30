# Releasing OpenAusBAS Mobile (Web, APKs and F-Droid)

This runbook covers a mobile release: the hosted web PWA, the GitHub release
APKs (regular and F-Droid flavour), and the F-Droid source submission. For the
F-Droid metadata and build recipe details see [`FDROID.md`](FDROID.md).

## Versions and tags

| What | Where | Example |
| --- | --- | --- |
| Desktop/root version | `pyproject.toml` | `0.11.0` |
| Mobile version + build number | `mobile/pubspec.yaml` | `version: 0.9.0+10` |
| Desktop release tag | `vX.Y.Z` (matches `pyproject.toml`) | `v0.11.0` |
| Mobile/F-Droid tag | `mobile-vX.Y.Z` (matches `mobile/pubspec.yaml`) | `mobile-v0.9.0` |

- `v*` tags trigger `.github/workflows/release.yml` (desktop + all companion
  builds + GitHub Release).
- `mobile-v*` tags do **not** trigger that workflow; they exist for F-Droid's
  auto-update (`UpdateCheckMode: Tags ^mobile-v[0-9.]+$` plus `UpdateCheckData`
  reading `mobile/pubspec.yaml`).
- Pushing to `master` with changes under `mobile/` triggers
  `.github/workflows/mobile-pages.yml`, which builds and deploys the web PWA to
  GitHub Pages.

## Step-by-step mobile release

1. **Bump the mobile version in BOTH `mobile/pubspec.yaml` and `mobile/pubspec_fdroid.yaml`**
   (the F-Droid build copies `pubspec_fdroid.yaml` over `pubspec.yaml`; a stale
   copy gives APKs named with the old version). `version: X.Y.Z+N`,
   where `N` is the Android versionCode base). Never reuse an `N`.
2. **Add the F-Droid/Fastlane changelogs**. F-Droid matches the APK
   version codes produced by `VercodeOperation` (`N * 10 + 1/2/3`), so for
   build number `N` add `fastlane/metadata/android/en-US/changelogs/N01.txt`,
   `N02.txt` and `N03.txt` (for `N=10`: `101.txt`, `102.txt`, `103.txt`); also
   keep `N.txt` (e.g. `10.txt`) for the build number. Keep the notes accurate
   for the F-Droid flavour (no Google Drive). Update `short_description.txt`,
   `full_description.txt` and screenshots if the app changed visibly.
3. **Run tests** (`flutter test` in `mobile/`, Python tests at the root as
   relevant) and commit/push to `master`.
4. **Web PWA**: push to `master` touching `mobile/**` deploys to
   <https://thatpikaga.github.io/OpenAusBAS/> via `mobile-pages.yml`. To test
   locally:

   ```bash
   cd mobile
   flutter build web --release --base-href /OpenAusBAS/   # or: bash tools/build-web.sh
   ```

   With the Pages base href unset the build targets the hosted root.
5. **Desktop + GitHub release** (also produces the web zip and Android APKs):
   bump `pyproject.toml` to match, commit, then create and push tag `vX.Y.Z`.
   `release.yml` runs `workflow_dispatch` the same builds/checks without
   publishing (useful to test the pipeline).
6. **F-Droid mobile tag**: push `mobile-vX.Y.Z` for the version in
   `mobile/pubspec.yaml`. F-Droid's `checkupdates` reads `mobile/pubspec.yaml`
   at that tag and applies `VercodeOperation` (`%c * 10 + 1/2/3`), producing
   version codes `N01`, `N02`, `N03` for armeabi-v7a, arm64-v8a and x86_64.
7. **If the F-Droid recipe needs changes** (dependencies, build steps, new
   native code), open/update an `fdroiddata` MR with
   `metadata/au.openausbas.app.yml` (copy from `docs/FDROID.md`, update
   `commit` to the new tag's full hash and `CurrentVersion`/`CurrentVersionCode`).

## Building each release file

The scripts can be run locally; CI runs them on matrix jobs.

- **Web**: `mobile/tools/build-web.sh` (Flutter web release; also packaged as
  `OpenAusBAS-<version>-web.zip` by `packaging/web/package.sh`).
- **Android regular APKs**: `packaging/android/package.sh`
  (`flutter build apk --release --split-per-abi` with Google Drive/ML Kit).
  Outputs `OpenAusBAS-mobile-<version>-android-{arm64,armv7,x86_64}.apk`.
- **Android F-Droid flavour**: `packaging/android/package-fdroid.sh` stages
  `mobile/` under `build/fdroid-mobile`, swaps in `mobile/pubspec_fdroid.yaml`
  and `mobile/fdroid/*.dart` (no Google Drive/Play Services/ML Kit; Tesseract
  OCR), builds split release APKs and writes
  `OpenAusBAS-mobile-<version>-fdroid-android-{arm64,armv7,x86_64}.apk`.
  Requires `DROPBOX_APP_KEY` (or it falls back to the checked-in app key).
  Signing uses `ANDROID_KEYSTORE_PATH`, `ANDROID_KEYSTORE_PASSWORD`,
  `ANDROID_KEY_ALIAS`, optional `ANDROID_KEY_PASSWORD`; without them builds
  use the debug key (testing only).
- **Desktop**:
  - Windows: PyInstaller + WiX v5 MSI + portable zip (`packaging/windows/package.ps1`)
  - macOS: PyInstaller + DMG (`packaging/macos/package.sh`)
  - Linux: PyInstaller + tar.gz/deb/rpm/AppImage/Flatpak (`packaging/linux/package.sh`)
  - FreeBSD: pkg + tar.gz (`packaging/freebsd/package.sh`, run in FreeBSD VM)
  - All driven by `packaging/build.py`; optional signing uses the secrets listed
    in `.github/workflows/release.yml` (Windows certificate, Apple
    Developer ID/notarisation, Android keystore, GPG key for checksums).

`release.yml` matrix:

| Job | Runner | Output |
| --- | --- | --- |
| `prepare` | ubuntu | desktop + mobile versions, tag validation |
| `windows` | windows x64/arm64 | MSI + portable zip |
| `macos` | macos arm64/x86_64 | DMG |
| `linux` | ubuntu x64/arm64 | AppImage, deb, rpm, flatpak, tar.gz |
| `freebsd` | ubuntu + FreeBSD VM | pkg, tar.gz |
| `web` | ubuntu | web zip |
| `android` | ubuntu | regular split APKs (3 ABIs) |
| (not in release) | ubuntu | F-Droid flavour APKs are built locally with `packaging/android/package-fdroid.sh`; F-Droid builds its own |
| `source` | ubuntu | demo workbook + install scripts |
| `checksums` | ubuntu | verifies every expected file via `packaging/release_assets.py`, writes `SHA256SUMS.txt`, optionally signs it |
| `release` | ubuntu (tags only) | publishes GitHub Release with notes from `packaging/RELEASE_BODY.md` |

## F-Droid build rules to remember

- F-Droid builds from source at `Builds[].commit`, with `subdir: mobile`. The
  recipe (`docs/FDROID.md`):
  - copies `pubspec_fdroid.yaml` over `pubspec.yaml` and the FOSS auth/OCR
    implementations into `lib/`,
  - uses `srclibs: flutter@3.50.4` and `ndk: 28.2.13676358`,
  - builds `--split-per-abi --target-platform=...` for arm/arm64/x64 with
    `--build-number $$VERCODE$$ -P force-version-code-ignoring-abi=true` so the
    APK version code matches `Builds[].versionCode` (101/102/103),
  - removes `mobile/web` via `rm` (reference PWA assets with wasm/gzip files
    trigger the scanner otherwise).
- `mobile/android/app/proguard-rules.pro` must not blanket-keep
  `io.flutter.embedding.**`: Flutter's `PlayStoreDeferredComponentManager` /
  `FlutterPlayStoreSplitApplication` reference `com.google.android.play.core`,
  and F-Droid's APK scanner rejects those classes. Keep
  `-dontwarn com.google.android.play.core.**` and let R8 strip them.
- Do not ship Google Play Services, ML Kit, Play Core, AdMob, Firebase or
  proprietary network dependencies in the F-Droid flavour. Optional proprietary
  services (here, Dropbox) require `AntiFeatures: NonFreeNet`.
- F-Droid signs APKs with its own key; users cannot switch between the GitHub
  APK and the F-Droid APK without uninstalling. Reproducible builds are a later
  improvement.
- Once a version is merged/published, do not move its tag. Use a new
  `mobile-vX.Y.Z` tag and new build number for every release.

## F-Droid submission pipeline (what the CI checks mean)

`fdroiddata` MR jobs for a new app:

- `schema validation` / `fdroid lint` / `fdroid rewritemeta` — metadata
  schema and canonical formatting; fix by running `fdroid rewritemeta <appid>`
  and copying its output.
- `checkupdates` — verifies tag pattern + `UpdateCheckData` parse the version
  and that it matches `CurrentVersion`/`CurrentVersionCode`; if the app has no
  `AutoName`, this job adds it.
- `fdroid build` — builds every `Builds` block from source with F-Droid's SDK
  and NDK; `check apk` runs `fdroid scanner` on the signed APK.
- `check apk` failures are usually: banned classes (Play Core/GMS),
  gzip/binaries/wasm files left in source, or an unverified Gradle wrapper
  (`distributionSha256Sum` required).
- If fork pipelines are blocked with “Identity verification is required to run
  CI jobs”, verify the GitLab account at `/‑/profile/account`.

**New-app policy reminder:** F-Droid's Inclusion Policy (Quality Control, point
6) requires the app to have been actively developed in public for at least
6 months unless an exception applies (proven users, author maintains other
F-Droid apps, event app). The public repo history starts on 2026-12-27/28, so
the earliest regular inclusion is around 2027-06-27/28. Use the `fdroiddata` MR
template `.gitlab/merge_request_templates/Default.md` when submitting/reopening.

See [`FDROID.md`](FDROID.md) for the full metadata file and the RFP/MR workflow.
