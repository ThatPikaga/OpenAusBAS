# AGENT B — Australian chart of accounts + receipt classifier

You are working in `/home/gabe/Documents/GitHub/BAS Mate`, a Flutter app ("BAS Mate") for
Australian BAS/GST bookkeeping. Another agent writes the OCR/receipt text parser, a third builds
the web shell, and the lead is wiring everything into the app. **You must not touch any file
outside your three files below.**

## Your files (create only these)

- `lib/data/au_categories.dart`
- `lib/receipts/categoriser.dart`
- `test/categoriser_test.dart`

## Read first

- `lib/receipts/models.dart` — the contract. `PresetCategory`, `Classification`,
  `CategoryTypes`, `ExpenseTypes`, `IncomeTypes`. Use these constants exactly.
- `lib/core/bas.dart` — how `expense_type` / `income_type` strings influence BAS labels.
- `lib/data/demo_data.dart` — existing category naming style (Title Case, no codes).

Pure Dart only (`dart:core`, `dart:math`, `dart:collection`). No Flutter, no `dart:io`, no new
packages. `flutter analyze lib/data lib/receipts` must be clean. Flutter lives at
`$HOME/.local/share/dev/flutter/bin`.

## Part 1 — `lib/data/au_categories.dart`

A comprehensive Australian small-business chart of accounts, as `const` data.

```dart
const List<PresetCategory> auPresetCategories;   // all presets, income first then expenses
List<PresetCategory> presetsFor(String type);    // filter by CategoryTypes
PresetCategory? presetByName(String name);       // case-insensitive
const Map<String, String> auMerchantCategories;  // UPPERCASE keyword -> preset category name
const Map<String, String> auCategoryKeywords;    // UPPERCASE keyword -> preset category name
const List<String> auDefaultEmployeeNames;       // leave empty or a couple of examples
```

Aim for **~28 income** and **~110 expense** categories. Expenses should be grouped logically and
each carries: `expenseType` (`Non-Capital Expense`, `Capital Expense`, `GST-Free Expense`,
`Input-Taxed Expense`), `includesGst`, `capital`, `cogs`, `businessUse`, and a short `note`
(one line, Australian + ATO flavoured, e.g. `'Input-taxed: no GST credit'`).

Cover at least these expense areas (AU-specific, with correct GST treatment):

- Cost of goods: stock & materials, packaging, freight-in (COGS flag where it belongs)
- Motor vehicle: fuel, servicing & repairs, tyres, registration & CTP (**GST-free**),
  insurance, tolls & parking, lease, finance, logbook/mileage notes, `<20` cents/km method
- Travel: domestic flights, accommodation, meals while travelling, taxi/Uber, train/bus,
  international travel, visas
- Home office: electricity, gas, internet, phone/mobile, rent (home office), rateable portion
- Occupancy: commercial rent, strata/body corporate, council rates (**GST-free**), water
  (**GST-free**), commercial insurance, land tax (**GST-free**), cleaning, security, repairs,
  electricity, gas, waste
- Office: stationery, office supplies, printing, postage, courier, computer equipment (capital
  with a note about the $1,000 / instant asset write-off thresholds), software subscriptions,
  IT support, hardware repairs, data & hosting, domain names
- Marketing: advertising, social media ads, graphic design, website, marketing events/sponsorship,
  signage, promotional items
- Professional: accounting/BAS agent fees, bookkeeping, legal, consulting, business coaching
- Financial: bank fees & merchant fees (**input-taxed, no GST credit**), interest, loan fees,
  PayPal/Stripe fees (**input-taxed**), FX fees, credit card annual fees (**input-taxed**),
  bad debts
- People: wages & salaries (no GST), superannuation (no GST), contractor/subcontractor fees,
  PAYG/withholding, workers comp, training, recruitment, uniforms, staff amenities, gifts/entertainment
- Assets: computer hardware, office furniture, plant & equipment, vehicle purchases (capital,
  GST notes re luxury car limit), improvements, software capitalised, depreciation, second-hand assets
- Other: donations (GST-free deduction), memberships & subscriptions (associations),
  licences & permits, government fees, fines (non-deductible note), insurance (business),
  research & development, tax agent fees, ATO interest, GST adjustments, samples, freight-out,
  foreign exchange gains, e-commerce fees, packaging consumables, waste/recycling,
  tools & consumables, safety equipment, PPE, protective clothing, laundry, union fees,
  self-education, conferences, books & technical literature, photography, vehicle lease
  novated, equipment hire, storage, factory/workshop costs, utilities for commercial premises,
  bank guarantee fees, professional indemnity insurance

