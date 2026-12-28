#!/usr/bin/env python3
"""Cross-check the calculator against the stored data.

Run: python3 tests/verify.py /path/to/data.qbs
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from open_ausbas.db import DataFile
from open_ausbas import bas as bas_mod


def main(path):
    ok = True
    with DataFile(path) as db:
        ws = db.worksheets()
        print(f"{len(ws)} worksheets")
        for w in ws:
            inc = db.transactions(w, "income")
            exp = db.transactions(w, "expenses")
            wag = db.transactions(w, "wages")
            # stored gst must use the worksheet's own GST rate
            rate = DataFile._gst_rate(w)
            bad = 0
            for r in inc:
                if "with gst" in (r.get("income_type") or "").lower():
                    expected = round(float(r["amount"]) * rate / (1 + rate), 2)
                    if abs(expected - float(r["gst"])) > 0.02:
                        bad += 1
            # nett + gst must equal amount
            for r in inc + exp:
                if abs(float(r.get("nett_gst") or 0) + float(r.get("gst") or 0) - float(r["amount"])) > 0.02:
                    bad += 1
            v = bas_mod.compute(inc, exp, wag, db.transactions(w, "extras"), w.tax_year)
            status = "OK" if bad == 0 else f"{bad} MISMATCHES"
            if bad:
                ok = False
            print(f"{w.fy}  inc={len(inc):3d} exp={len(exp):3d} wag={len(wag):2d}  "
                  f"G1={v['G1']:>10,.2f} 1A={v['1A']:>9,.2f} 1B={v['1B']:>9,.2f}  "
                  f"9={v['9']:>10,.2f}  {status}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "data/OpenAusBAS.qbs"))
