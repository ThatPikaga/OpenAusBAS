import 'dart:convert';
import 'dart:typed_data';

import 'package:bas_mate/core/money.dart';
import 'package:bas_mate/receipts/decision.dart';
import 'package:bas_mate/receipts/models.dart';
import 'package:bas_mate/ui/receipts/receipt_review.dart';
import 'package:bas_mate/ui/receipts/scan_progress.dart';
import 'package:bas_mate/ui/theme/app_theme.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

/// A 1x1 PNG, so the photo section has something real to decode.
final Uint8List _pixel = base64Decode(
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8Dw'
  'HwAFAAH/q842iQAAAABJRU5ErkJggg==',
);

ReceiptReviewArgs _args({
  Map<String, Object?>? duplicate,
  double? printedGst = 11.22,
  Uint8List? imageBytes,
  double ocrConfidence = 0.82,
}) {
  final receipt = ParsedReceipt(
    rawText: 'BUNNINGS WAREHOUSE\n12/06/2025\nDRILL BIT SET 45.95\n'
        'TOTAL 123.45\nGST 11.22',
    merchant: 'Bunnings Warehouse',
    date: DateTime(2025, 6, 12),
    subtotal: 112.23,
    total: 123.45,
    gst: printedGst,
    paymentMethod: 'card',
    lines: const [
      ReceiptLine(description: 'DRILL BIT SET', amount: 45.95),
      ReceiptLine(description: 'SAFETY GLASSES', amount: 27.5),
    ],
    confidence: 0.82,
  );
  return ReceiptReviewArgs(
    receipt: receipt,
    ocr: OcrResult(
      text: receipt.rawText,
      confidence: ocrConfidence,
      warnings: const [],
    ),
    imageBytes: imageBytes,
    suggestion: const Classification(
      category: 'Tools & Consumables',
      expenseType: ExpenseTypes.nonCapital,
      confidence: 0.92,
      reason: 'Known merchant: Bunnings Warehouse',
    ),
    alternatives: const [
      Classification(
        category: 'Office Supplies',
        confidence: 0.41,
        reason: 'Office keywords',
      ),
      Classification(category: 'Repairs & Maintenance', confidence: 0.33),
    ],
    knownCategories: const [
      'Tools & Consumables',
      'Office Supplies',
      'Repairs & Maintenance',
      'Stock Purchases',
    ],
    gstRate: 0.10,
    duplicate: duplicate,
    hints: const ['Cents per kilometre also available for vehicle costs.'],
  );
}

class _Host {
  final List<ReceiptDecision> decisions = [];
  int cancels = 0;

  ReceiptDecision get decision => decisions.single;
}

/// Pumps the review widget straight into a Scaffold, capturing its result.
Future<_Host> _pumpSheet(
  WidgetTester tester,
  ReceiptReviewArgs args, {
  Size size = const Size(393, 851),
  double keyboard = 0,
}) async {
  await tester.binding.setSurfaceSize(size);
  addTearDown(() => tester.binding.setSurfaceSize(null));
  final host = _Host();
  await tester.pumpWidget(
    MaterialApp(
      theme: basTheme(Brightness.light),
      home: MediaQuery(
        data: MediaQueryData(
          size: size,
          viewInsets: EdgeInsets.only(bottom: keyboard),
        ),
        child: Scaffold(
          body: ReceiptReviewSheet(
            args: args,
            onSubmit: host.decisions.add,
            onCancel: () => host.cancels++,
          ),
        ),
      ),
    ),
  );
  await tester.pumpAndSettle();
  return host;
}

String _fieldText(WidgetTester tester, Key key) =>
    tester.widget<TextField>(find.byKey(key)).controller!.text;

String _textOf(WidgetTester tester, Key key) => key == ReceiptReviewKeys.category
    ? tester.widget<Text>(find.byKey(key)).textSpan!.toPlainText()
    : tester.widget<Text>(find.byKey(key)).data!;

/// Scrolls a control into view before tapping it (the sheet scrolls).
Future<void> _tapKey(WidgetTester tester, Key key) async {
  final finder = find.byKey(key);
  await tester.ensureVisible(finder);
  await tester.pumpAndSettle();
  await tester.tap(finder);
  await tester.pumpAndSettle();
}

