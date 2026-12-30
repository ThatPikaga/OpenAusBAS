/// Native builds have no deployed web bundle to check.
library;

Future<String?> fetchDeployedVersionJson() async => null;

Future<void> activateDeployedUpdate() async {}
