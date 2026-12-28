"""CSV/HTML reports for a worksheet."""
import csv
import io
import html
from . import bas as bas_mod

INCOME_HEAD = ["Date", "Category", "Income With GST", "GST-Free Income", "Export Income",
               "Income Total", "Income Nett GST", "GST Received", "Notes"]
EXPENSE_HEAD = ["Date", "Category", "Non-Capital", "Capital", "% Business Use",
                "Business Cost", "Nett GST", "GST Paid", "Notes"]
WAGES_HEAD = ["Date", "Employee", "Wage", "Withheld Type", "Withheld",
              "Superannuation", "Notes"]


def _f(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def period_rows(rows, fy_end, quarter=None):
    if quarter is None:
        return [r for r in rows
                if bas_mod.quarter_of(r.get("entry_date"), fy_end) in (1, 2, 3, 4)]
    return [r for r in rows
            if bas_mod.quarter_of(r.get("entry_date"), fy_end) == quarter]


def income_csv(rows, fy_end, quarter=None):
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(INCOME_HEAD)
    for r in period_rows(rows, fy_end, quarter):
        t = (r.get("income_type") or "").lower()
        amt = _f(r.get("amount"))
        with_gst = amt if "with gst" in t else 0.0
        free = amt if ("gst-free" in t or "gst free" in t) else 0.0
        export = amt if "export" in t else 0.0
        w.writerow([r.get("entry_date"), r.get("income_category"), round(with_gst, 2),
                    round(free, 2), round(export, 2), round(amt, 2),
                    round(_f(r.get("nett_gst")), 2), round(_f(r.get("gst")), 2),
                    r.get("notes") or ""])
    return buf.getvalue()


def expense_csv(rows, fy_end, quarter=None):
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(EXPENSE_HEAD)
    for r in period_rows(rows, fy_end, quarter):
        t = (r.get("expense_type") or "").lower()
        amt = _f(r.get("amount"))
        share = _f(r.get("business_use") if r.get("business_use") is not None else 100) / 100.0
        is_capital = ("capital" in t) and ("non-capital" not in t) and ("non capital" not in t)
        cap = amt if is_capital else 0.0
        noncap = 0.0 if is_capital else amt
        w.writerow([r.get("entry_date"), r.get("expense_category"), round(noncap, 2),
                    round(cap, 2), r.get("business_use"), round(_f(r.get("business_amount")), 2),
                    round(_f(r.get("nett_gst")), 2), round(_f(r.get("gst")), 2),
                    r.get("notes") or ""])
    return buf.getvalue()


def wages_csv(rows, fy_end, quarter=None):
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(WAGES_HEAD)
    for r in period_rows(rows, fy_end, quarter):
        w.writerow([r.get("entry_date"), r.get("employee"), round(_f(r.get("wage")), 2),
                    r.get("withheld_type"), round(_f(r.get("withheld")), 2),
                    round(_f(r.get("superannuation")), 2), r.get("notes") or ""])
    return buf.getvalue()


def bas_html(ws, values, quarter=None):
    """A printable BAS summary (save as .html and open/print to PDF)."""
    title = f"BAS - {ws.business_name} - {ws.fy}"
    if quarter:
        title += f" - {bas_mod.QUARTERS[quarter]}"
    rows = []
    for key in ["G1", "G2", "G3", "G10", "G11", "1A", "1B", "W1", "W2", "W3", "W4", "W5",
                "5A", "5B", "6A", "6B", "7", "1C", "1D", "1E", "1F", "7C", "7D",
                "8A", "8B", "9"]:
        val = values.get(key, 0.0)
        if abs(val) > 0.00001 or key in ("8A", "8B", "9"):
            label = bas_mod.BAS_LABELS[key]
            rows.append(f"<tr><td>{html.escape(label)}</td><td class='n'>${val:,.2f}</td></tr>")
    return (
        "<!doctype html><html><head><meta charset='utf-8'>"
        f"<title>{html.escape(title)}</title><style>body{{font-family:sans-serif;margin:2em}}"
        "table{border-collapse:collapse;width:100%;max-width:640px}"
        "td{border-bottom:1px solid #ddd;padding:6px 8px}.n{text-align:right;font-variant-numeric:tabular-nums}"
        "h1{font-size:1.2em}</style></head><body>"
        f"<h1>{html.escape(title)}</h1>"
        f"<p>ABN: {html.escape(ws.abn)}</p>"
        f"<table>{''.join(rows)}</table>"
        "<p style='color:#666;font-size:0.8em'>Generated from your own .qbs data. "
        "Check against the ATO before lodging.</p></body></html>"
    )


# ---------------------------------------------------------------------------
# Reports screen ("Choose a Report to Run"): category/employee tables by
# period, with GST-inclusive / GST-exclusive / GST-only values.
# ---------------------------------------------------------------------------
MONTHS = ["Jul", "Aug", "Sep", "Oct", "Nov", "Dec", "Jan", "Feb", "Mar",
          "Apr", "May", "Jun"]
QUARTERS = ["Jul-Sep", "Oct-Dec", "Jan-Mar", "Apr-Jun"]

PERIOD_WORD = {"monthly": "by Month", "quarterly": "by Quarter", "annual": "for the Year"}
GST_WORD = {"inc": "Including GST", "ex": "Excluding GST", "gst": "GST Only"}
TAX_WORD = {"inc": "Including Tax Withheld", "ex": "Excluding Tax Withheld",
            "gst": "Tax Withheld Only"}

REPORT_KINDS = ["income", "expenses", "wages", "super", "pl"]


def _bucket(date_str, fy_end, period_type):
    q = bas_mod.quarter_of(date_str, fy_end)
    if q is None:
        return None
    if period_type == "quarterly":
        return q - 1
    if period_type == "annual":
        return 0
    try:
        m = int(str(date_str)[5:7])
    except (ValueError, TypeError):
        return None
    return (m - 7) if m >= 7 else (m + 5)


def _cols_for(period_type, pl_period=None):
    if pl_period:
        return [pl_period]
    if period_type == "monthly":
        return MONTHS + ["Annual"]
    if period_type == "annual":
        return ["Annual"]
    return QUARTERS + ["Annual"]


def _assemble(names, rows, name_fn, value_fn, period_type, fy_end, cols, pl_period=None):
    idx = {c: i for i, c in enumerate(cols)}
    grid = {n: [0.0] * len(cols) for n in names}
    annual_i = idx.get("Annual")
    for r in rows:
        b = _bucket(r.get("entry_date"), fy_end, period_type)
        if b is None:
            continue
        nm = name_fn(r)
        if nm not in grid:
            grid[nm] = [0.0] * len(cols)
            names.append(nm)
        v = value_fn(r)
        if pl_period:
            q = bas_mod.quarter_of(r.get("entry_date"), fy_end)
            if q is None or QUARTERS[q - 1] != pl_period:
                continue
            grid[nm][0] += v
            continue
        if period_type == "annual":
            grid[nm][0] += v
        else:
            if b < len(cols) - 1:
                grid[nm][b] += v
            if annual_i is not None:
                grid[nm][annual_i] += v
    return grid


def _fmt(v):
    return f"${v:,.2f}" if abs(v) > 1e-9 else "-"


def _cat_names(categories, ctype):
    out = []
    for c in categories:
        if (c.get("category_type") or "").upper() != ctype:
            continue
        nm = c.get("category")
        if nm and nm not in out:
            out.append(nm)
    return out


def _emp_names(categories, wages):
    out = _cat_names(categories, "EMPLOYEE")
    for r in wages:
        nm = r.get("employee")
        if nm and nm not in out:
            out.append(nm)
    return out


def build_report(kind, mode, period_type, fy_end, income, expenses, wages,
                 categories, pl_period=None):
    """Build a Reports-screen table.

    kind: income | expenses | wages | super | pl
    mode: inc (GST/tax inclusive) | ex (exclusive) | gst (GST/tax only)
    period_type: monthly | quarterly | annual
    Returns dict(title, headers, rows, bold_rows, raw).
    """
    cols = _cols_for(period_type, pl_period)
    pword = PERIOD_WORD.get(period_type, "by Quarter")

    if kind == "income":
        names = _cat_names(categories, "INCOME")
        vf = {"inc": lambda r: _f(r.get("amount")),
              "ex": lambda r: _f(r.get("nett_gst")),
              "gst": lambda r: _f(r.get("gst"))}[mode]
        grid = _assemble(names, income, lambda r: r.get("income_category") or "[ no category set ]",
                         vf, period_type, fy_end, cols, pl_period)
        title = f"Income Categories {pword} {GST_WORD[mode]}"
        first = "Income Category"
        rows = [[n] + [_fmt(v) for v in grid[n]] for n in names]
        return {"title": title, "headers": [first] + cols, "rows": rows,
                "bold_rows": set(), "raw": grid}

    if kind == "expenses":
        names = _cat_names(categories, "EXPENSE")
        vf = {"inc": lambda r: _f(r.get("amount")),
              "ex": lambda r: _f(r.get("nett_gst")),
              "gst": lambda r: _f(r.get("gst"))}[mode]
        grid = _assemble(names, expenses, lambda r: r.get("expense_category") or "[ no category set ]",
                         vf, period_type, fy_end, cols, pl_period)
        title = f"Expense Categories {pword} {GST_WORD[mode]}"
        rows = [[n] + [_fmt(v) for v in grid[n]] for n in names]
        return {"title": title, "headers": ["Expense Category"] + cols, "rows": rows,
                "bold_rows": set(), "raw": grid}

    if kind == "wages":
        names = _emp_names(categories, wages)
        vf = {"inc": lambda r: _f(r.get("wage")),
              "ex": lambda r: _f(r.get("wage")) - _f(r.get("withheld")),
              "gst": lambda r: _f(r.get("withheld"))}[mode]
        grid = _assemble(names, wages, lambda r: r.get("employee") or "[ not specified ]",
                         vf, period_type, fy_end, cols, pl_period)
        title = f"Employee Wages {pword} {TAX_WORD[mode]}"
        rows = [[n] + [_fmt(v) for v in grid[n]] for n in names]
        return {"title": title, "headers": ["Employee"] + cols, "rows": rows,
                "bold_rows": set(), "raw": grid}

    if kind == "super":
        names = _emp_names(categories, wages)
        grid = _assemble(names, wages, lambda r: r.get("employee") or "[ not specified ]",
                         lambda r: _f(r.get("superannuation")), period_type, fy_end, cols, pl_period)
        title = f"Employee Superannuation {pword}"
        rows = [[n] + [_fmt(v) for v in grid[n]] for n in names]
        return {"title": title, "headers": ["Employee"] + cols, "rows": rows,
                "bold_rows": set(), "raw": grid}

    # ---- Profit and Loss (GST-exclusive) --------------------------------
    inc_names = _cat_names(categories, "INCOME")
    exp_names = _cat_names(categories, "EXPENSE")
    inc_grid = _assemble(inc_names, income,
                         lambda r: r.get("income_category") or "[ no category set ]",
                         lambda r: _f(r.get("nett_gst")), period_type, fy_end, cols, pl_period)
    exp_grid = _assemble(exp_names, expenses,
                         lambda r: r.get("expense_category") or "[ no category set ]",
                         lambda r: _f(r.get("nett_gst")), period_type, fy_end, cols, pl_period)
    n = len(cols)
    tot_i = [sum(inc_grid[k][i] for k in inc_names) for i in range(n)]
    tot_e = [sum(exp_grid[k][i] for k in exp_names) for i in range(n)]
    net = [tot_i[i] - tot_e[i] for i in range(n)]
    rows, bold = [], set()
    rows.append(["INCOME"] + [""] * n)
    bold.add(len(rows) - 1)
    for nm in inc_names:
        rows.append([nm] + [_fmt(v) for v in inc_grid[nm]])
    rows.append(["Total Income"] + [_fmt(v) for v in tot_i])
    bold.add(len(rows) - 1)
    rows.append([""] * (n + 1))
    rows.append(["EXPENSES"] + [""] * n)
    bold.add(len(rows) - 1)
    for nm in exp_names:
        rows.append([nm] + [_fmt(v) for v in exp_grid[nm]])
    rows.append(["Total Expenses"] + [_fmt(v) for v in tot_e])
    bold.add(len(rows) - 1)
    rows.append([""] * (n + 1))
    rows.append(["Net Profit / Loss"] + [_fmt(v) for v in net])
    bold.add(len(rows) - 1)
    title = "Profit and Loss Report"
    if pl_period:
        title += f" - {pl_period}"
    return {"title": title, "headers": ["Profit and Loss (GST-exclusive)"] + cols,
            "rows": rows, "bold_rows": bold,
            "raw": {"income": inc_grid, "expenses": exp_grid, "net": net}}


def report_html(title, subtitle, headers, rows, bold_rows=None):
    """Printable HTML of a Reports-screen table."""
    bold_rows = bold_rows or set()
    head = "".join(f"<th>{html.escape(str(h))}</th>" for h in headers)
    body = []
    for i, row in enumerate(rows):
        cls = " class='b'" if i in bold_rows else ""
        cells = "".join(
            f"<td class='{'n' if j else 'l'}'>{html.escape(str(v))}</td>"
            for j, v in enumerate(row))
        body.append(f"<tr{cls}>{cells}</tr>")
    return (
        "<!doctype html><html><head><meta charset='utf-8'>"
        f"<title>{html.escape(title)}</title><style>"
        "body{font-family:-apple-system,Helvetica,Arial,sans-serif;margin:2em;color:#222}"
        "h1{font-size:1.15em;background:#cddcd5;padding:8px 12px;border-radius:4px}"
        "p.sub{color:#555;font-size:0.85em}"
        "table{border-collapse:collapse;width:100%}"
        "th{background:#eee;border-bottom:1px solid #bbb;padding:6px 8px;font-size:0.8em;text-align:right}"
        "th:first-child{text-align:left}"
        "td{padding:5px 8px;border-bottom:1px solid #e5e5e5;font-size:0.85em;font-variant-numeric:tabular-nums}"
        "tr:nth-child(even) td{background:#edf2ef}"
        "td.n{text-align:right}tr.b td{font-weight:700}"
        "@media print{body{margin:0.8em}h1{background:none}}"
        f"</style></head><body><h1>{html.escape(title)}</h1>"
        f"<p class='sub'>{html.escape(subtitle)}</p>"
        f"<table><thead><tr>{head}</tr></thead><tbody>{''.join(body)}</tbody></table>"
        "<p class='sub'>Generated from your own .qbs data. Not financial advice.</p>"
        "</body></html>")
