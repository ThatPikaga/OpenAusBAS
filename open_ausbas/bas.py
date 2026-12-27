"""BAS calculation, applying published ATO rules to transaction rows.

Label meanings (ATO standard BAS):
  G1  Total sales            G2  Export sales         G3  Other GST-free sales
  1A  GST on sales           1B  GST on purchases
  G10 Capital purchases      G11 Non-capital purchases
  W1  Total salary & wages   W2  Amounts withheld from W1
  W3  Other amounts withheld W4  Withheld, no ABN quoted
  W5  Total withheld (W2+W3+W4)
  5A  PAYG income tax instalment      5B  Credit from PAYG variation
  6A  FBT instalment                  6B  Credit from FBT variation
  7   Deferred company instalment
  1C  Wine equalisation tax           1D  WET refundable
  1E  Luxury car tax                  1F  LCT refundable
  7C  Fuel tax credit over-claim      7D  Fuel tax credit
  8A  Amounts you owe                 8B  Amounts the ATO owes
  9   Payment or refund (8A - 8B; negative = refund)
"""
from . import rules as rules_mod

QUARTERS = {1: "Q1 Jul-Sep", 2: "Q2 Oct-Dec", 3: "Q3 Jan-Mar", 4: "Q4 Apr-Jun"}

# extras labels that are amounts (as opposed to per-quarter options)
EXTRA_FIELDS = ["1C", "1D", "1E", "1F", "5A", "5B", "6A", "6B", "7", "7C", "7D",
                "G21", "G22", "G23", "G24", "T1", "T2", "T3", "T4", "T4a", "T7", "T8", "T9", "T11"]

# ATO sample BAS (NAT 4189): 8A = 1A + 4(W5) + 5A + 7, 8B = 1B + 5B.
# Form variants add WET/LCT/FBT/fuel-credit labels to the same summary.
# Fuel tax: 7D is the credit (ATO owes you), 7C is an over-claim (you owe).
PAYABLE = ["1A", "W5", "5A", "6A", "7", "1C", "1E", "7C"]
RECEIVABLE = ["1B", "5B", "6B", "1D", "1F", "7D"]

BAS_LABELS = {
    "G1": "Total sales (G1)", "G2": "Export sales (G2)", "G3": "Other GST-free sales (G3)",
    "G10": "Capital purchases (G10)", "G11": "Non-capital purchases (G11)",
    "1A": "GST on sales (1A)", "1B": "GST on purchases (1B)",
    "W1": "Total salary and wages (W1)", "W2": "Amounts withheld from W1 (W2)",
    "W3": "Other amounts withheld (W3)", "W4": "Withheld, no ABN quoted (W4)",
    "W5": "Total withheld (W5)",
    "5A": "PAYG income tax instalment (5A)", "5B": "Credit from PAYG variation (5B)",
    "6A": "FBT instalment (6A)", "6B": "Credit from FBT variation (6B)",
    "7": "Deferred company instalment (7)",
    "1C": "Wine equalisation tax (1C)", "1D": "WET refundable (1D)",
    "1E": "Luxury car tax (1E)", "1F": "LCT refundable (1F)",
    "7C": "Fuel tax credit over-claim (7C)", "7D": "Fuel tax credit (7D)",
    "8A": "Amounts you owe the ATO (8A)", "8B": "Amounts the ATO owes you (8B)",
    "9": "Payment or refund (9)",
}


def quarter_of(date_str, fy_end):
    """Quarter 1..4 of financial year ending fy_end, or None if outside it."""
    if not date_str:
        return None
    try:
        y, m = int(date_str[:4]), int(date_str[5:7])
    except (ValueError, TypeError):
        return None
    start_year = fy_end - 1
    if m >= 7:
        if y != start_year:
            return None
        return 1 if m <= 9 else 2
    if y != fy_end:
        return None
    return 3 if m <= 3 else 4


def _f(v, default=0.0):
    try:
        return float(v) if v is not None else default
    except (TypeError, ValueError):
        return default


def _in_quarter(row, quarter, fy_end):
    if quarter is None:
        return True
    return quarter_of(row.get("entry_date"), fy_end) == quarter


