import contextlib
import csv
import io
import os
import re
import shutil
import tempfile
import unittest
import zlib
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication, QPushButton

from open_ausbas import cli, gui_qt, reports, theme
from open_ausbas import pdf as pdf_mod
from open_ausbas.db import DataFile


def pdf_pages(path):
    """Decoded content of each page, in page order (image XObjects skipped)."""
    with open(path, "rb") as f:
        data = f.read()
    pages = []
    for head, stream in re.findall(rb"obj\n(<<.*?>>)\nstream\n(.*?)\nendstream", data, re.S):
        if b"/Subtype /Image" in head:
            continue
        try:
            pages.append(zlib.decompress(stream).decode("latin-1", "replace"))
        except zlib.error:
            pages.append(stream.decode("latin-1", "replace"))
    return pages


def pdf_text(path):
    with open(path, "rb") as f:
        data = f.read()
    out = b""
    for stream in re.findall(rb"stream\n(.*?)\nendstream", data, re.S):
        try:
            out += zlib.decompress(stream)
        except zlib.error:
            out += stream
    return out.decode("latin-1", "replace")


def sample_data():
    categories = [
        {"category": "Consulting", "category_type": "INCOME"},
        {"category": "Unused Income", "category_type": "INCOME"},
        {"category": "Q2 Only", "category_type": "INCOME"},
        {"category": "Office", "category_type": "EXPENSE"},
        {"category": "Unused Expense", "category_type": "EXPENSE"},
        {"category": "Alex", "category_type": "EMPLOYEE"},
        {"category": "Unused Emp", "category_type": "EMPLOYEE"},
    ]
    income = [
        {"entry_date": "2024-08-16", "income_category": "Consulting",
         "income_type": "Income with GST", "amount": 1100.0,
         "nett_gst": 1000.0, "gst": 100.0, "notes": "alpha q1"},
        {"entry_date": "2024-08-17", "income_category": "",
         "income_type": "Income with GST", "amount": 110.0,
         "nett_gst": 100.0, "gst": 10.0, "notes": "uncat"},
        {"entry_date": "2024-11-05", "income_category": "Consulting",
         "income_type": "GST-Free Income", "amount": 500.0,
         "nett_gst": 500.0, "gst": 0.0, "notes": "beta q2"},
        {"entry_date": "2024-12-01", "income_category": "Q2 Only",
         "income_type": "Export Income", "amount": 300.0,
         "nett_gst": 300.0, "gst": 0.0, "notes": "gamma q2"},
    ]
    expenses = [
        {"entry_date": "2024-08-20", "expense_category": "Office",
         "expense_type": "Non-Capital Expense", "amount": 55.0,
         "business_use": 100, "business_amount": 55.0,
         "nett_gst": 50.0, "gst": 5.0, "notes": "exp q1"},
        {"entry_date": "2024-11-10", "expense_category": "Office",
         "expense_type": "Capital Expense", "amount": 220.0,
         "business_use": 50, "business_amount": 110.0,
         "nett_gst": 200.0, "gst": 20.0, "notes": "exp q2"},
        {"entry_date": "2024-11-11", "expense_category": "",
         "expense_type": "Non-Capital Expense", "amount": 22.0,
         "business_use": 100, "business_amount": 22.0,
         "nett_gst": 20.0, "gst": 2.0, "notes": "uncat exp"},
    ]
    wages = [
        {"entry_date": "2024-09-01", "employee": "Alex", "wage": 800.0,
         "withheld_type": "PAYG Tax Withheld", "withheld": 100.0,
         "superannuation": 90.0, "notes": "wage q1"},
        {"entry_date": "2024-11-15", "employee": "Alex", "wage": 900.0,
         "withheld_type": "PAYG Tax Withheld", "withheld": 120.0,
         "superannuation": 100.0, "notes": "wage q2"},
    ]
    return categories, income, expenses, wages


