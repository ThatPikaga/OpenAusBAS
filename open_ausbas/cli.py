"""Command-line interface for the .qbs reader / BAS calculator."""
import argparse
import os
import sys

from . import abn as abn_mod
from . import bas as bas_mod
from . import paths
from . import pdf as pdf_mod
from . import reports
from .db import DataFile


def _load(path):
    return DataFile(path, read_only=True)


def cmd_list(args):
    with _load(args.qbs) as db:
        for w in db.worksheets():
            done = "done" if w.complete else "open"
            abn_note = "ABN \u2713" if abn_mod.valid_abn(w.abn) else "ABN \u2717 (checksum)"
            print(f"{w.tax_year}  {w.fy}  {w.business_name:<24} {w.abn:<14} "
                  f"{abn_note:<16} GST {w.gst:g}%  {done}")


def _values(db, w, quarter):
    return bas_mod.compute(
        db.transactions(w, "income"),
        db.transactions(w, "expenses"),
        db.transactions(w, "wages"),
        db.transactions(w, "extras"),
        w.tax_year, quarter,
    )


def cmd_bas(args):
    with _load(args.qbs) as db:
        w = db.worksheet(args.year, args.business)
        v = _values(db, w, args.quarter)
        opts = bas_mod.options(db.transactions(w, "extras"), args.quarter)
        head = f"{w.business_name}  {w.fy}  "
        head += bas_mod.QUARTERS[args.quarter] if args.quarter else "ANNUAL SUMMARY"
        print(head)
        print("ABN:", w.abn)
        if opts:
            print("Options:", opts)
        print("-" * 56)
        for k in ["G1", "G2", "G3", "G10", "G11", "1A", "1B", "W1", "W2", "W3", "W4", "W5",
                  "5A", "5B", "6A", "6B", "7", "1C", "1D", "1E", "1F", "7C", "7D",
                  "8A", "8B", "9"]:
            if abs(v[k]) > 1e-9 or k in ("8A", "8B", "9"):
                print(f"{bas_mod.BAS_LABELS[k]:<40} {v[k]:>12,.2f}")
        sup = bas_mod.super_estimate(db.transactions(w, "wages"), w.tax_year)
        if sup:
            print(f"\nSuper estimate @ {sup[1]*100:.1f}%: {sup[0]:,.2f}")
        if args.html:
            with open(args.html, "w", encoding="utf-8") as f:
                f.write(reports.bas_html(w, v, args.quarter))
            print("Wrote", args.html)
        if args.pdf:
            pdf_mod.bas_pdf(w, v, args.quarter, opts, sup, args.pdf)
            print("Wrote", args.pdf)


def cmd_export(args):
    out_dir = args.out or paths.exports_dir()
    with _load(args.qbs) as db:
        w = db.worksheet(args.year, args.business)
        os.makedirs(out_dir, exist_ok=True)
        files = {
            f"{w.fy}_income.csv": reports.income_csv(db.transactions(w, "income"), w.tax_year, args.quarter),
            f"{w.fy}_expenses.csv": reports.expense_csv(db.transactions(w, "expenses"), w.tax_year, args.quarter),
            f"{w.fy}_wages.csv": reports.wages_csv(db.transactions(w, "wages"), w.tax_year, args.quarter),
        }
        v = _values(db, w, args.quarter)
        files[f"{w.fy}_bas.html"] = reports.bas_html(w, v, args.quarter)
        for name, text in files.items():
            p = os.path.join(out_dir, name)
            with open(p, "w", encoding="utf-8") as f:
                f.write(text)
            print("Wrote", p)
        opts = bas_mod.options(db.transactions(w, "extras"), args.quarter)
        sup = bas_mod.super_estimate(db.transactions(w, "wages"), w.tax_year)
        pdf_out = os.path.join(out_dir, f"{w.fy}_bas.pdf")
        pdf_mod.bas_pdf(w, v, args.quarter, opts, sup, pdf_out)
        print("Wrote", pdf_out)
        for kind, cols, widths, right in [
            ("income",
             ["entry_date", "income_category", "income_type", "amount", "nett_gst", "gst", "notes"],
             [12, 18, 20, 14, 14, 12, 24], {3, 4, 5}),
            ("expenses",
             ["entry_date", "expense_category", "expense_type", "amount", "business_use",
              "business_amount", "nett_gst", "gst", "notes"],
             [12, 17, 18, 13, 7, 13, 13, 11, 22], {3, 4, 5, 6, 7}),
            ("wages",
             ["entry_date", "employee", "wage", "withheld_type", "withheld", "superannuation", "notes"],
             [12, 18, 14, 20, 14, 12, 22], {2, 4, 5}),
        ]:
            rows = db.transactions(w, kind)
            if args.quarter is not None:
                rows = [r for r in rows
                        if bas_mod.quarter_of(r.get("entry_date"), w.tax_year) == args.quarter]
            head = [c.replace("_", " ").title() for c in cols]
            numeric = {"amount", "nett_gst", "gst", "business_amount", "wage", "withheld",
                       "superannuation", "business_use"}
            body = []
            for r in rows:
                line = []
                for c in cols:
                    v = r.get(c)
                    if c in numeric and v is not None:
                        line.append(f"{float(v):,.2f}" if c != "business_use" else f"{float(v):g}")
                    else:
                        line.append("" if v is None else str(v))
                body.append(line)
            out = os.path.join(out_dir, f"{w.fy}_{kind}.pdf")
            pdf_mod.table_pdf(f"{kind.title()} report",
                              f"{w.business_name}  ABN {w.abn}  FY {w.fy}",
                              head, body, out, widths=widths, right_cols=right)
            print("Wrote", out)


