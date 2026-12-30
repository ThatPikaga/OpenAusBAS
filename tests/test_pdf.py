import os
import re
import shutil
import struct
import subprocess
import tempfile
import unittest
import zlib

from open_ausbas import __app_name__, __version__, pdf
from open_ausbas import bas as bas_mod
from open_ausbas.db import Worksheet

PDFTOTEXT = shutil.which("pdftotext")
PDFINFO = shutil.which("pdfinfo")
URL = "https://github.com/ThatPikaga/OpenAusBAS"


def page_streams(path):
    """Decoded page content streams, one per page, in page order.

    Image XObjects are skipped; they are not page content.
    """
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


def page_dicts(raw):
    """Page dictionaries (not the Pages tree) of a PDF given as latin-1 text."""
    return re.findall(r"<< /Type /Page /.*?\nendobj", raw, re.S)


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
        # Cells are rectangles; the only free-standing rule is the shared footer's.
        self.assertIn(" re ", text)
        self.assertEqual(text.count(" l S"), 1)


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
        # G1 is stored GST-inclusive, so the answer is Yes.
        self.assertTrue(_shown(text, "Yes"))
        self.assertFalse(_shown(text, "No"))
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
        # G1 is stored GST-inclusive, so the answer is Yes.
        self.assertTrue(_shown(text, "Yes"))
        self.assertFalse(_shown(text, "No"))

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


def _png_chunk(kind, body):
    return struct.pack(">I", len(body)) + kind + body + \
        struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)


def _paeth(a, b, c):
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    return a if pa <= pb and pa <= pc else (b if pb <= pc else c)


def _encode_png(width, height, color, depth, rows, palette=None, trns=None,
                filters=(0, 1, 2, 3, 4)):
    """Build a PNG from packed scanlines, cycling through the given filter types."""
    channels = pdf._PNG_CHANNELS[color]
    stride = (width * channels * depth + 7) // 8
    bpp = max(1, channels * depth // 8)
    raw = bytearray()
    prev = bytes(stride)
    for y, row in enumerate(rows):
        ftype = filters[y % len(filters)]
        raw.append(ftype)
        for i in range(stride):
            a = row[i - bpp] if i >= bpp else 0
            b = prev[i]
            c = prev[i - bpp] if i >= bpp else 0
            pred = {0: 0, 1: a, 2: b, 3: (a + b) // 2, 4: _paeth(a, b, c)}[ftype]
            raw.append((row[i] - pred) & 0xFF)
        prev = row
    chunks = _png_chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, depth, color, 0, 0, 0))
    if palette is not None:
        chunks += _png_chunk(b"PLTE", palette)
    if trns is not None:
        chunks += _png_chunk(b"tRNS", trns)
    chunks += _png_chunk(b"IDAT", zlib.compress(bytes(raw)))
    chunks += _png_chunk(b"IEND", b"")
    return pdf._PNG_SIG + chunks


def _icon_path():
    return os.path.join(os.path.dirname(pdf.__file__), "assets", "icon_128.png")


