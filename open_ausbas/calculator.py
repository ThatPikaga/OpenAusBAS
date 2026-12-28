"""Pure BAS calculator for the Calculator tab. No Qt imports."""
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
              gst_option=1, g21=0, g23=0, gst_rate=0.10):
    g1, g2, g3, g10, g11 = map(_f, (g1, g2, g3, g10, g11))
    w1, w2, w3, w4, payg_5a = map(_f, (w1, w2, w3, w4, payg_5a))
    g21, g23, rate = _f(g21), _f(g23), _f(gst_rate)

    error = None
    if g1 < g2 + g3:
        error = "G1 must be at least G2 + G3"

    taxable_sales = max(0.0, g1 - g2 - g3)
    purchases = g10 + g11

    if int(gst_option) == 3:
        one_a = g23 if g23 else g21
        one_b = 0.0
    else:
        one_a = taxable_sales * rate / (1 + rate)
        one_b = purchases * rate / (1 + rate)

    w5 = w2 + w3 + w4
    eight_a = one_a + w5 + payg_5a
    eight_b = one_b
    nine = eight_a - eight_b

    return {
        "G1": _r2(g1), "G2": _r2(g2), "G3": _r2(g3),
        "G10": _r2(g10), "G11": _r2(g11),
        "G12": _r2(purchases),
        "W1": _r2(w1), "W2": _r2(w2), "W3": _r2(w3),
        "W4": _r2(w4), "W5": _r2(w5),
        "5A": _r2(payg_5a),
        "1A": _r2(one_a), "1B": _r2(one_b),
        "8A": _r2(eight_a), "8B": _r2(eight_b), "9": _r2(nine),
        "error": error,
        "workings": {
            "taxable_sales": _r2(taxable_sales),
            "gst_rate": rate,
            "one_a": (f"({g1:,.2f} - {g2:,.2f} - {g3:,.2f}) "
                      f"x {rate:.0%} / (1 + {rate:.0%}) = {one_a:,.2f}"),
            "one_b": (f"({g10:,.2f} + {g11:,.2f}) "
                      f"x {rate:.0%} / (1 + {rate:.0%}) = {one_b:,.2f}"),
            "w5": f"{w2:,.2f} + {w3:,.2f} + {w4:,.2f} = {w5:,.2f}",
        },
    }
