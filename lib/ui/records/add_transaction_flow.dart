import 'package:material_ui/material_ui.dart';

import '../../data/app_controller.dart';
import '../receipts/scan_receipt.dart';
import 'transaction_editor.dart';

/// The shared "add a row" journey, used by both the Records tab's add button
/// and the BAS home tab's quick actions.
///
/// Income and wages open the editor directly. Expenses first offer the choice
/// between scanning a receipt and typing it in, exactly the same from either
/// entry point.
Future<void> openAddTransactionFlow(
  BuildContext context,
  AppController controller, {
  required String kind,
}) async {
  if (kind != 'expenses') {
    await showTxnEditor(context, controller, kind: kind);
    return;
  }
  final action = await showModalBottomSheet<String>(
    context: context,
    showDragHandle: true,
    builder: (ctx) => SafeArea(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(20, 4, 20, 8),
            child: Row(
              children: [
                Text(
                  'Add an expense',
                  style: Theme.of(ctx).textTheme.titleMedium!
                      .copyWith(fontWeight: FontWeight.w800),
                ),
              ],
            ),
          ),
          ListTile(
            leading: const Icon(Icons.document_scanner_outlined),
            title: const Text('Scan a receipt'),
            subtitle: const Text(
              'Reads the photo, fills in the total, GST and category',
            ),
            onTap: () => Navigator.of(ctx).pop('scan'),
          ),
          ListTile(
            leading: const Icon(Icons.keyboard_outlined),
            title: const Text('Type it in'),
            subtitle: const Text('The usual form, with every field'),
            onTap: () => Navigator.of(ctx).pop('manual'),
          ),
          const SizedBox(height: 8),
        ],
      ),
    ),
  );
  if (!context.mounted) return;
  if (action == 'scan') {
    await startReceiptScan(context, controller);
  } else if (action == 'manual') {
    await showTxnEditor(context, controller, kind: 'expenses');
  }
}
