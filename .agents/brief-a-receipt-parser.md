# AGENT A — Receipt text parser (pure Dart)

You are working in `/home/gabe/Documents/GitHub/BAS Mate`, a Flutter app ("BAS Mate") for
Australian BAS/GST bookkeeping. Another agent is adding a big category taxonomy, a third is
building the web/PWA shell, and the lead is refactoring storage. **You must not touch any file
outside your two files below.**

## Your files (create only these)

- `lib/receipts/receipt_parser.dart`
- `test/receipt_parser_test.dart`

## Read first

- `lib/receipts/models.dart` — the contract. `ParsedReceipt`, `ReceiptLine`, `ExpenseTypes`.
- `lib/core/abn.dart` (existing ABN helper — reuse if suitable, otherwise implement validation locally).
- `lib/core/bas.dart` — `parseLooseDate` exists; **do not import it** (keep your module
  dependency-free), but match its accepted formats.

## Public API (exact names)

```dart
/// Turn raw OCR text from an Australian receipt / tax invoice into fields.
ParsedReceipt parseReceipt(String rawText, {DateTime? now});

/// Validate the AU ABN checksum. Returns the digits, or null.
String? validateAbn(String? digits);

/// Date parser tuned for receipt formats. Null when unparseable.
DateTime? parseReceiptDate(String text);
```

`now` is used for two-digit years and for sanity-checking future dates; default `DateTime.now()`.

## Requirements

Pure Dart only: `dart:core`, `dart:math`. No Flutter, no `dart:io`, no new packages.
Must be `flutter analyze` clean (no warnings) and handle arbitrary/broken OCR output
without throwing.

Extraction rules (be thorough, this is the heart of the feature):

1. **Total** — find the amount paid, GST-inclusive. Priority order of anchor labels:
   `TOTAL AMOUNT DUE`, `AMOUNT DUE`, `TOTAL (INC GST)`, `TOTAL INCL GST`, `TOTAL`, `BALANCE DUE`,
   `BALANCE`, `GRAND TOTAL`, `AMOUNT PAID`, `SUBTOTAL/SUB TOTAL` (last resort).
   `TOTAL EX GST`, `SUBTOTAL`, `SUB TOTAL`, `TOTAL GST`, `GST`, `CHANGE`, `CASH`, `EFTPOS`,
   `ROUNDING`, `SAVINGS`, `YOU SAVED`, `DISCOUNT` lines must never be mistaken for the paid total.
   Prefer the number on the same line as the anchor, else the next 1–2 lines. Amounts may be
   `$1,234.56`, `1 234,56` (bad OCR), `1234.56`, `(12.34)` (negative), `-12.34`, `12.34-`, `12,34`.
   Ignore numbers that look like dates, times, ABNs (11 digits), phone numbers, card numbers.
2. **GST** — only when explicitly printed: `GST`, `GST 10%`, `TOTAL GST`, `GST INCLUDED`,
   `TAX INVOICE` blocks with `GST $x.xx`. Also recognise `GST FREE`, `NO GST`, `GST EXEMPT`,
   `GST EXEMPT SUPPLY`. If both a `TOTAL EX GST`/`SUBTOTAL` and `TOTAL` exist, derive GST from
   the difference when it is within 0.02 of `total/11`, and note the discrepancy otherwise.
3. **Date** — formats used in Australia: `12/07/2026`, `12/07/26`, `12-07-2026`, `2026-07-12`,
   `12 JUL 2026`, `12 JULY 26`, `12.07.26`, `20260712`, and receipts that print `TIME 14:32` on the
   same line. Strip times first. Two-digit years: `>=70` -> 1900s, else 2000s, and clamp anything
   later than `now + 1 day` (some receipts print the expiry date). Prefer the date nearest a word
   like `DATE`/`TIME`/a weekday name.
