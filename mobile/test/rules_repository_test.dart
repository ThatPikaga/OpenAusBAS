import 'dart:async';
import 'dart:convert';

import 'package:bas_mate/data/app_paths.dart';
import 'package:bas_mate/data/platform/fs_memory.dart';
import 'package:bas_mate/data/rules_repository.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

String _rulesJson(String checkedOn) => jsonEncode({
  'schema': 1,
  'checked_on': checkedOn,
  'gst_rate': 0.10,
  'financial_years': {
    '2025-26': {'super_rate': 0.12},
  },
});

http.Client _streamingClient({
  required Stream<List<int>> stream,
  int? contentLength,
  int statusCode = 200,
  void Function(http.BaseRequest request)? onRequest,
}) {
  return MockClient.streaming((request, bodyStream) async {
    onRequest?.call(request);
    return http.StreamedResponse(
      stream,
      statusCode,
      contentLength: contentLength,
    );
  });
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  late MemoryFs fs;
  late AppPaths paths;

  setUp(() {
    fs = MemoryFs();
    paths = AppPaths(fs)..ensureDirs();
  });

  test('streams bytes, reports progress, and saves a newer override', () async {
    final bytes = utf8.encode(_rulesJson('2099-01-01'));
    final split = bytes.length ~/ 2;
    final chunks = [bytes.sublist(0, split), bytes.sublist(split)];
    http.BaseRequest? seen;
    final client = _streamingClient(
      stream: Stream.fromIterable(chunks),
      contentLength: bytes.length,
      onRequest: (request) => seen = request,
    );
    final repo = RulesRepository(paths, client: client);
    final progress = <(int, int)>[];

    final updated = await repo.checkForUpdate(
      onProgress: (received, total) => progress.add((received, total)),
    );

    expect(updated, isTrue);
    expect(seen?.method, 'GET');
    expect(seen?.url.toString(), rulesUrl);
    expect(seen?.headers['user-agent'], 'OpenAusBAS');
    expect(progress.first, (0, bytes.length));
    expect(progress.last, (bytes.length, bytes.length));
    expect(progress.length, greaterThanOrEqualTo(3));
    for (var i = 1; i < progress.length; i++) {
      expect(progress[i].$1, greaterThanOrEqualTo(progress[i - 1].$1));
      expect(progress[i].$2, bytes.length);
    }

    expect(fs.exists(paths.rulesOverrideFile), isTrue);
    final saved = jsonDecode(fs.readString(paths.rulesOverrideFile)) as Map;
    expect(saved['checked_on'], '2099-01-01');
    expect((await repo.load()).checkedOn, '2099-01-01');
  });

  test('reports total 0 when Content-Length is unknown', () async {
    final bytes = utf8.encode(_rulesJson('2099-01-01'));
    final repo = RulesRepository(
      paths,
      client: _streamingClient(stream: Stream.value(bytes)),
    );
    final progress = <(int, int)>[];

    final updated = await repo.checkForUpdate(
      onProgress: (received, total) => progress.add((received, total)),
    );

    expect(updated, isTrue);
    expect(progress.first, (0, 0));
    expect(progress.last, (bytes.length, 0));
  });

  test('returns false and writes nothing when already up to date', () async {
    final repo = RulesRepository(paths);
    final current = await repo.load();
    expect(current.checkedOn, isNotEmpty);

    final bytes = utf8.encode(_rulesJson(current.checkedOn));
    final fetchRepo = RulesRepository(
      paths,
      client: _streamingClient(
        stream: Stream.value(bytes),
        contentLength: bytes.length,
      ),
    );
    final progress = <(int, int)>[];

    final updated = await fetchRepo.checkForUpdate(
      onProgress: (received, total) => progress.add((received, total)),
    );

    expect(updated, isFalse);
    expect(fs.exists(paths.rulesOverrideFile), isFalse);
    expect(progress.last, (bytes.length, bytes.length));
  });

  test('returns false for an older remote table', () async {
    final current = await RulesRepository(paths).load();
    final older = DateTime.parse(current.checkedOn)
        .subtract(const Duration(days: 30))
        .toIso8601String();
    final bytes = utf8.encode(_rulesJson(older));
    final repo = RulesRepository(
      paths,
      client: _streamingClient(
        stream: Stream.value(bytes),
        contentLength: bytes.length,
      ),
    );

    expect(await repo.checkForUpdate(), isFalse);
    expect(fs.exists(paths.rulesOverrideFile), isFalse);
  });

  test(
    'rejects malformed or invalid tables without writing override',
    () async {
      for (final payload in [
        'not json',
        jsonEncode({'checked_on': '2099-01-01'}),
        jsonEncode({'checked_on': '2099-01-01', 'gst_rate': 99}),
      ]) {
        final bytes = utf8.encode(payload);
        final repo = RulesRepository(
          paths,
          client: _streamingClient(
            stream: Stream.value(bytes),
            contentLength: bytes.length,
          ),
        );
        await expectLater(
          repo.checkForUpdate(),
          throwsA(isA<FormatException>()),
        );
        expect(fs.exists(paths.rulesOverrideFile), isFalse);
      }
    },
  );

  test('throws on a non-200 response', () async {
    final repo = RulesRepository(
      paths,
      client: _streamingClient(stream: const Stream.empty(), statusCode: 503),
    );
    await expectLater(
      repo.checkForUpdate(),
      throwsA(
        isA<Exception>().having(
          (error) => error.toString(),
          'message',
          contains('503'),
        ),
      ),
    );
    expect(fs.exists(paths.rulesOverrideFile), isFalse);
  });

  test('times out when the stream stalls', () async {
    final socket = StreamController<List<int>>();
    addTearDown(socket.close);
    final repo = RulesRepository(
      paths,
      client: _streamingClient(stream: socket.stream, contentLength: 100),
    );

    await expectLater(
      repo.checkForUpdate(timeout: const Duration(milliseconds: 40)),
      throwsA(isA<TimeoutException>()),
    );
    expect(fs.exists(paths.rulesOverrideFile), isFalse);
  });
}
