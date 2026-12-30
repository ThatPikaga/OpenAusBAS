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
import calendar
from datetime import date, datetime

from . import rules as rules_mod
from .util import round_money as _r2
from .util import to_float as _f

QUARTERS = {1: "Q1 Jul-Sep", 2: "Q2 Oct-Dec", 3: "Q3 Jan-Mar", 4: "Q4 Apr-Jun"}

# extras labels that are amounts (as opposed to per-quarter options)
EXTRA_FIELDS = ["1C", "1D", "1E", "1F", "5A", "5B", "6A", "6B", "7", "7C", "7D",
                "G21", "G22", "G23", "G24", "T1", "T2", "T3", "T4", "T4a", "T7", "T8", "T9", "T11"]

FIELD_KEYS = (
    ["G1", "G2", "G3", "G10", "G11", "1A", "1B",
     "W1", "W2", "W3", "W4", "W5"]
    + EXTRA_FIELDS
    + ["8A", "8B", "9"]
)

# Bas field order used by summaries, exports and the HTML/CLI reports.
BAS_ORDER = [
    "G1", "G2", "G3", "G10", "G11", "1A", "1B",
    "W1", "W2", "W3", "W4", "W5",
    "5A", "5B", "6A", "6B", "7", "1C", "1D", "1E", "1F", "7C", "7D",
    "8A", "8B", "9",
]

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


# ---- GST reporting options (labels as the ATO and QuickBAS show them) ------
GST_OPTION_LABELS = {
    1: "Option 1: Calculate GST and report quarterly",
    2: "Option 2: Calculate GST quarterly, report annually",
    3: "Option 3: Pay GST instalment amount quarterly",
}
GST_OPTION2_TITLE = "Calculate GST quarterly and report annually"
GST_OPTION2_NOTES = (
    "Make sure you tick Option 2 in the GST section of your BAS form.",
    "In addition to your BAS, you will also need to fill out an annual GST report. "
    "See the ATO website for further details about reporting for Option 2.",
)
OPTION3_HELP = (
    "The G23 value depends on the BAS quarter\n\n"
    "For Q1: G23 is 25% of estimated annual GST at G22\n"
    "For Q2: G23 is 50% of estimated annual GST at G22 less any instalment paid in Q1\n"
    "For Q3: G23 is 75% of estimated annual GST at G22 less any instalments paid in Q1 and Q2\n"
    "For Q4: G23 is 100% of estimated annual GST at G22 less any instalments paid in Q1 - Q3"
)
# G24: reason code for varying the GST instalment (0 means none).
REASON_CODES = [
    (22, "22 - Current business structure not continuing"),
    (23, "23 - Significant changes in trading conditions"),
    (24, "24 - Internal business restructure"),
    (25, "25 - Change in legislation or product mix"),
    (26, "26 - Financial market change"),
]
# Share of the estimated annual GST (G22) due by the end of each quarter.
GST_PCT = {1: 0.25, 2: 0.5, 3: 0.75, 4: 1.0}

MONTH_FULL = ["July", "August", "September", "October", "November", "December",
              "January", "February", "March", "April", "May", "June"]

# ---- BAS forms: which optional fields each form shows ----------------------
# Field tokens are the codes printed on the form. "5A" here is the PAYG
# instalment in the amounts-you-owe card; the annual PAYG line is always shown.
FORM_CHOICES = [
    ("all", "Show All Options"),
    ("simpler", "Simpler BAS"),
    ("A", "Form A"),
    ("C", "Form C"),
    ("D", "Form D"),
    ("F", "Form F"),
    ("U", "Form U"),
    ("V", "Form V"),
    ("W", "Form W"),
    ("X", "Form X"),
]
FORM_CODES = [code for code, _name in FORM_CHOICES]
FORM_NAMES = dict(FORM_CHOICES)
DEFAULT_FORM = "all"
# Where the chosen form is stored: an extras row with quarter 0 (never summed).
FORM_LABEL = "BAS_FORM"

