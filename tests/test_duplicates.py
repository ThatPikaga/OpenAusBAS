import os
import tempfile
import unittest

from open_ausbas import db as db_mod


class TestDuplicateDetection(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.path = os.path.join(self.tmp, "dups.qbs")
        self.df = db_mod.DataFile(self.path, read_only=False)
        self.ws = self.df.create_worksheet("Duplicates", abn="51824753556",
                                           tax_year=2025)

    def tearDown(self):
        self.df.con.close()

    def add_income(self, date="2024-07-05", category="Consulting",
                   amount=110.0, notes=""):
        return self.df.add_transaction(
            self.ws, "income",
            {"entry_date": date, "income_category": category,
             "income_type": "Income with GST", "amount": amount, "notes": notes})

    def add_expense(self, date="2024-07-06", category="Office Supplies",
                    amount=55.0):
        return self.df.add_transaction(
            self.ws, "expenses",
            {"entry_date": date, "expense_category": category,
             "expense_type": "Non-Capital Expense", "amount": amount,
             "business_use": 100, "notes": ""})

    def add_wage(self, date="2024-07-07", employee="Alex", wage=800.0):
        return self.df.add_transaction(
            self.ws, "wages",
            {"entry_date": date, "employee": employee, "wage": wage,
             "withheld_type": "PAYG Tax Withheld", "withheld": 0,
             "superannuation": 0, "notes": ""})

    def test_income_duplicate_exact_and_normalised(self):
        self.add_income(category="Consulting", amount=110.0)
        dup = self.df.find_duplicate_transaction(
            self.ws, "income",
            {"entry_date": " 2024-07-05 ", "income_category": "  consulting  ",
             "amount": 110.0})
        self.assertIsNotNone(dup)
        self.assertEqual(dup["income_category"], "Consulting")

    def test_income_amount_tolerance(self):
        self.add_income(amount=110.00)
        within = self.df.find_duplicate_transaction(
            self.ws, "income",
            {"entry_date": "2024-07-05", "income_category": "consulting",
             "amount": 110.01})
        self.assertIsNotNone(within)
        outside = self.df.find_duplicate_transaction(
            self.ws, "income",
            {"entry_date": "2024-07-05", "income_category": "consulting",
             "amount": 110.02})
        self.assertIsNone(outside)

    def test_income_mismatches(self):
        self.add_income(date="2024-07-05", category="Consulting", amount=110.0)
        self.assertIsNone(self.df.find_duplicate_transaction(
            self.ws, "income",
            {"entry_date": "2024-07-06", "income_category": "Consulting",
             "amount": 110.0}))
        self.assertIsNone(self.df.find_duplicate_transaction(
            self.ws, "income",
            {"entry_date": "2024-07-05", "income_category": "Sales",
             "amount": 110.0}))
        self.assertIsNone(self.df.find_duplicate_transaction(
            self.ws, "income",
            {"entry_date": "2024-07-05", "income_category": "Consulting",
             "amount": 99.0}))

    def test_income_edit_excludes_self(self):
        rid = self.add_income()
        self.assertIsNone(self.df.find_duplicate_transaction(
            self.ws, "income",
            {"entry_date": "2024-07-05", "income_category": "Consulting",
             "amount": 110.0}, exclude_id=rid))
        rid2 = self.add_income(category=" Other ")
        dup = self.df.find_duplicate_transaction(
            self.ws, "income",
            {"entry_date": "2024-07-05", "income_category": "Consulting",
             "amount": 110.0}, exclude_id=rid2)
        self.assertIsNotNone(dup)
        self.assertEqual(dup["id"], rid)

    def test_expenses_duplicate_and_mismatches(self):
        self.add_expense(category="Office Supplies", amount=55.0)
        dup = self.df.find_duplicate_transaction(
            self.ws, "expenses",
            {"entry_date": "2024-07-06", "expense_category": " office supplies ",
             "amount": 55.005})
        self.assertIsNotNone(dup)
        self.assertIsNone(self.df.find_duplicate_transaction(
            self.ws, "expenses",
            {"entry_date": "2024-07-07", "expense_category": "Office Supplies",
             "amount": 55.0}))
        self.assertIsNone(self.df.find_duplicate_transaction(
            self.ws, "expenses",
            {"entry_date": "2024-07-06", "expense_category": "Travel",
             "amount": 55.0}))
        self.assertIsNone(self.df.find_duplicate_transaction(
            self.ws, "expenses",
            {"entry_date": "2024-07-06", "expense_category": "Office Supplies",
             "amount": 60.0}))
        rid = self.add_expense(category="Travel", amount=20.0)
        self.assertIsNone(self.df.find_duplicate_transaction(
            self.ws, "expenses",
            {"entry_date": "2024-07-06", "expense_category": "Travel",
             "amount": 20.0}, exclude_id=rid))

    def test_wages_duplicate_and_mismatches(self):
        self.add_wage(employee="Alex", wage=800.0)
        dup = self.df.find_duplicate_transaction(
            self.ws, "wages",
            {"entry_date": "2024-07-07", "employee": " alex ", "wage": 800.0})
        self.assertIsNotNone(dup)
        self.assertIsNone(self.df.find_duplicate_transaction(
            self.ws, "wages",
            {"entry_date": "2024-07-08", "employee": "Alex", "wage": 800.0}))
        self.assertIsNone(self.df.find_duplicate_transaction(
            self.ws, "wages",
            {"entry_date": "2024-07-07", "employee": "Sam", "wage": 800.0}))
        self.assertIsNone(self.df.find_duplicate_transaction(
            self.ws, "wages",
            {"entry_date": "2024-07-07", "employee": "Alex", "wage": 900.0}))
        rid = self.add_wage(employee="Sam", wage=900.0)
        self.assertIsNone(self.df.find_duplicate_transaction(
            self.ws, "wages",
            {"entry_date": "2024-07-07", "employee": "Sam", "wage": 900.0},
            exclude_id=rid))

    def test_categories_duplicate_normalised_and_type_scoped(self):
        cid = self.df.add_category(
            self.ws, {"category": " Office Supplies ", "category_type": "EXPENSE",
                      "includes_gst": "Yes", "business_use": 100})
        dup = self.df.find_duplicate_category(
            self.ws, "office supplies", "expense")
        self.assertIsNotNone(dup)
        self.assertEqual(dup["_rowid"], cid)
        # Different category_type is not a duplicate.
        self.assertIsNone(self.df.find_duplicate_category(
            self.ws, "Office Supplies", "INCOME"))
        self.assertIsNone(self.df.find_duplicate_category(
            self.ws, "Travel", "EXPENSE"))
        # Editing the same row excludes itself.
        self.assertIsNone(self.df.find_duplicate_category(
            self.ws, "office supplies", "EXPENSE", exclude_rowid=cid))

    def test_category_edit_exclude_still_finds_other_duplicate(self):
        cid1 = self.df.add_category(
            self.ws, {"category": "Rent", "category_type": "EXPENSE",
                      "includes_gst": "Yes", "business_use": 100})
        cid2 = self.df.add_category(
            self.ws, {"category": " rent ", "category_type": "EXPENSE",
                      "includes_gst": "Yes", "business_use": 100})
        dup = self.df.find_duplicate_category(
            self.ws, "RENT", "EXPENSE", exclude_rowid=cid2)
        self.assertIsNotNone(dup)
        self.assertEqual(dup["_rowid"], cid1)


if __name__ == "__main__":
    unittest.main()