Income categories: sales with GST (retail sales, wholesale sales, online sales, cafe/bar sales,
service income, consulting income, labour income, commissions, rent received with GST),
GST-free income (fresh food, exports (separate type), donations, bank interest (**input-taxed**,
note), insurance payouts, NDIS?), export income, other (grants, government subsidies,
asset sale, forex gains, interest income (**input-taxed**)).

For income categories set `incomeType` to `Income with GST`, `GST-Free Income` or `Export Income`
and `includesGst` accordingly.

`auMerchantCategories` — an Australian merchant knowledge base, **at least 220 entries**, keys are
UPPERCASE substrings that appear in the receipt merchant/text, values are exact preset names.
Include, at minimum:

Woolworths, Coles, IGA, Aldi, Foodland, Costco, Metcash, Bunnings, Mitre 10, Officeworks,
Staples, JB Hi-Fi, Harvey Norman, The Good Guys, Apple, Microsoft, Amazon AU, eBay, Kmart,
Target, Big W, Myer, David Jones, Spotlight, Supercheap Auto, Repco, Autobarn, Beaurepaires,
Kmart Tyre, Bob Jane, Tyrepower, Ampol, Caltex, BP, Shell, United Petroleum, 7-Eleven,
EG Fuel, Metro Fuel, Telstra, Optus, Vodafone, TPG, Aussie Broadband, iiNet, Belong, Xero, MYOB,
QuickBooks, Reckon, Dropbox, Google, Adobe, Canva, Microsoft 365, Slack, Zoom, Atlassian,
Shopify, Stripe, Square, PayPal, Tyro, Afterpay, Zip, Sendle, Australia Post, StarTrack,
TNT, DHL, FedEx, Uber, Uber Eats, DiDi, Ola, Menulog, DoorDash, Deliveroo, Airtasker, Airbnb,
Qantas, Virgin Australia, Jetstar, Rex, Webjet, Flight Centre, Hertz, Avis, Budget, Europcar,
Chemist Warehouse, Priceline, Amcal, Terry White, Specsavers, Bupa, Medibank, HCF, NIB,
AusPost, NAB, Commonwealth Bank, ANZ, Westpac, St George, Bankwest, Bendigo, ING, Macquarie,
Suncorp, ATO, Service NSW, VCAT, Worksafe, ASIC, Fair Work, Seek, Indeed, LinkedIn, Indeed,
Snap Print, Kwik Kopy, Office National, Winc, COS, Complete Office Supplies, Office Choice,
Vistaprint, Instant Colour Press, Signwave, Kwik Kopy, Bakers Delight, Bakers Maison,
Bidfood, PFD Food Services, Campbells, Country Grocers, Chefs Warehouse, Fisho, Harris Farm,
Guzman y Gomez, Grill'd, Nando's, Domino's, Pizza Hut, KFC, McDonald's, Hungry Jack's,
Red Rooster, Subway, Starbucks, Gloria Jean's, Zarraffa's, Zarrafa's, Boost Juice,
Chemist, Bunnings Trade, Reece, Tradelink, Plumbers Supplies, Actrol, Middy's, CNW,
Blackwoods, Motion Australia, Bearing Wholesalers, Total Tools, Sydney Tools, Hare & Forbes,
Aussie Disposals, Anaconda, BCF, Macpac, Kathmandu, Bunnings Warehouse, IKEA, Fantastic
Furniture, Temple & Webster, Office Furniture, Ergonomics, SafetyQuip, RSEA, Rydges,
Accor, Quest, Mantra, Meriton, Oaks, Travelodge, Ibis, Novotel, Crown, qantas, Velocity.

(Consolidate duplicates; names must match a preset name exactly.)