class TestPngDecoder(unittest.TestCase):
    def test_app_icon_decodes_with_transparency(self):
        with open(_icon_path(), "rb") as f:
            img = pdf.decode_png(f.read())
        self.assertEqual((img.width, img.height), (128, 128))
        self.assertEqual(len(img.rgb), 128 * 128 * 3)
        self.assertIsNotNone(img.alpha)
        self.assertEqual(len(img.alpha), 128 * 128)
        self.assertEqual(img.alpha[0], 0)            # rounded corner is transparent
        self.assertEqual(max(img.alpha), 255)
        self.assertIs(pdf.brand_icon(), pdf.brand_icon())  # decoded once

    def test_rgba_all_five_filters(self):
        w, h = 5, 4
        px = [[(x * 40 + y, 255 - x * 20 - y, (x * 37 + y * 11) % 256, (x * 61 + y * 17) % 256)
               for x in range(w)] for y in range(h)]
        rows = [bytes(v for p in line for v in p) for line in px]
        img = pdf.decode_png(_encode_png(w, h, 6, 8, rows))
        self.assertEqual(img.rgb, bytes(v for line in px for p in line for v in p[:3]))
        self.assertEqual(img.alpha, bytes(p[3] for line in px for p in line))

    def test_rgb_without_alpha_has_no_soft_mask(self):
        rows = [bytes([10, 20, 30, 40, 50, 60]), bytes([70, 80, 90, 100, 110, 120])]
        img = pdf.decode_png(_encode_png(2, 2, 2, 8, rows))
        self.assertEqual(img.rgb, bytes([10, 20, 30, 40, 50, 60, 70, 80, 90, 100, 110, 120]))
        self.assertIsNone(img.alpha)

    def test_gray_one_bit_and_colour_key(self):
        # 8 pixels per row, bits 1 0 1 1 0 0 0 1 -> 255 0 255 255 0 0 0 255
        rows = [bytes([0b10110001])]
        img = pdf.decode_png(_encode_png(8, 1, 0, 1, rows))
        self.assertEqual(list(img.rgb[::3]), [255, 0, 255, 255, 0, 0, 0, 255])
        # 8-bit gray with a colour key (tRNS) value 7 -> those pixels transparent.
        rows = [bytes([7, 8, 7])]
        img = pdf.decode_png(_encode_png(3, 1, 0, 8, rows, trns=struct.pack(">H", 7)))
        self.assertEqual(list(img.alpha), [0, 255, 0])

    def test_gray_alpha_sixteen_bit(self):
        rows = [bytes([0x80, 0x01, 0x00, 0xFF, 0xFF, 0x00, 0x00, 0x40])]
        img = pdf.decode_png(_encode_png(2, 1, 4, 16, rows))
        self.assertEqual(img.rgb, bytes([0x80] * 3 + [0xFF] * 3))
        self.assertEqual(img.alpha, bytes([0x00, 0x00]))

    def test_palette_with_per_entry_alpha(self):
        palette = bytes([255, 0, 0, 0, 255, 0, 0, 0, 255, 9, 9, 9])
        rows = [bytes([0b00011011])]           # indices 0, 1, 2, 3 at 2 bits each
        img = pdf.decode_png(_encode_png(4, 1, 3, 2, rows, palette=palette,
                                         trns=bytes([0, 128])))
        self.assertEqual(img.rgb, bytes([255, 0, 0, 0, 255, 0, 0, 0, 255, 9, 9, 9]))
        self.assertEqual(img.alpha, bytes([0, 128, 255, 255]))

    def test_rgb_sixteen_bit_keeps_high_byte(self):
        rows = [bytes([0xAB, 0x12, 0xCD, 0x34, 0xEF, 0x56])]
        img = pdf.decode_png(_encode_png(1, 1, 2, 16, rows))
        self.assertEqual(img.rgb, bytes([0xAB, 0xCD, 0xEF]))

    def test_rejects_non_png_bad_crc_and_interlace(self):
        with self.assertRaises(ValueError):
            pdf.decode_png(b"GIF89a....")
        good = _encode_png(1, 1, 2, 8, [bytes([1, 2, 3])])
        broken = bytearray(good)
        broken[-16] ^= 0xFF                      # damage the IDAT payload
        with self.assertRaises(ValueError):
            pdf.decode_png(bytes(broken))
        interlaced = bytearray(good)
        ihdr = interlaced.index(b"IHDR")
        head = bytearray(interlaced[ihdr + 4:ihdr + 4 + 13])
        head[12] = 1                             # interlace flag
        interlaced[ihdr + 4:ihdr + 4 + 13] = head
        crc = struct.pack(">I", zlib.crc32(bytes(interlaced[ihdr:ihdr + 17])) & 0xFFFFFFFF)
        interlaced[ihdr + 17:ihdr + 21] = crc
        with self.assertRaises(ValueError):
            pdf.decode_png(bytes(interlaced))