4. **Merchant** — the business that sold you the thing. Scan the first ~8 meaningful lines.
   Reject lines that are: the tax-invoice words (`TAX INVOICE`, `INVOICE`, `RECEIPT`, `ABN`,
   `GST`, `PHONE`, `PH`, `TEL`, `FAX`, `WWW`, `http`, `EMAIL`, `@`), contain an ABN, a phone number,
   a postcode, a street suffix (`ST`, `STREET`, `RD`, `ROAD`, `HWY`, `AVE`, `DR`, `LANE`, `PLACE`,
   `CTR`, `SHOP`, `LEVEL`, `UNIT`), a state code (`NSW VIC QLD WA SA TAS NT ACT`), a time, an amount,
   or are mostly punctuation/digits. Strip leading/trailing junk and `*`, `#`, `-`. Title-case only
   if the line is all-caps. Cap at 48 chars. Recognise common AU chains when mangled
   (e.g. `WOOLW0RTHS` -> `Woolworths`, `COLES`, `BUNNINGS`, `OFFICEWORKS`, `BP`, `AMPOL`,
   `CALTEX`, `JB HI-FI`, `BWS`, `DAN MURPHYS`, `CHEMIST WAREHOUSE`, `KMART`, `BIG W`, `ALDI`,
   `IGA`, `7-ELEVEN`, `UBER`, `MENULOG`, `DOORDASH`, `TELSTRA`, `OPTUS`, `XERO`, `MYOB`).
5. **ABN** — 11 digits, possibly labelled `ABN`, possibly spaced `12 345 678 901`.
   Validate with the standard weighted checksum (subtract 1 from the first digit, weights
   `[10,1,3,5,7,9,11,13,15,17,19]`, sum % 89 == 0). Only set `abn` when valid.
6. **paymentMethod** — `card` for VISA/MASTERCARD/AMEX/EFTPOS/DEBIT/CREDIT/CARD/CONTACTLESS/
   PAYPAL/AFTERPAY/ZIP/KLARNA; `cash` for CASH/CHANGE/PAID BY; else null.
7. **lines** — item lines: description text plus a trailing amount. Exclude total/GST/tender lines.
   Cap at 40 lines. Amount per line is best effort.
8. **warnings** — human sentences, e.g. `'No total found — check the photo'`,
   `'GST printed does not match total/11'`, `'Total looks unusual: $9,999.00'`,
   `'Receipt appears to be GST-free'`.
9. **confidence** — 0..1. Weights: merchant 0.30, date 0.30, total 0.40. Subtract 0.1 if any
   warning about missing/unusual totals. Round to 2dp.

Also handle multi-page / duplicate totals gracefully (a receipt where LAYBUY shows the same total
twice) and never return a total of `0.00`.

## Tests

Write `test/receipt_parser_test.dart` with `package:flutter_test` (or `package:test` if available —
flutter_test is already a dev dependency, use it). Cover at least 14 realistic receipts, including:

- Woolworths-style receipt with `GST INCLUDED`, per-rate GST lines (`GST 10.00% 2.31`)
- Coles with `TOTAL` then `EFTPOS` tendered amount larger than total
- Bunnings tax invoice with `TOTAL INCL GST`, ABN spaced in groups
- Bunnings with `TOTAL EX GST` + `GST 10%`
- a servo (Ampol) receipt with pump number and litres
- a cafe receipt with just a date, no ABN, all caps
- an Uber Eats screenshot (`Total`, `GST`, `$` with comma thousands)
- a GST-free receipt (fresh food market)
- a negative/refund receipt
- a photo OCR with garbage lines and `rn`/`O`/`l` substitutions
- dd/mm/yy date and month-name date variants
- a receipt with no total (confidence low, warning present)
- a receipt whose only amount is a card number fragment (must return null total)
- `validateAbn` unit tests: known-good (`51 824 753 556`) and several invalid.

Run `flutter test test/receipt_parser_test.dart` and `flutter analyze lib/receipts` until green.
Flutter is at `$HOME/.local/share/dev/flutter/bin` — add it to PATH.

When done, reply with: the API you shipped, the number of tests, and anything the lead must wire up.