`auCategoryKeywords` — at least 260 generic UPPERCASE keyword -> preset name entries for *text*
in a receipt, e.g. `FUEL` -> Fuel, `DIESEL` -> Fuel, `UNLEADED` -> Fuel, `PETROL`, `REGISTRATION`,
`CTP`, `TOLL`, `PARKING`, `HOTEL`, `MOTEL`, `FLIGHT`, `AIRFARE`, `ACCOMMODATION`, `STATIONERY`,
`PAPER`, `TONER`, `INK`, `PRINTER`, `LAPTOP`, `MONITOR`, `MOBILE`, `PHONE`, `INTERNET`,
`BROADBAND`, `ELECTRICITY`, `WATER`, `RATES`, `RENT`, `INSURANCE`, `SUBSCRIPTION`, `HOSTING`,
`DOMAIN`, `ADVERTISING`, `FACEBOOK ADS`, `GOOGLE ADS`, `PRINTING`, `SIGNAGE`, `POSTAGE`,
`COURIER`, `FREIGHT`, `ACCOUNTING`, `BOOKKEEPING`, `LEGAL`, `CONSULTING`, `BANK FEE`,
`MERCHANT FEE`, `INTEREST`, `SUPER`, `WAGES`, `SALARY`, `SUB CONTRACTOR`, `TRAINING`,
`CONFERENCE`, `UNIFORM`, `PPE`, `SAFETY`, `TOOLS`, `CLEANING`, `WASTE`, `RECYCLING`,
`COFFEE` -> (careful: could be entertainment vs stock — default to Staff amenities/Meals),
`FOOD`, `GROCERIES`, `MEALS`, `ENTERTAINMENT`, `DONATION`, `MEMBERSHIP`, `LICENCE`, `PERMIT`,
`FINE`, `PENALTY`, `EQUIPMENT`, `MACHINERY`, `FURNITURE`, `SIGN`, `CAMERA`, `SOFTWARE`,
`LICENSE`, `APPS`, `HARDWARE`, `REPAIRS`, `MAINTENANCE`, `GAS`, `ELECTRICIAN`, `PLUMBER`,
`SECURITY`, `STRATA`, `STORAGE`, `HIRE`, `LEASE`, `FINANCE`, `LOAN`, `FX`, `FOREX`,
`SUPERANNUATION`, `WORKERS COMP`, `RECRUITMENT`, `STAFF`, `GIFT`, `CHRISTMAS`, `CLIENT`,
`VISA`, `PASSPORT`, `TRAVEL`, `TAXI`, `UBER`, `PARKING`, `METER`.

## Part 2 — `lib/receipts/categoriser.dart`

```dart
/// Suggest a category for a purchase.
Classification classifyExpense({
  String? merchant,
  String? abn,
  String text = '',
  double? amount,
  List<String> knownCategories = const [],   // categories already in the open worksheet
  List<Classification> history = const [],   // previous user choices, most recent first
});

/// Suggest a category for money coming in.
Classification classifyIncome({
  String? merchant,
  String text = '',
  double? amount,
  List<String> knownCategories = const [],
});
```

Scoring, in descending priority:

1. **History** — if a previous classification has the same merchant (case-insensitive), reuse it
   with confidence `min(0.98, 0.80 + 0.03 * count)`; reason `'You filed ${merchant} here before'`.
2. **Exact merchant KB** — longest matching `auMerchantCategories` key inside the normalised
   merchant, confidence `0.90 - 0.05 * (longestMatchRank)`. Reason `'Known merchant: Woolworths'`.
3. **Keyword KB** on `merchant + text`, weighted by keyword length and count, confidence capped
   at `0.85`. Reason `'Receipt mentions "${kw}"'`.
4. **ABN** — a handful of well-known ABNs to hard-code if you are confident (otherwise ignore).
5. **Amount heuristics** — e.g. amount >= 1000 with equipment keywords nudges `Capital Expense`
   categories; amount < 20 with food keywords nudges staff amenities/meals.
6. **Fallback** — `Classification.unknown` with alternatives from the top-3 keyword hits.

If `knownCategories` contains the suggested name (case-insensitive), return that **exact** casing
(the worksheet is the source of truth). If the suggestion is not in `knownCategories` but an
alternative is, prefer the alternative. Normalise text: uppercase, collapse whitespace, strip
punctuation except `-` and `&`.

`alternatives` should hold up to 3 other candidate category names, best first, never including the
chosen one.

## Tests — `test/categoriser_test.dart`

`package:flutter_test`. At minimum:

- Woolworths -> a groceries/COGS-ish category at >= 0.8
- Bunnings -> tools/hardware category
- Ampol + "UNLEADED" -> fuel
- "NAB BANK FEE" -> bank fees, `includesGst == false`, `expenseType == Input-Taxed Expense`
- "COUNCIL RATES" -> rates, `includesGst == false`, GST-free
- "SUPERANNUATION" -> wages/super, no GST
- Officeworks + "PRINTER" -> office/computer category
- Uber trip -> travel/taxi
- history wins over merchant KB
- `knownCategories` casing is returned exactly
- unknown merchant falls back to `Uncategorised` with alternatives
- every preset: `includesGst == false` implies `expenseType` is GST-free or input-taxed
  (consistency test over the whole taxonomy)
- every value in `auMerchantCategories` and `auCategoryKeywords` is a real preset name
  (typo guard — important, please include this)
- no duplicate preset names (case-insensitive)
- counts: at least 28 income and 110 expense presets, 220 merchant keys, 260 keyword keys

Run `flutter test test/categoriser_test.dart` and `flutter analyze lib/data lib/receipts` until
green. If the taxonomy is short of the counts, extend it — do not lower the assertions.

When done, reply with: preset/merchant/keyword counts, the classifier API, and any category names
the lead should seed into existing worksheets.
