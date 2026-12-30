#!/usr/bin/env python3
"""Regenerate every README screenshot from the demo data set.

    ~/.local/share/openausbas-build/venv/bin/python tools/make_screenshots.py

Writes PNGs into docs/screenshots/ (the Worksheets page, the BAS sheet, the
Income, Expenses and Wages records tabs, Reports, dialogs, exports and the
in-app tutorial overlay). Any PNG left in that folder by an earlier run that
this script no longer writes is removed. Run it with the build virtualenv: the
UI grabs need PySide6, and rendering the exported files needs poppler
(pdftoppm) plus Chromium.

Every image is the same size (1400x820): tabs are captured at that size, and
dialogs and exported documents are centred on the same canvas with a soft
shadow, so the README grid lines up. The UI is rendered offscreen, so no window
manager is involved and the result is identical on any machine.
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
# Isolated settings so screenshots always use the default Classic + Rounded look
# and never depend on (or modify) the developer's own saved preferences.
os.environ["XDG_CONFIG_HOME"] = os.path.join(ROOT, "build", "demo", "config")

import make_demo  # noqa: E402
from PySide6.QtCore import QDate, QRect, Qt  # noqa: E402
from PySide6.QtGui import QColor, QImage, QPainter, QPen  # noqa: E402
from PySide6.QtWidgets import QApplication, QDateEdit  # noqa: E402

from open_ausbas import __app_name__, gui_qt, ui_bas_sheet, ui_tutorial  # noqa: E402
from open_ausbas import bas as bas_mod  # noqa: E402
from open_ausbas import rules as rules_mod  # noqa: E402

CANVAS_W, CANVAS_H = 1400, 820          # every image in the README
FIT_W, FIT_H = 1280, 780                # largest a document may be on the canvas
BG = QColor("#efeae0")
WRITTEN = set()                        # every PNG name this run has written
SAFETY_TEXT = (f"All {__app_name__} files stay in ~/Documents/OpenAusBAS  |  "
               "backups go to backups/ before the first change.")


def ensure_demo():
    if not os.path.exists(DEMO):
        make_demo.build_data(DEMO)
    return DEMO


def _canvas():
    img = QImage(CANVAS_W, CANVAS_H, QImage.Format.Format_RGB32)
    img.fill(BG)
    return img


def _shadow(painter, rect, radius=14):
    for i, alpha in enumerate((16, 12, 9, 5)):
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(0, 0, 0, alpha))
        painter.drawRoundedRect(rect.adjusted(-6 - i * 3, -5 - i * 3,
                                              6 + i * 3, 8 + i * 3),
                                radius, radius)


def save_flat(pixmap, name):
    """A tab grab is already exactly one canvas."""
    path = os.path.join(OUT, name)
    if not pixmap.save(path):
        raise SystemExit(f"could not write {path}")
    WRITTEN.add(name)
    print("wrote", os.path.relpath(path, ROOT))


def save_overlay(backdrop, widget, name, dim=110):
    """Centre a dialog grab on a dimmed copy of the screen it belongs to."""
    canvas = _canvas()
    p = QPainter(canvas)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    if backdrop:
        p.drawImage(QRect(0, 0, CANVAS_W, CANVAS_H), QImage(backdrop))
        p.fillRect(canvas.rect(), QColor(0, 0, 0, dim))

    shot = widget.grab()
    w, h = shot.width(), shot.height()
    x, y = (CANVAS_W - w) // 2, (CANVAS_H - h) // 2
    _shadow(p, QRect(x, y, w, h))
    p.drawPixmap(x, y, shot)
    p.setPen(QPen(QColor(0, 0, 0, 70), 1))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawRect(x - 1, y - 1, w + 2, h + 2)
    p.end()

    path = os.path.join(OUT, name)
    canvas.save(path)
    WRITTEN.add(name)
    print("wrote", os.path.relpath(path, ROOT))


def save_fitted(source, name):
    """Centre a rendered document (PDF page, HTML page) on the canvas."""
    img = QImage(source)
    if img.isNull():
        return False
    img = img.scaled(FIT_W, FIT_H, Qt.AspectRatioMode.KeepAspectRatio,
                     Qt.TransformationMode.SmoothTransformation)
    canvas = _canvas()
    p = QPainter(canvas)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    x, y = (CANVAS_W - img.width()) // 2, (CANVAS_H - img.height()) // 2
    _shadow(p, QRect(x, y, img.width(), img.height()), radius=6)
    p.drawImage(x, y, img)
    p.setPen(QPen(QColor(0, 0, 0, 80), 1))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawRect(x - 1, y - 1, img.width() + 2, img.height() + 2)
    p.end()

    path = os.path.join(OUT, name)
    canvas.save(path)
    WRITTEN.add(name)
    print("wrote", os.path.relpath(path, ROOT))
    return True


def _disable_background_network():
    """Screenshots must never trigger an update prompt or fetch ATO rates."""
    from open_ausbas import gui_qt as gui_mod
    from open_ausbas import rules as rules_mod
    from open_ausbas import ui_update
    ui_update.check_for_updates_on_startup = lambda *a, **k: None
    rules_mod.check_for_update = lambda *a, **k: None
    gui_mod.App._start_update_check = lambda self: None
    gui_mod.App._start_rules_check = lambda self: None


def gui_shots(app):
    _disable_background_network()
    win = gui_qt.App(ensure_demo())
    # README screenshots are always the light theme, whatever this machine uses.
    win.settings.setValue("mode", "light")
    win.settings.setValue("theme", "classic")
    win.settings.setValue("color_theme", "classic")
    win.settings.setValue("layout", "classic")
    win.settings.setValue("ui_style", "rounded")
    # Normal screenshots represent a returning user who already saw the tour;
    # tutorial.png shows the real overlay explicitly below.
    win.settings.setValue(ui_tutorial.TUTORIAL_SEEN_KEY, True)
    win.settings.sync()
    gui_qt.theme.set_theme("light")
    gui_qt.theme.set_color_theme("classic")
    gui_qt.theme.set_layout("classic")
    gui_qt.theme.set_ui_style("rounded")
    win._apply_theme()
    win.resize(CANVAS_W, CANVAS_H)
    win.show()
    app.processEvents()
    win.safety.setText(SAFETY_TEXT)

    demo_day = QDate(2025, 3, 19)
    for i in range(win.tabs.count()):            # dates inside the demo year
        for widget in win.tabs.widget(i).findChildren(QDateEdit):
            # Leave the disabled Repeats Until box blank, as it is when
            # Repeats is Never, instead of overwriting its blank date.
            if widget.isEnabled():
                widget.setDate(demo_day)

    tabs = {win.tabs.tabText(i): i for i in range(win.tabs.count())}
    # The single navigation row must open on Worksheets, far top-left, with
    # the watermark at the far right and no legacy tab bar.
    assert win.nav_order == [
        "Worksheets", "Categories", "Income", "Expenses", "Wages",
        "BAS", "Data Health", "Reports"]
    assert win.tabs.tabText(0) == "Worksheets"
    assert win.tabs.tabBar().isHidden()
    shots = {}

    def show(title):
        win.tabs.setCurrentIndex(tabs[title])
        win._sync_nav_buttons()
        app.processEvents()
        app.processEvents()

    # Capture the redesigned full-page Worksheet Manager in its opening New
    # mode, with the filter set to Show All and the active row selected.
    manager = win.worksheets_tab
    manager.set_mode("new")
    manager.reset_new_form()
    manager.set_hide_completed(False)
    manager.refresh()
    app.processEvents()

    show("BAS")
    win.bas_sheet.period_buttons[2].click()      # Q2: export sale + capital buy
    # Show the finished ATO rate check state without making any network call.
    checked_on = rules_mod.load().get("checked_on")
    win.bas_sheet.rules_check_finished(updated=False, checked_on=checked_on)
    app.processEvents()

    plan = [("BAS", "bas-sheet.png"), ("Categories", "categories.png"),
            ("Worksheets", "worksheets.png"),
            ("Income", "records-income.png"),
            ("Expenses", "records-expenses.png"),
            ("Wages", "records-wages.png")]

    for title, name in plan:
        show(title)
        if title == "Income":
            # Demonstrate the new repeat frequency and interval dropdowns.
            fields = win.entries["income"]
            fields["repeat"].setCurrentText("Weekly")
            fields["every"].setCurrentText("2 Weeks")
            fields["until"].setDate(QDate(2025, 6, 30))
        elif title == "Wages":
            # Show a W4 withholding type and the repeat interval choices.
            fields = win.entries["wages"]
            fields["type"].setCurrentText("Withheld No ABN")
            fields["repeat"].setCurrentText("Monthly")
            fields["every"].setCurrentText("3 Months")
            fields["until"].setDate(QDate(2025, 12, 31))
        app.processEvents()
        shot = win.grab()
        save_flat(shot, name)
        shots[name] = os.path.join(OUT, name)

    show("Reports")
    win._set_report_kind("income_transactions")  # detailed transaction view
    win._set_report_period("quarterly")
    win.pl_period.setCurrentText("Oct-Dec")
    app.processEvents()
    app.processEvents()
    save_flat(win.grab(), "reports.png")
    shots["reports.png"] = os.path.join(OUT, "reports.png")

    # ---- dialogs, each centred on the screen it belongs to --------------
    def monthly_dialog():
        db, ws = win.db, win.ws
        income = db.transactions(ws, "income")
        expenses = db.transactions(ws, "expenses")
        wages = db.transactions(ws, "wages")
        months = bas_mod.monthly(income, expenses, wages, ws.tax_year)
        annual = bas_mod.compute(income, expenses, wages,
                                 db.transactions(ws, "extras"), ws.tax_year, None)
        return ui_bas_sheet.MonthlyDialog(ws, months, annual, parent=win)

    def worksheet_dialog():
        dlg = gui_qt.NewWorksheetDialog(win)
        dlg.business.setText("Kangaroo Coast Coffee Roasters")
        dlg.abn.setText("12 345 678 901")
        dlg.year.setValue(2025)
        dlg.gst.setValue(10.0)
        return dlg

    def category_dialog():
        dlg = gui_qt.CategoryDialog(win)
        dlg.name.setText("Coffee Cart Supplies")
        dlg.buse.setValue(100)
        return dlg

    first_run_box = None

    def first_run_dialog():
        nonlocal first_run_box
        box, _choose, _default, _open, _quit = gui_qt._first_run_box()
        box.setInformativeText(
            "Choose a folder where OpenAusBAS should keep your .qbs data, backups "
            "and exports, or open an existing .qbs file.\n\n"
            "Current folder: ~/Documents/OpenAusBAS")
        first_run_box = box
        return box

    for backdrop, factory, name in [
        ("bas-sheet.png", monthly_dialog, "bas-monthly.png"),
        ("categories.png", category_dialog, "dialog-category.png"),
        ("bas-sheet.png", worksheet_dialog, "dialog-new-worksheet.png"),
        (None, first_run_dialog, "dialog-first-run.png"),
    ]:
        dlg = factory()
        # The monthly table needs its designed size; adjustSize would shrink it.
        if not isinstance(dlg, ui_bas_sheet.MonthlyDialog):
            dlg.adjustSize()
        dlg.show()
        app.processEvents()
        save_overlay(shots[backdrop] if backdrop else None, dlg, name)
        dlg.close()
        app.processEvents()

    # ---- settings dialog (new in 0.5.0): Appearance + Cloud Backup tabs ---
    settings = gui_qt.SettingsDialog(win)
    settings.adjustSize()
    settings.show()
    app.processEvents()
    save_overlay(shots["bas-sheet.png"], settings, "dialog-settings.png")
    settings_tabs = getattr(settings, "tabs", None)
    if settings_tabs is not None:
        cloud_idx = next((i for i in range(settings_tabs.count())
                          if settings_tabs.tabText(i) == "Cloud Backup"), -1)
        if cloud_idx >= 0:
            settings_tabs.setCurrentIndex(cloud_idx)
        app.processEvents()
        settings.adjustSize()
        app.processEvents()
        save_overlay(shots["bas-sheet.png"], settings, "dialog-cloud.png")
    settings.reject()
    app.processEvents()

    # ---- in-app tutorial overlay (real widget over the Worksheets page) ---
    show("Worksheets")                            # manager page behind the tour
    manager.set_mode("new")
    manager.refresh()
    overlay = ui_tutorial.show_tutorial(win, settings=win.settings, mark_seen=False)
    if overlay is not None:
        keys = [step["key"] for step in overlay.steps]
        overlay._show_step(keys.index("worksheet_bar"))
        app.processEvents()
        app.processEvents()
        save_flat(win.grab(), "tutorial.png")
        shots["tutorial.png"] = os.path.join(OUT, "tutorial.png")
        overlay.skip()
        app.processEvents()


def exports():
    if os.path.isdir(EXPORTS):
        shutil.rmtree(EXPORTS)
    env = dict(os.environ)
    subprocess.run([sys.executable, "-m", "open_ausbas.cli", "export", DEMO,
                    "--out", EXPORTS, "--year", "2025"],
                   cwd=ROOT, env=env, check=True, stdout=subprocess.DEVNULL)
    return EXPORTS


def render_exports(export_dir):
    pdf = os.path.join(export_dir, "2024-25_bas.pdf")
    html = os.path.join(export_dir, "2024-25_bas.html")

    if shutil.which("pdftoppm"):
        tmp = tempfile.mkdtemp(prefix="oab-shot-")
        try:
            subprocess.run(["pdftoppm", "-png", "-r", "120", "-f", "1", "-l", "1",
                            pdf, os.path.join(tmp, "page")], check=True)
            page = sorted(os.path.join(tmp, f) for f in os.listdir(tmp))[0]
            # Keep the whole page so the OpenAusBAS footer, version and
            # GitHub address at the bottom of the BAS PDF are visible.
            save_fitted(page, "export-pdf.png")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    else:
        print("pdftoppm not found: skipping export-pdf.png")

    browser = next((b for b in ("chromium", "chromium-browser", "google-chrome",
                                "google-chrome-stable") if shutil.which(b)), None)
    if browser:
        tmp = tempfile.mkdtemp(prefix="oab-html-")
        try:
            page = os.path.join(tmp, "html.png")
            subprocess.run([browser, "--headless=new", "--disable-gpu", "--no-sandbox",
                            "--hide-scrollbars", "--force-device-scale-factor=1",
                            "--window-size=1000,742", f"--screenshot={page}",
                            "file://" + html], check=False,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if not save_fitted(page, "export-html.png"):
                print("chromium produced no screenshot: skipping export-html.png")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    else:
        print("no Chromium found: skipping export-html.png")


def optimize():
    if not shutil.which("magick"):
        return
    for name in sorted(os.listdir(OUT)):
        if name.endswith(".png"):
            path = os.path.join(OUT, name)
            subprocess.run(["magick", path, "-strip", path], check=False)


def prune_stale():
    """Delete PNGs in docs/screenshots/ that this run did not write."""
    for name in sorted(os.listdir(OUT)):
        if name.endswith(".png") and name not in WRITTEN:
            os.remove(os.path.join(OUT, name))
            print("removed stale", name)


def main():
    os.makedirs(OUT, exist_ok=True)
    # Start from a clean isolated preferences folder (no stale tutorial or
    # cloud sign-in state from an earlier run).
    shutil.rmtree(os.path.join(ROOT, "build", "demo", "config"), ignore_errors=True)
    app = QApplication(sys.argv)
    gui_shots(app)
    render_exports(exports())
    optimize()
    prune_stale()
    print("\nAll screenshots are 1400x820 in docs/screenshots/ — demo data only.")


if __name__ == "__main__":
    main()
