import 'package:material_ui/material_ui.dart';

import '../../core/money.dart';
import '../../data/app_controller.dart';
import '../../receipts/capture.dart';
import '../../receipts/models.dart';
import '../../receipts/ocr/ocr.dart';
import '../records/transaction_editor.dart';
import '../theme/app_theme.dart';
import '../widgets/common.dart';
import 'receipt_review.dart';
import 'scan_progress.dart';

/// The whole receipt journey, from tapping "Scan" to a filed expense:
///
///   choose camera/gallery -> capture and shrink the photo -> read the text
///   -> parse the merchant/date/total/GST -> suggest a category
///   -> review -> save with the photo attached.
///
/// Nothing is written until the person confirms on the review screen.
Future<void> startReceiptScan(
  BuildContext context,
  AppController controller, {
  bool? preferCamera,
}) async {
  if (!await receiptOcrAvailable) {
    if (!context.mounted) return;
    await _showNoEngine(context, controller);
    return;
  }
  if (!context.mounted) return;

  final source = preferCamera == null
      ? await _chooseSource(context)
      : (preferCamera ? 'camera' : 'library');
  if (source == null || !context.mounted) return;

  ReceiptImage? image;
  try {
    image = await captureReceipt(preferCamera: source == 'camera');
  } on ReceiptCaptureException catch (error) {
    if (!context.mounted) return;
    _toast(context, error.toString(), isError: true);
    return;
  }
  if (image == null || !context.mounted) return;

  final progress = ValueNotifier<double>(0);
  final ocrProgress = ValueNotifier<ScanStage>(ScanStage.readingText);
  _showProgress(context, progress, ocrProgress);

  OcrResult ocr;
  try {
    ocr = await readReceiptText(
      image,
      onProgress: (value) => progress.value = value,
    );
  } on Object catch (error) {
    if (context.mounted) {
      Navigator.of(context, rootNavigator: true).pop();
      _toast(context, 'Could not read the photo: $error', isError: true);
    }
    return;
  }
  if (!context.mounted) return;
  ocrProgress.value = ScanStage.findingNumbers;
  await Future<void>.delayed(const Duration(milliseconds: 220));
  if (!context.mounted) return;

  final args = controller.prepareReceipt(
    rawText: ocr.text,
    imageBytes: image.bytes,
    imageMime: image.mimeType,
    ocr: ocr,
  );
  ocrProgress.value = ScanStage.checkingNumbers;
  Navigator.of(context, rootNavigator: true).pop();

  if (!context.mounted) return;
  final decision = await showReceiptReview(context, args);
  if (decision == null || !context.mounted) return;

  if (args.duplicate != null && !decision.allowDuplicate) {
    final anyway = await showConfirmDialog(
      context,
      title: 'Save this twice?',
      message: 'An expense of ${money(decision.amount)} is already recorded '
          'around the same date. Saving adds a second one, and the GST credit '
          'is claimed twice.',
      confirmLabel: 'Save anyway',
      destructive: true,
    );
    if (!anyway) return;
  }

  final rowId = controller.addExpenseFromReceipt(
    decision,
    image: decision.attachImage ? image.bytes : null,
    merchant: args.receipt.merchant,
  );
  if (!context.mounted) return;
  if (rowId == null) {
    _toast(context, controller.lastError ?? 'Could not save the receipt',
        isError: true);
    return;
  }

  final messenger = ScaffoldMessenger.of(context);
  messenger.showSnackBar(
    SnackBar(
      content: Text('${money(decision.amount)} filed under ${decision.category}'),
      action: SnackBarAction(
        label: 'Undo',
        onPressed: () => controller.deleteExpenseWithAttachment(rowId),
      ),
    ),
  );
}

/// Adds a receipt photo to an existing expense row.
Future<void> attachReceiptToExpense(
  BuildContext context,
  AppController controller,
  Map<String, Object?> row,
) async {
  final rowId = asInt(row['id']);
  ReceiptImage? image;
  try {
    image = await captureReceipt(preferCamera: false);
  } on ReceiptCaptureException catch (error) {
    if (context.mounted) _toast(context, error.toString(), isError: true);
    return;
  }
  if (image == null || !context.mounted) return;
  controller.attachReceipt('expenses', rowId, image.bytes);
  if (!context.mounted) return;
  _toast(context, 'Photo attached to this expense');
}

