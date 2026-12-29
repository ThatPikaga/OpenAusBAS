"""Pure BAS arithmetic helper (no Qt). The desktop BAS tab uses bas.py instead;
this module is kept with its unit tests."""
from decimal import ROUND_HALF_UP, Decimal


def _r2(x):
    try:
        return float(Decimal(str(x)).quantize(Decimal("0.01"),
                                              rounding=ROUND_HALF_UP))
    except Exception:
        return 0.0


def _f(v):
    try:
        return float(v or 0)
    except (TypeError, ValueError):
        return 0.0


def calculate(g1=0, g2=0, g3=0, g10=0, g11=0,
              w1=0, w2=0, w3=0, w4=0, payg_5a=0,
              gst_option=1, g21=0, g23=0, gst_rate=0.10,
              g1_includes_gst=True, wet_1c=0, wet_refund_1d=0,
              luxury_1e=0, luxury_refund_1f=0, payg_credit_5b=0,
              fbt_6a=0, fbt_credit_6b=0, deferred_7=0,
              fuel_over_7c=0, fuel_credit_7d=0):
    """Calculate the BAS labels for a set of scratch figures.

    ``g1_includes_gst`` mirrors the "Does G1 include GST?" Yes/No switch.
    Purchase figures are always treated as GST-inclusive, matching the way
    OpenAusBAS stores expenses.
    """
    g1, g2, g3, g10, g11 = map(_f, (g1, g2, g3, g10, g11))
    w1, w2, w3, w4, payg_5a = map(_f, (w1, w2, w3, w4, payg_5a))
    g21, g23, rate = _f(g21), _f(g23), _f(gst_rate)
    wet_1c, wet_refund_1d = _f(wet_1c), _f(wet_refund_1d)
    luxury_1e, luxury_refund_1f = _f(luxury_1e), _f(luxury_refund_1f)
    payg_credit_5b = _f(payg_credit_5b)
    fbt_6a, fbt_credit_6b = _f(fbt_6a), _f(fbt_credit_6b)
    deferred_7 = _f(deferred_7)
    fuel_over_7c, fuel_credit_7d = _f(fuel_over_7c), _f(fuel_credit_7d)

    error = None
    if g1 < g2 + g3:
        error = "G1 must be at least G2 + G3"

    taxable_sales = max(0.0, g1 - g2 - g3)
    purchases = g10 + g11

    if int(gst_option) == 3:
        one_a = g23 if g23 else g21
        one_b = 0.0
    else:
        divisor = 1 + rate if g1_includes_gst else 1.0
        one_a = taxable_sales * rate / divisor
        one_b = purchases * rate / (1 + rate)

    w5 = w2 + w3 + w4
    eight_a = (one_a + w5 + payg_5a + wet_1c + luxury_1e + fbt_6a
               + deferred_7 + fuel_over_7c)
    eight_b = (one_b + wet_refund_1d + luxury_refund_1f + payg_credit_5b
               + fbt_credit_6b + fuel_credit_7d)
    nine = eight_a - eight_b
    if g1_includes_gst:
        one_a_expr = (f"({g1:,.2f} - {g2:,.2f} - {g3:,.2f}) "
                      f"x {rate:.0%} / (1 + {rate:.0%}) = {one_a:,.2f}")
    else:
        one_a_expr = (f"({g1:,.2f} - {g2:,.2f} - {g3:,.2f}) "
                      f"x {rate:.0%} = {one_a:,.2f}")

    return {
        "G1": _r2(g1), "G2": _r2(g2), "G3": _r2(g3),
        "G10": _r2(g10), "G11": _r2(g11),
        "G12": _r2(purchases),
        "W1": _r2(w1), "W2": _r2(w2), "W3": _r2(w3),
        "W4": _r2(w4), "W5": _r2(w5),
        "5A": _r2(payg_5a), "5B": _r2(payg_credit_5b),
        "1A": _r2(one_a), "1B": _r2(one_b),
        "1C": _r2(wet_1c), "1D": _r2(wet_refund_1d),
        "1E": _r2(luxury_1e), "1F": _r2(luxury_refund_1f),
        "6A": _r2(fbt_6a), "6B": _r2(fbt_credit_6b),
        "7": _r2(deferred_7),
        "7C": _r2(fuel_over_7c), "7D": _r2(fuel_credit_7d),
        "8A": _r2(eight_a), "8B": _r2(eight_b), "9": _r2(nine),
        "error": error,
        "workings": {
            "taxable_sales": _r2(taxable_sales),
            "gst_rate": rate,
            "g1_includes_gst": bool(g1_includes_gst),
            "one_a": one_a_expr,
            "one_b": (f"({g10:,.2f} + {g11:,.2f}) "
                      f"x {rate:.0%} / (1 + {rate:.0%}) = {one_b:,.2f}"),
            "w5": f"{w2:,.2f} + {w3:,.2f} + {w4:,.2f} = {w5:,.2f}",
        },
    }