WAGE_TOKENS = ("W1", "W2", "W4", "W3", "W5")
OWE_TOKENS = ("1C", "1E", "4", "5A", "6A", "7", "7C")
OWED_TOKENS = ("1D", "1F", "5B", "6B", "7D")
_ALL_TOKENS = frozenset(WAGE_TOKENS + OWE_TOKENS + OWED_TOKENS)
FORM_FIELDS = {
    "all": _ALL_TOKENS,
    "simpler": frozenset(),
    "A": frozenset(WAGE_TOKENS + ("4", "5A", "5B", "7")),
    "C": _ALL_TOKENS - {"7C", "7D"},
    "D": frozenset(),
    "F": frozenset(WAGE_TOKENS + ("4",)),
    "U": frozenset(WAGE_TOKENS + ("4", "5A", "5B", "7C", "7D")),
    "V": _ALL_TOKENS - {"7"},
    "W": frozenset(("7C", "7D")),
    "X": frozenset(WAGE_TOKENS + ("4", "7C", "7D")),
}
# Token -> the value it displays (token 4 is PAYG tax withheld, i.e. W5).
TOKEN_VALUE = {"4": "W5"}


# GST on sales and purchases are on every form.
ALWAYS_TOKENS = frozenset(("1A", "1B"))


def form_shows(form, token):
    """True when ``form`` displays the field ``token``."""
    if token in ALWAYS_TOKENS:
        return True
    return token in FORM_FIELDS.get(form, _ALL_TOKENS)


def form_has_wages(form):
    return any(form_shows(form, t) for t in WAGE_TOKENS)


def hidden_values(form, values):
    """Non-zero optional amounts that ``form`` hides (still counted in totals)."""
    out = []
    for token in WAGE_TOKENS + OWE_TOKENS + OWED_TOKENS:
        # 5A is always shown; token 4 repeats W5, which is listed when hidden.
        if token in ("5A", "4") or form_shows(form, token):
            continue
        key = TOKEN_VALUE.get(token, token)
        amount = float((values or {}).get(key, 0.0) or 0.0)
        if abs(amount) >= 0.005:
            out.append((token, amount))
    return out


