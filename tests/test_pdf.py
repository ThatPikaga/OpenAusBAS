import os
import re
import shutil
import tempfile
import unittest
import zlib

from open_ausbas import __version__, pdf
from open_ausbas import bas as bas_mod
from open_ausbas.db import Worksheet


def page_streams(path):
    """Decoded content streams, one per page, in page order."""
    with open(path, "rb") as f:
        data = f.read()
    pages = []
    for stream in re.findall(rb"stream\n(.*?)\nendstream", data, re.S):
        try:
            pages.append(zlib.decompress(stream).decode("latin-1", "replace"))
        except zlib.error:
            pages.append(stream.decode("latin-1", "replace"))
    return pages


class TestPDF(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(lambda: shutil.rmtree(self.tmp, ignore_errors=True))
        self.path = os.path.join(self.tmp, "table.pdf")

    def test_large_table_is_compressed_and_has_info(self):
        rows = [[f"2024-01-{i % 28 + 1:02d}", f"{i}.00"] for i in range(100)]
        pdf.table_pdf("Table report", "Subtitle", ["Date", "Amount"], rows,
                      self.path, widths=[2, 1], right_cols={1})
        with open(self.path, "rb") as f:
            data = f.read()
        self.assertTrue(data.startswith(b"%PDF-"))
        self.assertIn(b"/FlateDecode", data)
        self.assertIn(b"/Info", data)
        self.assertLess(len(data), 100 * 1024)
        self.assertIn("Page 1 of", "".join(page_streams(self.path)))

    def test_esc_maps_unicode(self):
        self.assertEqual(pdf._esc("A\u2013B \u2713"), "A-B v")

    def test_wrap_hard_breaks_long_tokens(self):
        lines = pdf._wrap("x" * 30, 10)
        self.assertTrue(all(len(line) <= 10 for line in lines))
        self.assertEqual("".join(lines), "x" * 30)

    def test_text_width_uses_helvetica_metrics(self):
        self.assertAlmostEqual(pdf.text_width("a", 1000), 556)
        self.assertAlmostEqual(pdf.text_width("1,100.00", 10), 38.92)
        self.assertGreater(pdf.text_width("Income", 10, bold=True),
                           pdf.text_width("Income", 10))

    def test_wrap_px_keeps_lines_within_width(self):
        text = "Pallet to Auckland roastery and other long notes " * 3
        lines = pdf._wrap_px(text, 60, 7.5)
        self.assertGreater(len(lines), 1)
        for line in lines:
            self.assertLessEqual(pdf.text_width(line, 7.5), 60 + 0.05)
        self.assertEqual(" ".join(lines).split(), text.split())

    def test_wrap_px_hard_breaks_long_word(self):
        lines = pdf._wrap_px("x" * 40, 30, 7.5)
        self.assertGreater(len(lines), 1)
        self.assertEqual("".join(lines), "x" * 40)

    def test_money_cells_never_wrap(self):
        headers = ["Name", "Amount"]
        rows = [["Consulting", "123,456.78"], ["Office", "9.00"]]
        size, xs, fits = pdf._grid_columns(headers, rows, [1, 1], {1}, 500)
        self.assertTrue(fits)
        amount_w = xs[2] - xs[1] - 2 * pdf._PAD_X
        self.assertGreaterEqual(amount_w + 1e-6, pdf.text_width("123,456.78", size, bold=True))

    def test_grid_shrinks_font_for_many_numeric_columns(self):
        headers = ["Name"] + [f"M{i}" for i in range(13)]
        rows = [["Wholesale Beans"] + ["$12,345.67"] * 13]
        size, xs, fits = pdf._grid_columns(headers, rows, [28] + [12] * 13,
                                           set(range(1, 14)), 523)
        self.assertLess(size, 7.5)
        self.assertFalse(fits)
        self.assertAlmostEqual(xs[-1], 523, places=3)

    def test_wide_summary_switches_to_landscape(self):
        headers = ["Name"] + [f"M{i}" for i in range(13)]
        rows = [["Wholesale Beans"] + ["$248,323.41"] * 13]
        self.assertEqual(pdf._table_page_size(headers, rows, [28] + [12] * 13,
                                              set(range(1, 14))), (842.0, 595.0))
        narrow = [["Date", "Amount"], ["16 Aug 2024", "1,100.00"]]
        self.assertEqual(pdf._table_page_size(narrow[0], narrow[1:], [2, 1], {1}),
                         (595.0, 842.0))

    def test_landscape_table_is_drawn_on_a_landscape_mediabox(self):
        headers = ["Name"] + [f"M{i}" for i in range(13)]
        rows = [["Wholesale Beans"] + ["$248,323.41"] * 13]
        pdf.table_pdf("Wide", None, headers, rows, self.path, [28] + [12] * 13,
                      right_cols=set(range(1, 14)))
        with open(self.path, "rb") as f:
            self.assertIn(b"/MediaBox [0 0 842 595]", f.read())

    def test_footer_reads_page_n_of_m(self):
        rows = [[f"row {i}", f"{i}.00"] for i in range(200)]
        pdf.table_pdf("Footer check", "Sub", ["Label", "Amount"], rows,
                      self.path, widths=[3, 1], right_cols={1})
        pages = page_streams(self.path)
        self.assertGreater(len(pages), 1)
        for i, text in enumerate(pages, start=1):
            self.assertIn(f"Page {i} of {len(pages)}", text)
        self.assertNotIn("Page 1.", "".join(pages))

    def test_pagination_repeats_header_row_on_every_page(self):
        rows = [[f"Row {i}", f"{i}.00", "note"] for i in range(200)]
        pdf.table_pdf("Header check", "Sub", ["Label", "Amount", "Notes"], rows,
                      self.path, widths=[2, 1, 2], right_cols={1})
        pages = page_streams(self.path)
        self.assertGreater(len(pages), 2)
        for text in pages:
            self.assertIn("Label", text)
            self.assertIn("Amount", text)
            self.assertIn("Notes", text)

    def test_bold_rows_draw_totals_with_bold_font(self):
        rows = [["a", "1.00"], ["Totals", "1.00"]]
        pdf.table_pdf("Totals", None, ["Label", "Amount"], rows, self.path,
                      widths=[2, 1], right_cols={1}, bold_rows={1})
        text = "".join(page_streams(self.path))
        self.assertIn("/F2 7.5 Tf", text)
        self.assertIn("(Totals) Tj", text)

    def test_detail_table_totals_row_is_drawn(self):
        rows = [["16 Aug 2024", "1,100.00"], ["Totals", "1,100.00"]]
        pdf.detail_pdf("Income Transactions 2024-2025", ["Test Co", "ABN: 51 824 753 556"],
                       ["Date", "Amount"], rows, self.path, [2, 1], right_cols={1},
                       bold_rows={1})
        text = "".join(page_streams(self.path))
        self.assertIn("Income Transactions 2024-2025", text)
        self.assertIn("Test Co", text)
        self.assertIn("(1,100.00) Tj", text)

    def test_row_separators_are_cell_borders_not_lines_through_text(self):
        rows = [["a", "1.00"], ["b", "2.00"]]
        pdf.table_pdf("Borders", None, ["Label", "Amount"], rows, self.path,
                      widths=[2, 1], right_cols={1})
        text = "".join(page_streams(self.path))
        # Cells are rectangles; no free-standing horizontal rules are drawn in tables.
        self.assertIn(" re ", text)
        self.assertNotIn(" l S", text)


def _ws(tax_year=2027, name="Test", abn="51824753556"):
    return Worksheet(tax_year=tax_year, business_name=name, abn=abn,
                     bas_name="Test_2027", gst=10.0, complete=False)


def _values(**over):
    """A BAS value set with a few non-zero figures (quarter or year)."""
    vals = {k: 0.0 for k in bas_mod.FIELD_KEYS}
    vals.update({"G1": 1100.0, "G11": 220.0, "1A": 100.0, "1B": 20.0,
                 "W1": 800.0, "W2": 100.0, "W5": 100.0, "W4": 0.0, "W3": 0.0,
                 "5A": 300.0, "7C": 12.0, "7D": 5.0, "1C": 55.0, "8A": 467.0,
                 "8B": 25.0, "9": 442.0})
    vals.update(over)
    return vals


def _body(path):
    """All decoded page content, plus the raw file for metadata."""
    with open(path, "rb") as f:
        raw = f.read()
    return "".join(page_streams(path)), raw.decode("latin-1")


def _shown(text, label):
    """True when the statement draws ``label`` as a text run."""
    return f"({pdf._esc(label)}) Tj" in text


class TestBasStatementPDF(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(lambda: shutil.rmtree(self.tmp, ignore_errors=True))

    def _render(self, name, **kwargs):
        path = os.path.join(self.tmp, name + ".pdf")
        quarter = kwargs.pop("quarter", None)
        values = kwargs.pop("values", None) or _values()
        pdf.bas_pdf(_ws(), values, quarter, path=path, **kwargs)
        return _body(path)

    def test_title_header_and_time_period(self):
        text, _raw = self._render("annual")
        self.assertIn("(BUSINESS ACTIVITY STATEMENT) Tj", text)
        self.assertTrue(_shown(text, "Business Name"))
        self.assertTrue(_shown(text, "51 824 753 556"))  # ABN grouped like the examples
        self.assertTrue(_shown(text, "2026 - 2027"))
        self.assertTrue(_shown(text, "Tax Year Summary 2026 - 2027"))

    def test_quarter_time_period_uses_each_quarters_calendar_year(self):
        cases = {1: "Quarter 1 Jul-Sep 2026", 2: "Quarter 2 Oct-Dec 2026",
                 3: "Quarter 3 Jan-Mar 2027", 4: "Quarter 4 Apr-Jun 2027"}
        for q, expected in cases.items():
            text, _raw = self._render(f"q{q}", quarter=q)
            self.assertTrue(_shown(text, expected), expected)
        self.assertEqual(pdf.bas_period_text(_ws(), 2), "Quarter 2 Oct-Dec 2026")

    def test_show_all_has_every_field_from_the_examples(self):
        text, _raw = self._render("all", form="all")
        for label in ("Total Sales", "Export Sales", "Other GST-free Sales",
                      "Capital Purchases", "Non-Capital Purchases",
                      "Annual PAYG income tax", "Total Salary and Wages",
                      "Amount Withheld from W1", "Withheld no ABN Quoted",
                      "Other Amounts Withheld", "GST on sales",
                      "Wine Equalisation Tax", "Luxury Car Tax", "PAYG Tax Withheld",
                      "PAYG Income Tax Instalment", "Fringe Benefits Tax Instalment",
                      "Deferred Company instalment", "Fuel Tax Over Claim",
                      "GST on purchases", "WET Refundable", "LCT Refundable",
                      "Credit from PAYG Variation", "Credit from FBT Variation",
                      "Fuel Tax Credit", "Amount You Owe"):
            self.assertTrue(_shown(text, label), label)
        self.assertTrue(_shown(text, "Does G1 Include GST?"))
        self.assertTrue(_shown(text, "Total Withheld (W2+W4+W3)"))

    def test_w5_is_the_total_withheld_code(self):
        text, _raw = self._render("w5", form="all")
        self.assertTrue(_shown(text, "W5"))
        self.assertFalse(_shown(text, "Total Withheld from W1"))

    def test_form_field_sets_in_the_statement(self):
        # (form, shown labels, hidden labels) - labels are the statement's own.
        cases = {
            "simpler": (["Total Sales", "Annual PAYG income tax", "GST on sales",
                         "GST on purchases"],
                        ["Total Salary and Wages", "Wine Equalisation Tax",
                         "PAYG Income Tax Instalment", "Fuel Tax Over Claim",
                         "Deferred Company instalment", "Fuel Tax Credit"]),
            "D": (["Total Sales", "Annual PAYG income tax"],
                  ["Total Salary and Wages", "Fuel Tax Over Claim"]),
            "A": (["Total Salary and Wages", "PAYG Tax Withheld",
                   "PAYG Income Tax Instalment", "Credit from PAYG Variation",
                   "Deferred Company instalment"],
                  ["Wine Equalisation Tax", "Fuel Tax Over Claim", "Fuel Tax Credit",
                   "Fringe Benefits Tax Instalment"]),
            "C": (["Wine Equalisation Tax", "Fringe Benefits Tax Instalment",
                   "Deferred Company instalment", "Credit from FBT Variation"],
                  ["Fuel Tax Over Claim", "Fuel Tax Credit"]),
            "F": (["Total Salary and Wages", "PAYG Tax Withheld"],
                  ["PAYG Income Tax Instalment", "Fuel Tax Over Claim"]),
            "U": (["PAYG Income Tax Instalment", "Credit from PAYG Variation",
                   "Fuel Tax Over Claim", "Fuel Tax Credit"],
                  ["Wine Equalisation Tax", "Deferred Company instalment",
                   "Fringe Benefits Tax Instalment"]),
            "V": (["Wine Equalisation Tax", "Fringe Benefits Tax Instalment",
                   "Fuel Tax Over Claim", "Fuel Tax Credit", "WET Refundable"],
                  ["Deferred Company instalment"]),
            "W": (["Fuel Tax Over Claim", "Fuel Tax Credit"],
                  ["Total Salary and Wages", "PAYG Tax Withheld",
                   "Wine Equalisation Tax", "Deferred Company instalment"]),
            "X": (["Total Salary and Wages", "PAYG Tax Withheld", "Fuel Tax Over Claim",
                   "Fuel Tax Credit"],
                  ["PAYG Income Tax Instalment", "Credit from PAYG Variation",
                   "Wine Equalisation Tax", "Deferred Company instalment"]),
        }
        for form, (shown, hidden) in cases.items():
            text, _raw = self._render(f"form_{form}", form=form)
            for label in shown:
                self.assertTrue(_shown(text, label), f"{form}: {label}")
            for label in hidden:
                self.assertFalse(_shown(text, label), f"{form}: {label}")
            # Every form keeps the totals and the payment section.
            self.assertTrue(_shown(text, "PAYMENT OR REFUND?"), form)
            self.assertTrue(_shown(text, "Total"), form)

    def test_form_w_has_no_wages_column(self):
        text, _raw = self._render("formw", form="W")
        self.assertNotIn("(WAGES AND WITHHOLDING) Tj", text)
        self.assertTrue(_shown(text, "PAYG INCOME TAX INSTALMENTS"))

    def test_option2_shows_explanation_instead_of_gst_lines(self):
        text, _raw = self._render("opt2", quarter=1, gst_options=[2], payg_set=False)
        self.assertTrue(_shown(text, "Option 2: Calculate GST quarterly, report annually"))
        self.assertTrue(_shown(text, "Make sure you tick Option 2 in the GST section of "
                                     "your BAS form."))
        self.assertTrue(any("annual GST report" in run for run in
                            re.findall(r"\((.*?)\) Tj", text)))
        self.assertFalse(_shown(text, "Total Sales"))
        self.assertFalse(_shown(text, "Does G1 Include GST?"))
        self.assertTrue(_shown(text, "GST on sales"))  # summary cards stay

    def test_option3_is_one_clean_line_with_instalment(self):
        values = _values(G21=250.0, G23=0.0)
        text, _raw = self._render("opt3", quarter=2, values=values, gst_options=[3],
                                  payg_set=False)
        header = "Option 3: Pay GST instalment amount quarterly"
        self.assertEqual(text.count(f"({header}) Tj"), 1)
        self.assertTrue(_shown(text, "GST Instalment"))
        self.assertIn("(G21) Tj", text)
        self.assertFalse(_shown(text, "Total Sales"))
        self.assertFalse(_shown(text, "GST on sales"))
        self.assertTrue(_shown(text, "No PAYG tax instalment option set"))

    def test_option3_lists_varied_amount_and_reason_when_set(self):
        values = _values(G21=0.0, G22=1000.0, G23=450.0, G24=22.0)
        text, _raw = self._render("opt3b", quarter=2, values=values, gst_options=[3])
        self.assertTrue(_shown(text, "Varied GST instalment"))
        self.assertTrue(_shown(text, "Est. GST for year"))
        self.assertTrue(_shown(text, "22 - Current business structure not continuing"))
        self.assertFalse(_shown(text, "22 22 - Current business structure not continuing"))

    def test_payg_line_for_quarters(self):
        # The owe card always has the 5A instalment line; the PAYG column adds a
        # second one only when the quarter has a PAYG instalment option.
        text, _raw = self._render("payg_no", quarter=1, payg_set=False)
        self.assertTrue(_shown(text, "No PAYG tax instalment option set"))
        self.assertEqual(text.count("(PAYG Income Tax Instalment) Tj"), 1)
        text, _raw = self._render("payg_yes", quarter=1, payg_set=True)
        self.assertFalse(_shown(text, "No PAYG tax instalment option set"))
        self.assertEqual(text.count("(PAYG Income Tax Instalment) Tj"), 2)

    def test_payment_section_follows_nine(self):
        text, _raw = self._render("owing", values=_values(**{"9": 442.0}))
        self.assertTrue(_shown(text, "This amount is payable to the ATO"))
        self.assertTrue(_shown(text, "YES"))
        self.assertTrue(_shown(text, "$442.00"))
        text, _raw = self._render("refund", values=_values(**{"9": -70.0, "8A": 0.0,
                                                             "8B": 70.0}))
        self.assertTrue(_shown(text, "This amount is refundable to you from the ATO"))
        self.assertTrue(_shown(text, "$70.00"))

    def test_footer_is_openausbas_branded_with_version_and_github(self):
        text, raw = self._render("footer")
        self.assertTrue(_shown(text, "OpenAusBAS"))
        self.assertTrue(_shown(text, f"OpenAusBAS version {__version__}"))
        self.assertTrue(_shown(text, "https://github.com/ThatPikaga/OpenAusBAS"))
        self.assertNotIn("quickbas", (text + raw).lower())
        self.assertNotIn("reconciliation", text.lower())
        self.assertNotIn("checksum", text.lower())

    def test_no_legacy_reconciliation_or_checksum_blocks(self):
        text, _raw = self._render("clean", quarter=1)
        self.assertFalse(_shown(text, "RECONCILIATION"))
        self.assertFalse(any("ABN checksum" in run for run in
                             re.findall(r"\((.*?)\) Tj", text)))

    def test_bas_pdf_has_no_superannuation_or_reconciliation_block(self):
        text, _raw = self._render("nosuper")
        self.assertNotIn("Superannuation", text)


class TestMonthlyPDF(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(lambda: shutil.rmtree(self.tmp, ignore_errors=True))

    def test_monthly_layout_matches_the_example(self):
        path = os.path.join(self.tmp, "monthly.pdf")
        vals = _values(W5=100.0)
        pdf.monthly_pdf(_ws(), "December", vals, path)
        text, raw = _body(path)
        self.assertTrue(_shown(text, "MONTHLY BAS REPORT"))
        self.assertTrue(_shown(text, "December"))
        self.assertTrue(_shown(text, "GST SUMMARY FOR DECEMBER"))
        self.assertTrue(_shown(text, "WAGES AND WITHHOLDING FOR DECEMBER"))
        for label in ("Total Sales", "Does G1 Include GST?", "Export Sales",
                      "Other GST-free Sales", "Capital Purchases",
                      "Non-Capital Purchases", "GST on Sales", "GST on Purchases",
                      "Total Salary and Wages", "Amount Withheld from W1",
                      "Withheld no ABN Quoted", "Other Amounts Withheld"):
            self.assertTrue(_shown(text, label), label)

    def test_monthly_total_withheld_is_w5_not_w2(self):
        path = os.path.join(self.tmp, "monthly_w5.pdf")
        pdf.monthly_pdf(_ws(), "August", _values(W5=100.0), path)
        text, _raw = _body(path)
        self.assertTrue(_shown(text, "Total Withheld (W2+W4+W3)"))
        self.assertIn("(W5) Tj", text)
        self.assertNotIn("(Total Withheld from W1) Tj", text)
        self.assertTrue(_shown(text, "$100.00"))

    def test_monthly_footer_and_branding(self):
        path = os.path.join(self.tmp, "monthly_footer.pdf")
        pdf.monthly_pdf(_ws(), "July", _values(), path)
        text, raw = _body(path)
        self.assertTrue(_shown(text, f"OpenAusBAS version {__version__}"))
        self.assertTrue(_shown(text, "https://github.com/ThatPikaga/OpenAusBAS"))
        self.assertNotIn("quickbas", (text + raw).lower())
        self.assertTrue(_shown(text, "Page 1 of 1"))


if __name__ == "__main__":
    unittest.main()
