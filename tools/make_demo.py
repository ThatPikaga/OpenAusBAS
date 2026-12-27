#!/usr/bin/env python3
"""Create a demo .qbs file with fake but realistic data, for screenshots.

Nothing here is real: the business, ABN, staff and every amount are invented.
The data is deterministic (fixed seed) so screenshots can be regenerated.

    python3 tools/make_demo.py [path]        # default: build/demo/demo.qbs

Then, to refresh the README images:

    python3 tools/make_screenshots.py
"""
import calendar
import os
import random
import sys
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from open_ausbas import paths  # noqa: E402
from open_ausbas.db import DataFile  # noqa: E402

BUSINESS = "Kangaroo Coast Coffee Roasters"
ABN = "12 345 678 901"
TAX_YEAR = 2025               # FY 2024-25
FY_START = date(2024, 7, 1)

INCOME_CATEGORIES = [
    ("Wholesale Beans", "TRUE"),
    ("Cafe Bar Sales", "TRUE"),
    ("Online Orders", "TRUE"),
    ("Export Beans", "FALSE"),
    ("Merch & Tote Bags", "TRUE"),
]
EXPENSE_CATEGORIES = [
    ("Green Beans", "TRUE", 100),
    ("Packaging", "TRUE", 100),
    ("Freight & Couriers", "TRUE", 100),
    ("Roasting Gas", "TRUE", 100),
    ("Rent - Roastery", "TRUE", 100),
    ("Insurance", "TRUE", 100),
    ("Marketing", "TRUE", 100),
    ("Accounting", "TRUE", 100),
    ("Equipment Repairs", "TRUE", 100),
    ("Vehicle", "TRUE", 80),
]
EMPLOYEES = [("Ana Nguyen", 11.5), ("Tom Whitaker", 11.5), ("Priya Raman", 12.0)]


def d(month, day):
    """A date in the demo financial year (month 7..12 = 2024, 1..6 = 2025)."""
    year = 2024 if month >= 7 else 2025
    day = min(day, calendar.monthrange(year, month)[1])   # 29th in February
    return date(year, month, day).isoformat()


