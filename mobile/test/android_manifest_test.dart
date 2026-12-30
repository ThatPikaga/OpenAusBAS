import 'dart:io';

import 'package:flutter_test/flutter_test.dart';

void main() {
  test('Android Auto Backup is disabled so books and cloud tokens stay local',
      () {
    final manifest =
        File('android/app/src/main/AndroidManifest.xml').readAsStringSync();
    expect(manifest, contains('android:allowBackup="false"'));
  });
}
