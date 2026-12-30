import 'package:file_picker/file_picker.dart';
import 'package:material_ui/material_ui.dart';

import '../data/app_controller.dart';

/// Opens Android's file picker, reads the chosen `.qbs` and makes it the
/// current data file. Returns null if the person cancelled.
Future<int?> pickAndImportQbs(
  BuildContext context,
  AppController controller,
) async {
  final files = await FilePicker.pickFiles(
    dialogTitle: 'Choose a .qbs file',
    type: FileType.any,
  );
  if (files.isEmpty) return null;
  final picked = files.first;
  final bytes = await picked.readAsBytes();
  return controller.importQbs(bytes, picked.name);
}
