# AGENT E — Receipt review screen (Flutter UI)

Repo: `/home/gabe/Documents/GitHub/BAS Mate` (Flutter, Australian BAS/GST bookkeeping app called
BAS Mate). Other agents work in parallel. **Only create the files listed below.**

## Read first (in this order)

- `lib/receipts/decision.dart` — `ReceiptReviewArgs` (input) and `ReceiptDecision` (output).
- `lib/receipts/models.dart` — `ParsedReceipt`, `Classification`, `ExpenseTypes`, `ReceiptLine`.
- `lib/ui/theme/app_theme.dart` and `lib/ui/widgets/common.dart` — the app's look: `SectionCard`,
  `SectionHeading`, `SheetBody`, `SheetHeader`, `EmptyState`, `showConfirmDialog`, `context.text`,
  `context.scheme`, `context.tint`, `Money`/`formatMoney` in `lib/core/money.dart`.
- `lib/ui/records/transaction_editor.dart` — the existing manual editor; match its field style,
  date picker, category picker and business-use slider patterns.
- `lib/ui/records/records_screen.dart` — how sheets are shown from the Records tab.

Do not import `dart:io`. Do not touch existing files except adding the one export/barrel line if
the brief says so. No new packages.

## Files you own

```
lib/ui/receipts/receipt_review.dart     # the review screen + its widgets
lib/ui/receipts/scan_progress.dart      # small reusable "reading the receipt" panel
test/receipt_review_test.dart           # widget tests
```

## What to build

```dart
/// Shows the scan for confirmation. Returns null when the person cancels.
Future<ReceiptDecision?> showReceiptReview(
  BuildContext context,
  ReceiptReviewArgs args,
);

/// The same screen as a plain widget (used by the tests).
class ReceiptReviewSheet extends StatefulWidget { ... }
```

Show it with `showBasSheet`/`showModalBottomSheet` in the same style as the rest of the app (the
repo has helpers in `widgets/common.dart`; reuse them rather than inventing a new look). It must be
fully usable on a 360 dp wide phone with the bottom sheet at ~90% height, scrolling inside.

Layout, top to bottom:

1. **Header** — "Scan a receipt" / "Check the receipt", with a close button.
2. **Photo** — the captured image (if `imageBytes != null`) as a rounded thumbnail, ~120 dp tall,
   tappable to open full screen (`Dialog` with `InteractiveViewer`). A small badge shows the OCR
   confidence, e.g. "read with 82% confidence" or "low confidence — check the numbers".
3. **Money** — a big editable amount field pre-filled with the amount paid (GST inclusive) and,
   underneath, the GST component derived at `args.gstRate` with an "edit" affordance. Show a
   warning row when the printed GST disagrees with `total/11` (see `args.receipt.gst`).
4. **Merchant + date** — merchant text field (pre-filled, placeholder "Who did you buy from?"),
   date row opening `showDatePicker` (pre-filled from the receipt, defaulting to today).
5. **Category** — the suggestion as a prominent choice with its `reason` and confidence, e.g.
   "Bunnings → Tools & Consumables (known merchant)". Alternatives as tappable chips, then a
   "Something else" button opening a searchable list of `args.knownCategories` (use a simple
   `showSearch`/dialog with a `TextField` filter). Selecting a category also updates the GST
   treatment option.
6. **GST treatment** — a segmented choice of `Non-Capital`, `Capital`, `GST-free`, `Input-taxed`
   mapping to `ExpenseTypes`, pre-selected from the suggestion, with a one-line explanation of
   what each does to the BAS ("Claims a 1B credit", "Claims no GST credit", "Goes to G10", ...).
7. **Business use** — slider 0–100% defaulting to the suggestion's `businessUse`, plus the
   derived business amount in dollars.
8. **Warnings** — `args.receipt.warnings`, `args.ocr?.warnings`, duplicate warning
   (`args.duplicate` non-null → red/amber banner "Looks like you already recorded $X on DATE —
   save anyway?" with a switch), and `args.hints` as small info rows.
9. **OCR text** — collapsed "Show the text we read" `ExpansionTile` with the raw text in a
   monospace-ish small style.
10. **Actions** — sticky bottom bar: `Add expense` (primary, `ReceiptDecision` built from the
    fields) and `Cancel`. Also a small "Don't keep the photo" toggle (`attachImage`).

Behaviour details that matter:

- Amount must parse Australian input: `1,234.56`, `$1,234.56`, `1 234.56`, `1234,56` (comma
  decimal), and blank/invalid disables the primary button with an inline hint.
- Business use default comes from the selected category when a `PresetCategory` is known
  (`presetByName` in `lib/data/au_categories.dart`), otherwise `args.suggestion.businessUse`, else 100.
- Choosing a GST-free/input-taxed treatment must zero the displayed GST and say so.
- Notes field: pre-filled with the receipt's line items (`args.receipt.lines`) collapsed to one
  line each, capped at ~10 lines; empty when there are none.
- Everything must work with a keyboard open (use `SingleChildScrollView` +
  `MediaQuery.viewInsets` padding) and never overflow at 320 dp.
- Accessibility: `TextField` labels, minimum 44 dp tap targets, no colour-only signals.

## Tests — `test/receipt_review_test.dart`

Widget tests with `pumpWidget` around a `MaterialApp(theme: basTheme())` inside a `Scaffold`:

- Pre-filled total/merchant/date/category render from a `ParsedReceipt`.
- Changing the amount updates the derived GST using `args.gstRate`.
- Selecting the GST-free treatment zeroes GST and still returns `ExpenseTypes.gstFree`.
- Choosing an alternative chip returns that category in the decision.
- Invalid amount disables the primary action.
- Duplicate banner appears when `args.duplicate != null`, and `allowDuplicate` is false until the
  switch is flipped.
- Cancel returns null.
- Renders without overflow at 320 dp and with `MediaQuery.viewInsets` set to 300 (keyboard).

Run `flutter test test/receipt_review_test.dart` and `flutter analyze lib/ui/receipts` until
green. Keep `flutter test` (whole suite) green too — do not break existing tests.

When finished, commit your files and report: the public API, test results, any widget you reused in
a way the lead must know about, and anything you left for the lead to wire (e.g. the sheet opener
from the Records screen).
