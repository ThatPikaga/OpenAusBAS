"""CSV/HTML reports for a worksheet."""
import calendar
import csv
import html
import io

from . import bas as bas_mod

INCOME_HEAD = ["Date", "Category", "Income with GST", "GST Free Income", "Export Income",
               "Income Total", "Income Net", "GST Received", "Notes"]
EXPENSE_HEAD = ["Date", "Category", "Non-Capital", "Capital", "% Use",
                "Business Cost", "Net GST", "GST Paid", "Notes"]
WAGES_HEAD = ["Date", "Employee", "Wage", "Withheld Type", "Withheld",
              "Superannuation", "Notes"]

DETAIL_HEADERS = {
    "income": INCOME_HEAD,
    "expenses": EXPENSE_HEAD,
    "wages": WAGES_HEAD,
}
DETAIL_TITLES = {
    "income": "Income Transactions",
    "expenses": "Expenses Transactions",
    "wages": "Wages Transactions",
}
DETAIL_WIDTHS = {
    "income": [9, 15, 11, 11, 10, 10, 10, 10, 16],
    "expenses": [9, 15, 10, 9, 6, 10.5, 9, 9, 16],
    "wages": [10, 18, 11, 14, 10, 12, 25],
}
DETAIL_MONEY_COLS = {
    "income": {2, 3, 4, 5, 6, 7},
    "expenses": {2, 3, 5, 6, 7},
    "wages": {2, 4, 5},
}
DETAIL_RIGHT_COLS = {
    "income": {2, 3, 4, 5, 6, 7},
    "expenses": {2, 3, 4, 5, 6, 7},
    "wages": {2, 4, 5},
}
DETAIL_REPORT_KINDS = {
    "income_transactions": "income",
    "expenses_transactions": "expenses",
    "wages_transactions": "wages",
}