Future<void> _showNoEngine(
  BuildContext context,
  AppController controller,
) async {
  await showBasSheet<void>(
    context,
    builder: (ctx) => SheetBody(
      children: [
        const SheetHeader(
          'Scanning needs the app or a browser',
          subtitle: 'Text recognition is not available on this device',
        ),
        const SectionCard(
          padding: EdgeInsets.fromLTRB(15, 13, 15, 13),
          child: Text(
            'Reading a receipt photo happens on the device itself. On a Linux '
            'or Windows desktop build there is no text recogniser bundled, so '
            'the scan button does nothing useful.',
          ),
        ),
        const SizedBox(height: 12),
        FilledButton.icon(
          onPressed: () {
            Navigator.of(ctx).pop();
            showTxnEditor(ctx, controller, kind: 'expenses');
          },
          icon: const Icon(Icons.edit_outlined, size: 18),
          label: const Text('Add the expense by hand'),
        ),
      ],
    ),
  );
}

/// Camera or library, in plain words.
Future<String?> _chooseSource(BuildContext context) {
  return showModalBottomSheet<String>(
    context: context,
    showDragHandle: true,
    builder: (ctx) => SafeArea(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(20, 4, 20, 10),
            child: Text(
              'Scan a receipt',
              style: Theme.of(ctx).textTheme.titleMedium!.copyWith(
                    fontWeight: FontWeight.w800,
                  ),
            ),
          ),
          ListTile(
            leading: const Icon(Icons.photo_camera_outlined),
            title: const Text('Take a photo'),
            subtitle: const Text('Point at the whole receipt'),
            onTap: () => Navigator.of(ctx).pop('camera'),
          ),
          ListTile(
            leading: const Icon(Icons.photo_library_outlined),
            title: const Text('Choose a screenshot or photo'),
            subtitle: const Text('Email receipts and PDF screenshots work too'),
            onTap: () => Navigator.of(ctx).pop('library'),
          ),
          const SizedBox(height: 8),
        ],
      ),
    ),
  );
}

void _showProgress(
  BuildContext context,
  ValueNotifier<double> progress,
  ValueNotifier<ScanStage> stage,
) {
  showDialog<void>(
    context: context,
    barrierDismissible: false,
    builder: (ctx) => PopScope(
      canPop: false,
      child: Dialog(
        child: Padding(
          padding: const EdgeInsets.all(8),
          child: ValueListenableBuilder<ScanStage>(
            valueListenable: stage,
            builder: (ctx, current, _) => ValueListenableBuilder<double>(
              valueListenable: progress,
              builder: (ctx, value, _) => ScanProgressPanel(
                stage: current,
                progress: value == 0 ? null : value,
                message: value > 0 && value < 1
                    ? '${(value * 100).round()}% of the photo read'
                    : null,
              ),
            ),
          ),
        ),
      ),
    ),
  );
}

void _toast(BuildContext context, String message, {bool isError = false}) {
  ScaffoldMessenger.of(context).showSnackBar(
    SnackBar(
      content: Text(message),
      backgroundColor: isError ? context.tint.bad : null,
    ),
  );
}

/// Full-screen look at the photo stored with an expense.
Future<void> showReceiptPhoto(
  BuildContext context,
  AppController controller,
  int rowId,
  Map<String, Object?> row,
) async {
  final bytes = controller.attachmentFor('expenses', rowId);
  if (bytes == null) {
    _toast(context, 'No photo is stored with this row');
    return;
  }
  final category = (row['expense_category'] ?? '').toString();
  final amount = asDouble(row['amount']);
  await showDialog<void>(
    context: context,
    builder: (ctx) => Dialog(
      insetPadding: const EdgeInsets.all(14),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 12, 6, 4),
            child: Row(
              children: [
                Expanded(
                  child: Text(
                    category.isEmpty ? 'Receipt' : category,
                    style: Theme.of(ctx).textTheme.titleSmall!.copyWith(
                          fontWeight: FontWeight.w800,
                        ),
                  ),
                ),
                Text(money(amount)),
                IconButton(
                  icon: const Icon(Icons.close),
                  onPressed: () => Navigator.of(ctx).pop(),
                ),
              ],
            ),
          ),
          Expanded(
            child: InteractiveViewer(
              maxScale: 5,
              child: Image.memory(bytes, fit: BoxFit.contain),
            ),
          ),
        ],
      ),
    ),
  );
}