class TestSummaryReportFiltering(unittest.TestCase):
    def setUp(self):
        self.categories, self.income, self.expenses, self.wages = sample_data()

    def names(self, rep):
        return [row[0] for row in rep["rows"]]

    def test_income_excludes_unused_category_and_keeps_uncategorised(self):
        rep = reports.build_report(
            "income", "inc", "quarterly", 2025, self.income, self.expenses,
            self.wages, self.categories)
        names = self.names(rep)
        self.assertIn("Consulting", names)
        self.assertIn("Q2 Only", names)
        self.assertIn("[ no category set ]", names)
        self.assertNotIn("Unused Income", names)

    def test_expenses_wages_super_exclude_unused(self):
        exp = reports.build_report(
            "expenses", "inc", "monthly", 2025, self.income, self.expenses,
            self.wages, self.categories)
        self.assertIn("Office", self.names(exp))
        self.assertIn("[ no category set ]", self.names(exp))
        self.assertNotIn("Unused Expense", self.names(exp))

        for kind in ("wages", "super"):
            rep = reports.build_report(
                kind, "inc", "annual", 2025, self.income, self.expenses,
                self.wages, self.categories)
            self.assertIn("Alex", self.names(rep))
            self.assertNotIn("Unused Emp", self.names(rep))

    def test_pl_excludes_unused_and_period_outside_categories(self):
        full = reports.build_report(
            "pl", "ex", "quarterly", 2025, self.income, self.expenses,
            self.wages, self.categories)
        text = "\n".join(str(row[:1]) for row in full["rows"])
        self.assertIn("Consulting", text)
        self.assertIn("Q2 Only", text)
        self.assertNotIn("Unused Income", text)
        self.assertNotIn("Unused Expense", text)

        q1 = reports.build_report(
            "pl", "ex", "quarterly", 2025, self.income, self.expenses,
            self.wages, self.categories, pl_period="Jul-Sep")
        q1_text = "\n".join(str(row[:1]) for row in q1["rows"])
        self.assertIn("Consulting", q1_text)
        self.assertNotIn("Q2 Only", q1_text)
        self.assertNotIn("Unused Income", q1_text)

    def test_pl_expense_counts_only_the_business_use_share(self):
        # $220 incl. GST at 50% business use: $200 ex GST, so $100 in the P&L.
        expenses = [{"entry_date": "2024-08-16", "expense_category": "Office",
                     "amount": 220.0, "business_use": 50, "nett_gst": 200.0,
                     "gst": 20.0, "business_amount": 110.0,
                     "expense_type": "Non-capital"}]
        rep = reports.build_report("pl", "ex", "annual", 2025, [], expenses,
                                   [], self.categories)
        rows = {row[0]: row for row in rep["rows"]}
        self.assertEqual(rows["Office"][1], "$100.00")
        self.assertEqual(rows["Total Expenses"][1], "$100.00")

        cat = reports.build_report("expenses", "ex", "annual", 2025, [], expenses,
                                   [], self.categories)
        cat_rows = {row[0]: row for row in cat["rows"]}
        self.assertEqual(cat_rows["Office"][1], "$100.00")

    def test_monthly_bucket_reads_day_first_dates(self):
        # 16/08/2024 is an ISO-incompatible dd/mm/yyyy date; it must still
        # land in August, not be dropped.
        cats = [{"category": "Consulting", "category_type": "INCOME"}]
        income = [{"entry_date": "16/08/2024", "income_category": "Consulting",
                   "income_type": "Income with GST", "amount": 110.0,
                   "nett_gst": 100.0, "gst": 10.0}]
        rep = reports.build_report(
            "income", "inc", "monthly", 2025, income, [], [], cats)
        self.assertEqual(rep["headers"][1:3], ["Jul", "Aug"])
        self.assertEqual(rep["raw"]["Consulting"][0], 0.0)
        self.assertEqual(rep["raw"]["Consulting"][1], 110.0)

    def test_html_export_uses_filtered_rows(self):
        rep = reports.build_report(
            "income", "inc", "quarterly", 2025, self.income, self.expenses,
            self.wages, self.categories)
        html = reports.report_html(rep["title"], "Test Co", rep["headers"],
                                   rep["rows"], rep["bold_rows"])
        self.assertIn("Consulting", html)
        self.assertNotIn("Unused Income", html)