def cmd_new(args):
    with DataFile(args.qbs, read_only=False) as db:
        w = db.create_worksheet(args.business, args.abn or "", args.year, args.gst,
                                copy_categories=not args.no_categories)
        print(f"Created {w.label}  ({w.bas_name})")


def cmd_delete(args):
    with DataFile(args.qbs, read_only=False) as db:
        w = db.worksheet(args.year, args.business)
        counts = db.worksheet_counts(w)
        if not args.yes:
            print(f"{w.label}: {counts}")
            print("refusing without --yes")
            return 1
        db.delete_worksheet(w)
        print(f"Deleted {w.label}")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="openausbas", description="OpenAusBAS - read .qbs data and calculate BAS.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("list", help="list worksheets")
    p.add_argument("qbs", help="path to a .qbs file")
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("bas", help="calculate BAS")
    p.add_argument("qbs", help="path to a .qbs file")
    p.add_argument("--year", type=int, required=True, help="tax_year (financial year end), e.g. 2024")
    p.add_argument("--quarter", type=int, choices=[1, 2, 3, 4], help="leave out for annual")
    p.add_argument("--business", help="business name if several share a year")
    p.add_argument("--html", help="write a printable HTML BAS")
    p.add_argument("--pdf", help="write a PDF BAS")
    p.set_defaults(func=cmd_bas)

    p = sub.add_parser("export", help="export CSV + HTML reports")
    p.add_argument("qbs", help="path to a .qbs file")
    p.add_argument("--year", type=int, required=True)
    p.add_argument("--quarter", type=int, choices=[1, 2, 3, 4])
    p.add_argument("--business")
    p.add_argument("--out", default=None, help="default: OpenAusBAS/exports/")
    p.set_defaults(func=cmd_export)

    p = sub.add_parser("new", help="create a worksheet")
    p.add_argument("qbs", help="path to a .qbs file")
    p.add_argument("--business", required=True)
    p.add_argument("--abn", default="")
    p.add_argument("--year", type=int, required=True, help="financial year end, e.g. 2027")
    p.add_argument("--gst", type=float, default=10.0)
    p.add_argument("--no-categories", action="store_true")
    p.set_defaults(func=cmd_new)

    p = sub.add_parser("delete", help="delete a worksheet (destructive)")
    p.add_argument("qbs", help="path to a .qbs file")
    p.add_argument("--year", type=int, required=True)
    p.add_argument("--business")
    p.add_argument("--yes", action="store_true", help="confirm deletion")
    p.set_defaults(func=cmd_delete)

    args = ap.parse_args(argv)
    try:
        r = args.func(args)
    except KeyError as e:
        print("error:", e, file=sys.stderr)
        return 1
    except (ValueError, PermissionError) as e:
        print("error:", e, file=sys.stderr)
        return 1
    return int(r) if isinstance(r, int) else 0


if __name__ == "__main__":
    sys.exit(main())
