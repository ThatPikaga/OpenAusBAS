"""First-run guided tour and in-app help for the OpenAusBAS desktop window.

The tour is a non-modal child overlay so it never blocks startup or requires a
compositor, and it works under ``QT_QPA_PLATFORM=offscreen``.  The spotlight
targets real widgets from the main window and the scrollable help card follows
the active light/dark theme.
"""
import html
import re
import weakref

from PySide6.QtCore import QEvent, QPoint, QRect, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from . import theme

TUTORIAL_SEEN_KEY = "tutorial_seen"

_BOLD_RE = re.compile(r"\*\*(.+?)\*\*")
_CODE_RE = re.compile(r"`([^`]+)`")


def _as_bool(value, default=False):
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    text = str(value).strip().lower()
    if text in ("1", "true", "yes", "on"):
        return True
    if text in ("0", "false", "no", "off"):
        return False
    return default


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


def build_steps(win):
    """Rich coach-mark steps targeting the real widgets on the main window."""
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


class TutorialOverlay(QWidget):
    """Dimmed overlay with a spotlight hole and a themed coach-mark card."""

    closed = Signal(str)

    def __init__(self, main_window, settings=None, steps=None, mark_seen=True,
                 parent=None):
        super().__init__(parent if parent is not None else main_window)
        self.main_window = main_window
        self.settings = settings if settings is not None else getattr(
            main_window, "settings", None)
        self.mark_seen = bool(mark_seen)
        self.steps = steps if steps is not None else build_steps(main_window)
        self.index = 0
        self.spot_rect = QRect()
        self._done = False
        self._original_tab = self._current_tab_index()

        self.setObjectName("tutorialOverlay")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName("OpenAusBAS guided tour")
        self.setAccessibleDescription(
            "Step-by-step help for OpenAusBAS. Use Next and Back, or press "
            "Escape to close.")
        self.setGeometry(main_window.rect())
        self._build_card()
        self._show_step(0)
        if main_window is not None:
            main_window.installEventFilter(self)

    # ---- construction ---------------------------------------------------
    def _build_card(self):
        self.card = QFrame(self)
        self.card.setObjectName("tutorialCard")
        self.card.setAccessibleName("Tutorial step")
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

        buttons = QHBoxLayout()
        buttons.setSpacing(6)
        self.back_btn = QPushButton("Back")
        self.back_btn.setToolTip("Go to the previous step (Left arrow)")
        self.back_btn.clicked.connect(self.back)
        buttons.addWidget(self.back_btn)
        self.skip_btn = QPushButton("Skip")
        self.skip_btn.setToolTip("Close the tour (Esc)")
        self.skip_btn.clicked.connect(self.skip)
        buttons.addWidget(self.skip_btn)
        buttons.addStretch(1)
        self.next_btn = QPushButton("Next")
        self.next_btn.setObjectName("tutorialPrimary")
        self.next_btn.setToolTip("Go to the next step (Right arrow or Enter)")
        self.next_btn.setDefault(True)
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

    # ---- state ----------------------------------------------------------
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

    def _show_step(self, index):
        if not self.steps:
            self._finish("skip")
            return
        self.index = max(0, min(len(self.steps) - 1, int(index)))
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
        self.back_btn.setEnabled(self.index > 0)
        last = self.index >= len(self.steps) - 1
        self.next_btn.setText("Done" if last else "Next")
        self.next_btn.setToolTip(
            "Close the tour" if last
            else "Go to the next step (Right arrow or Enter)")
        self._update_geometry()
        self.card.raise_()

    def next(self):
        if self.index >= len(self.steps) - 1:
            self._finish("finish")
        else:
            self._show_step(self.index + 1)

    def back(self):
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
        self._restore_tab()
        if self.mark_seen:
            mark_tutorial_seen(self.settings)
        try:
            self.closed.emit(reason)
        except Exception:
            pass
        self.hide()
        self.deleteLater()

    # ---- geometry/painting ----------------------------------------------
    def _target_rect(self):
        step = self.step
        target = step.get("target")
        if target is None:
            return QRect()
        try:
            widgets = target(self.main_window) if callable(target) else target
        except Exception:
            widgets = []
        if isinstance(widgets, QWidget):
            widgets = [widgets]
        widgets = widgets or []
        rect = QRect()
        parent = self.main_window if self.main_window is not None else self
        offset = self.pos()
        for widget in widgets:
            if widget is None:
                continue
            try:
                if not widget.isVisible():
                    continue
                if widget is parent:
                    top_left = QPoint(0, 0)
                else:
                    top_left = widget.mapTo(parent, QPoint(0, 0))
                candidate = QRect(top_left, widget.size()).translated(-offset)
            except (RuntimeError, TypeError, AttributeError):
                continue
            if candidate.width() <= 0 or candidate.height() <= 0:
                continue
            rect = candidate if rect.isNull() else rect.united(candidate)
        if rect.isNull():
            return QRect()
        return rect.intersected(self.rect())

    def _update_geometry(self):
        parent = self.main_window
        if parent is not None:
            self.setGeometry(parent.rect())
        raw = self._target_rect()
        if raw.isNull():
            self.spot_rect = QRect()
        else:
            margin = 5
            self.spot_rect = raw.adjusted(-margin, -margin, margin, margin).intersected(
                self.rect())
        self._position_card()
        self.update()

    def _position_card(self):
        width = max(1, self.width())
        height = max(1, self.height())
        card_w = min(500, max(280, width - 32))
        self.card.setFixedWidth(card_w)
        max_card_h = max(180, min(560, height - 24))
        self.card.setMaximumHeight(max_card_h)
        self.body_scroll.setMaximumHeight(max(100, min(300, max_card_h - 150)))
        self.card.layout().activate()
        self.card.adjustSize()
        card_h = max(140, self.card.sizeHint().height())
        card_h = min(card_h, max_card_h)
        margin = 16
        gap = 16
        spot = self.spot_rect
        if spot.isNull():
            x = (width - card_w) // 2
            y = (height - card_h) // 2
        else:
            below = spot.bottom() + gap
            above = spot.top() - gap - card_h
            if below + card_h <= height - margin:
                y = below
            elif above >= margin:
                y = above
            else:
                y = (height - card_h) // 2
            x = spot.center().x() - card_w // 2
        x = max(margin, min(x, max(margin, width - card_w - margin)))
        y = max(margin, min(y, max(margin, height - card_h - margin)))
        self.card.setGeometry(int(x), int(y), int(card_w), int(card_h))
        self.card.raise_()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        c = theme.colors()
        m = theme.metrics()
        alpha = 165 if theme.is_dark() else 130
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
            glow.setAlpha(80)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(glow, 7))
            painter.drawRoundedRect(QRectF(self.spot_rect), radius, radius)
            painter.setPen(QPen(QColor(c["accent"]), 2))
            painter.drawRoundedRect(QRectF(self.spot_rect), radius, radius)
        else:
            painter.fillRect(self.rect(), dim)
        painter.end()

    # ---- events ---------------------------------------------------------
    def show_overlay(self):
        self.setGeometry(self.main_window.rect())
        self.show()
        self.raise_()
        self.setFocus(Qt.FocusReason.OtherFocusReason)
        self._update_geometry()

    def eventFilter(self, obj, event):
        if obj is self.main_window and event.type() in (
                QEvent.Type.Resize, QEvent.Type.Show,
                QEvent.Type.WindowStateChange):
            if not self._done:
                self._update_geometry()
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
