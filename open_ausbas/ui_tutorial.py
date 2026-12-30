"""First-run guided tour and in-app help for the OpenAusBAS desktop window.

The tour is a non-modal child overlay so it never blocks startup or requires a
compositor, and it works under ``QT_QPA_PLATFORM=offscreen``.  The spotlight
targets real widgets from the main window and the scrollable help card follows
the active light/dark theme.
"""
import html
import re
import weakref

from PySide6.QtCore import QEvent, QPoint, QPointF, QRect, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import (
    QAbstractButton,
    QAbstractItemView,
    QAbstractScrollArea,
    QAbstractSpinBox,
    QApplication,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from . import theme
from .util import as_bool as _as_bool

TUTORIAL_SEEN_KEY = "tutorial_seen"

_BOLD_RE = re.compile(r"\*\*(.+?)\*\*")
_CODE_RE = re.compile(r"`([^`]+)`")


def tutorial_seen(settings):
    """Return True once the user has skipped or finished the tour."""
    if settings is None:
        return False
    try:
        return _as_bool(settings.value(TUTORIAL_SEEN_KEY, False), False)
    except Exception:
        return False


def mark_tutorial_seen(settings):
    if settings is None:
        return
    try:
        settings.setValue(TUTORIAL_SEEN_KEY, True)
        settings.sync()
    except Exception:
        pass


def should_show_tutorial(settings):
    return not tutorial_seen(settings)


def _inline_html(text):
    escaped = html.escape(str(text or ""))
    escaped = _BOLD_RE.sub(r"<b>\1</b>", escaped)
    escaped = _CODE_RE.sub(r"<code>\1</code>", escaped)
    return escaped


def format_tutorial_body(text):
    """Turn lightweight headings/bullets/newlines into safe rich-text HTML.

    Recognises ``## Heading`` lines, ``- bullet`` (or ``•``) lines, blank lines
    as paragraph breaks, and inline ``**bold**`` / ```code``` markers.
    """
    blocks = []
    paragraph = []
    bullets = []

    def flush_paragraph():
        if paragraph:
            blocks.append(
                '<p style="margin:0 0 5px 0;">'
                + "<br>".join(paragraph)
                + "</p>"
            )
            paragraph.clear()

    def flush_bullets():
        if bullets:
            items = "".join(
                f'<li style="margin:0 0 3px 0;">{item}</li>' for item in bullets
            )
            blocks.append(
                '<ul style="margin:2px 0 6px 0; padding-left:18px;">'
                + items
                + "</ul>"
            )
            bullets.clear()

    for raw_line in str(text or "").splitlines():
        stripped = raw_line.strip()
        if not stripped:
            flush_paragraph()
            flush_bullets()
            continue
        if stripped.startswith("## "):
            flush_paragraph()
            flush_bullets()
            blocks.append(
                '<p style="margin:8px 0 3px 0; font-weight:700;">'
                + _inline_html(stripped[3:])
                + "</p>"
            )
        elif stripped.startswith(("- ", "\u2022 ")):
            flush_paragraph()
            bullets.append(_inline_html(stripped[2:]))
        else:
            flush_bullets()
            paragraph.append(_inline_html(stripped))
    flush_paragraph()
    flush_bullets()
    return "".join(blocks)


def _tab_index(win, label):
    tabs = getattr(win, "tabs", None)
    if tabs is None:
        return -1
    for i in range(tabs.count()):
        if tabs.tabText(i) == label:
            return i
    return -1


def _tab_page(win, label):
    tabs = getattr(win, "tabs", None)
    idx = _tab_index(win, label)
    if tabs is None or idx < 0:
        return None
    return tabs.widget(idx)


def _table(win, kind):
    return ((getattr(win, "tables", {}) or {}).get(kind) or (None,))[0]


def _records_strip(win, kind):
    """The top strip of a records tab: period, category, search, Filter, exports."""
    view = (getattr(win, "records", {}) or {}).get(kind)
    if view is None:
        return []
    return [view.period, view.category, view.search, view.filter_btn,
            view.export_pdf, view.export_csv, view.export_tsv]


def _records_export_buttons(win, kind):
    view = (getattr(win, "records", {}) or {}).get(kind)
    if view is None:
        return []
    return [view.export_pdf, view.export_csv, view.export_tsv]


def _base_steps(win):
    """The original rich coach-mark steps targeting real widgets."""
    return [
        {
            "key": "welcome",
            "chapter": "Chapter 1 \u00b7 Getting started",
            "title": "Welcome to OpenAusBAS",
            "body": (
                "## Your records stay on this computer\n"
                "OpenAusBAS reads and edits a **.qbs** workbook (an ordinary "
                "SQLite database) and calculates BAS figures from your entries "
                "and the bundled ATO rate table. It never lodges anything with "
                "the ATO.\n"
                "- **First launch:** choose a data folder, use the default, or "
                "open an existing .qbs. The default is ~/Documents/OpenAusBAS "
                "for packaged installs, or the checkout folder when running "
                "from source.\n"
                "- **Inside that folder:** data/ holds the working .qbs, "
                "backups/ receives timestamped copies before changes, and "
                "exports/ is where PDF, CSV and HTML files are saved by "
                "default.\n"
                "- **Moving folders:** point OPEN_AUS_BAS_HOME at another "
                "folder, or use Import .qbs later. Nothing is written inside "
                "the app bundle."
            ),
            "tab": None,
            "target": lambda w: [getattr(w, "safety", None)],
        },
        {
            "key": "worksheet_bar",
            "chapter": "Chapter 2 \u00b7 Worksheets",
            "title": "One navigation row for every page",
            "body": (
                "## Worksheets is the opening page\n"
                "OpenAusBAS uses a single top navigation row. **Worksheets** "
                "sits at the far top-left and opens first; to its right are "
                "**Categories**, **Income**, **Expenses**, **Wages**, "
                "**BAS**, **Data Health** and **Reports**. "
                "The OpenAusBAS watermark sits at the top-right.\n"
                "- **Switch pages:** click any navigation button to change "
                "tab. The active button is highlighted, and the current "
                "worksheet is always named in the **status bar** along the "
                "bottom of the window.\n"
                "- **All worksheet management lives on the Worksheets page:** "
                "creating, duplicating, editing, completing, deleting and "
                "importing worksheets happen only in the full-page Worksheet "
                "Manager covered in the next two steps.\n"
                "- **Every tab follows the active worksheet:** open a "
                "worksheet from Worksheet Manager and Categories, Income, "
                "Expenses, Wages, BAS, Data Health and Reports "
                "all switch to that business and financial year."
            ),
            "tab": None,
            "target": lambda w: [
                (getattr(w, "nav_buttons", {}) or {}).get(title)
                for title in getattr(w, "nav_order", [])
            ],
        },
        {
            "key": "worksheet_dialog",
            "chapter": "Chapter 2 \u00b7 Worksheets",
            "title": "New worksheet details in the sidebar",
            "body": (
                "## Business, ABN, tax year and GST rate\n"
                "The **Worksheets** page opens in **New** mode, with the form "
                "in the left sidebar. It works even when the file has zero "
                "worksheets.\n"
                "- **New Business** labels the worksheet and seeds its "
                "internal table names.\n"
                "- **Tax Year** is the financial year ending 30 June (FY "
                "ending 2025 means 2024-25). Quarters run Jul-Sep, Oct-Dec, "
                "Jan-Mar and Apr-Jun.\n"
                "- **A.B.N.** shows a live green tick or red cross using the "
                "modulus-89 checksum. That checks the format only; it does "
                "not confirm the business is registered.\n"
                "- **GST %** defaults to 10% and is used for GST on income "
                "and expenses. Change it only if this worksheet genuinely "
                "uses another rate.\n"
                "- **Cancel** clears the form and **Save** creates the "
                "worksheet and selects it in the table. New worksheets keep "
                "table columns compatible with other BAS software. The same "
                "sidebar switches to **Duplicate** and **Edit** modes."
            ),
            "tab": "Worksheets",
            "target": lambda w: [
                getattr(getattr(w, "worksheets_tab", None), attr, None)
                for attr in ("sidebar", "new_mode_btn", "new_business",
                             "new_year", "new_abn", "new_gst", "new_save_btn",
                             "new_cancel_btn")
            ],
        },
        {
            "key": "worksheet_manager",
            "chapter": "Chapter 2 \u00b7 Worksheets",
            "title": "Worksheet Manager: every worksheet action",
            "body": (
                "## The full-page manager for every worksheet\n"
                "The **Worksheets** page is the **WORKSHEET MANAGER**. Its "
                "header has the title, a **Show All** / **Hide Completed** "
                "segmented toggle and an **Import .qbs** action. The left "
                "sidebar has **New**, **Duplicate** and **Edit** modes; the "
                "right table lists every worksheet in the file.\n"
                "- **Table columns:** **Created**, **Business Name**, **Tax "
                "Year**, **ABN** and **GST**, followed by four icon action "
                "columns on every row.\n"
                "- **Open:** the blue folder icon (or double-clicking any "
                "row) activates that worksheet and switches to the **BAS** "
                "tab. Creating or duplicating a worksheet selects it "
                "automatically.\n"
                "- **Done:** the green check icon toggles between **Mark "
                "Completed** and **Reopen** on the selected worksheet. "
                "**Hide Completed** filters completed rows out of the table; "
                "**Show All** brings them back.\n"
                "- **Edit:** the orange pencil icon selects the row and opens "
                "the sidebar's **Edit** mode with its business name, ABN, "
                "tax year and GST rate. **Save** keeps all tables and "
                "transactions; **Cancel** returns to New mode.\n"
                "- **Duplicate:** choose a **Source worksheet**, a **New tax "
                "year**, and optionally tick **Copy Income and Expense "
                "Categories** to copy the income, expense and employee lists "
                "too (transactions are not copied), then **Save**.\n"
                "- **Delete:** the red bin icon shows the income, expense, "
                "wage and category row counts, asks for confirmation and "
                "saves a timestamped backup in backups/ before removing the "
                "worksheet. Deleting the active worksheet selects a remaining "
                "one, or clears every view if it was the last worksheet.\n"
                "- **Import .qbs:** copies another workbook into data/, opens "
                "it and makes it the active worksheet. The status bar always "
                "names the active worksheet."
            ),
            "tab": "Worksheets",
            "target": lambda w: [
                getattr(getattr(w, "worksheets_tab", None), attr, None)
                for attr in ("banner", "show_all_btn", "hide_completed_btn",
                             "import_btn", "sidebar", "table")
            ],
        },
        {
            "key": "categories_overview",
            "chapter": "Chapter 3 \u00b7 Categories",
            "title": "Categories: income, expense and employees",
            "body": (
                "## Three lists keep entry forms tidy\n"
                "The Categories tab has three colour-coded lists: **INCOME**, "
                "**EXPENSE** and **EMPLOYEES**.\n"
                "- Click a row to load it into the **Edit** panel on the left; "
                "use **Cancel** to return to New mode.\n"
                "- **Delete Category** removes the selected row after "
                "confirmation. It does not delete transactions; existing "
                "entries keep their old text until you edit them.\n"
                "- Income and expense categories fill the matching entry "
                "form and repeat panel. Employee rows appear in the employee "
                "helper list and superannuation reports.\n"
                "- Renaming a category updates every matching transaction row "
                "in that worksheet (income, expense or employee) and reports "
                "how many rows were renamed."
            ),
            "tab": "Categories",
            "target": lambda w: [
                (getattr(w, "cat_tables", {}) or {}).get(k)
                for k in ("INCOME", "EXPENSE", "EMPLOYEE")
            ],
        },
        {
            "key": "category_fields",
            "chapter": "Chapter 3 \u00b7 Categories",
            "title": "Category defaults and duplicate checks",
            "body": (
                "## Defaults that follow the category\n"
                "- **Category Type:** Income, Expense or Employee changes "
                "which fields apply.\n"
                "- **Includes GST:** records whether this category normally "
                "carries GST as a reference default for income/expense "
                "categories.\n"
                "- **Business Use % (expense):** prefills the Business Use "
                "value in the expense entry panel, useful for mixed-use "
                "phone, vehicle or home-office costs.\n"
                "- **Capital Expense (expense):** marks a category that "
                "normally buys a capital asset; the entry's expense type "
                "still decides G10 versus G11.\n"
                "- **Super % (employee):** stores a reference superannuation "
                "percentage for that employee. Actual super amounts are "
                "entered on each wage, and the BAS tab also shows a separate "
                "estimate at the rate in rules.json.\n"
                "- **Possible duplicates:** saving a category whose name "
                "matches an existing category of the same type (ignoring case "
                "and extra spaces) asks whether to add it anyway. Edit mode "
                "excludes the row being edited."
            ),
            "tab": "Categories",
            "target": lambda w: [
                getattr(w, "cat_type", None),
                getattr(w, "cat_name", None),
                getattr(w, "cat_buse", None),
                getattr(w, "cat_gst", None),
                getattr(w, "cat_super", None),
                getattr(w, "cat_save", None),
                getattr(w, "cat_delete", None),
            ],
        },
        {
            "key": "income",
            "chapter": "Chapter 4 \u00b7 Income, expenses and wages",
            "title": "Income entries and GST treatments",
            "body": (
                "## Record sales on the Income tab\n"
                "The Income tab has the records table on the right and an "
                "entry panel on the left. With nothing selected the panel is "
                "in **New** mode:\n"
                "- **Date** and **Category** place the sale in the right "
                "quarter and report line.\n"
                "- **Type** sets GST treatment: **Income with GST** extracts "
                "GST from the GST-inclusive total at the worksheet GST rate; "
                "**GST-Free Income** and **Export Income** record no GST.\n"
                "- **Total** is the GST-inclusive amount. The read-only "
                "**GST** box and the preview line under the panel update as "
                "you type. **Notes** are optional and appear in exports.\n"
                "- **Clear** empties the panel and **Add** saves the entry. "
                "With repeats set, the button shows how many entries it will "
                "add.\n"
                "- **Edit:** select one row to load it into **Edit** mode, "
                "then change it and press **Update**, or press **Cancel**. "
                "**Delete This Entry** removes it after confirmation. "
                "Double-clicking a row jumps to its **Total** box."
            ),
            "tab": "Income",
            "target": lambda w: [
                (getattr(w, "entry_panels", {}) or {}).get("income"),
                _table(w, "income"),
            ],
        },
        {
            "key": "expenses",
            "chapter": "Chapter 4 \u00b7 Income, expenses and wages",
            "title": "Expenses: capital, GST and business use",
            "body": (
                "## Claim only the business share\n"
                "The Expenses panel works like the Income panel, with extra "
                "controls for business use and capital purchases.\n"
                "- **Expense type:** **Non-Capital Expense** goes to G11 after "
                "business use is applied; **Capital Expense** goes to G10; "
                "**GST-Free Expense** is excluded from G11 and from GST "
                "credits.\n"
                "- **Includes GST:** tick it when the total already contains "
                "GST; untick it to add GST at the worksheet rate. The preview "
                "line shows GST, net amount and business cost.\n"
                "- **Business Use %:** the claimable share. Business cost is "
                "total \u00d7 use%, and the GST credit used for 1B is scaled "
                "by the same percentage. A category with a default business "
                "use fills this box when you pick it.\n"
                "- **Edit and Delete:** select a row to edit it in the panel, "
                "then **Update** or **Cancel**. **Delete This Entry** removes "
                "it after confirmation. Repeats work as they do for income."
            ),
            "tab": "Expenses",
            "target": lambda w: [
                (getattr(w, "entry_panels", {}) or {}).get("expenses"),
                _table(w, "expenses"),
            ],
        },
        {
            "key": "wages",
            "chapter": "Chapter 4 \u00b7 Income, expenses and wages",
            "title": "Wages, PAYG withholding and super",
            "body": (
                "## Track pay, tax withheld and super\n"
                "The Wages tab uses the same panel. With nothing selected it "
                "adds a new wage; select one row to edit it. The fields are:\n"
                "- **Employee** (pick an existing name or type a new one) and "
                "**Date**.\n"
                "- **Total Wages** \u2014 gross pay for the entry.\n"
                "- **Withheld Type** \u2014 **PAYG Tax Withheld** counts toward "
                "W2, **Withheld No ABN** counts toward W4, and **Withheld "
                "Other** counts toward W3.\n"
                "- **Amount Withheld** \u2014 the dollar amount withheld for "
                "that pay.\n"
                "- **Superannuation** \u2014 the actual super amount for that "
                "entry. Separately, the BAS tab adds a super estimate at the "
                "statutory rate for the financial year from rules.json "
                "(total gross wages \u00d7 rate).\n"
                "- **Notes** for your own reference. Wages and withholding "
                "feed W1, W2, W3, W4 and W5 on the BAS tab. **Delete This Entry** "
                "removes the selected wage after confirmation."
            ),
            "tab": "Wages",
            "target": lambda w: [
                (getattr(w, "entry_panels", {}) or {}).get("wages"),
                _table(w, "wages"),
            ],
        },
        {
            "key": "records_tools",
            "chapter": "Chapter 4 \u00b7 Income, expenses and wages",
            "title": "Filters, search, sort and footer totals",
            "body": (
                "## The strip above every records table\n"
                "Income, Expenses and Wages share one layout:\n"
                "- **All, Q1, Q2, Q3, Q4:** show the whole year or one quarter. "
                "The dropdown beside them filters by category (or by employee "
                "on Wages).\n"
                "- **Search** highlights matching text in the rows. Turn on "
                "**Filter** to hide the rows that do not match. **Esc** clears "
                "the search box.\n"
                "- **Click a column header** to sort ascending; click it again "
                "to sort descending.\n"
                "- **Footer:** the **TOTAL** row adds up the rows shown. While "
                "Filter is on and the search box has text, it reads "
                "**FILTERED**.\n"
                "- **Several rows:** select them with Shift-click or Ctrl-click. "
                "On income and expenses the panel becomes a batch edit: change "
                "only the fields you need, because blank fields stay unchanged. "
                "Wages can be deleted in bulk but not batch-edited. "
                "**Delete N Entries** removes the highlighted rows after "
                "confirmation.\n"
                "- **Export PDF, Export CSV and Export TSV** save exactly the "
                "rows on screen."
            ),
            "tab": "Income",
            "target": lambda w: _records_strip(w, "income"),
        },
        {
            "key": "repeats",
            "chapter": "Chapter 4 \u00b7 Income, expenses and wages",
            "title": "Repeating entries and duplicate checks",
            "body": (
                "## Faster entry, with a safety net\n"
                "- **Repeats:** choose Never, Daily, Weekly or Monthly in an "
                "income, expense or wage panel. While Never, **Repeats "
                "Every** and **Repeats Until** are blank and disabled. "
                "Choosing a frequency fills **Repeats Every** with the "
                "interval choices (1 Day to 7 Days, Week to 6 Weeks, Month "
                "to 6 Months) and enables the **Repeats Until** calendar. Add "
                "creates each dated entry up to 500 occurrences.\n"
                "- **Possible duplicate:** whenever you add or edit an "
                "income, expense, wage or category that matches an existing "
                "row \u2014 same date, category/employee and amount within "
                "one cent, or same category name and type \u2014 OpenAusBAS "
                "shows the existing entry and asks whether to save the "
                "duplicate anyway.\n"
                "- Repeating batches check each generated date; skipped "
                "duplicates are reported in the status bar."
            ),
            "tab": "Income",
            "target": lambda w: [
                (getattr(w, "entries", {}) or {}).get("income", {}).get(k)
                for k in ("repeat", "every", "until", "date", "category")
            ],
        },
        {
            "key": "bas_overview",
            "chapter": "Chapter 5 \u00b7 BAS and data health",
            "title": "BAS sheet: period, GST and PAYG",
            "body": (
                "## A BAS sheet laid out like the paper form\n"
                "- **Period bar:** choose **Annual**, **Q1 Jul-Sep**, **Q2 "
                "Oct-Dec**, **Q3 Jan-Mar** or **Q4 Apr-Jun**. Annual adds the "
                "four quarters together. **Monthly** opens the month-by-month "
                "dialog covered in the last BAS step.\n"
                "- **Sidebar:** shows the quarter or tax year, the business "
                "name and ABN, the **My BAS Form** picker and quick tips. The "
                "picker offers **Show All Options**, **Simpler BAS** and "
                "**Form A/C/D/F/U/V/W/X**. Fields a form does not use are "
                "hidden on screen and left out of the PDF, while the totals "
                "still count them; a note lists any hidden amounts that are "
                "not zero. The choice is saved per worksheet.\n"
                "- **GST card:** the QuickBAS-style GST reporting option for "
                "the quarter. **Option 1: Calculate GST and report quarterly** "
                "shows **G1** total sales, **G2** export sales, **G3** other "
                "GST-free sales, **G10** capital purchases and **G11** "
                "non-capital purchases. **Option 2: Calculate GST quarterly, "
                "report annually** replaces those lines with the annual GST "
                "report explanation. **Option 3: Pay GST instalment amount "
                "quarterly** shows **G21** GST instalment, **G22** estimated "
                "GST for the year, **G23** varied amount and **G24** reason "
                "code, with a **?** help dialog and **Save**. Option 3 is "
                "read-only on Annual.\n"
                "- **PAYG Tax Withheld card:** **W1** total wages and salary, "
                "**W2** amount withheld from W1, **W3** other amounts withheld, "
                "**W4** withheld with no ABN quoted and **W5** total withheld "
                "(W2 + W3 + W4).\n"
                "Transaction figures are calculated from your income, expense "
                "and wage rows. They are never typed in."
            ),
            "tab": "BAS",
            "target": lambda w: [
                *((getattr(getattr(w, "bas_sheet", None), "period_buttons", None)
                   or {}).values()),
                getattr(getattr(w, "bas_sheet", None), "sidebar", None),
                getattr(getattr(w, "bas_sheet", None), "gst_card", None),
                getattr(getattr(w, "bas_sheet", None), "payg_card", None),
            ],
        },
        {
            "key": "bas_extras",
            "chapter": "Chapter 5 \u00b7 BAS and data health",
            "title": "Owe and owed summaries, Edit buttons and payment",
            "body": (
                "## Edit the extras, then read 8A, 8B and 9\n"
                "- **Owe and owed summaries:** 8A (amounts you owe the ATO) "
                "adds 1A, 1C, 1E, W5 (shown as 4), 5A, 6A, 7 and 7C. 8B "
                "(amounts the ATO owes you) adds 1B, 1D, 1F, 5B, 6B and 7D.\n"
                "- **Edit buttons:** choose a quarter, then press **Edit** "
                "beside an amount to save it for that quarter. Editable "
                "amounts are W4, 1C, 1E, 6A, 7, 7C, 1D, 1F, 5B, 6B and 7D. "
                "In the Annual view the Edit buttons are off, because the four "
                "quarters are added together. The GST Option 3 fields G21, "
                "G22, G23 and G24 are edited inline in the GST card and saved "
                "with **Save** (also read-only on Annual); G23 is worked out "
                "from G22 (25/50/75/100% less earlier instalments) when left "
                "at 0, and an explicit G23 wins, then G22, then G21.\n"
                "- **5A PAYG income tax instalment:** Edit opens the instalment "
                "settings for the quarter: **T7** the instalment the ATO "
                "supplied, or **T8** estimated tax for the year and **T9** the "
                "varied amount, plus the **T4** reason code. 5A uses T9 if set, "
                "then T8, then T7.\n"
                "- **Payment or refund strip:** the bottom card asks **Is 8A "
                "more than 8B?** and shows **9**. Positive means payable to the "
                "ATO; negative means a refund to you.\n"
                "- **GST option:** option 2 is saved for the quarter and "
                "replaces the G1-G11 lines on screen and in the PDF with the "
                "annual GST report explanation (the totals still count "
                "normally). **Option 3** replaces 1A with the GST instalment "
                "(shown as **GST Instalment**) and leaves 1B blank; G24 stores "
                "the reason code for varying the instalment.\n"
                "- **Rate table:** Check now, or the launch checkbox, fetches "
                "the project's rules.json from GitHub (not a live ATO API). "
                "While checking, a progress bar and **Checking ATO rates\u2026** "
                "status appear; success shows a green **\u2713 Up to Date** "
                "status and failure shows an error instead of a tick. An amber "
                "banner warns when its checked_on date is over a year old.\n"
                "- **Important:** OpenAusBAS calculates and exports figures "
                "only. It **does not lodge with the ATO**. Verify every number "
                "against the ATO or your accountant before submitting."
            ),
            "tab": "BAS",
            "target": lambda w: [
                getattr(getattr(w, "bas_sheet", None), "owe_card", None),
                getattr(getattr(w, "bas_sheet", None), "owed_card", None),
                getattr(getattr(w, "bas_sheet", None), "payment_card", None),
                getattr(w, "auto_update_rules", None),
                getattr(w, "rules_check_btn", None),
            ],
        },
        {
            "key": "data_health",
            "chapter": "Chapter 5 \u00b7 BAS and data health",
            "title": "Data Health checks",
            "body": (
                "## Catch problems before you lodge\n"
                "The **Data Health** tab (the syringe/medical icon in the "
                "navigation row) reconciles the annual BAS against "
                "the sum of its four quarters and lists rows that need "
                "attention:\n"
                "- dates that are missing, unreadable or outside the "
                "worksheet's financial year;\n"
                "- negative amounts and expenses with 0% business use;\n"
                "- income or expense rows with no category, and wage rows "
                "with no employee;\n"
                "- annual-versus-quarters differences found by the "
                "reconciliation check.\n"
                "The summary shows **annual = sum of quarters \u2713** or "
                "the number of differences. Click **Refresh** after editing "
                "entries elsewhere, then correct anything flagged on the "
                "relevant tab."
            ),
            "tab": "Data Health",
            "target": lambda w: [getattr(w, "health_tab", None)],
        },
        {
            "key": "bas_actions",
            "chapter": "Chapter 5 \u00b7 BAS and data health",
            "title": "Monthly dialog, copy and export",
            "body": (
                "## Check, copy or save the BAS\n"
                "- **Monthly:** opens a QuickBAS-style dialog with **July to "
                "June month tabs** (year labels at either end), an "
                "**IMPORTANT** note and two cards for the selected month: "
                "**GST Summary** (G1, G2, G3, G10, G11, 1A, 1B) and **PAYG "
                "Withholding** (W1, W2, W4, W3, W5). It is read-only, is for "
                "information only and is not a monthly BAS. **Export PDF** "
                "saves the selected month as a MONTHLY BAS REPORT; **Done** "
                "closes it.\n"
                "- **Copy summary:** copies every BAS field for the period on "
                "screen to the clipboard as plain text, ending with the amount "
                "owing or refund at 9.\n"
                "- **Export BAS PDF, Export BAS HTML and Export CSV:** save the "
                "figures for the period on screen. The BAS PDF follows the "
                "example layout, shows only the fields for the selected My BAS "
                "Form, GST option and quarter, and carries an OpenAusBAS "
                "footer with the version, print time and GitHub address. "
                "**Export BAS HTML** writes a self-contained printable page; "
                "**Export CSV** lists the code, label and amount for each "
                "field.\n"
                "- The sheet recalculates whenever you change income, expense, "
                "wage or extra amounts, so it never goes stale."
            ),
            "tab": "BAS",
            "target": lambda w: [
                getattr(getattr(w, "bas_sheet", None), btn, None)
                for btn in ("monthly_btn", "copy_btn", "export_pdf_btn",
                            "export_html_btn", "export_csv_btn")
            ],
        },
        {
            "key": "reports",
            "chapter": "Chapter 6 \u00b7 Reports and exports",
            "title": "Reports by category, employee and period",
            "body": (
                "## Summary reports keep unused rows out\n"
                "Choose a report on the left, then a period and GST/tax mode:\n"
                "- **Summary kinds:** Income, Expenses, Wages, Superannuation "
                "and Profit and Loss. Categories or employees with no activity "
                "in the selected period are hidden so reports stay readable.\n"
                "- **Periods:** Monthly, Quarterly or Annual. Profit & Loss is "
                "always GST-exclusive and has its own period picker (Full "
                "year, Jul-Sep, Oct-Dec, Jan-Mar, Apr-Jun).\n"
                "- **Modes:** Inc. GST / Ex. GST / GST for income and "
                "expenses; Inc. Tax / Ex. Tax / Tax (amount withheld) for wages; "
                "disabled for super, which sums the recorded superannuation "
                "amounts. Bold rows show totals; P&L shows income, expenses "
                "and net profit or loss."
            ),
            "tab": "Reports",
            "target": lambda w: [
                (getattr(w, "report_kind_buttons", {}) or {}).get("income"),
                (getattr(w, "report_kind_buttons", {}) or {}).get("expenses"),
                (getattr(w, "report_kind_buttons", {}) or {}).get("wages"),
                (getattr(w, "report_kind_buttons", {}) or {}).get("pl"),
                (getattr(w, "report_period_buttons", {}) or {}).get("quarterly"),
                (getattr(w, "report_mode_buttons", {}) or {}).get("ex"),
                getattr(w, "report_table", None),
            ],
        },
        {
            "key": "report_transactions",
            "chapter": "Chapter 6 \u00b7 Reports and exports",
            "title": "Detailed transaction reports and the Export menu",
            "body": (
                "## Every transaction, with totals\n"
                "- **Detail kinds:** choose **Income Transactions**, "
                "**Expenses Transactions** or **Wages Transactions** for a "
                "row-by-row table with its own Full year / quarter picker "
                "(Jul-Sep, Oct-Dec, Jan-Mar, Apr-Jun).\n"
                "- **Columns and totals:** income shows Income with GST, GST "
                "Free Income, Export Income, Income Total, Income Net, GST "
                "Received and Notes; expenses show Non-Capital, Capital, "
                "% Use, Business Cost, Net GST and GST Paid; wages show Wage, "
                "Withheld Type, Withheld and Superannuation. A bold **Totals** "
                "row is appended at the bottom.\n"
                "- **Export menu:** the **Export** button offers PDF, CSV, TSV "
                "or HTML for the report on screen. Detailed reports use styled "
                "tables with business name and ABN headers, aligned totals and "
                "page footers that read Page N of M."
            ),
            "tab": "Reports",
            "target": lambda w: [
                (getattr(w, "report_kind_buttons", {}) or {}).get("income_transactions"),
                (getattr(w, "report_kind_buttons", {}) or {}).get("expenses_transactions"),
                (getattr(w, "report_kind_buttons", {}) or {}).get("wages_transactions"),
                getattr(w, "export_btn", None),
                getattr(w, "report_table", None),
            ],
        },
        {
            "key": "exports",
            "chapter": "Chapter 6 \u00b7 Reports and exports",
            "title": "Exports and where they go",
            "body": (
                "## Paper, spreadsheet or web page\n"
                "- **Reports:** **Export** offers PDF, CSV, TSV or HTML for "
                "the report on screen: summary tables, or detailed transaction "
                "tables with headers, totals and page footers.\n"
                "- **BAS tab:** **Export BAS PDF** gives a formatted statement "
                "with the figures, ABN, rules date and reconciliation; "
                "**Export BAS HTML** gives a self-contained page; **Export "
                "CSV** lists each field. The Monthly dialog has its own PDF.\n"
                "- **Income, Expenses and Wages tabs:** **Export PDF**, "
                "**Export CSV** and **Export TSV** export the rows currently "
                "visible. The selected period, the category or employee "
                "dropdown, the search text and the displayed order all apply, "
                "so the file matches the table. PDFs use the detailed layout "
                "with the business name and ABN header, full columns, a totals "
                "row and a page footer reading Page N of M.\n"
                "- **Save location:** every save dialog starts in the "
                "worksheet's exports/ folder and lets you choose another "
                "destination. Nothing is uploaded anywhere unless you enable "
                "Google Drive sync."
            ),
            "tab": "Reports",
            "target": lambda w: [
                getattr(w, "export_btn", None),
                getattr(getattr(w, "bas_sheet", None), "export_pdf_btn", None),
                getattr(getattr(w, "bas_sheet", None), "export_csv_btn", None),
                *_records_export_buttons(w, "income"),
            ],
        },
        {
            "key": "files",
            "chapter": "Chapter 7 \u00b7 Files, backup and sync",
            "title": "Data, backups and config locations",
            "body": (
                "## Know where your files live\n"
                "- **Data root:** ~/Documents/OpenAusBAS for packaged "
                "installs, or the checkout folder when running from source. "
                "Override it with OPEN_AUS_BAS_HOME or the first-run folder "
                "picker.\n"
                "- **data/:** the working .qbs OpenAusBAS opens (default "
                "data/OpenAusBAS.qbs). Imported files are copied here.\n"
                "- **backups/:** timestamped SQLite snapshots made before the "
                "first change and before destructive edits such as deleting a "
                "worksheet, plus Google Drive conflict copies named "
                "openausbas-conflict-*.qbs or openausbas-remote-conflict-*.qbs.\n"
                "- **exports/:** default folder for PDF, CSV, TSV and HTML output.\n"
                "- **Config folder:** ~/.config/OpenAusBAS (Linux), "
                "%APPDATA%\\OpenAusBAS (Windows) or "
                "~/Library/Application Support/OpenAusBAS (macOS) holds "
                "config.json, google_token.json and sync_state.json. "
                "Preferences such as colour theme, layout, UI style, "
                "light/dark mode, sound and tutorial_seen live in the OS "
                "settings store. The .qbs is ordinary SQLite and is "
                "never written inside the app bundle."
            ),
            "tab": None,
            "target": lambda w: [getattr(w, "safety", None)],
        },
        {
            "key": "cloud_sync",
            "chapter": "Chapter 7 \u00b7 Files, backup and sync",
            "title": "Optional Google Drive backup and sync",
            "body": (
                "## Sync with mobile without an OpenAusBAS server\n"
                "Open **Settings \u2192 Cloud Backup** to connect Google "
                "Drive. The app talks directly to Google using its own public "
                "installed-app OAuth desktop client; there is no OpenAusBAS "
                "server, and the desktop client secret is not confidential "
                "and stays local.\n"
                "- **Sign in with Google** opens Google sign-in and the "
                "account chooser in your browser; approve Drive app-data "
                "access. The token is stored in the local config folder with "
                "user-only permissions.\n"
                "- **Sync automatically** checks Drive at launch before "
                "opening the .qbs and uploads a consistent SQLite snapshot "
                "after changes. **Sync now** runs a full two-way check on "
                "demand; **Disconnect** deletes the local token and leaves "
                "your data on the computer.\n"
                "- **Shared with mobile:** both apps use the same hidden "
                "Drive appdata file named openausbas-sync.qbs, so desktop and "
                "the mobile OpenAusBAS app can share one workbook.\n"
                "- **Conflicts:** if both this device and Google Drive "
                "changed since the last sync, a **conflict chooser** shows "
                "each copy's modified time and size and asks whether to "
                "**Use this device (upload)** or **Use Google Drive "
                "(download)**; **Not now** is the safe default and leaves "
                "local data, Drive data and sync state untouched. The copy "
                "not kept is saved first as a timestamped backup in backups/, "
                "and choosing Google Drive validates the download before "
                "reloading the open workbook. The prompt appears at startup "
                "sync, Sync now and automatic upload after edits. Offline or "
                "missing cloud dependencies never block the rest of the app."
            ),
            "tab": None,
            "target": lambda w: [getattr(w, "settings_btn", None)],
        },
        {
            "key": "settings",
            "chapter": "Chapter 8 \u00b7 Settings and updates",
            "title": "Settings, appearance and About",
            "body": (
                "## Make the window yours\n"
                "The **gear** button next to the light/dark switch opens "
                "Settings:\n"
                "- **Appearance:** choose a **Theme** colour scheme \u2014 "
                "Classic (default), Emerald, Ocean, Sunset, Violet or High "
                "Contrast \u2014 independently of **Layout** (Classic, "
                "Compact or Spacious) and **UI style** (Rounded, Flat, Sharp, "
                "Outlined). Theme, layout and UI style preview immediately; "
                "Cancel restores the previous look. The **Sound effects** "
                "checkbox toggles subtle click, success and delete sounds; "
                "sound is silent when no audio device is available.\n"
                "- **Cloud Backup:** Google Drive status, automatic sync, "
                "Sign in with Google, Sync now and Disconnect.\n"
                "- **About:** the version, open-source MIT licence with a "
                "clickable GitHub link, clickable ATO BAS guidance, the "
                "not tax advice / does not lodge legal note and the reminder "
                "that your data stays on this device and works offline.\n"
                "- **Tutorial:** the footer button replays this guided tour "
                "at any time, even after tutorial_seen is stored. The "
                "bottom-right half-moon/sun button toggles light and dark "
                "mode and remembers it between launches. Qt styling follows "
                "the system default."
            ),
            "tab": None,
            "target": lambda w: [
                getattr(w, "settings_btn", None),
                getattr(w, "theme_btn", None),
            ],
        },
        {
            "key": "updates",
            "chapter": "Chapter 8 \u00b7 Settings and updates",
            "title": "Keeping the app and rate table current",
            "body": (
                "## Two different checks\n"
                "- **App updates:** a few seconds after launch (once the tour "
                "is closed) OpenAusBAS quietly asks GitHub Releases for the "
                "latest version. Offline and rate-limit errors are ignored. "
                "When a newer release exists, a prompt shows release notes "
                "and **Update now** / **Later**. Update now detects your "
                "system (macOS, Windows or Linux) and runs that release's "
                "official install script in place, keeping your data, then "
                "restarts. If the system cannot be detected a popup asks "
                "once and saves the answer to user-device.json for future "
                "updates. A packaged build is used when the release publishes "
                "one, and a failed download or installer falls back to "
                "**Open release page**. There is no telemetry.\n"
                "- **Manual installs:** re-run the one-line installer "
                "(macOS, Linux or Windows) from the README; it updates the "
                "source and virtual environment in place.\n"
                "- **ATO rates:** the BAS tab's launch checkbox and **Check "
                "now** fetch the project's rules.json from GitHub master when "
                "its checked_on date is newer. While checking, a progress bar "
                "and **Checking ATO rates\u2026** status appear, followed by a "
                "green **\u2713 Up to Date** status on success or an error "
                "message instead of a tick. That is not a live ATO API; verify "
                "rates against the ATO each July."
            ),
            "tab": None,
            "target": lambda w: [w.statusBar()],
        },
        {
            "key": "finish",
            "chapter": "Wrap-up",
            "title": "You're ready to go",
            "body": (
                "## Quick checklist\n"
                "- Create, duplicate or import a worksheet on the "
                "**Worksheets** page (the far-left tab in the single "
                "navigation row), add your categories, then enter income, "
                "expenses and wages on their tabs. Select a row to edit it in "
                "the panel; **Delete This Entry** removes the selected row "
                "after confirmation.\n"
                "- Use repeating entries for regular bills and check the "
                "duplicate prompt before saving.\n"
                "- Review the BAS sheet (Annual, a quarter or Monthly), resolve "
                "anything on Data Health, and copy the summary when you need it.\n"
                "- Use Reports for summary and transaction views and the Export "
                "menu, or export PDF, CSV or TSV from a records tab for the rows "
                "currently visible. Make a backup or connect Google Drive if you "
                "want sync with mobile.\n"
                "- Remember: OpenAusBAS does not lodge with the ATO and is not "
                "tax advice. Verify every figure before submitting.\n"
                "You can replay this tour any time from **Settings \u2192 "
                "Tutorial**, or press Esc to close it."
            ),
            "tab": None,
            "target": None,
        },
    ]



def _dummy_win_getter(win, attr, default=None):
    return getattr(win, attr, default)


def _category_table(win, ctype):
    return (getattr(win, "cat_tables", {}) or {}).get(ctype)


def _entry_field(win, kind, name):
    return ((getattr(win, "entries", {}) or {}).get(kind, {}) or {}).get(name)


def _record_view(win, kind):
    return (getattr(win, "records", {}) or {}).get(kind)


def _nav_button(win, title):
    return (getattr(win, "nav_buttons", {}) or {}).get(title)


def _bas_period(win, idx):
    sheet = getattr(win, "bas_sheet", None)
    return ((getattr(sheet, "period_buttons", {}) or {}).get(idx))


def _build_new_steps(win):
    """Additional hands-on / watch steps that deepen the walkthrough."""
    return {
        "worksheet_table": {
            "key": "worksheet_table",
            "chapter": "Chapter 2 \u00b7 Worksheets",
            "title": "Hands-on: select and open a worksheet row",
            "body": (
                "## Safe row actions in the worksheet table\n"
                "The right-hand table lists **Created**, **Business Name**, "
                "**Tax Year**, **ABN** and **GST** for every worksheet in the "
                "file. Click a row to select it (the tour waits for your click) "
                "and then try the icon buttons yourself:\n"
                "- **Open** (the blue folder icon) activates the worksheet and "
                "switches to the **BAS** tab; **double-click** a row does the "
                "same.\n"
                "- **Done** (the green check icon) toggles **Mark Completed** "
                "and **Reopen**. **Hide Completed** filters completed rows out "
                "of the table; **Show All** brings them back.\n"
                "- **Edit** (the orange pencil icon) selects the row and opens "
                "the sidebar's **Edit** mode with its business name, ABN, tax "
                "year and GST rate. **Save** keeps its tables and transactions; "
                "**Cancel** returns to New mode.\n"
                "- **Delete** (the red bin icon) shows the row counts, asks for "
                "confirmation and saves a timestamped backup in backups/ before "
                "removing anything. The tour never confirms Delete for you, "
                "and clicking elsewhere in the app is never blocked."
            ),
            "tab": "Worksheets",
            "target": lambda w: [getattr(w.worksheets_tab, "table", None)],
            "spot": lambda w: [getattr(w.worksheets_tab, "table", None)],
            "required_click": lambda w: [getattr(w.worksheets_tab, "table", None)],
            "required_label": "Click a worksheet row in the table",
        },
        "categories_nav": {
            "key": "categories_nav",
            "chapter": "Chapter 3 \u00b7 Categories",
            "title": "Hands-on: open Categories",
            "body": (
                "## Click the Categories tab yourself\n"
                "Click the highlighted **Categories** button in the single top "
                "navigation row. The tutorial is non-blocking: the tab changes "
                "immediately and the help card moves aside, so you can always "
                "operate the app normally while the tour is open.\n"
                "- Categories stores the three lists that feed your entry "
                "forms: **INCOME**, **EXPENSE** and **EMPLOYEES**.\n"
                "- If you have no categories yet, add one with the form on the "
                "left; the tour itself never saves or deletes anything for you."
            ),
            "tab": "Worksheets",
            "target": lambda w: [_nav_button(w, "Categories")],
            "spot": lambda w: [_nav_button(w, "Categories")],
            "required_click": lambda w: [_nav_button(w, "Categories")],
            "required_label": "Click Categories in the top navigation row",
        },
        "categories_save": {
            "key": "categories_save",
            "chapter": "Chapter 3 \u00b7 Categories",
            "title": "Watch: Save, Update and Delete Category",
            "body": (
                "## The category form buttons\n"
                "The pointer demonstrates where **Save** sits without pressing "
                "it for you. On the Categories form:\n"
                "- **Save** adds a new category (it changes to **Update** when "
                "you select a row); blank names show a prompt, and a possible "
                "duplicate asks first.\n"
                "- **Cancel** clears the form and returns to New mode; it does "
                "not delete anything.\n"
                "- **Delete Category** removes the selected category only after "
                "you confirm; existing transactions keep their old text until "
                "you edit them.\n"
                "Try typing a name and saving it yourself when you want to "
                "create a category; the watch animation is only a guide."
            ),
            "tab": "Categories",
            "target": lambda w: [
                getattr(w, "cat_save", None),
                getattr(w, "cat_cancel", None),
                getattr(w, "cat_delete", None),
                getattr(w, "cat_name", None),
            ],
            "spot": lambda w: [
                getattr(w, "cat_save", None),
                getattr(w, "cat_cancel", None),
                getattr(w, "cat_delete", None),
            ],
            "demo_click": lambda w: [getattr(w, "cat_save", None)],
        },
        "records_nav": {
            "key": "records_nav",
            "chapter": "Chapter 4 \u00b7 Income, expenses and wages",
            "title": "Hands-on: open the Income tab",
            "body": (
                "## Click Income to start entering records\n"
                "Click the highlighted **Income** button in the top navigation "
                "row. Income, **Expenses** and **Wages** all share the same "
                "layout: a top strip of filters and exports, a records table "
                "with a TOTAL footer, and a New/Edit entry panel on the left.\n"
                "- The active worksheet stays selected while you move between "
                "tabs; the status bar names it at the bottom.\n"
                "- Your existing rows are never changed by the tour."
            ),
            "tab": "Worksheets",
            "target": lambda w: [_nav_button(w, "Income")],
            "spot": lambda w: [_nav_button(w, "Income")],
            "required_click": lambda w: [_nav_button(w, "Income")],
            "required_label": "Click Income in the top navigation row",
        },
        "records_search": {
            "key": "records_search",
            "chapter": "Chapter 4 \u00b7 Income, expenses and wages",
            "title": "Hands-on: search, Filter and sort a records table",
            "body": (
                "## Find and order the rows on screen\n"
                "Click the highlighted **Search** box and type a word or amount. "
                "Matching text is highlighted in the table; turn on **Filter** "
                "to hide the rows that do not match (the footer changes from "
                "**TOTAL** to **FILTERED**). Press **Esc** in the search box to "
                "clear it.\n"
                "- Click a column header once to sort ascending and again to "
                "sort descending.\n"
                "- The category or employee dropdown beside the period buttons "
                "narrows the list, and **All**, **Q1**, **Q2**, **Q3**, **Q4** "
                "choose the whole year or one quarter.\n"
                "- **Shift-click** or **Ctrl-click** selects several rows for "
                "batch edit or bulk delete (after confirmation)."
            ),
            "tab": "Income",
            "target": lambda w: [
                getattr(_record_view(w, "income"), "search", None),
                getattr(_record_view(w, "income"), "filter_btn", None),
                _table(w, "income"),
            ],
            "spot": lambda w: [
                getattr(_record_view(w, "income"), "search", None),
                getattr(_record_view(w, "income"), "filter_btn", None),
            ],
            "required_click": lambda w: [
                getattr(_record_view(w, "income"), "search", None)
            ],
            "required_label": "Click the Search box on the Income tab",
        },
        "records_export_demo": {
            "key": "records_export_demo",
            "chapter": "Chapter 4 \u00b7 Income, expenses and wages",
            "title": "Watch: Export PDF, CSV and TSV",
            "body": (
                "## Export exactly the rows you see\n"
                "The pointer demonstrates the **Export PDF**, **Export CSV** and "
                "**Export TSV** buttons above the records table. Clicking one "
                "opens a save dialog; the tour never confirms a save dialog or "
                "writes a file for you.\n"
                "- The selected period, category or employee dropdown, search "
                "text and displayed sort order all apply to the export.\n"
                "- PDF exports use the detailed layout with the business name "
                "and ABN header, full columns, a totals row and a page footer "
                "reading Page N of M.\n"
                "- Save dialogs start in the worksheet's exports/ folder and let "
                "you choose another destination."
            ),
            "tab": "Income",
            "target": lambda w: [
                getattr(_record_view(w, "income"), "export_pdf", None),
                getattr(_record_view(w, "income"), "export_csv", None),
                getattr(_record_view(w, "income"), "export_tsv", None),
                _table(w, "income"),
            ],
            "spot": lambda w: [
                getattr(_record_view(w, "income"), "export_pdf", None),
                getattr(_record_view(w, "income"), "export_csv", None),
                getattr(_record_view(w, "income"), "export_tsv", None),
            ],
            "demo_click": lambda w: [
                getattr(_record_view(w, "income"), "export_pdf", None)
            ],
        },
        "bas_nav": {
            "key": "bas_nav",
            "chapter": "Chapter 5 \u00b7 BAS and data health",
            "title": "Hands-on: open the BAS tab",
            "body": (
                "## Click BAS to see your statement\n"
                "Click the highlighted **BAS** button in the top navigation row. "
                "The BAS sheet is calculated from your income, expense and wage "
                "rows and the rules.json ATO rate table; the transaction "
                "figures G1, G2, G3, G10, G11, W1 to W5, 1A and 1B are never "
                "typed in by hand.\n"
                "- The sheet recalculates whenever you change entries or the "
                "selected period.\n"
                "- It calculates and exports figures only; it never lodges with "
                "the ATO."
            ),
            "tab": "Worksheets",
            "target": lambda w: [_nav_button(w, "BAS")],
            "spot": lambda w: [_nav_button(w, "BAS")],
            "required_click": lambda w: [_nav_button(w, "BAS")],
            "required_label": "Click BAS in the top navigation row",
        },
        "bas_form_gst": {
            "key": "bas_form_gst",
            "chapter": "Chapter 5 \u00b7 BAS and data health",
            "title": "Watch: My BAS Form and GST reporting option",
            "body": (
                "## Two pickers shape the BAS sheet\n"
                "The pointer shows where the **My BAS Form** picker sits in the "
                "sidebar and the **GST** reporting option sits at the top of the "
                "GST card. The tour only demonstrates them: click a picker "
                "yourself whenever you want to change it.\n"
                "- **My BAS Form** offers **Show All Options**, **Simpler BAS** "
                "and **Form A/C/D/F/U/V/W/X**. The choice is saved per worksheet; "
                "unused fields are hidden on screen and left out of the PDF while "
                "every total still counts.\n"
                "- **GST option 1** shows the G1-G11 labels; **GST option 2** "
                "replaces them with the annual GST report explanation; **GST "
                "option 3** shows **G21**, **G22**, **G23**, **G24**, a **?** "
                "help dialog and **Save**. Changes are saved for the selected "
                "quarter and are read-only on Annual."
            ),
            "tab": "BAS",
            "target": lambda w: [
                getattr(w.bas_sheet, "form_picker", None),
                getattr(w.bas_sheet, "gst_option", None),
                getattr(w.bas_sheet, "sidebar", None),
            ],
            "spot": lambda w: [getattr(w.bas_sheet, "sidebar", None)],
            "demo_click": lambda w: [
                getattr(w.bas_sheet, "form_picker", None)
            ],
        },
        "reports_nav": {
            "key": "reports_nav",
            "chapter": "Chapter 6 \u00b7 Reports and exports",
            "title": "Hands-on: open Reports",
            "body": (
                "## Click Reports to run a summary\n"
                "Click the highlighted **Reports** button in the top navigation "
                "row. Reports has a left panel for choosing the kind, period "
                "and GST/tax mode, and a table on the right showing the figures "
                "for the active worksheet.\n"
                "- Summary kinds are **Income**, **Expenses**, **Wages**, "
                "**Superannuation** and **Profit and Loss**.\n"
                "- Detailed kinds are **Income Transactions**, **Expenses "
                "Transactions** and **Wages Transactions**."
            ),
            "tab": "Worksheets",
            "target": lambda w: [_nav_button(w, "Reports")],
            "spot": lambda w: [_nav_button(w, "Reports")],
            "required_click": lambda w: [_nav_button(w, "Reports")],
            "required_label": "Click Reports in the top navigation row",
        },
        "reports_mode": {
            "key": "reports_mode",
            "chapter": "Chapter 6 \u00b7 Reports and exports",
            "title": "Hands-on: change the report mode",
            "body": (
                "## Inc. GST, Ex. GST and GST only\n"
                "Click the highlighted **Ex. GST** mode button in the Reports "
                "options panel. Switching modes redraws the table immediately; "
                "it never changes your underlying transactions.\n"
                "- Income and expense reports offer **Inc. GST**, **Ex. GST** and "
                "**GST**. Wages reports relabel the same buttons **Inc. Tax**, "
                "**Ex. Tax** and **Tax** (the withheld amount); superannuation "
                "has no GST/tax mode and disables them.\n"
                "- **Profit and Loss** is always GST-exclusive and uses its own "
                "period picker (Full year, Jul-Sep, Oct-Dec, Jan-Mar, Apr-Jun).\n"
                "- Categories or employees with no activity in the selected "
                "period are hidden so the report stays readable."
            ),
            "tab": "Reports",
            "target": lambda w: [
                getattr(w, "report_mode_buttons", {}).get("inc"),
                getattr(w, "report_mode_buttons", {}).get("ex"),
                getattr(w, "report_mode_buttons", {}).get("gst"),
                getattr(w, "pl_period", None),
            ],
            "spot": lambda w: [
                getattr(w, "report_mode_buttons", {}).get("inc"),
                getattr(w, "report_mode_buttons", {}).get("ex"),
                getattr(w, "report_mode_buttons", {}).get("gst"),
            ],
            "required_click": lambda w: [
                getattr(w, "report_mode_buttons", {}).get("ex")
            ],
            "required_label": "Click Ex. GST in the Reports options panel",
        },
        "settings_tabs": {
            "key": "settings_tabs",
            "chapter": "Chapter 8 \u00b7 Settings and updates",
            "title": "Watch: open Settings for Theme, Layout, About and Tutorial",
            "body": (
                "## Open the Settings dialog yourself\n"
                "The pointer shows the **gear** button in the bottom bar; click "
                "it whenever you like. The tutorial stays open alongside the "
                "dialog because it is non-blocking.\n"
                "- **Appearance** has **Theme**, **Layout**, **UI style** and "
                "**Sound effects**; changes preview immediately and **Cancel** "
                "restores the previous look.\n"
                "- **Cloud Backup** shows Google Drive status and the **Sign in "
                "with Google**, **Sync now** and **Disconnect** controls.\n"
                "- **About** shows the version, the MIT licence, the clickable "
                "GitHub and ATO links and the not tax advice / does not lodge "
                "note.\n"
                "- The footer **Tutorial** button replays this walkthrough; "
                "**OK** or **Cancel** closes Settings and returns to the app. "
                "The half-moon/sun button still switches light and dark mode."
            ),
            "tab": None,
            "target": lambda w: [
                getattr(w, "settings_btn", None),
                getattr(w, "theme_btn", None),
            ],
            "spot": lambda w: [getattr(w, "settings_btn", None)],
            "demo_click": lambda w: [getattr(w, "settings_btn", None)],
        },
    }


def build_steps(win):
    """Rich coach-mark steps targeting real widgets, with hands-on actions."""
    steps = _base_steps(win)
    by_key = {step["key"]: step for step in steps}

    welcome = by_key["welcome"]
    welcome["body"] = (
        "## Welcome to the interactive tour\n"
        "This tutorial is a non-blocking, hands-on practice run over your "
        "current worksheet (treat it as a blank practice worksheet): it never "
        "edits, deletes or confirms anything for you, and it leaves no test "
        "data behind. It shows you all the buttons to click to help you manage "
        "your finance records, and if no worksheet exists yet it guides you to "
        "create one on the Worksheets page. A fake pointer and click ripple "
        "demonstrate where to click; on hands-on steps you click the real "
        "highlighted control yourself to continue.\n\n"
        + str(welcome["body"])
    )

    # Existing steps: add compact spotlights and safe hands-on targets.
    by_key["worksheet_bar"].update({
        "spot": lambda w: [_nav_button(w, "Worksheets")],
        "required_click": lambda w: [_nav_button(w, "Worksheets")],
        "required_label": "Click the highlighted Worksheets tab top-left",
    })
    by_key["worksheet_dialog"].update({
        "spot": lambda w: [getattr(getattr(w, "worksheets_tab", None), "sidebar", None)],
        "required_click": lambda w: [
            getattr(getattr(w, "worksheets_tab", None), "new_business", None)
        ],
        "required_label": "Click the New business field in the sidebar",
    })
    by_key["worksheet_manager"].update({
        "spot": lambda w: [
            getattr(getattr(w, "worksheets_tab", None), "banner", None),
            getattr(getattr(w, "worksheets_tab", None), "show_all_btn", None),
            getattr(getattr(w, "worksheets_tab", None), "hide_completed_btn", None),
            getattr(getattr(w, "worksheets_tab", None), "import_btn", None),
        ],
        "required_click": lambda w: [
            getattr(getattr(w, "worksheets_tab", None), "show_all_btn", None)
        ],
        "required_label": "Click Show All above the worksheet table",
    })
    by_key["categories_overview"].update({
        "spot": lambda w: [_category_table(w, "INCOME")],
        "required_click": lambda w: [_category_table(w, "INCOME")],
        "required_label": "Click a row in the INCOME categories table",
    })
    by_key["category_fields"].update({
        "spot": lambda w: [
            getattr(w, "cat_type", None),
            getattr(w, "cat_name", None),
            getattr(w, "cat_buse", None),
            getattr(w, "cat_gst", None),
            getattr(w, "cat_super", None),
        ],
        "required_click": lambda w: [getattr(w, "cat_name", None)],
        "required_label": "Click the Category Name field",
    })
    by_key["income"].update({
        "spot": lambda w: [
            (getattr(w, "entry_panels", {}) or {}).get("income")
        ],
        "required_click": lambda w: [_entry_field(w, "income", "total")],
        "required_label": "Click the Total box in the Income entry panel",
    })
    by_key["expenses"].update({
        "spot": lambda w: [
            (getattr(w, "entry_panels", {}) or {}).get("expenses")
        ],
        "required_click": lambda w: [_entry_field(w, "expenses", "business_use")],
        "required_label": "Click the Business Use box in the Expenses panel",
    })
    by_key["wages"].update({
        "spot": lambda w: [
            (getattr(w, "entry_panels", {}) or {}).get("wages")
        ],
        "required_click": lambda w: [_entry_field(w, "wages", "total")],
        "required_label": "Click the Total Wages box in the Wages panel",
    })
    by_key["records_tools"].update({
        "spot": lambda w: _records_strip(w, "income"),
        "required_click": lambda w: [
            _record_view(w, "income").period.buttons[1]
            if _record_view(w, "income") is not None else None
        ],
        "required_label": "Click Q1 in the period filter above the table",
    })
    by_key["repeats"].update({
        "spot": lambda w: [
            _entry_field(w, "income", k)
            for k in ("repeat", "every", "until", "date", "category")
        ],
        "demo_click": lambda w: [_entry_field(w, "income", "repeat")],
    })
    by_key["bas_overview"].update({
        "spot": lambda w: list(
            (getattr(getattr(w, "bas_sheet", None), "period_buttons", {}) or {}).values()
        ),
        "required_click": lambda w: [_bas_period(w, 1)],
        "required_label": "Click Q1 Jul-Sep in the BAS period bar",
    })
    by_key["bas_extras"].update({
        "spot": lambda w: [getattr(getattr(w, "bas_sheet", None), "owe_card", None)],
        "demo_click": lambda w: [getattr(getattr(w, "bas_sheet", None), "owe_card", None)],
    })
    by_key["data_health"].update({
        "spot": lambda w: [
            getattr(getattr(w, "health_tab", None), "summary", None),
            getattr(getattr(w, "health_tab", None), "refresh_btn", None),
        ],
        "required_click": lambda w: [
            getattr(getattr(w, "health_tab", None), "refresh_btn", None)
        ],
        "required_label": "Click Refresh on the Data Health tab",
    })
    by_key["bas_actions"].update({
        "spot": lambda w: [
            getattr(getattr(w, "bas_sheet", None), attr, None)
            for attr in ("monthly_btn", "copy_btn", "export_pdf_btn",
                         "export_html_btn", "export_csv_btn")
        ],
        "required_click": lambda w: [
            getattr(getattr(w, "bas_sheet", None), "copy_btn", None)
        ],
        "required_label": "Click Copy summary on the BAS tab",
        "demo_click": lambda w: [
            getattr(getattr(w, "bas_sheet", None), "monthly_btn", None)
        ],
    })
    by_key["reports"].update({
        "spot": lambda w: [getattr(w, "report_panel", None)],
        "required_click": lambda w: [
            (getattr(w, "report_period_buttons", {}) or {}).get("monthly")
        ],
        "required_label": "Click Monthly under Options on Reports",
    })
    by_key["report_transactions"].update({
        "spot": lambda w: [getattr(w, "report_panel", None)],
        "required_click": lambda w: [
            (getattr(w, "report_kind_buttons", {}) or {}).get("income_transactions")
        ],
        "required_label": "Click Income Transactions on Reports",
    })
    by_key["exports"].update({
        "spot": lambda w: [getattr(w, "export_btn", None)],
        "demo_click": lambda w: [getattr(w, "export_btn", None)],
    })
    by_key["cloud_sync"].update({
        "spot": lambda w: [getattr(w, "settings_btn", None)],
        "demo_click": lambda w: [getattr(w, "settings_btn", None)],
    })
    by_key["settings"].update({
        "spot": lambda w: [
            getattr(w, "settings_btn", None),
            getattr(w, "theme_btn", None),
        ],
        "required_click": lambda w: [getattr(w, "theme_btn", None)],
        "required_label": "Click the light/dark switch in the bottom-right corner",
        "demo_click": lambda w: [getattr(w, "theme_btn", None)],
    })
    by_key["updates"].update({
        "spot": lambda w: [w.statusBar() if hasattr(w, "statusBar") else None],
        "demo_click": lambda w: [w.statusBar() if hasattr(w, "statusBar") else None],
    })
    finish = by_key["finish"]
    finish["body"] = str(finish["body"]) + (
        "\n\nThe tour never blocks the app: every highlighted control stays "
        "clickable, a wrong click only shows a gentle hint, and nothing is "
        "changed or confirmed for you."
    )

    extra = _build_new_steps(win)
    before = {
        "categories_overview": ["categories_nav"],
        "income": ["records_nav"],
        "bas_overview": ["bas_nav"],
        "reports": ["reports_nav"],
    }
    after = {
        "worksheet_manager": ["worksheet_table"],
        "category_fields": ["categories_save"],
        "records_tools": ["records_search", "records_export_demo"],
        "bas_overview": ["bas_form_gst"],
        "reports": ["reports_mode"],
        "settings": ["settings_tabs"],
    }
    out = []
    for step in steps:
        for key in before.get(step["key"], []):
            out.append(extra[key])
        out.append(step)
        for key in after.get(step["key"], []):
            out.append(extra[key])
    return out


class TutorialOverlay(QWidget):
    """Non-blocking guided tour: a click-through paint layer and a card.

    ``TutorialOverlay`` itself is the mouse-transparent scrim that paints the
    dim cutout, spotlight, glow, fake pointer and click ripple.  The themed
    interactive ``card`` is a separate sibling child of the main window, so it
    only consumes mouse events inside its own bounds while every other widget
    in the app remains clickable.  Hands-on steps listen for the user's own
    click on the highlighted target; a wrong click never blocks the app and
    instead shows a gentle hint pulse.
    """

    closed = Signal(str)
    _MOVE_MS = 650
    _CLICK_MS = 650
    _HOLD_MS = 700
    _TICK_MS = 16

    def __init__(self, main_window, settings=None, steps=None, mark_seen=True,
                 parent=None):
        host = parent if parent is not None else main_window
        super().__init__(host)
        self.main_window = main_window
        self._host = host
        self.settings = settings if settings is not None else getattr(
            main_window, "settings", None)
        self.mark_seen = bool(mark_seen)
        self.steps = steps if steps is not None else build_steps(main_window)
        self.index = 0
        self.spot_rect = QRect()
        self._done = False
        self._original_tab = self._current_tab_index()

        # Interactive requirement state.
        self._required_targets = []
        self._requires_click = False
        self._required_satisfied = True
        self._pending_complete_index = -1
        self._required_hint = ""
        self._target_connections = []

        # Animation state (fake pointer + click ripple + hint pulse).
        self.pointer_pos = QPointF()
        self.fake_cursor_pos = QPointF()
        self._pointer_start = QPointF()
        self._pointer_target_pos = QPointF()
        self._pointer_progress = 0.0
        self._ripple_progress = 0.0
        self._animation_phase = "idle"
        self._anim_elapsed = 0.0
        self._pointer_demo = False
        self._hint_pulse = 0.0
        self._anim_timer = QTimer(self)
        self._anim_timer.setInterval(self._TICK_MS)
        self._anim_timer.timeout.connect(self._on_animation_tick)
        self.animation_timer = self._anim_timer

        # The scrim is purely visual and never grabs mouse input.
        self.setObjectName("tutorialOverlay")
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setAccessibleName("OpenAusBAS guided tour")
        self.setAccessibleDescription(
            "Step-by-step help for OpenAusBAS. Click the highlighted control "
            "on hands-on steps, or use Next and Back, or press Escape to close.")
        if main_window is not None:
            self.setGeometry(main_window.rect())

        # The interactive card is a sibling of the scrim, parented to the
        # window so it is not part of the transparent paint widget.
        self.card = QFrame(host)
        self.card.setObjectName("tutorialCard")
        self.card.setAccessibleName("Tutorial step")
        self._build_card()
        self._install_filters()
        self._show_step(0)

    # ---- construction ---------------------------------------------------
    def _build_card(self):
        layout = QVBoxLayout(self.card)
        layout.setContentsMargins(18, 14, 18, 14)
        layout.setSpacing(8)

        meta = QHBoxLayout()
        meta.setSpacing(8)
        self.chapter_label = QLabel("")
        self.chapter_label.setObjectName("tutorialChapter")
        self.chapter_label.setWordWrap(True)
        self.chapter_label.setAccessibleName("Tutorial chapter")
        meta.addWidget(self.chapter_label, 1)
        self.step_label = QLabel("")
        self.step_label.setObjectName("tutorialStep")
        self.step_label.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.step_label.setAccessibleName("Tutorial progress")
        meta.addWidget(self.step_label, 0)
        layout.addLayout(meta)

        self.progress_bar = QProgressBar()
        self.progress_bar.setObjectName("tutorialProgress")
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setFixedHeight(6)
        self.progress_bar.setAccessibleName("Tutorial progress")
        layout.addWidget(self.progress_bar)

        self.title_label = QLabel("")
        self.title_label.setObjectName("tutorialTitle")
        self.title_label.setWordWrap(True)
        self.title_label.setAccessibleName("Tutorial title")
        layout.addWidget(self.title_label)

        self.body_scroll = QScrollArea()
        self.body_scroll.setObjectName("tutorialBodyScroll")
        self.body_scroll.setWidgetResizable(True)
        self.body_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.body_scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.body_scroll.setMinimumHeight(90)
        self.body_scroll.setMaximumHeight(300)
        self.body_scroll.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.body_scroll.setAccessibleName("Tutorial help text")
        body_content = QWidget()
        body_content.setObjectName("tutorialBodyContent")
        body_layout = QVBoxLayout(body_content)
        body_layout.setContentsMargins(0, 0, 0, 0)
        body_layout.setSpacing(0)
        body_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.body_label = QLabel("")
        self.body_label.setObjectName("tutorialBody")
        self.body_label.setWordWrap(True)
        self.body_label.setTextFormat(Qt.TextFormat.RichText)
        self.body_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse)
        self.body_label.setAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self.body_label.setAccessibleName("Tutorial help text")
        body_layout.addWidget(self.body_label)
        self.body_scroll.setWidget(body_content)
        layout.addWidget(self.body_scroll, 1)

        self.hint_label = QLabel("")
        self.hint_label.setObjectName("tutorialHint")
        self.hint_label.setWordWrap(True)
        self.hint_label.setAccessibleName("Tutorial action hint")
        self.hint_label.hide()
        layout.addWidget(self.hint_label)

        buttons = QHBoxLayout()
        buttons.setSpacing(6)
        self.back_btn = QPushButton("Back")
        self.back_btn.setObjectName("tutorialBack")
        self.back_btn.setToolTip("Go to the previous step (Left arrow)")
        self.back_btn.clicked.connect(self.back)
        buttons.addWidget(self.back_btn)
        self.skip_btn = QPushButton("Skip")
        self.skip_btn.setObjectName("tutorialSkip")
        self.skip_btn.setToolTip("Close the tour (Esc)")
        self.skip_btn.clicked.connect(self.skip)
        buttons.addWidget(self.skip_btn)
        buttons.addStretch(1)
        self.next_btn = QPushButton("Next")
        self.next_btn.setObjectName("tutorialPrimary")
        self.next_btn.setToolTip("Go to the next step (Right arrow or Enter)")
        self.next_btn.clicked.connect(self.next)
        buttons.addWidget(self.next_btn)
        layout.addLayout(buttons)
        self.apply_theme()

    def apply_theme(self):
        c = theme.colors()
        m = theme.metrics()
        border = max(1, int(m.get("border_width", 1)))
        radius = max(8, int(m.get("card_radius", 10)))
        title_px = max(16, int(round(18 * m.get("font_scale", 1.0))))
        body_px = max(12, int(round(13 * m.get("font_scale", 1.0))))
        self.card.setStyleSheet(
            f"QFrame#tutorialCard {{ background-color: {c['surface']};"
            f" border: {border + 1}px solid {c['accent']};"
            f" border-radius: {radius}px; }}"
            f"QLabel {{ background: transparent; color: {c['text']}; }}"
            f"QLabel#tutorialChapter {{ color: {c['accent_text']};"
            f" font-weight: 700; }}"
            f"QLabel#tutorialStep {{ color: {c['muted']}; font-weight: 600; }}"
            f"QLabel#tutorialTitle {{ color: {c['text']}; font-weight: 700;"
            f" font-size: {title_px}px; }}"
            f"QLabel#tutorialBody {{ color: {c['text']};"
            f" font-size: {body_px}px; }}"
            f"QLabel#tutorialHint {{ color: {c['accent_text']};"
            f" font-weight: 700; }}"
            f"QScrollArea#tutorialBodyScroll {{ background: transparent;"
            f" border: none; }}"
            f"QScrollArea#tutorialBodyScroll > QWidget > QWidget {{"
            f" background: transparent; }}"
            f"QWidget#tutorialBodyContent {{ background: transparent; }}"
            f"QProgressBar#tutorialProgress {{ background-color:"
            f" {c['border_soft']}; border: none; border-radius: 3px; }}"
            f"QProgressBar#tutorialProgress::chunk {{ background-color:"
            f" {c['accent']}; border-radius: 3px; }}"
            f"QPushButton {{ color: {c['text']}; padding: {m['button_padding']};"
            f" border-radius: {m['radius']}px; border: {border}px solid {c['border']};"
            f" background-color: {c['button_bg']}; }}"
            f"QPushButton:hover {{ background-color: {c['button_hover']};"
            f" border-color: {c['accent']}; }}"
            f"QPushButton:disabled {{ color: {c['muted']};"
            f" background-color: {c['disabled_bg']}; }}"
            f"QPushButton#tutorialPrimary {{ background-color: {c['accent_dark']};"
            f" color: {c['on_accent']}; border-color: {c['accent_dark']};"
            f" font-weight: 600; }}"
            f"QPushButton#tutorialPrimary:hover {{"
            f" background-color: {c['accent_hover']};"
            f" border-color: {c['accent_hover']}; }}"
        )
        self.update()
        if getattr(self, "card", None) is not None:
            self.card.update()

    # ---- helpers / state ------------------------------------------------
    def _current_tab_index(self):
        tabs = getattr(self.main_window, "tabs", None)
        try:
            return tabs.currentIndex() if tabs is not None else -1
        except Exception:
            return -1

    def _restore_tab(self):
        tabs = getattr(self.main_window, "tabs", None)
        if tabs is None or self._original_tab is None or self._original_tab < 0:
            return
        try:
            if self._original_tab < tabs.count():
                tabs.setCurrentIndex(self._original_tab)
        except Exception:
            pass

    @property
    def step(self):
        if 0 <= self.index < len(self.steps):
            return self.steps[self.index]
        return {}

    def _resolve_widgets(self, spec):
        """Resolve a callable/list target spec to concrete QWidget objects."""
        if spec is None:
            return []
        try:
            result = spec(self.main_window) if callable(spec) else spec
        except Exception:
            return []
        out = []

        def add(value):
            if value is None:
                return
            if isinstance(value, (list, tuple, set)):
                for item in value:
                    add(item)
            elif isinstance(value, QWidget):
                out.append(value)

        add(result)
        return out

    @staticmethod
    def _unique_widgets(widgets):
        seen = set()
        out = []
        for widget in widgets:
            if widget is None:
                continue
            key = id(widget)
            if key in seen:
                continue
            seen.add(key)
            out.append(widget)
        return out

    def _required_widgets(self, step=None):
        step = step or self.step
        for key in ("required_click", "click_target", "required_target",
                    "action_target"):
            widgets = self._resolve_widgets(step.get(key))
            if widgets:
                return self._unique_widgets(widgets)
        action = step.get("action")
        if isinstance(action, dict) and action.get("type") in (None, "click"):
            widgets = self._resolve_widgets(
                action.get("target") or action.get("click"))
            if widgets:
                return self._unique_widgets(widgets)
        return []

    def _spot_widgets(self, step=None):
        step = step or self.step
        widgets = self._resolve_widgets(step.get("spot"))
        if widgets:
            return widgets
        return self._resolve_widgets(step.get("target"))

    def _demo_widgets(self, step=None):
        step = step or self.step
        widgets = self._resolve_widgets(step.get("demo_click"))
        if widgets:
            return widgets
        required = self._required_widgets(step)
        if required:
            return required
        return self._spot_widgets(step)

    def _install_filters(self):
        app = QApplication.instance()
        if app is not None:
            app.installEventFilter(self)
        if self.main_window is not None:
            self.main_window.installEventFilter(self)

    def _remove_filters(self):
        try:
            app = QApplication.instance()
            if app is not None:
                app.removeEventFilter(self)
        except Exception:
            pass
        try:
            if self.main_window is not None:
                self.main_window.removeEventFilter(self)
        except Exception:
            pass

    def _clear_required_connections(self):
        for button, slot in self._target_connections:
            try:
                button.clicked.disconnect(slot)
            except Exception:
                pass
        self._target_connections = []

    def _connect_required_targets(self):
        self._clear_required_connections()
        for target in self._required_targets:
            if not isinstance(target, QAbstractButton):
                continue

            def slot(*_a):
                self._on_required_target_activated(from_button_clicked=True)

            try:
                target.clicked.connect(slot)
                self._target_connections.append((target, slot))
            except Exception:
                pass

    def _show_step(self, index):
        if self._done:
            return
        if not self.steps:
            self._finish("skip")
            return
        self.index = max(0, min(len(self.steps) - 1, int(index)))
        self._pending_complete_index = -1
        self._clear_required_connections()
        step = self.step
        tab = step.get("tab")
        tabs = getattr(self.main_window, "tabs", None)
        if tab and tabs is not None:
            tab_idx = _tab_index(self.main_window, tab)
            if tab_idx >= 0:
                tabs.setCurrentIndex(tab_idx)
        chapter = str(step.get("chapter") or "Guided tour")
        title = str(step.get("title") or "")
        body = str(step.get("body") or "")
        self.chapter_label.setText(chapter)
        self.step_label.setText(
            f"Step {self.index + 1} of {len(self.steps)}")
        self.progress_bar.setRange(0, max(1, len(self.steps)))
        self.progress_bar.setValue(self.index + 1)
        self.title_label.setText(title)
        self.body_label.setText(format_tutorial_body(body))
        self.body_label.setAccessibleDescription(body)
        self.body_scroll.verticalScrollBar().setValue(0)
        self.setAccessibleDescription(f"{chapter}. {title}. {body}")

        self._required_targets = self._required_widgets(step)
        self._requires_click = bool(self._required_targets)
        self._required_satisfied = not self._requires_click
        self._required_hint = str(
            step.get("required_label")
            or "Click the highlighted control to continue.")
        if self._requires_click:
            self.hint_label.setText("Hands-on: " + self._required_hint + ".")
            self.hint_label.show()
        else:
            demo = step.get("demo_click")
            if demo is not None:
                self.hint_label.setText(
                    "Watch the pointer demonstration, then click Next.")
                self.hint_label.show()
            elif step.get("target") is not None:
                self.hint_label.setText(
                    "You can click controls in the app yourself while the "
                    "tour stays open.")
                self.hint_label.show()
            else:
                self.hint_label.setText("")
                self.hint_label.hide()
        self._connect_required_targets()

        self.back_btn.setEnabled(self.index > 0)
        last = self.index >= len(self.steps) - 1
        self.next_btn.setText("Done" if last else "Next")
        self.next_btn.setEnabled(not self._requires_click)
        if self._requires_click:
            self.next_btn.setToolTip(
                "Click the highlighted control to continue (or use Skip/Esc)")
        elif last:
            self.next_btn.setToolTip("Close the tour")
        else:
            self.next_btn.setToolTip(
                "Go to the next step (Right arrow or Enter)")
        self._update_geometry()
        self._start_pointer_animation()
        self.card.raise_()
        QTimer.singleShot(0, self._deferred_refresh)

    def _deferred_refresh(self):
        if self._done:
            return
        try:
            self._update_geometry()
            self._sync_pointer_target()
        except RuntimeError:
            pass

    def next(self):
        if self._done:
            return
        if self._requires_click and not self._required_satisfied:
            self._on_wrong_action()
            return
        self._pending_complete_index = -1
        if self.index >= len(self.steps) - 1:
            self._finish("finish")
        else:
            self._show_step(self.index + 1)

    def back(self):
        if self._done:
            return
        if self.index > 0:
            self._show_step(self.index - 1)

    def skip(self):
        self._finish("skip")

    def finish(self):
        self._finish("finish")

    def _finish(self, reason):
        if self._done:
            return
        self._done = True
        self._shutdown()
        self._restore_tab()
        if self.mark_seen:
            mark_tutorial_seen(self.settings)
        try:
            self.closed.emit(reason)
        except Exception:
            pass
        self.hide()
        self.deleteLater()

    def _shutdown(self):
        self._clear_required_connections()
        self._remove_filters()
        try:
            self._anim_timer.stop()
        except Exception:
            pass
        self._pointer_demo = False
        self._animation_phase = "idle"
        self._requires_click = False
        card = getattr(self, "card", None)
        if card is not None:
            try:
                card.hide()
                card.deleteLater()
            except RuntimeError:
                pass

    # ---- geometry/painting ----------------------------------------------
    @staticmethod
    def _raw_widget_rect(widget, host):
        try:
            if widget is None or not widget.isVisible():
                return QRect()
            if widget is host:
                top_left = QPoint(0, 0)
            else:
                top_left = widget.mapTo(host, QPoint(0, 0))
            rect = QRect(top_left, widget.size())
        except (RuntimeError, TypeError, AttributeError):
            return QRect()
        # Clip targets inside a scroll viewport so a spotlight never lands on
        # hidden scrolled-away controls.
        try:
            parent = widget.parentWidget()
            while parent is not None and parent is not host:
                if isinstance(parent, QAbstractScrollArea):
                    vp = parent.viewport()
                    vp_rect = QRect(vp.mapTo(host, QPoint(0, 0)), vp.size())
                    rect = rect.intersected(vp_rect)
                    break
                parent = parent.parentWidget()
        except (RuntimeError, TypeError, AttributeError):
            pass
        try:
            return rect.intersected(host.rect())
        except (RuntimeError, TypeError, AttributeError):
            return QRect()

    def _target_rect(self):
        widgets = self._spot_widgets()
        if not widgets:
            return QRect()
        host = self._host if self._host is not None else self
        rect = QRect()
        for widget in widgets:
            candidate = self._raw_widget_rect(widget, host)
            if candidate.isNull() or candidate.width() <= 0 or candidate.height() <= 0:
                continue
            rect = candidate if rect.isNull() else rect.united(candidate)
        if rect.isNull():
            return QRect()
        if host is not self:
            origin = self.mapFrom(host, QPoint(0, 0))
            rect = rect.translated(-origin)
        return rect.intersected(self.rect())

    def _update_geometry(self):
        host = self._host
        if host is not None:
            try:
                self.setGeometry(host.rect())
            except RuntimeError:
                return
        raw = self._target_rect()
        if raw.isNull():
            self.spot_rect = QRect()
        else:
            margin = 5
            self.spot_rect = raw.adjusted(
                -margin, -margin, margin, margin).intersected(self.rect())
        self._position_card()
        self.update()

    def _set_card_geometry(self, x, y, w, h):
        self.card.setFixedWidth(int(w))
        self.card.setMaximumHeight(max(180, min(560, self.height() - 24)))
        self.card.setGeometry(int(x), int(y), int(w), int(h))
        self.body_scroll.setMaximumHeight(
            max(90, min(300, int(h) - 145)))
        self.card.raise_()

    def _prepare_card_height(self, w, max_h):
        self.card.setFixedWidth(int(w))
        self.body_scroll.setMaximumHeight(max(100, min(300, max_h - 150)))
        self.card.layout().activate()
        self.card.adjustSize()
        return max(140, min(self.card.sizeHint().height(), max_h))

    def _position_card(self):
        width = max(1, self.width())
        height = max(1, self.height())
        margin = 16
        gap = 16
        base_w = min(480, max(240, width - 2 * margin))
        max_h = max(180, min(560, height - 2 * margin))
        base_h = self._prepare_card_height(base_w, max_h)
        spot = self.spot_rect
        if spot.isNull():
            x = (width - base_w) // 2
            y = (height - base_h) // 2
            self._set_card_geometry(x, y, base_w, base_h)
            return

        side_left = spot.left() - margin - gap
        side_right = width - spot.right() - 1 - margin - gap
        widths = [base_w]
        for side_w in (side_left, side_right):
            if side_w >= 220:
                widths.append(int(min(base_w, side_w)))
        tried = []
        for w in dict.fromkeys(widths):
            h = base_h if w == base_w else self._prepare_card_height(w, max_h)
            cx = spot.center().x() - w // 2
            options = [
                (cx, spot.bottom() + 1 + gap),
                (cx, spot.top() - gap - h),
                (spot.right() + 1 + gap, spot.center().y() - h // 2),
                (spot.left() - gap - w, spot.center().y() - h // 2),
            ]
            for x, y in options:
                x = max(margin, min(int(x), max(margin, width - w - margin)))
                y = max(margin, min(int(y), max(margin, height - h - margin)))
                rect = QRect(x, y, w, h)
                if not rect.intersects(spot):
                    self._set_card_geometry(x, y, w, h)
                    return
                tried.append((w, h, rect))

        # No completely free side: pick the candidate with the least overlap.
        best = None
        for order, (w, h, rect) in enumerate(tried):
            overlap = rect.intersected(spot)
            area = 0 if overlap.isEmpty() else overlap.width() * overlap.height()
            key = (area, order)
            if best is None or key < best[0]:
                best = (key, w, h, rect)
        if best is not None:
            _, w, h, rect = best
            self._set_card_geometry(rect.x(), rect.y(), w, h)

    # ---- animation ------------------------------------------------------
    @staticmethod
    def _ease(t):
        t = max(0.0, min(1.0, float(t)))
        return t * t * (3.0 - 2.0 * t)

    def _widget_center_in_self(self, widget):
        try:
            if widget is None or not widget.isVisible():
                return None
            host = self._host if self._host is not None else self
            if widget is host:
                center = QPointF(host.rect().center())
            elif widget is self:
                center = QPointF(self.rect().center())
            else:
                center = QPointF(widget.mapTo(host, widget.rect().center()))
            if host is not self:
                origin = self.mapFrom(host, QPoint(0, 0))
                center = QPointF(center.x() - origin.x(),
                                 center.y() - origin.y())
            return center
        except (RuntimeError, TypeError, AttributeError):
            return None

    def _pointer_target_point(self):
        for widget in self._demo_widgets():
            point = self._widget_center_in_self(widget)
            if point is not None:
                return point
        if not self.spot_rect.isNull():
            return QPointF(self.spot_rect.center())
        return None

    def _start_pointer_animation(self):
        self._anim_elapsed = 0.0
        self._pointer_progress = 0.0
        self._ripple_progress = 0.0
        self._hint_pulse = 0.0
        point = self._pointer_target_point()
        if point is None:
            self._pointer_demo = False
            self._animation_phase = "idle"
            self._anim_timer.stop()
            self.update()
            return
        self._pointer_demo = True
        self._pointer_target_pos = QPointF(point)
        self._set_pointer_start(point)
        self.pointer_pos = QPointF(self._pointer_start)
        self.fake_cursor_pos = QPointF(self.pointer_pos)
        self._animation_phase = "move"
        self._advance_animation(0)
        self._anim_timer.start()

    def _set_pointer_start(self, point):
        w = max(1, self.width())
        h = max(1, self.height())
        sx = max(12.0, min(w - 12.0, point.x() - 130.0))
        sy = max(12.0, min(h - 12.0, point.y() + 85.0))
        self._pointer_start = QPointF(sx, sy)

    def _sync_pointer_target(self):
        if not self._pointer_demo or self._done:
            return
        point = self._pointer_target_point()
        if point is None:
            self._pointer_demo = False
            self._anim_timer.stop()
            self._animation_phase = "idle"
            self.update()
            return
        if (abs(point.x() - self._pointer_target_pos.x()) > 1.0
                or abs(point.y() - self._pointer_target_pos.y()) > 1.0):
            self._pointer_target_pos = QPointF(point)
            if self._anim_elapsed < 48:
                self._set_pointer_start(point)
            self._advance_animation(0)

    def _on_animation_tick(self):
        self._advance_animation(self._TICK_MS)

    def _advance_animation(self, delta_ms=16):
        """Advance the fake pointer/ripple/hint animation by ``delta_ms``."""
        if self._done:
            return
        delta = float(delta_ms)
        if self._hint_pulse > 0.0:
            self._hint_pulse = max(0.0, self._hint_pulse - delta / 700.0)
        if self._pointer_demo:
            total = self._MOVE_MS + self._CLICK_MS + self._HOLD_MS
            self._anim_elapsed = (self._anim_elapsed + delta) % total
            elapsed = self._anim_elapsed
            if elapsed < self._MOVE_MS:
                self._animation_phase = "move"
                self._pointer_progress = elapsed / self._MOVE_MS
                self._ripple_progress = 0.0
                eased = self._ease(self._pointer_progress)
                self.pointer_pos = QPointF(
                    self._pointer_start.x()
                    + (self._pointer_target_pos.x() - self._pointer_start.x()) * eased,
                    self._pointer_start.y()
                    + (self._pointer_target_pos.y() - self._pointer_start.y()) * eased,
                )
            elif elapsed < self._MOVE_MS + self._CLICK_MS:
                self._animation_phase = "click"
                self._pointer_progress = 1.0
                self._ripple_progress = (
                    elapsed - self._MOVE_MS) / self._CLICK_MS
                self.pointer_pos = QPointF(self._pointer_target_pos)
            else:
                self._animation_phase = "hold"
                self._pointer_progress = 1.0
                self._ripple_progress = 0.0
                self.pointer_pos = QPointF(self._pointer_target_pos)
        else:
            self._animation_phase = "idle" if self._hint_pulse <= 0.0 else "hint"
            if self._hint_pulse <= 0.0:
                self._anim_timer.stop()
        self.fake_cursor_pos = QPointF(self.pointer_pos)
        self.update()

    def animation_state(self):
        """Snapshot of the fake pointer/click animation for tests/automation."""
        return {
            "active": self._anim_timer.isActive(),
            "phase": self._animation_phase,
            "pointer_progress": round(float(self._pointer_progress), 3),
            "ripple_progress": round(float(self._ripple_progress), 3),
            "pointer_pos": (round(self.pointer_pos.x(), 2),
                            round(self.pointer_pos.y(), 2)),
            "pointer_target": (round(self._pointer_target_pos.x(), 2),
                               round(self._pointer_target_pos.y(), 2)),
            "hint_pulse": round(float(self._hint_pulse), 3),
            "requires_click": self._requires_click,
            "required_satisfied": self._required_satisfied,
        }

    @property
    def is_animating(self):
        return bool(self._anim_timer.isActive())

    def _trigger_hint(self, message=None):
        if message:
            self._required_hint = message
        if self._requires_click:
            self.hint_label.setText(
                "Not quite \u2014 " + self._required_hint + ".")
        self.hint_label.show()
        self._hint_pulse = 1.0
        if not self._anim_timer.isActive():
            self._anim_timer.start()
        self.update()

    def _on_wrong_action(self):
        self._trigger_hint()

    def _on_required_target_activated(self, from_button_clicked=False):
        if self._done or not self._requires_click:
            return
        if self._required_satisfied:
            if (from_button_clicked
                    and self._pending_complete_index == self.index):
                # The release filter already marked the step satisfied; finish
                # synchronously now that the button's own clicked slot ran.
                self._complete_required_step()
            return
        if self._pending_complete_index == self.index:
            if from_button_clicked:
                self._complete_required_step()
            return
        self._required_satisfied = True
        self._pending_complete_index = self.index
        self.next_btn.setEnabled(True)
        self.hint_label.setText("Nice \u2014 continuing\u2026")
        self.hint_label.show()
        if from_button_clicked:
            self._complete_required_step()
        else:
            QTimer.singleShot(0, self._complete_required_step)

    def _complete_required_step(self):
        if self._done:
            return
        if self._pending_complete_index != self.index:
            return
        index = self._pending_complete_index
        self._pending_complete_index = -1
        if index >= len(self.steps) - 1:
            self._finish("finish")
        else:
            self._show_step(index + 1)

    # ---- painting -------------------------------------------------------
    def _draw_cursor(self, painter, point, c):
        painter.save()
        painter.translate(point)
        arrow = QPolygonF([
            QPointF(0.0, 0.0), QPointF(0.0, 15.0), QPointF(4.0, 11.0),
            QPointF(7.0, 18.0), QPointF(10.0, 16.5), QPointF(7.0, 9.8),
            QPointF(12.5, 9.8),
        ])
        painter.setPen(QPen(QColor(c["accent_dark"]), 1.5))
        painter.setBrush(QColor(c["surface"]))
        painter.drawPolygon(arrow)
        painter.restore()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        c = theme.colors()
        m = theme.metrics()
        alpha = 145 if theme.is_dark() else 112
        dim = QColor(0, 0, 0, alpha)
        radius = max(8, int(m.get("card_radius", 10)))
        if not self.spot_rect.isNull():
            hole = QPainterPath()
            hole.addRoundedRect(QRectF(self.spot_rect), radius, radius)
            shade = QPainterPath()
            shade.addRect(QRectF(self.rect()))
            shade = shade.subtracted(hole)
            painter.fillPath(shade, dim)
            glow = QColor(c["accent"])
            glow.setAlpha(85)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(glow, 7))
            painter.drawRoundedRect(QRectF(self.spot_rect), radius, radius)
            painter.setPen(QPen(QColor(c["accent"]), 2))
            painter.drawRoundedRect(QRectF(self.spot_rect), radius, radius)
            if self._hint_pulse > 0.0:
                grow = 4.0 + 18.0 * (1.0 - self._hint_pulse)
                pulse = QColor(c["accent"])
                pulse.setAlpha(int(200 * self._hint_pulse))
                painter.setPen(QPen(pulse, 4))
                painter.drawRoundedRect(
                    QRectF(self.spot_rect).adjusted(
                        -grow, -grow, grow, grow),
                    radius + grow, radius + grow)
        else:
            painter.fillRect(self.rect(), dim)

        if self._pointer_demo:
            target = self._pointer_target_pos
            if self._animation_phase == "click" and self._ripple_progress > 0.0:
                p = max(0.0, min(1.0, self._ripple_progress))
                rad = 8.0 + 42.0 * p
                ripple = QColor(c["accent"])
                ripple.setAlpha(int(180 * (1.0 - p)))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.setPen(QPen(ripple, max(1.5, 4.0 * (1.0 - p))))
                painter.drawEllipse(target, rad, rad)
                inner = QColor(c["accent"])
                inner.setAlpha(int(120 * (1.0 - p)))
                painter.setPen(QPen(inner, 2))
                painter.drawEllipse(target, rad * 0.55, rad * 0.55)
                press = QColor(c["accent"])
                press.setAlpha(int(110 * (1.0 - p)))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(press)
                painter.drawEllipse(target, 4.0 + 5.0 * p, 4.0 + 5.0 * p)
            self._draw_cursor(painter, self.pointer_pos, c)
        painter.end()

    # ---- events ---------------------------------------------------------
    def show_overlay(self):
        host = self._host
        if host is not None:
            self.setGeometry(host.rect())
        self.show()
        self.raise_()
        self.card.show()
        self.card.raise_()
        self._update_geometry()
        self._start_pointer_animation()

    def _is_in_card(self, widget):
        try:
            current = widget
            while current is not None:
                if current is self.card or current is self:
                    return True
                current = current.parentWidget()
        except (RuntimeError, TypeError, AttributeError):
            return False
        return False

    def _is_in_main_window(self, widget):
        win = self.main_window
        if win is None or widget is None:
            return False
        try:
            current = widget
            while current is not None:
                if current is win:
                    return True
                current = current.parentWidget()
        except (RuntimeError, TypeError, AttributeError):
            return False
        return False

    def _matches_required(self, widget):
        if widget is None:
            return False
        for target in self._required_targets:
            try:
                if widget is target:
                    return True
                if target.isAncestorOf(widget):
                    return True
            except (RuntimeError, TypeError, AttributeError):
                continue
        return False

    def _event_widget(self, obj, event):
        if isinstance(obj, QWidget):
            if not self._is_in_card(obj) and self._is_in_main_window(obj):
                return obj
        try:
            gpos = event.globalPosition().toPoint()
            widget = QApplication.widgetAt(gpos)
            if isinstance(widget, QWidget) and not self._is_in_card(widget):
                return widget
        except Exception:
            pass
        if isinstance(obj, QWidget):
            return obj
        return None

    @staticmethod
    def _is_editing_widget(widget):
        return isinstance(
            widget,
            (QLineEdit, QPlainTextEdit, QTextEdit, QAbstractSpinBox,
             QComboBox, QAbstractItemView),
        )

    def _handle_mouse_event(self, obj, event):
        if event.type() != QEvent.Type.MouseButtonRelease:
            return False
        try:
            if event.button() != Qt.MouseButton.LeftButton:
                return False
        except AttributeError:
            return False
        if QApplication.activeModalWidget() is not None:
            return False
        if QApplication.activePopupWidget() is not None:
            return False
        widget = self._event_widget(obj, event)
        if widget is None or self._is_in_card(widget):
            return False
        if not self._is_in_main_window(widget):
            return False
        if self._requires_click and not self._required_satisfied:
            if self._matches_required(widget):
                self._on_required_target_activated()
            else:
                self._on_wrong_action()
        # A click may have changed tabs or layout; refresh the spotlight next tick.
        QTimer.singleShot(0, self._deferred_refresh)
        return False

    def _should_handle_arrows(self):
        if self._done:
            return False
        if self._is_in_card(QApplication.focusWidget()):
            return True
        focus = QApplication.focusWidget()
        if focus is None:
            return True
        if focus is self.main_window:
            return True
        if self._is_in_card(focus):
            return True
        if self._is_editing_widget(focus):
            return False
        try:
            if self._is_in_main_window(focus):
                return True
        except Exception:
            pass
        return False

    def _handle_key_event(self, obj, event):
        if event.type() != QEvent.Type.KeyPress:
            return False
        if QApplication.activeModalWidget() is not None:
            return False
        if QApplication.activePopupWidget() is not None:
            return False
        key = event.key()
        focus = QApplication.focusWidget()
        if focus is None and isinstance(obj, QWidget):
            focus = obj
        # Keyboard activation of a required button target.
        if (self._requires_click and not self._required_satisfied
                and key in (Qt.Key.Key_Space, Qt.Key.Key_Return,
                            Qt.Key.Key_Enter)
                and isinstance(focus, QAbstractButton)
                and self._matches_required(focus)):
            self._on_required_target_activated()
            return False
        if key == Qt.Key.Key_Escape:
            # Let a search/text field clear itself first; otherwise close tour.
            if isinstance(focus, QLineEdit) and focus.text():
                return False
            self.skip()
            return True
        if key in (Qt.Key.Key_Left, Qt.Key.Key_Right):
            if not self._should_handle_arrows():
                return False
            if key == Qt.Key.Key_Right:
                self.next()
            else:
                self.back()
            return True
        return False

    def eventFilter(self, obj, event):
        if self._done:
            return False
        if obj is self.main_window and event.type() in (
                QEvent.Type.Resize, QEvent.Type.Show,
                QEvent.Type.WindowStateChange):
            try:
                self._update_geometry()
                self._sync_pointer_target()
            except RuntimeError:
                pass
            return False
        etype = event.type()
        if etype in (QEvent.Type.MouseButtonPress,
                     QEvent.Type.MouseButtonRelease):
            return self._handle_mouse_event(obj, event)
        if etype == QEvent.Type.KeyPress:
            return self._handle_key_event(obj, event)
        return super().eventFilter(obj, event)

    def keyPressEvent(self, event):
        key = event.key()
        if key == Qt.Key.Key_Escape:
            self.skip()
        elif key in (Qt.Key.Key_Right, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.next()
        elif key == Qt.Key.Key_Left:
            self.back()
        else:
            super().keyPressEvent(event)

    def closeEvent(self, event):
        if not self._done:
            self._done = True
            self._shutdown()
            self._restore_tab()
            if self.mark_seen:
                mark_tutorial_seen(self.settings)
            try:
                self.closed.emit("closed")
            except Exception:
                pass
        super().closeEvent(event)


def show_tutorial(main_window, settings=None, mark_seen=True):
    """Show the tour, closing any overlay already attached to the window."""
    if settings is None:
        settings = getattr(main_window, "settings", None)
    existing = getattr(main_window, "_tutorial_overlay", None)
    if existing is not None:
        try:
            existing.close()
        except Exception:
            pass
    overlay = TutorialOverlay(main_window, settings=settings,
                              mark_seen=mark_seen)
    try:
        main_window._tutorial_overlay = overlay
    except Exception:
        pass

    win_ref = weakref.ref(main_window)
    overlay_ref = weakref.ref(overlay)

    def _cleanup(_reason=None):
        try:
            win = win_ref()
            current = overlay_ref()
            if win is not None and current is not None:
                if getattr(win, "_tutorial_overlay", None) is current:
                    win._tutorial_overlay = None
        except Exception:
            pass

    overlay.closed.connect(_cleanup)
    if main_window is not None and not main_window.isVisible():
        try:
            main_window.show()
        except Exception:
            pass
    QApplication.processEvents()
    overlay.show_overlay()
    return overlay


def maybe_show_tutorial(main_window, settings=None):
    """Show the tour only if it has not been completed or skipped yet."""
    if settings is None:
        settings = getattr(main_window, "settings", None)
    if not should_show_tutorial(settings):
        return None
    return show_tutorial(main_window, settings=settings)