def compute(income, expenses, wages, extras, fy_end, quarter=None):
    """Compute BAS fields. quarter=None means the whole financial year."""
    out = {k: 0.0 for k in (
        ["G1", "G2", "G3", "G10", "G11", "1A", "1B", "W1", "W2", "W3", "W4", "W5"]
        + EXTRA_FIELDS + ["8A", "8B", "9"])}

    # --- income ---------------------------------------------------------
    for r in income:
        if not _in_quarter(r, quarter, fy_end):
            continue
        amt = _f(r.get("amount"))
        gst = _f(r.get("gst"))
        itype = (r.get("income_type") or "").lower()
        no_gst = ("gst-free" in itype) or ("gst free" in itype) or ("export" in itype)
        out["G1"] += amt
        if "export" in itype:
            out["G2"] += amt
        elif no_gst:
            out["G3"] += amt
        if not no_gst:
            out["1A"] += gst

    # --- expenses -------------------------------------------------------
    for r in expenses:
        if not _in_quarter(r, quarter, fy_end):
            continue
        share = _f(r.get("business_use"), 100.0) / 100.0
        amount = _f(r.get("amount"))
        bcost = _f(r.get("business_amount"), amount * share)
        gst = _f(r.get("gst")) * share
        etype = (r.get("expense_type") or "").lower()
        is_capital = ("capital" in etype) and ("non-capital" not in etype) and ("non capital" not in etype)
        is_gst_free = ("gst-free" in etype) or ("gst free" in etype)
        if is_capital:
            out["G10"] += bcost
        elif not is_gst_free:
            out["G11"] += bcost
        if not is_gst_free:
            out["1B"] += gst

    # --- wages ----------------------------------------------------------
    for r in wages:
        if not _in_quarter(r, quarter, fy_end):
            continue
        out["W1"] += _f(r.get("wage"))
        wh = _f(r.get("withheld"))
        wtype = (r.get("withheld_type") or "").lower()
        if "payg" in wtype:
            out["W2"] += wh
        else:
            out["W3"] += wh

    # --- extras (per quarter stored rows) --------------------------------
    for r in extras or []:
        label = r.get("label")
        q = int(r.get("quarter") or 0)
        if label not in EXTRA_FIELDS and label != "W4":
            continue
        if quarter is not None and q != quarter:
            continue
        if quarter is None and q not in (1, 2, 3, 4):
            continue
        out[label] += _f(r.get("amount"))

    out["W5"] = out["W2"] + out["W3"] + out["W4"]

    # --- ATO sample form (NAT 4189) option rules -------------------------
    exts = extras or []

    def opt(q, label):
        for r in exts:
            if r.get("label") == label and int(r.get("quarter") or 0) == q:
                return _f(r.get("amount"))
        return 0.0

    quarters = [quarter] if quarter is not None else [1, 2, 3, 4]

    # 5A PAYG income tax instalment: direct 5A, else T9 (varied), T7 (ATO amount),
    # T11 (T1 x T2/T3).  Option 1 uses T7/T8/T9, option 2 uses T1/T2/T3/T11.
    if out["5A"] == 0:
        total_5a = 0.0
        for q in quarters:
            v = opt(q, "5A")
            if not v:
                t9 = opt(q, "T9")
                t8 = opt(q, "T8")
                t7 = opt(q, "T7")
                t11 = opt(q, "T11")
                t1, t2, t3 = opt(q, "T1"), opt(q, "T2"), opt(q, "T3")
                if t9:
                    v = t9
                elif t8:
                    v = t8
                elif t7:
                    v = t7
                elif t11:
                    v = t11
                elif t1 and (t2 or t3):
                    v = t1 * ((t3 or t2) / 100.0)
            total_5a += v
        out["5A"] = total_5a

    # GST option 3 (pay instalment amount): report G21 (or G23 if varied) at 1A
    # and do NOT complete 1B. Options 1 and 2 report normal 1A/1B.
    if quarter is not None:
        if opt(quarter, "gst_option") == 3:
            g23, g21 = opt(quarter, "G23"), opt(quarter, "G21")
            out["1A"] = g23 if g23 else g21
            out["1B"] = 0.0
    else:
        if all(opt(q, "gst_option") == 3 for q in (1, 2, 3, 4)):
            total_1a = 0.0
            for q in (1, 2, 3, 4):
                g23, g21 = opt(q, "G23"), opt(q, "G21")
                total_1a += g23 if g23 else g21
            out["1A"] = total_1a
            out["1B"] = 0.0

    out["8A"] = sum(out[k] for k in PAYABLE)
    out["8B"] = sum(out[k] for k in RECEIVABLE)
    out["9"] = round(out["8A"] - out["8B"], 2)
    for k in list(out):
        if isinstance(out[k], float):
            out[k] = round(out[k], 2)
    return out


def options(extras, quarter=None):
    """Return gst_option and payg option for a quarter (or Q1 for annual)."""
    q = quarter if quarter is not None else 1
    opts = {}
    for r in extras or []:
        if int(r.get("quarter") or 0) == q and r.get("label") in ("gst_option", "PAYGtax_option"):
            opts[r["label"]] = _f(r["amount"])
    return opts


def super_estimate(wages, fy_end, rules=None):
    """Superannuation owed on this year's wages at the statutory rate."""
    rate = rules_mod.super_rate(fy_end, rules)
    if rate is None:
        return None
    total = sum(_f(r.get("wage")) for r in wages)
    if not wages or total == 0:
        return None
    return round(total * rate, 2), rate