def _f(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def _fmt_money(v):
    return f"{_f(v):,.2f}"


def format_date(value):
    """Format an entry date for reports, e.g. 2013-08-16 -> 16 Aug 2013."""
    d = bas_mod.parse_date(value)
    if d is None:
        return "" if value is None else str(value)
    return f"{d.day} {calendar.month_abbr[d.month]} {d.year}"


def period_rows(rows, fy_end, quarter=None):
    if quarter is None:
        return [r for r in rows
                if bas_mod.quarter_of(r.get("entry_date"), fy_end) in (1, 2, 3, 4)]
    return [r for r in rows
            if bas_mod.quarter_of(r.get("entry_date"), fy_end) == quarter]


# ---------------------------------------------------------------------------
# Detailed transaction tables (shared by the data tabs, Reports views and the
# combined full export).
# ---------------------------------------------------------------------------
def _business_use(r):
    v = r.get("business_use")
    if v is None or v == "":
        return 100.0
    return _f(v)


def _detail_raw(kind, r):
    """Return a detail row with numeric money cells kept as floats."""
    if kind == "income":
        t = (r.get("income_type") or "").lower()
        amt = _f(r.get("amount"))
        with_gst = amt if "with gst" in t else 0.0
        free = amt if ("gst-free" in t or "gst free" in t) else 0.0
        export = amt if "export" in t else 0.0
        return [
            format_date(r.get("entry_date")),
            r.get("income_category") or "",
            with_gst,
            free,
            export,
            amt,
            _f(r.get("nett_gst")),
            _f(r.get("gst")),
            r.get("notes") or "",
        ]
    if kind == "expenses":
        t = (r.get("expense_type") or "").lower()
        amt = _f(r.get("amount"))
        is_capital = (("capital" in t) and ("non-capital" not in t)
                      and ("non capital" not in t))
        cap = amt if is_capital else 0.0
        noncap = 0.0 if is_capital else amt
        return [
            format_date(r.get("entry_date")),
            r.get("expense_category") or "",
            noncap,
            cap,
            _business_use(r),
            _f(r.get("business_amount")),
            _f(r.get("nett_gst")),
            _f(r.get("gst")),
            r.get("notes") or "",
        ]
    if kind == "wages":
        return [
            format_date(r.get("entry_date")),
            r.get("employee") or "",
            _f(r.get("wage")),
            r.get("withheld_type") or "",
            _f(r.get("withheld")),
            _f(r.get("superannuation")),
            r.get("notes") or "",
        ]
    raise ValueError(f"unknown detail kind: {kind}")


def _format_detail_cell(kind, index, value):
    if index in DETAIL_MONEY_COLS[kind]:
        return _fmt_money(value)
    if kind == "expenses" and index == 4:
        return f"{_f(value):g}%"
    return "" if value is None else str(value)


def detail_rows(kind, rows):
    """Display rows (formatted strings) for a detailed transaction table."""
    out = []
    for r in rows:
        raw = _detail_raw(kind, r)
        out.append([_format_detail_cell(kind, i, v) for i, v in enumerate(raw)])
    return out


def detail_totals_row(kind, rows):
    headers = DETAIL_HEADERS[kind]
    raw_rows = [_detail_raw(kind, r) for r in rows]
    out = [""] * len(headers)
    out[0] = "Totals"
    for i in sorted(DETAIL_MONEY_COLS[kind]):
        out[i] = _fmt_money(sum(_f(rr[i]) for rr in raw_rows))
    return out


def build_detail_report(kind, rows, fy_end=None, title_suffix=None):
    """Build a detailed transaction report from the rows supplied.

    ``rows`` are used in the order given (so callers can honour a table's
    current filter/search/order).  A bold Totals row is appended.
    """
    headers = list(DETAIL_HEADERS[kind])
    display_rows = detail_rows(kind, rows)
    totals = detail_totals_row(kind, rows)
    title = DETAIL_TITLES[kind]
    if fy_end is not None:
        fy_end = int(fy_end)
        title += f" {fy_end - 1}-{fy_end}"
    if title_suffix:
        title += f" - {title_suffix}"
    return {
        "title": title,
        "headers": headers,
        "rows": display_rows + [totals],
        "bold_rows": {len(display_rows)},
        "right_cols": set(DETAIL_RIGHT_COLS[kind]),
        "widths": list(DETAIL_WIDTHS[kind]),
        "detail": True,
        "kind": kind,
        "raw_rows": rows,
        "total_row": totals,
    }


def detail_csv(kind, rows, title=None, include_title=False):
    """CSV text for a detailed transaction table including its Totals row."""
    buf = io.StringIO()
    w = csv.writer(buf)
    if include_title and title:
        w.writerow([title])
    w.writerow(DETAIL_HEADERS[kind])
    for row in detail_rows(kind, rows):
        w.writerow(row)
    w.writerow(detail_totals_row(kind, rows))
    return buf.getvalue()


def income_csv(rows, fy_end, quarter=None):
    return detail_csv("income", period_rows(rows, fy_end, quarter))


def expense_csv(rows, fy_end, quarter=None):
    return detail_csv("expenses", period_rows(rows, fy_end, quarter))


def wages_csv(rows, fy_end, quarter=None):
    return detail_csv("wages", period_rows(rows, fy_end, quarter))


def build_full_export(income, expenses, wages, fy_end, quarter=None):
    """Build all three detailed transaction reports as a list of sections."""
    suffix = bas_mod.QUARTERS.get(quarter) if quarter else None
    sections = []
    for kind, rows in (("income", income), ("expenses", expenses),
                       ("wages", wages)):
        filtered = period_rows(rows, fy_end, quarter)
        sections.append(build_detail_report(kind, filtered, fy_end,
                                            title_suffix=suffix))
    return sections


def sections_csv(sections, business_name="", abn=""):
    """Render detailed report sections as one CSV with clear separators."""
    buf = io.StringIO()
    w = csv.writer(buf)
    if business_name or abn:
        if business_name:
            w.writerow([business_name])
        if abn:
            w.writerow([f"ABN: {abn}"])
        w.writerow([])
    for idx, rep in enumerate(sections):
        if idx:
            w.writerow([])
        w.writerow([rep["title"]])
        w.writerow(rep["headers"])
        for row in rep["rows"]:
            w.writerow(row)
    return buf.getvalue()


def full_export_csv(income, expenses, wages, fy_end, quarter=None,
                    business_name="", abn=""):
    sections = build_full_export(income, expenses, wages, fy_end, quarter)
    return sections_csv(sections, business_name=business_name, abn=abn)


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
        f"<p>ABN: {html.escape(str(ws.abn or ''))}</p>"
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

REPORT_KINDS = ["income", "expenses", "wages", "super", "pl",
                "income_transactions", "expenses_transactions",
                "wages_transactions"]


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
    seen = set()
    for r in rows:
        b = _bucket(r.get("entry_date"), fy_end, period_type)
        if b is None:
            continue
        if pl_period:
            q = bas_mod.quarter_of(r.get("entry_date"), fy_end)
            if q is None or QUARTERS[q - 1] != pl_period:
                continue
        nm = name_fn(r)
        if nm not in grid:
            grid[nm] = [0.0] * len(cols)
            names.append(nm)
        seen.add(nm)
        v = value_fn(r)
        if pl_period:
            grid[nm][0] += v
            continue
        if period_type == "annual":
            grid[nm][0] += v
        else:
            if b < len(cols) - 1:
                grid[nm][b] += v
            if annual_i is not None:
                grid[nm][annual_i] += v
    # Hide defined categories/employees with no activity in the period.
    names[:] = [n for n in names if n in seen]
    return {n: grid[n] for n in names}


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


def _quarter_from_label(label):
    if not label:
        return None
    for q in (1, 2, 3, 4):
        if label in (bas_mod.QUARTERS[q], QUARTERS[q - 1]):
            return q
    return None


def build_report(kind, mode, period_type, fy_end, income, expenses, wages,
                 categories, pl_period=None):
    """Build a Reports-screen table.

    kind: income | expenses | wages | super | pl, or a detailed transaction
          report kind (income_transactions | expenses_transactions |
          wages_transactions)
    mode: inc (GST/tax inclusive) | ex (exclusive) | gst (GST/tax only)
    period_type: monthly | quarterly | annual
    Returns dict(title, headers, rows, bold_rows, raw).
    """
    detail_kind = DETAIL_REPORT_KINDS.get(kind)
    if detail_kind:
        by_kind = {"income": income, "expenses": expenses, "wages": wages}
        q = _quarter_from_label(pl_period)
        rows = period_rows(by_kind[detail_kind], fy_end, q)
        return build_detail_report(detail_kind, rows, fy_end,
                                   title_suffix=pl_period)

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


def report_html(title, subtitle, headers, rows, bold_rows=None, right_cols=None):
    """Printable HTML of a Reports-screen table."""
    bold_rows = bold_rows or set()
    if right_cols is None:
        right_cols = set(range(1, len(headers)))
    else:
        right_cols = set(right_cols)
    head = "".join(f"<th>{html.escape(str(h))}</th>" for h in headers)
    body = []
    for i, row in enumerate(rows):
        cls = " class='b'" if i in bold_rows else ""
        cells = "".join(
            f"<td class='{'n' if j in right_cols else 'l'}'>{html.escape(str(v))}</td>"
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
        "td.n{text-align:right}td.l{text-align:left}tr.b td{font-weight:700}"
        "@media print{body{margin:0.8em}h1{background:none}}"
        f"</style></head><body><h1>{html.escape(title)}</h1>"
        f"<p class='sub'>{html.escape(subtitle)}</p>"
        f"<table><thead><tr>{head}</tr></thead><tbody>{''.join(body)}</tbody></table>"
        "<p class='sub'>Generated from your own .qbs data. Not financial advice.</p>"
        "</body></html>")
