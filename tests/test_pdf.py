import os
import re
import tempfile
import unittest
import zlib

from open_ausbas import pdf


class TestPDF(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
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
        decoded = b""
        for stream in re.findall(rb"stream\n(.*?)\nendstream", data, re.S):
            try:
                decoded += zlib.decompress(stream)
            except zlib.error:
                pass
        self.assertIn(b"Page 1 of", decoded)

    def test_esc_maps_unicode(self):
        self.assertEqual(pdf._esc("A\u2013B \u2713"), "A-B v")

    def test_wrap_hard_breaks_long_tokens(self):
        lines = pdf._wrap("x" * 30, 10)
        self.assertTrue(all(len(line) <= 10 for line in lines))
        self.assertEqual("".join(lines), "x" * 30)


if __name__ == "__main__":
    unittest.main()
