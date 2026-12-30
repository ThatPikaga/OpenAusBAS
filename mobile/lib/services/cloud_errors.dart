/// A readable failure from cloud sync or cloud authentication.
class CloudSyncException implements Exception {
  final String message;
  const CloudSyncException(this.message);

  @override
  String toString() => message;
}
