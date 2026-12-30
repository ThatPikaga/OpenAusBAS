import 'dart:convert';
import 'dart:io';

import 'package:bas_mate/core/bas.dart' as bas;
import 'package:bas_mate/data/app_controller.dart';
import 'package:bas_mate/data/app_paths.dart';
import 'package:bas_mate/data/demo_data.dart';
import 'package:bas_mate/data/platform/platform_io.dart';
import 'package:bas_mate/ui/exporters.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';

String pdfText(List<int> bytes) {
  final raw = latin1.decode(bytes);
  final matches = RegExp(r'\((?:\\.|[^\\)])*\) Tj').allMatches(raw);
  return matches.map((m) {
    var text = m.group(0)!.substring(1, m.group(0)!.length - 4);
    text = text.replaceAll(r'\\', '\\');
    text = text.replaceAll(r'\(', '(');
    text = text.replaceAll(r'\)', ')');
    return text;
  }).join(' ');
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  const shareChannel = MethodChannel('dev.fluttercommunity.plus/share');
  late Directory tmp;
  late AppController controller;
  late List<String> sharedPaths;

  setUp(() async {
    tmp = Directory.systemTemp.createTempSync('bas_mate_pdf_nil');
    final paths = AppPaths(IoFs(root: tmp.path, scratchDir: '${tmp.path}/tmp'))
      ..ensureDirs();
    DemoData.build(paths, taxYear: 2027);
    controller = AppController(paths);
    await controller.init();
    controller.setQuarter(1);
    sharedPaths = [];
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
        .setMockMethodCallHandler(shareChannel, (call) async {
      if (call.method == 'share') {
        final args = Map<String, dynamic>.from(call.arguments as Map);
        sharedPaths.addAll((args['paths'] as List).cast<String>());
        return 'test';
      }
      return null;
    });
  });

  tearDown(() async {
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
        .setMockMethodCallHandler(shareChannel, null);
    controller.dispose();
    tmp.deleteSync(recursive: true);
  });

  Future<String> exportedText() async {
    await shareBasPdfFile(controller);
    expect(sharedPaths, hasLength(1));
    return pdfText(File(sharedPaths.single).readAsBytesSync());
  }

  test('explicit nil G23 prints the \$0 varied instalment line', () async {
    controller.saveExtras(1, {
      'gst_option': 3,
      'G21': 400,
      'G22': 2000,
      'G23': 0,
      bas.nilMarkerLabel('G23'): 1,
      'G24': 22,
    });
    final text = await exportedText();
    expect(text, contains(r'Varied GST instalment G23 $0.00'));
  });

  test('explicit nil T9 still shows a \$0 PAYG instalment line', () async {
    controller.saveExtras(1, {
      'T7': 1000,
      'T8': 800,
      'T9': 0,
      bas.nilMarkerLabel('T9'): 1,
    });
    final text = await exportedText();
    expect(text, contains(r'PAYG Income Tax Instalment 5A $0.00'));
  });
}
