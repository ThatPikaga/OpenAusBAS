import os
import tempfile
import unittest

from open_ausbas import db as db_mod


class TestDataFile(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.path = os.path.join(self.tmp, "t.qbs")
        self.df = db_mod.DataFile(self.path, read_only=False)
        self.ws = self.df.create_worksheet("Test", abn="51824753556", tax_year=2024)
        self.rid = self.df.add_transaction(
            self.ws, "income",
            {"entry_date": "2024-01-01", "income_type": "Income with GST",
             "amount": 1100.0, "notes": ""})

    def tearDown(self):
        self.df.con.close()

    def test_partial_update_keeps_derived(self):
        self.df.update_transaction(self.ws, "income", self.rid, {"notes": "just a note"})
        table = self.df._table(self.ws, "income")
        row = self.df.con.execute(
            f'SELECT * FROM "{table}" WHERE id = ?', (self.rid,)).fetchone()
        self.assertEqual(row["gst"], 100.0)
        self.assertEqual(row["nett_gst"], 1000.0)
        self.assertEqual(row["notes"], "just a note")

    def test_gst_rate_used_in_derive(self):
        self.ws.gst = 15.0
        rid = self.df.add_transaction(
            self.ws, "income",
            {"entry_date": "2024-01-01", "income_type": "Income with GST",
             "amount": 1150.0, "notes": ""})
        table = self.df._table(self.ws, "income")
        row = self.df.con.execute(
            f'SELECT * FROM "{table}" WHERE id = ?', (rid,)).fetchone()
        self.assertAlmostEqual(row["gst"], 150.0, places=2)

    def test_backup_uses_sqlite_snapshot(self):
        from open_ausbas import paths
        old_root = paths._ROOT
        paths._ROOT = self.tmp
        try:
            dest = self.df.backup()
        finally:
            paths._ROOT = old_root
        self.assertTrue(os.path.exists(dest))
        copy = db_mod.sqlite3.connect(dest)
        try:
            self.assertEqual(copy.execute("PRAGMA quick_check").fetchone()[0], "ok")
            self.assertEqual(copy.execute("SELECT COUNT(*) FROM bas").fetchone()[0], 1)
        finally:
            copy.close()

    def test_bad_file_raises_valueerror(self):
        bad = os.path.join(self.tmp, "bad.qbs")
        with open(bad, "w") as f:
            f.write("not a database")
        with self.assertRaises(ValueError):
            db_mod.DataFile(bad, read_only=True)
        with self.assertRaises(ValueError):
            db_mod.DataFile(bad, read_only=False)


if __name__ == "__main__":
    unittest.main()
