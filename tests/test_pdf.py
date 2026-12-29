import os
import re
import shutil
import tempfile
import unittest
import zlib

from open_ausbas import pdf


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


if __name__ == "__main__":
    unittest.main()