def _image_objects(raw):
    """(dict text, decoded samples) for every image XObject or soft mask."""
    found = []
    for head, stream in re.findall(rb"obj\n(<<[^\n]*Subtype /Image.*?>>)\nstream\n(.*?)\nendstream",
                                   raw, re.S):
        found.append((head.decode("latin-1"), zlib.decompress(stream)))
    return found


class TestImageEmbedding(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(lambda: shutil.rmtree(self.tmp, ignore_errors=True))
        self.path = os.path.join(self.tmp, "img.pdf")

    def _write(self, doc):
        doc.save(self.path)
        with open(self.path, "rb") as f:
            return f.read().decode("latin-1")

    def test_one_shared_image_object_is_referenced_on_every_page(self):
        doc = pdf.PDF()
        icon = pdf.brand_icon()
        for _ in range(3):
            doc.new_page()
            doc.image(42, 100, 34, 34, icon)
            doc.image(200, 300, 34, 34, _icon_copy())
        raw = self._write(doc)
        self.assertEqual(len(doc.images), 1)           # same pixels: one object
        images = _image_objects(raw.encode("latin-1"))
        self.assertEqual(len(images), 2)               # the image and its /SMask
        image_head, samples = images[0]
        self.assertIn("/Subtype /Image", image_head)
        self.assertIn("/Width 128 /Height 128", image_head)
        self.assertIn("/ColorSpace /DeviceRGB", image_head)
        self.assertIn("/SMask", image_head)
        self.assertEqual(len(samples), 128 * 128 * 3)
        self.assertIn("/SMask ", image_head)
        self.assertIn("/ColorSpace /DeviceGray", images[1][0])
        pages = page_dicts(raw)
        self.assertEqual(len(pages), 3)
        for page in pages:
            self.assertRegex(page, r"/XObject << /Im1 \d+ 0 R >>")
        for content in page_streams(self.path):
            self.assertEqual(content.count("/Im1 Do"), 2)

    def test_opaque_image_has_no_soft_mask(self):
        doc = pdf.PDF()
        doc.new_page()
        rgb = pdf.PNGImage(2, 1, bytes([255, 0, 0, 0, 0, 255]))
        doc.image(10, 10, 20, 10, rgb)
        raw = self._write(doc)
        self.assertNotIn("/SMask", raw)
        (head, samples), = _image_objects(raw.encode("latin-1"))
        self.assertIn("/Width 2 /Height 1", head)
        self.assertEqual(samples, bytes([255, 0, 0, 0, 0, 255]))
        self.assertIn("q 20.00 0 0 10.00 10.00 ", _content(self.path))

    def test_image_placement_uses_top_origin(self):
        doc = pdf.PDF(300, 400)
        doc.new_page()
        doc.image(5, 50, 40, 30, pdf.PNGImage(1, 1, bytes(3)))
        self._write(doc)
        self.assertIn("q 40.00 0 0 30.00 5.00 320.00 cm /Im1 Do Q", _content(self.path))

    def test_saved_image_is_a_valid_flate_stream_of_the_right_length(self):
        doc = pdf.PDF()
        doc.new_page()
        doc.image(0, 0, 10, 10, pdf.brand_icon())
        raw = self._write(doc)
        for m in re.finditer(rb"/Length (\d+) >>\nstream\n", raw.encode("latin-1")):
            start = m.end()
            length = int(m.group(1))
            self.assertEqual(raw.encode("latin-1")[start + length:start + length + 10],
                             b"\nendstream")
        self.assertLess(len(raw), 40 * 1024)  # icon embedded once, compressed

    def test_pages_without_images_have_no_xobject_resources(self):
        doc = pdf.PDF()
        doc.new_page()
        raw = self._write(doc)
        self.assertNotIn("/XObject", raw)


def _icon_copy():
    """A separately decoded copy of the icon (same pixels, different object)."""
    with open(_icon_path(), "rb") as f:
        return pdf.decode_png(f.read())


def _content(path):
    return "\n".join(page_streams(path))


def _labels(content):
    """Text drawn by the content stream, unescaped."""
    out = []
    for m in re.finditer(r"\((.*?)\) Tj", content):
        out.append(re.sub(r"\\(.)", r"\1", m.group(1)))
    return out


def _squash(s):
    return re.sub(r"\s+", "", s)


class TestSharedFooterBranding(unittest.TestCase):
    """Every export carries the same OpenAusBAS branding block on every page."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(lambda: shutil.rmtree(self.tmp, ignore_errors=True))
        self.path = os.path.join(self.tmp, "brand.pdf")

    def _check(self, path, title):
        with open(path, "rb") as f:
            raw = f.read().decode("latin-1")
        contents = page_streams(path)
        pages = page_dicts(raw)
        self.assertEqual(len(pages), len(contents))
        self.assertGreater(len(contents), 0)
        # One icon object plus its soft mask for the whole document.
        self.assertEqual(raw.count("/Subtype /Image"), 2)
        for i, (page, content) in enumerate(zip(pages, contents), start=1):
            self.assertRegex(page, r"/XObject << /Im1 \d+ 0 R >>")
            self.assertIn("/Im1 Do", content, f"icon missing on page {i}")
            self.assertIn(f"({__app_name__} version {__version__}) Tj", content)
            self.assertIn(f"({URL}) Tj", content)
            self.assertIn(f"({__app_name__}) Tj", content)
            self.assertRegex(content, r"\((\w+day), \w+ \d{1,2}, \d{4} \d{1,2}:\d{2} [AP]M\) Tj")
            self.assertIn(f"Page {i} of {len(contents)}", content)
            self.assertIn(f"({title}) Tj", content)
            self.assertIn("/Im1 Do", content)
            self._icon_left_of_text(content)
            self._clear_of_footer(content, title, len(contents), i)
        return raw, contents

    def _icon_left_of_text(self, content):
        m = re.search(r"q ([\d.]+) 0 0 ([\d.]+) ([\d.-]+) ([\d.-]+) cm /Im1 Do Q", content)
        t = re.search(r"1 0 0 1 ([\d.-]+) ([\d.-]+) Tm \(OpenAusBAS version", content)
        self.assertIsNotNone(m)
        self.assertIsNotNone(t)
        w, h, ix, iy = (float(v) for v in m.groups())
        tx, ty = float(t.group(1)), float(t.group(2))
        self.assertLess(ix + w, tx, "icon must sit left of the branding text")
        self.assertLessEqual(iy, ty)
        self.assertLessEqual(ty, iy + h)            # text aligned with the icon

    def _clear_of_footer(self, content, title, n_pages, page_no):
        """Nothing but the footer is drawn below the footer rule."""
        rule = pdf.FOOTER_RULE
        footer = {f"{__app_name__}", f"{__app_name__} version {__version__}", URL,
                  title, f"Page {page_no} of {n_pages}"}
        for m in re.finditer(r"1 0 0 1 ([\d.-]+) ([\d.-]+) Tm \((.*?)\) Tj", content):
            y, label = float(m.group(2)), m.group(3)
            if y < rule:
                self.assertTrue(label in footer or re.match(r"\w+day, ", label),
                                f"text below footer rule: {label!r}")
        for m in re.finditer(r"([\d.-]+) ([\d.-]+) ([\d.-]+) ([\d.-]+) re", content):
            self.assertGreaterEqual(float(m.group(2)), rule - 0.01)
        for m in re.finditer(r"([\d.-]+) ([\d.-]+) m ([\d.-]+) ([\d.-]+) l S", content):
            self.assertGreaterEqual(float(m.group(2)), rule - 0.01)

    def _pdftotext(self, path):
        if not PDFTOTEXT:
            self.skipTest("pdftotext not installed")
        out = subprocess.run([PDFTOTEXT, "-layout", path, "-"], capture_output=True,
                             text=True, check=True).stdout
        return out

    def test_table_report_every_page_is_branded(self):
        rows = [[f"Row {i}", f"Supplier {i} with a longer description text", f"{i}.00"]
                for i in range(160)]
        pdf.table_pdf("Brand table", "Sub", ["Label", "Description", "Amount"], rows,
                      self.path, widths=[2, 4, 1], right_cols={2})
        raw, contents = self._check(self.path, "Brand table")
        self.assertGreater(len(contents), 2)
        # Text is extractable and nothing vanishes from the content.
        extracted = self._pdftotext(self.path)
        for label in _labels(_content(self.path)):
            self.assertIn(_squash(label), _squash(extracted), label)
        pages = extracted.split("\f")
        for i, page in enumerate(pages[:len(contents)], start=1):
            self.assertIn(f"{__app_name__} version {__version__}", page)
            self.assertIn(URL, page)
            self.assertIn(f"Page {i} of {len(contents)}", page)

    def test_detail_report_is_branded(self):
        rows = [["16 Aug 2024", "1,100.00"], ["Totals", "1,100.00"]]
        pdf.detail_pdf("Income Transactions 2024-2025", ["Test Co", "ABN: 51 824 753 556"],
                       ["Date", "Amount"], rows, self.path, [2, 1], right_cols={1},
                       bold_rows={1})
        self._check(self.path, "Income Transactions 2024-2025")

    def test_wide_landscape_report_is_branded_on_landscape_pages(self):
        headers = ["Name"] + [f"M{i}" for i in range(13)]
        rows = [["Wholesale Beans"] + ["$248,323.41"] * 13]
        pdf.table_pdf("Wide", None, headers, rows, self.path, [28] + [12] * 13,
                      right_cols=set(range(1, 14)))
        raw, _contents = self._check(self.path, "Wide")
        self.assertIn("/MediaBox [0 0 842 595]", raw)

    def test_bas_statements_are_branded(self):
        vals = _values()
        for name, quarter in (("annual", None), ("q2", 2)):
            path = os.path.join(self.tmp, name + ".pdf")
            pdf.bas_pdf(_ws(), vals, quarter, path=path)
            self._check(path, f"BAS - Test - FY {_ws().fy} - "
                              f"{bas_mod.QUARTERS[quarter] if quarter else 'Annual summary'}")

    def test_monthly_report_is_branded(self):
        path = os.path.join(self.tmp, "monthly.pdf")
        pdf.monthly_pdf(_ws(), "December", _values(W5=100.0), path)
        self._check(path, f"Monthly BAS - Test - FY {_ws().fy} - December")

    def test_branding_block_is_not_duplicated_in_bas_body(self):
        path = os.path.join(self.tmp, "once.pdf")
        pdf.bas_pdf(_ws(), _values(), 1, path=path)
        text = "".join(page_streams(path))
        self.assertEqual(text.count(f"({__app_name__} version {__version__}) Tj"), 1)

    @unittest.skipUnless(PDFINFO, "pdfinfo not installed")
    def test_output_parses_with_pdfinfo(self):
        rows = [[f"Row {i}", f"{i}.00"] for i in range(120)]
        pdf.table_pdf("Parse", None, ["Label", "Amount"], rows, self.path,
                      widths=[2, 1], right_cols={1})
        out = subprocess.run([PDFINFO, self.path], capture_output=True, text=True,
                             check=True).stdout
        self.assertRegex(out, r"Pages:\s+\d+")
        self.assertIn("Title:", out)
        self.assertNotIn("Syntax Error", out)

    @unittest.skipUnless(PDFTOTEXT, "pdftotext not installed")
    def test_bas_text_survives_extraction(self):
        path = os.path.join(self.tmp, "extract.pdf")
        pdf.bas_pdf(_ws(), _values(), 1, path=path, form="all")
        extracted = self._pdftotext(path)
        self.assertIn(f"{__app_name__} version {__version__}", extracted)
        self.assertIn(URL, extracted)
        for label in _labels(_content(path)):
            self.assertIn(_squash(label), _squash(extracted), label)


if __name__ == "__main__":
    unittest.main()