void main() {
  group('parseAuAmount', () {
    test('accepts the ways Australians type an amount', () {
      expect(parseAuAmount('1,234.56'), 1234.56);
      expect(parseAuAmount(r'$1,234.56'), 1234.56);
      expect(parseAuAmount('1 234.56'), 1234.56);
      expect(parseAuAmount('1234,56'), 1234.56);
      expect(parseAuAmount('1,234'), 1234);
      expect(parseAuAmount('1.234,56'), 1234.56);
      expect(parseAuAmount('42.5'), 42.5);
      expect(parseAuAmount(r'$0.99'), 0.99);
    });

    test('rejects blank and malformed input', () {
      expect(parseAuAmount(''), isNull);
      expect(parseAuAmount('   '), isNull);
      expect(parseAuAmount(r'$'), isNull);
      expect(parseAuAmount('abc'), isNull);
      expect(parseAuAmount('1.2.3'), isNull);
      expect(parseAuAmount('.'), isNull);
    });
  });

  testWidgets('pre-fills total, merchant, date and category', (tester) async {
    final host = await _pumpSheet(tester, _args());

    expect(_fieldText(tester, ReceiptReviewKeys.amount), '123.45');
    expect(_fieldText(tester, ReceiptReviewKeys.merchant), 'Bunnings Warehouse');
    expect(find.text('12 Jun 2025'), findsOneWidget);
    expect(_textOf(tester, ReceiptReviewKeys.category),
        contains('Tools & Consumables'));
    expect(find.textContaining('Known merchant: Bunnings Warehouse'),
        findsOneWidget);
    // Line items become notes, one per line.
    expect(_fieldText(tester, ReceiptReviewKeys.notes),
        'DRILL BIT SET ${money(45.95)}\nSAFETY GLASSES ${money(27.5)}');
    // Derived GST: 1/11th of 123.45.
    expect(_textOf(tester, ReceiptReviewKeys.gst), money(11.22));
    expect(host.decisions, isEmpty);
    expect(tester.takeException(), isNull);
  });

  testWidgets('typing an amount updates the GST at the worksheet rate',
      (tester) async {
    await _pumpSheet(tester, _args());

    await tester.enterText(find.byKey(ReceiptReviewKeys.amount), '220.00');
    await tester.pumpAndSettle();
    expect(_textOf(tester, ReceiptReviewKeys.gst), money(20));

    // Australian grouping and comma decimals parse the same way.
    await tester.enterText(find.byKey(ReceiptReviewKeys.amount), r'$1,234.56');
    await tester.pumpAndSettle();
    expect(_textOf(tester, ReceiptReviewKeys.gst), money(112.23));

    await tester.enterText(find.byKey(ReceiptReviewKeys.amount), '1234,56');
    await tester.pumpAndSettle();
    expect(_textOf(tester, ReceiptReviewKeys.gst), money(112.23));
  });

  testWidgets('GST-free zeroes the GST and is saved on the decision',
      (tester) async {
    final host = await _pumpSheet(tester, _args());
    expect(_textOf(tester, ReceiptReviewKeys.gst), money(11.22));

    await _tapKey(tester, ReceiptReviewKeys.treatmentChip(ExpenseTypes.gstFree));

    expect(_textOf(tester, ReceiptReviewKeys.gst), money(0));
    expect(find.textContaining('Claims no GST credit'), findsOneWidget);

    await _tapKey(tester, ReceiptReviewKeys.submit);
    expect(host.decision.expenseType, ExpenseTypes.gstFree);
    expect(host.decision.amount, 123.45);
  });

  testWidgets('a typed GST correction is carried on the decision',
      (tester) async {
    final host = await _pumpSheet(tester, _args());
    await _tapKey(tester, ReceiptReviewKeys.gstEdit);
    await tester.enterText(
      find.descendant(
        of: find.byType(AlertDialog),
        matching: find.byType(TextField),
      ),
      '2.00',
    );
    await tester.tap(find.text('Use this'));
    await tester.pumpAndSettle();
    expect(_textOf(tester, ReceiptReviewKeys.gst), money(2));

    await _tapKey(tester, ReceiptReviewKeys.submit);
    expect(host.decision.gst, 2.0);
  });

  testWidgets('a GST correction is not carried for a GST-free treatment',
      (tester) async {
    final host = await _pumpSheet(tester, _args());
    await _tapKey(tester, ReceiptReviewKeys.gstEdit);
    await tester.enterText(
      find.descendant(
        of: find.byType(AlertDialog),
        matching: find.byType(TextField),
      ),
      '2.00',
    );
    await tester.tap(find.text('Use this'));
    await tester.pumpAndSettle();
    await _tapKey(tester, ReceiptReviewKeys.treatmentChip(ExpenseTypes.gstFree));
    await _tapKey(tester, ReceiptReviewKeys.submit);
    expect(host.decision.expenseType, ExpenseTypes.gstFree);
    expect(host.decision.gst, isNull);
  });

  testWidgets('an alternative chip becomes the chosen category',
      (tester) async {
    final host = await _pumpSheet(tester, _args());

    await _tapKey(tester, ReceiptReviewKeys.categoryChip('Office Supplies'));
    expect(_textOf(tester, ReceiptReviewKeys.category),
        contains('Office Supplies'));

    await _tapKey(tester, ReceiptReviewKeys.submit);
    expect(host.decision.category, 'Office Supplies');
  });

  testWidgets('an invalid amount disables the primary action', (tester) async {
    final host = await _pumpSheet(tester, _args());
    expect(
      tester
          .widget<FilledButton>(find.byKey(ReceiptReviewKeys.submit))
          .onPressed,
      isNotNull,
    );

    await tester.enterText(find.byKey(ReceiptReviewKeys.amount), '1.2.3');
    await tester.pumpAndSettle();
    expect(
      tester
          .widget<FilledButton>(find.byKey(ReceiptReviewKeys.submit))
          .onPressed,
      isNull,
    );
    expect(find.byKey(ReceiptReviewKeys.amountHint), findsOneWidget);

    await tester.enterText(find.byKey(ReceiptReviewKeys.amount), '0');
    await tester.pumpAndSettle();
    expect(
      tester
          .widget<FilledButton>(find.byKey(ReceiptReviewKeys.submit))
          .onPressed,
      isNull,
    );

    await tester.enterText(find.byKey(ReceiptReviewKeys.amount), '42.50');
    await tester.pumpAndSettle();
    expect(
      tester
          .widget<FilledButton>(find.byKey(ReceiptReviewKeys.submit))
          .onPressed,
      isNotNull,
    );

    // Nothing was saved while the amount was unusable.
    expect(host.decisions, isEmpty);
  });

  testWidgets('the duplicate warning is off until the switch is flipped',
      (tester) async {
    final host = await _pumpSheet(
      tester,
      _args(duplicate: {
        'amount': 123.45,
        'entry_date': '2025-06-12',
        'notes': 'Bunnings',
      }),
    );

    expect(find.byKey(ReceiptReviewKeys.duplicate), findsOneWidget);
    expect(find.textContaining('save anyway?'), findsOneWidget);
    expect(
      tester
          .widget<Switch>(find.byKey(ReceiptReviewKeys.duplicateSwitch))
          .value,
      isFalse,
    );

    await _tapKey(tester, ReceiptReviewKeys.submit);
    expect(host.decisions.last.allowDuplicate, isFalse);

    await _tapKey(tester, ReceiptReviewKeys.duplicateSwitch);
    expect(
      tester
          .widget<Switch>(find.byKey(ReceiptReviewKeys.duplicateSwitch))
          .value,
      isTrue,
    );

    await _tapKey(tester, ReceiptReviewKeys.submit);
    expect(host.decisions.last.allowDuplicate, isTrue);
  });

  testWidgets('the photo badge reports the OCR confidence', (tester) async {
    await _pumpSheet(tester, _args(imageBytes: _pixel));
    expect(find.byKey(ReceiptReviewKeys.photo), findsOneWidget);
    expect(find.byKey(ReceiptReviewKeys.confidence), findsOneWidget);
    expect(find.textContaining('82% confidence'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

  testWidgets('shows the OCR text collapsed and the hints', (tester) async {
    await _pumpSheet(tester, _args());
    expect(find.text('Show the text we read'), findsOneWidget);
    expect(find.textContaining('Cents per kilometre'), findsOneWidget);
    expect(
      tester.widget<ExpansionTile>(find.byType(ExpansionTile)).initiallyExpanded,
      isFalse,
    );

    await tester.ensureVisible(find.text('Show the text we read'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Show the text we read'));
    await tester.pumpAndSettle();

    expect(find.byType(SelectableText), findsOneWidget);
    expect(find.textContaining('DRILL BIT SET 45.95'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

  testWidgets('warns when the printed GST is not 1/11th of the total',
      (tester) async {
    await _pumpSheet(tester, _args(printedGst: 8.00));
    expect(find.byKey(ReceiptReviewKeys.gstMismatch), findsOneWidget);
    expect(find.textContaining('The receipt prints'), findsOneWidget);
  });

  testWidgets('cancel returns null through showReceiptReview', (tester) async {
    await tester.binding.setSurfaceSize(const Size(393, 851));
    addTearDown(() => tester.binding.setSurfaceSize(null));

    late Future<ReceiptDecision?> result;
    await tester.pumpWidget(
      MaterialApp(
        theme: basTheme(Brightness.light),
        home: Scaffold(
          body: Builder(
            builder: (context) => Center(
              child: TextButton(
                onPressed: () => result = showReceiptReview(context, _args()),
                child: const Text('Open review'),
              ),
            ),
          ),
        ),
      ),
    );

    await tester.tap(find.text('Open review'));
    await tester.pumpAndSettle();
    expect(find.text('Check the receipt'), findsOneWidget);

    await tester.tap(find.byKey(ReceiptReviewKeys.cancel));
    await tester.pumpAndSettle();
    expect(find.text('Check the receipt'), findsNothing);

    expect(await result, isNull);
  });

  testWidgets('showReceiptReview returns the confirmed expense', (tester) async {
    await tester.binding.setSurfaceSize(const Size(393, 851));
    addTearDown(() => tester.binding.setSurfaceSize(null));

    late Future<ReceiptDecision?> result;
    await tester.pumpWidget(
      MaterialApp(
        theme: basTheme(Brightness.light),
        home: Scaffold(
          body: Builder(
            builder: (context) => Center(
              child: TextButton(
                onPressed: () => result = showReceiptReview(context, _args()),
                child: const Text('Open review'),
              ),
            ),
          ),
        ),
      ),
    );

    await tester.tap(find.text('Open review'));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(ReceiptReviewKeys.submit));
    await tester.pumpAndSettle();

    final decision = await result;
    expect(decision, isNotNull);
    expect(decision!.category, 'Tools & Consumables');
    expect(decision.expenseType, ExpenseTypes.nonCapital);
    expect(decision.amount, 123.45);
    expect(decision.date, DateTime(2025, 6, 12));
    expect(decision.businessUse, 100);
    expect(decision.gst, isNull);
    expect(decision.attachImage, isFalse);
    expect(decision.allowDuplicate, isFalse);
  });

  testWidgets('lays out at 320 dp with the keyboard open', (tester) async {
    await _pumpSheet(
      tester,
      _args(imageBytes: _pixel, duplicate: {'amount': 99.0}),
      size: const Size(320, 640),
      keyboard: 300,
    );

    expect(tester.takeException(), isNull);
    expect(find.byKey(ReceiptReviewKeys.amount), findsOneWidget);
    expect(find.byKey(ReceiptReviewKeys.submit), findsOneWidget);

    // Typing with the keyboard up still works and does not overflow.
    await tester.enterText(find.byKey(ReceiptReviewKeys.amount), '99.99');
    await tester.pumpAndSettle();
    expect(tester.takeException(), isNull);
    expect(_textOf(tester, ReceiptReviewKeys.gst), money(9.09));
  });

  testWidgets('the scan progress panel renders each stage', (tester) async {
    await tester.binding.setSurfaceSize(const Size(360, 640));
    addTearDown(() => tester.binding.setSurfaceSize(null));

    await tester.pumpWidget(
      MaterialApp(
        theme: basTheme(Brightness.light),
        home: const Scaffold(
          body: ScanProgressPanel(stage: ScanStage.findingNumbers),
        ),
      ),
    );
    // The spinner animates forever, so pump a frame instead of settling.
    await tester.pump();

    expect(find.text('Finding the numbers…'), findsOneWidget);
    expect(find.byType(LinearProgressIndicator), findsOneWidget);
    expect(find.byType(CircularProgressIndicator), findsOneWidget);
    expect(tester.takeException(), isNull);

    // The finished stage shows a tick instead of a spinner.
    await tester.pumpWidget(
      MaterialApp(
        theme: basTheme(Brightness.light),
        home: const Scaffold(
          body: ScanProgressPanel(stage: ScanStage.done),
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('Got the receipt'), findsOneWidget);
    expect(find.byType(CircularProgressIndicator), findsNothing);
    expect(tester.takeException(), isNull);
  });
}
