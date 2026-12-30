import 'dart:async';
import 'dart:convert';
import 'dart:typed_data';

import 'package:flutter/services.dart' show rootBundle;
import 'package:http/http.dart' as http;

import '../core/rules.dart';
import 'app_paths.dart';

const String rulesUrl =
    'https://raw.githubusercontent.com/ThatPikaga/OpenAusBAS/master/rules.json';

/// Loads the ATO rate table: a user-updated copy on disk wins, otherwise the
/// table bundled with the app. Works identically on the phone and in a
/// browser.
class RulesRepository {
  final AppPaths paths;
  final http.Client? _client;

  RulesRepository(this.paths, {http.Client? client}) : _client = client;

  Future<AtoRules> load() async {
    AtoRules? best;
    try {
      final override = paths.rulesOverrideFile;
      if (paths.fs.exists(override)) {
        final data = jsonDecode(paths.fs.readString(override));
        if (data is Map<String, dynamic> && AtoRules.isValid(data)) {
          best = AtoRules(data);
        }
      }
    } catch (_) {
      // Ignore a corrupt override and fall back to the bundled table.
    }

    try {
      final bundled = jsonDecode(
        await rootBundle.loadString('assets/rules.json'),
      );
      if (bundled is Map<String, dynamic> && AtoRules.isValid(bundled)) {
        final candidate = AtoRules(bundled);
        if (best == null || candidate.checkedOn.compareTo(best.checkedOn) > 0) {
          best = candidate;
        }
      }
    } catch (_) {
      // The bundled file should always exist; keep going if it cannot load.
    }

    return best ?? const AtoRules({});
  }

  /// Fetches the project's rate table. Returns true when a newer table was saved.
  ///
  /// The response is streamed so callers can show download progress. [total]
  /// is the Content-Length when the server sends one, otherwise 0.
  Future<bool> checkForUpdate({
    Duration timeout = const Duration(seconds: 10),
    void Function(int received, int total)? onProgress,
  }) async {
    final client = _client ?? http.Client();
    final ownsClient = _client == null;
    try {
      final request = http.Request('GET', Uri.parse(rulesUrl))
        ..headers['User-Agent'] = 'OpenAusBAS';
      final http.StreamedResponse response;
      try {
        response = await client.send(request).timeout(timeout);
      } on TimeoutException {
        throw TimeoutException(
          'Timed out contacting the rates server',
          timeout,
        );
      }
      if (response.statusCode != 200) {
        throw Exception('Rates server returned ${response.statusCode}');
      }

      final headerLength = int.tryParse(
        response.headers['content-length']?.trim() ?? '',
      );
      final rawTotal = response.contentLength ?? headerLength ?? 0;
      final total = rawTotal > 0 ? rawTotal : 0;
      final builder = BytesBuilder(copy: false);
      var received = 0;
      onProgress?.call(0, total);
      final body = Completer<Uint8List>();
      late StreamSubscription<List<int>> subscription;
      Timer? stallTimer;
      void cancelStallTimer() {
        stallTimer?.cancel();
        stallTimer = null;
      }

      void armStallTimer() {
        cancelStallTimer();
        stallTimer = Timer(timeout, () {
          if (body.isCompleted) return;
          unawaited(subscription.cancel());
          body.completeError(
            TimeoutException('Downloading the rates timed out', timeout),
          );
        });
      }

      subscription = response.stream.listen(
        (chunk) {
          builder.add(chunk);
          received += chunk.length;
          onProgress?.call(received, total);
          armStallTimer();
        },
        onError: (Object error, StackTrace stackTrace) {
          cancelStallTimer();
          if (!body.isCompleted) body.completeError(error, stackTrace);
        },
        onDone: () {
          cancelStallTimer();
          if (!body.isCompleted) body.complete(builder.takeBytes());
        },
        cancelOnError: true,
      );
      armStallTimer();
      final Uint8List bodyBytes;
      try {
        bodyBytes = await body.future;
      } catch (_) {
        await subscription.cancel();
        rethrow;
      }

      final Map<String, dynamic> data;
      try {
        final decoded = jsonDecode(utf8.decode(bodyBytes));
        if (decoded is! Map<String, dynamic> || !AtoRules.isValid(decoded)) {
          throw const FormatException('The downloaded rate table is malformed');
        }
        data = decoded;
      } on FormatException {
        throw const FormatException('The downloaded rate table is malformed');
      }

      final current = await load();
      if ((data['checked_on']?.toString() ?? '').compareTo(current.checkedOn) <=
          0) {
        return false;
      }
      paths.fs.writeString(
        paths.rulesOverrideFile,
        const JsonEncoder.withIndent('  ').convert(data),
      );
      await paths.fs.flush();
      return true;
    } finally {
      if (ownsClient) client.close();
    }
  }
}