def build_data(path):
    rng = random.Random(20250630)
    for p in (path,):
        if os.path.exists(p):
            os.remove(p)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)

    with DataFile(path, read_only=False) as db:
        ws = db.create_worksheet(BUSINESS, ABN, TAX_YEAR, 10.0)

        for name, gst in INCOME_CATEGORIES:
            db.add_category(ws, {"category": name, "category_type": "INCOME",
                                 "includes_gst": gst, "super_percent": 0,
                                 "business_use": 100})
        for name, gst, use in EXPENSE_CATEGORIES:
            db.add_category(ws, {"category": name, "category_type": "EXPENSE",
                                 "includes_gst": gst, "super_percent": 0,
                                 "business_use": use})
        for name, sup in EMPLOYEES:
            db.add_category(ws, {"category": name, "category_type": "EMPLOYEE",
                                 "includes_gst": "FALSE", "super_percent": sup,
                                 "business_use": 100})

        # ---- income ----------------------------------------------------
        for month in range(7, 19):
            m = month if month <= 12 else month - 12
            # wholesale invoices to cafes, twice a month
            for day, lo, hi, note in ((5, 5200, 7400, "Wholesale order"),
                                      (19, 4300, 6800, "Wholesale order")):
                db.add_transaction(ws, "income", {
                    "entry_date": d(m, day), "income_category": "Wholesale Beans",
                    "income_type": "Income with GST", "amount": round(rng.uniform(lo, hi), 2),
                    "notes": note})
            # bar sales collected most weeks
            for day in (8, 15, 22, 29):
                db.add_transaction(ws, "income", {
                    "entry_date": d(m, day), "income_category": "Cafe Bar Sales",
                    "income_type": "Income with GST", "amount": round(rng.uniform(940, 2380), 2),
                    "notes": "Counter takings"})
            # online shop orders
            db.add_transaction(ws, "income", {
                "entry_date": d(m, 12), "income_category": "Online Orders",
                "income_type": "Income with GST", "amount": round(rng.uniform(620, 1980), 2),
                "notes": "Web store payout"})
            # merch, now and then
            if m in (8, 10, 12, 3, 5):
                db.add_transaction(ws, "income", {
                    "entry_date": d(m, 23), "income_category": "Merch & Tote Bags",
                    "income_type": "Income with GST", "amount": round(rng.uniform(180, 460), 2),
                    "notes": "Totes and keep cups"})

        # one GST-free export shipment
        db.add_transaction(ws, "income", {
            "entry_date": d(11, 14), "income_category": "Export Beans",
            "income_type": "Export Income", "amount": 22400.00,
            "notes": "Pallet to Auckland roastery"})

        # ---- expenses --------------------------------------------------
        for month in range(7, 19):
            m = month if month <= 12 else month - 12
            db.add_transaction(ws, "expenses", {
                "entry_date": d(m, 3), "expense_category": "Rent - Roastery",
                "expense_type": "Non-Capital Expense", "amount": 3200.00,
                "business_use": 100, "notes": "Monthly rent"})
            for day, lo, hi in ((7, 2100, 3400), (21, 1800, 3100)):
                db.add_transaction(ws, "expenses", {
                    "entry_date": d(m, day), "expense_category": "Green Beans",
                    "expense_type": "Non-Capital Expense", "amount": round(rng.uniform(lo, hi), 2),
                    "business_use": 100, "notes": "Green bean purchase"})
            db.add_transaction(ws, "expenses", {
                "entry_date": d(m, 10), "expense_category": "Packaging",
                "expense_type": "Non-Capital Expense", "amount": round(rng.uniform(310, 640), 2),
                "business_use": 100, "notes": "Bags, boxes, labels"})
            db.add_transaction(ws, "expenses", {
                "entry_date": d(m, 17), "expense_category": "Freight & Couriers",
                "expense_type": "Non-Capital Expense", "amount": round(rng.uniform(240, 720), 2),
                "business_use": 100, "notes": "Courier account"})
            db.add_transaction(ws, "expenses", {
                "entry_date": d(m, 24), "expense_category": "Roasting Gas",
                "expense_type": "Non-Capital Expense", "amount": round(rng.uniform(180, 340), 2),
                "business_use": 100, "notes": "LPG cylinders"})
            db.add_transaction(ws, "expenses", {
                "entry_date": d(m, 26), "expense_category": "Vehicle",
                "expense_type": "Non-Capital Expense", "amount": round(rng.uniform(210, 380), 2),
                "business_use": 80, "notes": "Fuel and servicing (80% business)"})
            if m in (7, 1):
                db.add_transaction(ws, "expenses", {
                    "entry_date": d(m, 1), "expense_category": "Insurance",
                    "expense_type": "Non-Capital Expense", "amount": 1480.00,
                    "business_use": 100, "notes": "Public liability + contents"})
            if m in (9, 3):
                db.add_transaction(ws, "expenses", {
                    "entry_date": d(m, 15), "expense_category": "Accounting",
                    "expense_type": "Non-Capital Expense", "amount": 660.00,
                    "business_use": 100, "notes": "Quarterly BAS + bookkeeping"})
            if m in (8, 10, 12, 2, 4, 6):
                db.add_transaction(ws, "expenses", {
                    "entry_date": d(m, 19), "expense_category": "Marketing",
                    "expense_type": "Non-Capital Expense", "amount": round(rng.uniform(280, 940), 2),
                    "business_use": 100, "notes": "Socials and local sponsorship"})
            if m in (9, 5):
                db.add_transaction(ws, "expenses", {
                    "entry_date": d(m, 9), "expense_category": "Equipment Repairs",
                    "expense_type": "Non-Capital Expense", "amount": round(rng.uniform(420, 900), 2),
                    "business_use": 100, "notes": "Roaster service"})

        # capital purchase
        db.add_transaction(ws, "expenses", {
            "entry_date": d(10, 22), "expense_category": "Equipment Repairs",
            "expense_type": "Capital Expense", "amount": 2850.00, "business_use": 100,
            "notes": "Second-hand cooling tray"})

        # ---- wages -----------------------------------------------------
        for month in range(7, 19):
            m = month if month <= 12 else month - 12
            for day in (12, 26):
                for name, sup in EMPLOYEES:
                    wage = {"Ana Nguyen": 2650.00, "Tom Whitaker": 2100.00,
                            "Priya Raman": 1850.00}[name] + round(rng.uniform(-40, 60), 2)
                    withheld = {"Ana Nguyen": 512.00, "Tom Whitaker": 355.00,
                                "Priya Raman": 262.00}[name]
                    db.add_transaction(ws, "wages", {
                        "entry_date": d(m, day), "employee": name, "wage": round(wage, 2),
                        "withheld_type": "PAYG Tax Withheld", "withheld": withheld,
                        "superannuation": round(wage * sup / 100.0, 2),
                        "notes": "Fortnightly pay"})

        # ---- BAS extras: PAYG instalments for each quarter -------------
        for quarter in (1, 2, 3, 4):
            db.set_extra(ws, "5A", quarter, {"1": 1180.0, "2": 1240.0,
                                            "3": 1310.0, "4": 1090.0}[str(quarter)])
    return path


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "build", "demo", "demo.qbs")
    os.environ.setdefault("OPEN_AUS_BAS_HOME", os.path.dirname(os.path.abspath(path)))
    build_data(path)
    print("Wrote", path)
    print("Business:", BUSINESS, "| ABN:", ABN, "| FY:", TAX_YEAR - 1, "-", str(TAX_YEAR)[2:])
    print("Rows are all invented demo data.")


if __name__ == "__main__":
    main()
