#!/usr/bin/env python3
"""Regenerate the README screenshots from the demo data set.

    ~/.local/share/openausbas-build/venv/bin/python tools/make_screenshots.py

Writes PNGs into docs/screenshots/. Run it with the build virtualenv: the UI
grabs need PyQt6, and rendering the exported files needs poppler (pdftoppm)
plus Chromium.
The UI is rendered offscreen, so no window manager is involved and the grabs
are the same size on any machine.
"""
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "docs", "screenshots")
DEMO = os.path.join(ROOT, "build", "demo", "OpenAusBAS.qbs")
EXPORTS = os.path.join(ROOT, "build", "demo", "exports")

sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))

os.environ["QT_QPA_PLATFORM"] = "offscreen"        # headless, deterministic size
os.environ["OPEN_AUS_BAS_HOME"] = os.path.join(ROOT, "build", "demo")

from PyQt6.QtCore import QDate  # noqa: E402
from PyQt6.QtWidgets import QApplication, QDateEdit  # noqa: E402

from open_ausbas import gui_qt  # noqa: E402
import make_demo  # noqa: E402

SAFETY_TEXT = ("All OpenAusBAS files stay in ~/Documents/OpenAusBAS  |  "
               "backups go to backups/ before the first change.")


def ensure_demo():
    if not os.path.exists(DEMO):
        make_demo.build_data(DEMO)
    return DEMO


def shot(widget, name):
    path = os.path.join(OUT, name)
    if not widget.grab().save(path):
        raise SystemExit(f"could not write {path}")
    print("wrote", os.path.relpath(path, ROOT))


def gui_shots(app):
    win = gui_qt.App(ensure_demo())
    win.resize(1400, 820)
    win.show()
    app.processEvents()
    win.safety.setText(SAFETY_TEXT)
    demo_day = QDate(2025, 3, 19)
    for i in range(win.tabs.count()):
        for widget in win.tabs.widget(i).findChildren(QDateEdit):
            widget.setDate(demo_day)      # a date inside the demo year

    tabs = {win.tabs.tabText(i): i for i in range(win.tabs.count())}

    def show(title):
        win.tabs.setCurrentIndex(tabs[title])
        app.processEvents()
        app.processEvents()

    show("Income")
    shot(win, "income.png")

    show("Expenses")
    shot(win, "expenses.png")

    show("Wages")
    shot(win, "wages.png")

    show("BAS")
    win.period.setCurrentIndex(2)          # Q2 Oct-Dec: export sale + capital buy
    app.processEvents()
    shot(win, "bas.png")

    show("Reports")
    win._set_report_kind("pl")             # profit and loss
    win._set_report_period("annual")
    app.processEvents()
    shot(win, "reports-pl.png")

    show("Categories")
    shot(win, "categories.png")

    cats = [{"category": "Wholesale Beans", "category_type": "INCOME"}]
    dlg = gui_qt.TransactionDialog(
        "income", cats,
        row={"entry_date": "2025-03-19", "income_category": "Wholesale Beans",
             "income_type": "Income with GST", "amount": 5840.0,
             "notes": "Wholesale order - The Anchor Cafe"},
        parent=win)
    dlg.show()
    app.processEvents()
    dlg.grab().save(os.path.join(OUT, "transaction-dialog.png"))
    print("wrote docs/screenshots/transaction-dialog.png")
    dlg.close()


def exports():
    if os.path.isdir(EXPORTS):
        shutil.rmtree(EXPORTS)
    env = dict(os.environ)
    subprocess.run([sys.executable, "-m", "open_ausbas.cli", "export", DEMO,
                    "--out", EXPORTS, "--year", "2025"],
                   cwd=ROOT, env=env, check=True,
                   stdout=subprocess.DEVNULL)
    return EXPORTS


def render_exports(export_dir):
    pdf = os.path.join(export_dir, "2024-25_bas.pdf")
    html = os.path.join(export_dir, "2024-25_bas.html")

    if shutil.which("pdftoppm"):
        tmp = tempfile.mkdtemp(prefix="oab-shot-")
        try:
            subprocess.run(["pdftoppm", "-png", "-r", "120", "-f", "1", "-l", "1",
                            pdf, os.path.join(tmp, "page")], check=True)
            page = [os.path.join(tmp, f) for f in sorted(os.listdir(tmp))][0]
            out = os.path.join(OUT, "export-bas-pdf.png")
            if shutil.which("magick"):
                # keep just the written part of the A4 page
                size = subprocess.run(["magick", "identify", "-format", "%w %h", page],
                                      capture_output=True, text=True, check=True).stdout
                width, height = (int(v) for v in size.split())
                subprocess.run(["magick", page, "-crop", f"{width}x{min(height, 790)}+0+0",
                                "+repage", "-bordercolor", "#e7e2d8",
                                "-border", "16", out], check=True)
            else:
                shutil.copy2(page, out)
            print("wrote docs/screenshots/export-bas-pdf.png")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    else:
        print("pdftoppm not found: skipping export-bas-pdf.png")

    browser = next((b for b in ("chromium", "chromium-browser", "google-chrome",
                                "google-chrome-stable") if shutil.which(b)), None)
    if browser:
        out = os.path.join(OUT, "export-bas-html.png")
        subprocess.run([browser, "--headless=new", "--disable-gpu", "--no-sandbox",
                        "--hide-scrollbars", "--force-device-scale-factor=1",
                        "--window-size=1000,530", f"--screenshot={out}",
                        "file://" + html], check=False,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if os.path.exists(out) and shutil.which("magick"):
            subprocess.run(["magick", out, "-bordercolor", "#e7e2d8",
                            "-border", "16", out], check=True)
        if os.path.exists(out):
            print("wrote docs/screenshots/export-bas-html.png")
    else:
        print("no Chromium found: skipping export-bas-html.png")


def optimize():
    if not shutil.which("magick"):
        return
    for name in os.listdir(OUT):
        if name.endswith(".png"):
            path = os.path.join(OUT, name)
            subprocess.run(["magick", path, "-strip", path], check=False)


def main():
    os.makedirs(OUT, exist_ok=True)
    app = QApplication(sys.argv)
    gui_shots(app)
    export_dir = exports()
    render_exports(export_dir)
    optimize()
    print("\nScreenshots in docs/screenshots/ — all data is invented demo data.")


if __name__ == "__main__":
    main()
