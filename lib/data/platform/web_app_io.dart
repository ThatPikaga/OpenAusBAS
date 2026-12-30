/// Native builds: there is no install prompt and no site origin.
library;

/// True only in the browser build.
const bool webAppHosted = false;

/// True when the web app is already running as an installed app.
const bool webAppStandalone = false;

/// True when the browser offered an install prompt.
const bool webAppInstallAvailable = false;

/// The origin the app is served from, or null natively.
String? get webAppOrigin => null;

/// No install to prompt for.
Future<String> promptWebInstall() async => 'unavailable';

/// Opens the "add to home screen" instructions; nothing to open here.
Future<void> openInstallHelp() async {}
