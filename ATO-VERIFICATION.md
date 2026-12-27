# ATO rule verification

Checked against primary ATO sources (fetched 27 Dec 2026). This records what
was verified, what was corrected, and what is still out of scope. Not tax
advice — verify against the ATO/your accountant before lodging.

## Sources

| Source | Used for |
|---|---|
| ATO — How GST works (ato.gov.au/.../gst/how-gst-works) | GST rate is 10% |
| ATO — Super guarantee, Table 21 (ato.gov.au/tax-rates-and-codes/key-superannuation-rates-and-thresholds/super-guarantee) | Super guarantee % by financial year |
| ATO — Step 1: Sales (completing-your-bas-for-gst/.../step-1-sales) | G1 total sales, G2 export sales, G3 other GST-free sales |
| ATO — Step 3: Purchases (…/step-3-purchases) | G10 capital purchases, G11 non-capital purchases |
| ATO — Step 5: Summary (…/step-5-summary) | 1A GST on sales, 1B GST on purchases |
| ATO sample BAS form NAT 4189 (PDF, 09.2025) | W1–W5, label 4 = W5, 8A/8B/9, T7/T8/T9/T11 → 5A, G21/G23 → 1A |
| ATO — Fuel tax credit labels (…/fuel-tax-credits/how-to-complete-your-activity-statement-labels) | 7D = fuel tax credit, 7C = over-claim |

## Verified in code

- **GST 10%**; income with GST stores `gst = round(amount / 11, 2)` (GST-inclusive).
- **G1** = all sales (taxable incl. GST, GST-free, export); **G2** = export sales;
  **G3** = other GST-free sales; **1A** = GST on taxable sales.
- **G10** = capital purchases, **G11** = non-capital purchases (GST-inclusive),
  **1B** = GST credits, scaled by business-use %.
- **W1** = total salary/wages; **W2** = withheld from W1 (PAYG);
  **W3** = other amounts withheld; **W4** = withheld where no ABN quoted;
  **W5** = W2 + W4 + W3.
- **8A** = 1A + 4 (W5) + 5A + 7 (+ WET/LCT/FBT/fuel over-claim on form variants).
- **8B** = 1B + 5B (+ WET/LCT/FBT refundable + fuel tax credit).
- **9** = 8A − 8B; negative means refundable.
- **PAYG instalment**: 5A = direct 5A, else T9 (varied), T8/T7, T11, or T1 × T2/T3.
- **GST option 3** (instalment amount): 1A = G21, or G23 if varied; 1B left blank.
  Options 1 and 2 report normal 1A/1B (option 2 also needs an annual GST return,
  which is not generated).
- **Fuel tax credits**: 7D is the credit (ATO owes you / reduces payable),
  7C is an over-claim (you owe). *This was backwards in the first version and
  has been fixed.*
- **Super guarantee %** (Table 21), all years updated:
  2014-15→2018-19 9.5%, 2019-20 9.5%, 2020-21 **9.5%**,
  2021-22 10%, 2022-23 10.5%, 2023-24 11%, 2024-25 11.5%, 2025-26 12%, 2026-27 12%.
  *2020-21 was wrongly 10% in the first version and has been fixed.*

## Cross-check against the stored data

`tests/verify.py` checks every worksheet: GST equals `amount/11` for GST-inclusive
income, and `nett_gst + gst = amount`. All 13 years pass. Calculated BAS totals
for 2023-24 agree with the values stored in the data file.

## Deliberately out of scope / simplified

- **PAYG withholding tax tables** are not implemented — the amount withheld is
  entered per wage (as in the original data); the app does not calculate withholding.
- **Whole-dollar rounding** on the paper BAS is not applied; the app keeps cents
  (the data also keeps cents; the paper/online form asks for whole dollars).
- **Input-taxed sales (G4), GST-free purchases (G13), adjustments, margin
  scheme, property settlement** — not modelled beyond the four income types and
  three expense types. Not relevant to this dataset.
- **Option 2 annual GST return** is not generated; only quarterly 1A/1B.
- **WET / LCT / FBT / fuel tax credits** are manual extras (the app does not
  calculate them), matching the data model.
- **Monthly BAS** is not a separate mode; quarterly/yearly only (full monthly BAS is not supported).
- Rates in `rules.json` must be re-checked each July; the ATO has no stable
  machine-readable feed for this.
