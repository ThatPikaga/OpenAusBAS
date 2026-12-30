/// Platform split for web update fetching/activation.
library;

export 'app_update_platform_io.dart'
    if (dart.library.js_interop) 'app_update_platform_web.dart';