def parse_date(value):
    """Parse ISO or common Australian date formats. Returns date or None."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    s = str(value).strip()
    if not s:
        return None
    for candidate in (s, s[:10]):
        try:
            return date.fromisoformat(candidate)
        except ValueError:
            pass
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y",
                "%Y/%m/%d", "%d %b %Y", "%d %B %Y", "%Y%m%d"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


def format_date(value, padded_day=False):
    """Format a stored date, e.g. 2024-08-05 -> 5 Aug 2024 (or 05 with padding)."""
    d = parse_date(value)
    if d is None:
        return "" if value is None else str(value)
    if padded_day:
        return f"{d.day:02d} {d.strftime('%b')} {d.year}"
    return f"{d.day} {calendar.month_abbr[d.month]} {d.year}"


def quarter_of(date_str, fy_end):
    """Quarter 1..4 of the financial year ending `fy_end`, or None if out of range."""
    d = parse_date(date_str)
    if d is None:
        return None
    y, m = d.year, d.month
    start_year = fy_end - 1
    if m >= 7:
        if y != start_year:
            return None
        return 1 if m <= 9 else 2
    if y != fy_end:
        return None
    return 3 if m <= 3 else 4


def _opt(extras, q, label):
    for r in extras or []:
        if r.get("label") == label and int(r.get("quarter") or 0) == q:
            return _f(r.get("amount"))
    return 0.0


def withheld_bucket(withheld_type):
    """BAS withholding bucket for a wage type: W2, W4 or W3.

    Legacy ``Other Amounts Withheld`` rows fall through to W3 so older files
    keep giving the same BAS figures.
    """
    t = (withheld_type or "").strip().lower()
    if "payg" in t:
        return "W2"
    if "no abn" in t or "no-abn" in t or "noabn" in t:
        return "W4"
    return "W3"


def auto_g23(extras, q):
    """Varied GST instalment for quarter q worked out from G22 (estimated annual GST).

    The instalments paid in earlier quarters are taken off the share due by the
    end of quarter q (25/50/75/100% for Q1-Q4). Never negative.
    """
    paid = sum(gst_instalment(extras, p) for p in range(1, q)
               if _opt(extras, p, "gst_option") == 3)
    return max(0.0, _r2(GST_PCT[q] * _opt(extras, q, "G22") - paid))


def gst_instalment(extras, q):
    """Option 3 instalment for quarter q: explicit G23, else auto from G22, else G21."""
    g23 = _opt(extras, q, "G23")
    if g23:
        return _r2(g23)
    if _opt(extras, q, "G22"):
        return auto_g23(extras, q)
    return _r2(_opt(extras, q, "G21"))


def form_for(extras):
    """The BAS form chosen for this worksheet (FORM_CODES), default Show All."""
    for r in extras or []:
        if r.get("label") == FORM_LABEL and int(r.get("quarter") or 0) == 0:
            idx = int(_f(r.get("amount")))
            if 0 <= idx < len(FORM_CODES):
                return FORM_CODES[idx]
    return DEFAULT_FORM


def gst_option_for(extras, quarter):
    """GST option (1, 2 or 3) stored for a quarter. Unset means Option 1."""
    opt = int(_opt(extras, quarter, "gst_option") or 1)
    return opt if opt in (1, 2, 3) else 1


def gst_options_used(extras, quarter=None):
    """Sorted GST options in use: one for a quarter, the set of four for the year."""
    if quarter is not None:
        return [gst_option_for(extras, quarter)]
    return sorted({gst_option_for(extras, q) for q in (1, 2, 3, 4)})


def payg_option_set(extras, quarter):
    """True when a PAYG tax instalment option (5A or T-values) is set for a quarter."""
    return any(_opt(extras, quarter, label)
               for label in ("5A", "T1", "T7", "T8", "T9", "T11"))


def export_settings(extras, quarter=None):
    """What a BAS export needs: form, GST option(s) and whether PAYG is set."""
    return {
        "form": form_for(extras),
        "gst_options": gst_options_used(extras, quarter),
        "payg_set": True if quarter is None else payg_option_set(extras, quarter),
    }


def _compute_quarter(income, expenses, wages, extras, fy_end, q):
    out = {k: 0.0 for k in FIELD_KEYS}

    # ---- income -------
    for r in income:
        if quarter_of(r.get("entry_date"), fy_end) != q:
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

    # ---- expenses -----
    for r in expenses:
        if quarter_of(r.get("entry_date"), fy_end) != q:
            continue
        share = _f(r.get("business_use"), 100.0) / 100.0
        amount = _f(r.get("amount"))
        bcost = _f(r.get("business_amount"), amount * share)
        gst = _f(r.get("gst")) * share
        etype = (r.get("expense_type") or "").lower()
        is_capital = (("capital" in etype)
                      and ("non-capital" not in etype)
                      and ("non capital" not in etype))
        is_gst_free = ("gst-free" in etype) or ("gst free" in etype)
        if is_capital:
            out["G10"] += bcost
        elif not is_gst_free:
            out["G11"] += bcost
        if not is_gst_free:
            out["1B"] += gst

    # ---- wages --------
    for r in wages:
        if quarter_of(r.get("entry_date"), fy_end) != q:
            continue
        out["W1"] += _f(r.get("wage"))
        wh = _f(r.get("withheld"))
        out[withheld_bucket(r.get("withheld_type"))] += wh

    # ---- extras for this quarter -----
    for r in extras or []:
        if int(r.get("quarter") or 0) != q:
            continue
        label = r.get("label")
        if label in EXTRA_FIELDS or label == "W4":
            out[label] += _f(r.get("amount"))

    out["W5"] = out["W2"] + out["W3"] + out["W4"]

    # ---- 5A PAYG instalment: direct, else T9/T8/T7/T11/T1 x T2 or T3 -----
    if out["5A"] == 0:
        v = _opt(extras, q, "5A")
        if not v:
            t9 = _opt(extras, q, "T9")
            t8 = _opt(extras, q, "T8")
            t7 = _opt(extras, q, "T7")
            t11 = _opt(extras, q, "T11")
            t1, t2, t3 = (_opt(extras, q, "T1"),
                          _opt(extras, q, "T2"),
                          _opt(extras, q, "T3"))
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
        out["5A"] = v

    # ---- GST option 3: instalment at 1A and leave 1B blank -----
    # G23 (varied) if entered, else worked out from G22, else G21. G23 shows the
    # figure actually used, so an auto-calculated varied amount is visible too.
    if _opt(extras, q, "gst_option") == 3:
        out["1A"] = gst_instalment(extras, q)
        out["1B"] = 0.0
        if not _opt(extras, q, "G23") and _opt(extras, q, "G22"):
            out["G23"] = auto_g23(extras, q)

    out["8A"] = sum(out[k] for k in PAYABLE)
    out["8B"] = sum(out[k] for k in RECEIVABLE)
    out["9"] = out["8A"] - out["8B"]
    return out


def compute(income, expenses, wages, extras, fy_end, quarter=None):
    """Compute BAS fields. quarter=None means the whole financial year."""
    if quarter is not None:
        out = _compute_quarter(income, expenses, wages, extras, fy_end, quarter)
        for k in FIELD_KEYS:
            out[k] = _r2(out[k])
    else:
        # The annual view is deliberately the sum of the four shown quarter
        # values, not a separate unrounded calculation, so it always reconciles.
        parts = [compute(income, expenses, wages, extras, fy_end, q)
                 for q in (1, 2, 3, 4)]
        out = {k: _r2(sum(p[k] for p in parts)) for k in FIELD_KEYS}
    return out


def annual_check(income, expenses, wages, extras, fy_end):
    """Return {'ok', 'annual', 'sum_of_quarters', 'differences'} for the annual view."""
    annual = compute(income, expenses, wages, extras, fy_end, None)
    parts = [compute(income, expenses, wages, extras, fy_end, q)
             for q in (1, 2, 3, 4)]
    sums = {k: _r2(sum(p[k] for p in parts)) for k in annual}
    diffs = {k: _r2(annual[k] - sums[k])
             for k in annual if abs(annual[k] - sums[k]) > 0.005}
    return {"ok": not diffs, "annual": annual,
            "sum_of_quarters": sums, "differences": diffs}


MONTH_NAMES = ["Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
               "Jan", "Feb", "Mar", "Apr", "May", "Jun"]


def monthly(income, expenses, wages, fy_end):
    """GST and PAYG values for each month of the financial year, Jul first.

    Returns 12 (month_name, values) tuples. Each month uses the same rules as
    a quarter, but only rows dated in that calendar month are counted. Extras
    are quarterly, so they are left out here.
    """
    out = []
    for i, name in enumerate(MONTH_NAMES):
        cal_month = (7 + i - 1) % 12 + 1
        year = fy_end - 1 if cal_month >= 7 else fy_end

        def in_month(r, key="entry_date", _y=year, _m=cal_month):
            d = parse_date(r.get(key))
            return d is not None and d.year == _y and d.month == _m

        q = quarter_of(f"{year:04d}-{cal_month:02d}-01", fy_end)
        vals = _compute_quarter(
            [r for r in income if in_month(r)],
            [r for r in expenses if in_month(r)],
            [r for r in wages if in_month(r)],
            [], fy_end, q)
        out.append((name, {k: _r2(vals[k]) for k in FIELD_KEYS}))
    return out


def data_warnings(income, expenses, wages, fy_end):
    """Rows that need attention, with a visible reason."""
    out = []
    for kind, rows in (("income", income), ("expenses", expenses), ("wages", wages)):
        for r in rows:
            rid = r.get("id")
            raw = r.get("entry_date")
            if not raw:
                out.append(f"{kind} row {rid}: missing date")
            elif parse_date(raw) is None:
                out.append(f"{kind} row {rid}: cannot parse date {raw!r}")
            elif quarter_of(raw, fy_end) is None:
                out.append(f"{kind} row {rid}: {raw} is outside "
                           f"FY {fy_end - 1}-{str(fy_end)[2:]}")

            amount = _f(r.get("wage") if kind == "wages" else r.get("amount"))
            if amount < 0:
                out.append(f"{kind} row {rid}: negative amount {amount:,.2f}")
            if kind == "expenses" and _f(r.get("business_use"), 100.0) == 0:
                out.append(f"expenses row {rid}: 0% business use")
            if kind == "income" and not (r.get("income_category") or "").strip():
                out.append(f"income row {rid}: missing category")
            if kind == "expenses" and not (r.get("expense_category") or "").strip():
                out.append(f"expenses row {rid}: missing category")
            if kind == "wages" and not (r.get("employee") or "").strip():
                out.append(f"wages row {rid}: missing employee")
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