class TestDetailExports(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(lambda: shutil.rmtree(self.tmp, ignore_errors=True))
        self.categories, self.income, self.expenses, self.wages = sample_data()

    def test_detail_report_columns_dates_and_totals(self):
        rep = reports.build_detail_report("income", self.income, 2025)
        self.assertEqual(rep["title"], "Income Transactions 2024-2025")
        self.assertEqual(rep["headers"], reports.INCOME_HEAD)
        self.assertEqual(rep["rows"][0][0], "16 Aug 2024")
        self.assertEqual(rep["rows"][0][5], "1,100.00")
        self.assertEqual(rep["rows"][0][6], "1,000.00")
        total = rep["rows"][-1]
        self.assertEqual(total[0], "Totals")
        self.assertEqual(total[2], "1,210.00")
        self.assertEqual(total[5], "2,010.00")
        self.assertEqual(total[7], "110.00")
        self.assertIn(len(rep["rows"]) - 1, rep["bold_rows"])

        exp = reports.build_detail_report("expenses", self.expenses, 2025)
        self.assertEqual(exp["headers"], reports.EXPENSE_HEAD)
        self.assertEqual(exp["rows"][0][4], "100%")
        self.assertEqual(exp["rows"][1][4], "50%")
        exp_total = exp["rows"][-1]
        self.assertEqual(exp_total[2], "77.00")
        self.assertEqual(exp_total[3], "220.00")
        self.assertEqual(exp_total[4], "")
        self.assertEqual(exp_total[5], "187.00")

        wages = reports.build_detail_report("wages", self.wages, 2025)
        self.assertEqual(wages["headers"], reports.WAGES_HEAD)
        self.assertEqual(wages["rows"][-1][2], "1,700.00")
        self.assertEqual(wages["rows"][-1][4], "220.00")
        self.assertEqual(wages["rows"][-1][5], "190.00")

    def test_detail_csv_has_columns_rows_and_totals(self):
        text = reports.detail_csv("income", self.income)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(rows[0], reports.INCOME_HEAD)
        self.assertEqual(rows[1][0], "16 Aug 2024")
        self.assertEqual(rows[1][5], "1,100.00")
        self.assertEqual(rows[-1][0], "Totals")
        self.assertEqual(rows[-1][5], "2,010.00")

        q2 = reports.period_rows(self.income, 2025, 2)
        rows_q2 = list(csv.reader(io.StringIO(reports.detail_csv("income", q2, 2025, 2))))
        self.assertEqual(len(rows_q2), 4)  # header + 2 q2 rows + totals
        self.assertEqual(rows_q2[-1][5], "800.00")

    def test_detail_tsv_uses_tab_delimiter_and_keeps_totals(self):
        text = reports.detail_tsv("income", self.income, 2025)
        lines = text.splitlines()
        self.assertEqual(lines[0].split("\t"), reports.INCOME_HEAD)
        for line in lines:
            self.assertEqual(len(line.split("\t")), len(reports.INCOME_HEAD))
        self.assertEqual(lines[1].split("\t")[0], "16 Aug 2024")
        self.assertEqual(lines[1].split("\t")[5], "1,100.00")
        self.assertTrue(lines[-1].startswith("Totals\t"))
        self.assertEqual(lines[-1].split("\t")[5], "2,010.00")
        self.assertTrue(text.endswith("\n"))

    def test_tsv_cells_never_break_the_row(self):
        rows = [dict(self.income[0], notes="line one\nline\ttwo\rthree")]
        lines = reports.detail_tsv("income", rows).splitlines()
        self.assertEqual(len(lines), 3)  # header, one row, totals
        self.assertEqual(lines[1].split("\t")[-1], "line one line two three")
        self.assertEqual(len(lines[1].split("\t")), len(reports.INCOME_HEAD))

    def test_table_text_csv_and_tsv(self):
        headers = ["Name", "Amount"]
        rows = [["Consulting, Inc", "1,100.00"]]
        csv_rows = list(csv.reader(io.StringIO(reports.table_text(headers, rows))))
        self.assertEqual(csv_rows[1], ["Consulting, Inc", "1,100.00"])
        self.assertEqual(reports.table_text(headers, rows, "\t"),
                         "Name\tAmount\nConsulting, Inc\t1,100.00\n")
        with self.assertRaises(ValueError):
            reports.table_text(headers, rows, ";")

    def test_detail_pdf_paginates_with_header_and_page_footer(self):
        rows = [dict(self.income[0], entry_date=f"2024-08-{i % 28 + 1:02d}",
                     amount=10.0, nett_gst=9.09, gst=0.91, notes=f"row {i}")
                for i in range(90)]
        rep = reports.build_detail_report("income", rows, 2025)
        path = os.path.join(self.tmp, "detail.pdf")
        pdf_mod.detail_pdf(rep["title"],
                           ["Test Co", "ABN: 51824753556"],
                           rep["headers"], rep["rows"], path,
                           rep["widths"], right_cols=rep["right_cols"],
                           bold_rows=rep["bold_rows"])
        with open(path, "rb") as f:
            self.assertTrue(f.read(5) == b"%PDF-")
        pages = pdf_pages(path)
        self.assertGreaterEqual(len(pages), 2)
        text = "".join(pages)
        self.assertIn("Income Transactions 2024-2025", text)
        self.assertIn("Test Co", text)
        self.assertIn("ABN: 51824753556", text)
        self.assertNotIn("Page 1.", text)
        for i, page in enumerate(pages, start=1):
            self.assertIn(f"Page {i} of {len(pages)}", page)
            # The header row repeats on every page.
            self.assertIn("Date", page)
            self.assertIn("Notes", page)
        # Only the last page carries the Totals row.
        self.assertIn("Totals", pages[-1])
        self.assertNotIn("Totals", pages[0])


class TestCliExport(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(lambda: shutil.rmtree(self.tmp, ignore_errors=True))
        self.qbs = os.path.join(self.tmp, "OpenAusBAS.qbs")
        categories, income, expenses, wages = sample_data()
        with DataFile(self.qbs, read_only=False) as db:
            ws = db.create_worksheet("Test Co", abn="51824753556", tax_year=2025)
            for c in categories:
                db.add_category(ws, c)
            for r in income:
                db.add_transaction(ws, "income", dict(r))
            for r in expenses:
                db.add_transaction(ws, "expenses", dict(r))
            for r in wages:
                db.add_transaction(ws, "wages", dict(r))

    def test_export_writes_tsv_beside_csv_and_pdf(self):
        out = os.path.join(self.tmp, "out")
        with contextlib.redirect_stdout(io.StringIO()):
            rc = cli.main(["export", self.qbs, "--year", "2025", "--out", out])
        self.assertEqual(rc, 0)
        for kind in ("income", "expenses", "wages"):
            base = os.path.join(out, f"2024-25_{kind}")
            for ext in ("csv", "tsv", "pdf"):
                self.assertTrue(os.path.exists(f"{base}.{ext}"), f"{base}.{ext}")
            with open(f"{base}.tsv", encoding="utf-8") as f:
                lines = f.read().splitlines()
            self.assertTrue(lines[-1].startswith("Totals\t"))
            self.assertEqual(lines[0].count("\t"), lines[-1].count("\t"))
            self.assertEqual(lines[0].count("\t") + 1, len(lines[1].split("\t")))
            with open(f"{base}.csv", encoding="utf-8", newline="") as f:
                self.assertEqual(next(csv.reader(f)),
                                 {"income": reports.INCOME_HEAD,
                                  "expenses": reports.EXPENSE_HEAD,
                                  "wages": reports.WAGES_HEAD}[kind])


class TestGuiReportExports(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        theme.set_theme("light")
        theme.set_layout("classic")
        theme.set_ui_style("rounded")
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(lambda: shutil.rmtree(self.tmp, ignore_errors=True))
        qbs = os.path.join(self.tmp, "data", "OpenAusBAS.qbs")
        categories, income, expenses, wages = sample_data()
        with DataFile(qbs, read_only=False) as db:
            ws = db.create_worksheet("Test Co", abn="51824753556", tax_year=2025)
            for c in categories:
                db.add_category(ws, c)
            for r in income:
                db.add_transaction(ws, "income", dict(r))
            for r in expenses:
                db.add_transaction(ws, "expenses", dict(r))
            for r in wages:
                db.add_transaction(ws, "wages", dict(r))
        self.settings = QSettings(
            os.path.join(self.tmp, "settings.ini"), QSettings.Format.IniFormat)
        for patch_obj in (
            patch.object(gui_qt, "_make_settings", lambda: self.settings),
            patch.object(gui_qt.App, "_start_rules_check", lambda self: None),
            patch.object(gui_qt.App, "_start_update_check", lambda self: None),
        ):
            patch_obj.start()
            self.addCleanup(patch_obj.stop)
        self.win = gui_qt.App(qbs)
        self.win.cloud_status_info = lambda: {
            "available": False, "configured": False, "connected": False,
            "email": None, "detail": "unavailable in test",
        }
        self.win.show()
        self.app.processEvents()
        self.addCleanup(self._close_window)

    def _close_window(self):
        self.app.processEvents()
        try:
            self.win.db.close()
        except Exception:
            pass
        self.win.close()
        self.settings.sync()
        self.app.processEvents()
        self.win.deleteLater()
        self.app.processEvents()
        self.win = None

    def _path_for(self, name):
        path = os.path.join(self.tmp, name)
        self.win._asksave = lambda _default, _flt, p=path: p
        return path

    def _page_for_kind(self, kind):
        table = self.win.tables[kind][0]
        for i in range(self.win.tabs.count()):
            page = self.win.tabs.widget(i)
            if page.isAncestorOf(table):
                return page
        self.fail(f"no page for {kind}")

    def test_data_tab_export_buttons_use_correct_kind(self):
        calls = []
        self.win._export_table_pdf = lambda kind: calls.append(("pdf", kind))
        self.win._export_table_csv = lambda kind: calls.append(("csv", kind))
        for kind in ("income", "expenses", "wages"):
            page = self._page_for_kind(kind)
            buttons = {b.text(): b for b in page.findChildren(QPushButton)}
            buttons["Export PDF"].click()
            buttons["Export CSV"].click()
        self.assertEqual(calls, [
            ("pdf", "income"), ("csv", "income"),
            ("pdf", "expenses"), ("csv", "expenses"),
            ("pdf", "wages"), ("csv", "wages"),
        ])

    def test_tab_exports_respect_period_and_search_filters(self):
        self.win.filter_boxes["income"].setCurrentIndex(2)  # Q2 Oct-Dec
        self.win.search_boxes["income"].setText("Consulting")
        self.win.records["income"].filter_btn.setChecked(True)  # Filter: hide other rows
        self.app.processEvents()

        csv_path = self._path_for("income_filtered.csv")
        self.win._export_table_csv("income")
        with open(csv_path, newline="", encoding="utf-8") as f:
            rows = list(csv.reader(f))
        with open(csv_path, encoding="utf-8") as f:
            csv_text = f.read()
        self.assertEqual(rows[0], reports.INCOME_HEAD)
        self.assertEqual(len(rows), 3)  # header + one matching row + totals
        self.assertEqual(rows[1][0], "5 Nov 2024")
        self.assertEqual(rows[1][1], "Consulting")
        self.assertEqual(rows[1][5], "500.00")
        self.assertEqual(rows[-1][0], "Totals")
        self.assertEqual(rows[-1][5], "500.00")
        self.assertNotIn("alpha q1", csv_text)
        self.assertNotIn("Q2 Only", csv_text)

        pdf_path = self._path_for("income_filtered.pdf")
        self.win._export_table_pdf("income")
        text = pdf_text(pdf_path)
        self.assertIn("Income Transactions 2024-2025", text)
        self.assertIn("Consulting", text)
        self.assertIn("5 Nov 2024", text)
        self.assertIn("Totals", text)
        self.assertIn("Page 1 of 1", text)
        self.assertNotIn("16 Aug 2024", text)
        self.assertNotIn("Q2 Only", text)

    def test_reports_detail_views_exports_and_summary_still_work(self):
        self.win._set_report_kind("income_transactions")
        self.app.processEvents()
        self.assertIn("Income Transactions 2024-2025",
                      self.win.report_title.text())
        table = self.win.report_table
        self.assertEqual(table.columnCount(), len(reports.INCOME_HEAD))
        headers = [table.horizontalHeaderItem(i).text()
                   for i in range(table.columnCount())]
        self.assertEqual(headers, reports.INCOME_HEAD)
        last = table.rowCount() - 1
        self.assertEqual(table.item(last, 0).text(), "Totals")
        self.assertEqual(table.item(last, 5).text(), "2,010.00")

        csv_path = self._path_for("report_detail.csv")
        self.win._export_report_csv()
        with open(csv_path, newline="", encoding="utf-8") as f:
            rows = list(csv.reader(f))
        self.assertEqual(rows[0], reports.INCOME_HEAD)
        self.assertEqual(rows[-1][0], "Totals")
        self.assertEqual(rows[-1][5], "2,010.00")

        pdf_path = self._path_for("report_detail.pdf")
        self.win._export_report_pdf()
        text = pdf_text(pdf_path)
        self.assertIn("Income Transactions 2024-2025", text)
        self.assertIn("Test Co", text)
        self.assertIn("Totals", text)
        self.assertIn("Page 1 of", text)

        tsv_path = self._path_for("report_detail.tsv")
        self.win._export_report_tsv()
        with open(tsv_path, encoding="utf-8") as f:
            self.assertEqual(f.read().splitlines()[0].split("\t"), reports.INCOME_HEAD)

        html_path = self._path_for("report_detail.html")
        self.win._export_report_html()
        with open(html_path, encoding="utf-8") as f:
            html = f.read()
        self.assertIn("Income with GST", html)
        self.assertIn("Totals", html)

        # Existing summary report and export still work and hide unused rows.
        self.win._set_report_kind("income")
        self.app.processEvents()
        self.assertNotIn("Unused Income", [
            self.win.report_table.item(i, 0).text()
            for i in range(self.win.report_table.rowCount())
        ])
        summary_csv = self._path_for("report_summary.csv")
        self.win._export_report_csv()
        with open(summary_csv, encoding="utf-8") as f:
            summary_text = f.read()
        self.assertIn("Consulting", summary_text)
        self.assertNotIn("Unused Income", summary_text)
        summary_pdf = self._path_for("report_summary.pdf")
        self.win._export_report_pdf()
        self.assertIn("Page 1 of", pdf_text(summary_pdf))

    def test_full_export_removed_and_tsv_added(self):
        self.assertFalse(hasattr(self.win, "full_export_btn"))
        self.assertFalse(hasattr(self.win, "_export_full_pdf"))
        self.assertFalse(hasattr(self.win, "_export_full_csv"))
        labels = [b.text() for b in self.win.findChildren(QPushButton)]
        self.assertFalse(any("full" in label.lower() for label in labels), labels)

        self.win._set_report_kind("income")
        self.app.processEvents()
        tsv_path = self._path_for("report_summary.tsv")
        self.win._export_report_tsv()
        with open(tsv_path, encoding="utf-8") as f:
            tsv_lines = f.read().splitlines()
        self.assertEqual(tsv_lines[0].split("\t")[0], "Income Category")
        self.assertTrue(any(line.startswith("Consulting\t") for line in tsv_lines))
        self.assertNotIn("Unused Income", "\n".join(tsv_lines))

        self.win._set_report_kind("income_transactions")
        self.app.processEvents()
        tsv_detail = self._path_for("report_detail.tsv")
        self.win._export_report_tsv()
        with open(tsv_detail, encoding="utf-8") as f:
            detail_lines = f.read().splitlines()
        self.assertEqual(detail_lines[0].split("\t"), reports.INCOME_HEAD)
        self.assertTrue(detail_lines[-1].startswith("Totals\t"))
        self.assertEqual(detail_lines[-1].split("\t")[5], "2,010.00")

    def test_bas_exports_still_work(self):
        pdf_path = self._path_for("bas.pdf")
        self.win._export_bas_pdf()
        with open(pdf_path, "rb") as f:
            self.assertTrue(f.read(5) == b"%PDF-")
        html_path = self._path_for("bas.html")
        self.win._export_bas_html()
        with open(html_path, encoding="utf-8") as f:
            html = f.read()
        self.assertIn("BAS - Test Co", html)


if __name__ == "__main__":
    unittest.main()
