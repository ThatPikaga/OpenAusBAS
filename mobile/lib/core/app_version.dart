/// The app version printed in exported PDFs.
///
/// `tools/build-web.sh` reads `version:` from pubspec.yaml and bakes it in as
/// `--dart-define=APP_VERSION=...` (the same value `lib/services/app_update.dart`
/// uses for update checks). Plain `flutter run` and tests have no define, so
/// they fall back to [appVersionFallback], which must match pubspec.yaml.
library;

/// The APP_VERSION define, empty when none was given.
const String appVersionDefine = String.fromEnvironment('APP_VERSION');

/// Version used when no APP_VERSION define is set. Keep equal to the part of
/// `version:` in pubspec.yaml before the "+" (a test checks this).
const String appVersionFallback = '0.8.0';

/// The version to show: the build's APP_VERSION, else [appVersionFallback].
String appVersionText() =>
    appVersionDefine.isEmpty ? appVersionFallback : appVersionDefine;
