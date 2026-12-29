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


class TestWorksheetManagement(unittest.TestCase):
    def setUp(self):
        from open_ausbas import paths
        self.tmp = tempfile.mkdtemp()
        self._old_root = paths._ROOT
        paths._ROOT = self.tmp
        self.path = os.path.join(self.tmp, "data", "manage.qbs")
        self.df = db_mod.DataFile(self.path, read_only=False)

    def tearDown(self):
        from open_ausbas import paths
        self.df.con.close()
        paths._ROOT = self._old_root

    def add_category(self, ws, name, ctype="INCOME"):
        return self.df.add_category(
            ws, {"category": name, "category_type": ctype,
                 "includes_gst": "Yes", "business_use": 100})

    def test_worksheets_read_abn_as_string_and_complete_flag(self):
        ws = self.df.create_worksheet("Alpha", abn="51824753556", tax_year=2025)
        loaded = self.df.worksheets()[0]
        self.assertEqual(loaded.abn, "51824753556")
        self.assertIsInstance(loaded.abn, str)
        self.assertFalse(loaded.complete)
        self.df.set_worksheet_complete(loaded, True)
        raw = self.df.con.execute(
            "SELECT complete FROM bas WHERE bas_name = ?", (ws.bas_name,)).fetchone()[0]
        self.assertEqual(raw, "TRUE")
        self.assertTrue(self.df.worksheets()[0].complete)
        self.assertTrue(loaded.complete)
        self.df.set_worksheet_complete(loaded, False)
        raw = self.df.con.execute(
            "SELECT complete FROM bas WHERE bas_name = ?", (ws.bas_name,)).fetchone()[0]
        self.assertEqual(raw, "FALSE")
        self.assertFalse(self.df.worksheets()[0].complete)

    def test_update_worksheet_keeps_tables_and_data(self):
        ws = self.df.create_worksheet("Alpha", abn="51824753556", tax_year=2025)
        rid = self.df.add_transaction(
            ws, "income",
            {"entry_date": "2024-08-01", "income_category": "Sales",
             "income_type": "Income with GST", "amount": 1100.0, "notes": ""})
        old_income_table = self.df._table(ws, "income")
        updated = self.df.update_worksheet(
            ws, business_name="Alpha Renamed", abn="123 456 789 01",
            tax_year=2026, gst=12.5)
        self.assertEqual(updated.bas_name, ws.bas_name)
        self.assertEqual(updated.business_name, "Alpha Renamed")
        self.assertEqual(updated.abn, "123 456 789 01")
        self.assertEqual(updated.tax_year, 2026)
        self.assertEqual(updated.fy, "2025-26")
        self.assertAlmostEqual(updated.gst, 12.5)
        # The underlying tables and rows are untouched.
        self.assertEqual(self.df._table(updated, "income"), old_income_table)
        rows = self.df.transactions(updated, "income")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["id"], rid)
        self.assertEqual(rows[0]["income_category"], "Sales")
        # Partial dict update leaves other fields alone.
        again = self.df.update_worksheet(updated, {"gst": 10.0})
        self.assertEqual(again.business_name, "Alpha Renamed")
        self.assertEqual(again.abn, "123 456 789 01")
        self.assertEqual(again.tax_year, 2026)
        self.assertAlmostEqual(again.gst, 10.0)

    def test_update_worksheet_rejects_duplicate_business_and_year(self):
        first = self.df.create_worksheet("Alpha", abn="51824753556", tax_year=2024)
        self.df.create_worksheet("Alpha", abn="51824753556", tax_year=2025)
        with self.assertRaises(ValueError):
            self.df.update_worksheet(first, tax_year=2025)
        with self.assertRaises(ValueError):
            self.df.update_worksheet(first, business_name="  ")

    def test_duplicate_uses_chosen_source_and_copy_categories_flag(self):
        older = self.df.create_worksheet(
            "Alpha", abn="51824753556", tax_year=2024, copy_categories=False)
        self.add_category(older, "Older Income", "INCOME")
        self.add_category(older, "Older Expense", "EXPENSE")
        self.df.add_transaction(
            older, "income",
            {"entry_date": "2024-08-01", "income_category": "Older Income",
             "income_type": "Income with GST", "amount": 110.0, "notes": ""})
        newer = self.df.create_worksheet(
            "Alpha", abn="51824753556", tax_year=2025, copy_categories=False)
        self.add_category(newer, "Newer Income", "INCOME")

        copied = self.df.duplicate_worksheet(
            older, tax_year=2026, copy_categories=True)
        self.assertEqual(copied.tax_year, 2026)
        self.assertEqual(copied.bas_name, "alpha2026")
        cats = self.df.transactions(copied, "categories")
        names = sorted(c["category"] for c in cats)
        self.assertEqual(names, ["Older Expense", "Older Income"])
        # No transactions are duplicated, only the empty transaction schemas.
        self.assertEqual(self.df.transactions(copied, "income"), [])
        self.assertEqual(self.df.transactions(copied, "expenses"), [])
        self.assertEqual(self.df.transactions(copied, "wages"), [])
        self.assertEqual(len(self.df.transactions(older, "income")), 1)

        empty = self.df.duplicate_worksheet(
            older, tax_year=2027, copy_categories=False)
        self.assertEqual(empty.bas_name, "alpha2027")
        self.assertEqual(self.df.transactions(empty, "categories"), [])
        self.assertEqual(self.df.transactions(empty, "income"), [])

    def test_create_worksheet_explicit_source_for_other_business(self):
        source = self.df.create_worksheet(
            "Alpha", abn="51824753556", tax_year=2025, copy_categories=False)
        self.add_category(source, "Source Cat", "EXPENSE")
        dest = self.df.create_worksheet(
            "Beta", abn="12345678901", tax_year=2025,
            copy_categories=True, source=source)
        self.assertEqual(dest.business_name, "Beta")
        cats = self.df.transactions(dest, "categories")
        self.assertEqual([c["category"] for c in cats], ["Source Cat"])
        self.assertEqual(self.df.transactions(dest, "income"), [])
        raw = self.df.con.execute(
            "SELECT complete FROM bas WHERE bas_name = ?", (dest.bas_name,)).fetchone()[0]
        self.assertEqual(raw, "FALSE")

    def test_delete_worksheet_backs_up_and_drops_tables(self):
        from open_ausbas import paths
        ws = self.df.create_worksheet("Alpha", abn="51824753556", tax_year=2025)
        self.add_category(ws, "Income Cat", "INCOME")
        self.df.delete_worksheet(ws)
        self.assertEqual(self.df.worksheets(), [])
        for kind in db_mod.KINDS:
            self.assertFalse(self.df._has(f"{ws.bas_name}_{kind}"))
        backups = os.listdir(paths.backups_dir())
        self.assertTrue(any(b.endswith(".qbs") for b in backups))


if __name__ == "__main__":
    unittest.main()
