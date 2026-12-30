"""Income, Expenses and Wages tabs: the records table, footer and entry panel.

The module-level helpers (columns, display text, filters, sorting, footer
totals, entry validation and payloads) have no Qt in them so they can be
tested directly. ``RecordsView`` is the tab body (top strip, table, footer)
and ``EntryPanel`` is the New / Edit sidebar.

Every write goes through ``DataFile`` (add/update/delete). Nothing here writes
the .qbs file itself.
"""
from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QDate, QItemSelectionModel, Qt, Signal
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (
    QAbstractItemView,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDateEdit,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from . import bas as bas_mod
from . import reports, theme, ui_tables
from .db import DataFile
from .util import to_float as _f

KINDS = ("income", "expenses", "wages")

INCOME_TYPES = ["Income with GST", "GST-Free Income", "Export Income"]
EXPENSE_TYPES = ["Non-Capital Expense", "Capital Expense", "GST-Free Expense"]
WITHHELD_TYPES = ["PAYG Tax Withheld", "Withheld No ABN", "Withheld Other"]
REPEAT_CHOICES = ["Never", "Daily", "Weekly", "Monthly"]
REPEAT_EVERY_OPTIONS = {
    "Daily": ["1 Day", "2 Days", "3 Days", "4 Days", "5 Days", "6 Days", "7 Days"],
    "Weekly": ["Week", "2 Weeks", "3 Weeks", "4 Weeks", "5 Weeks", "6 Weeks"],
    "Monthly": ["Month", "2 Months", "3 Months", "4 Months", "5 Months", "6 Months"],
}
PERIOD_LABELS = ["All", "Q1", "Q2", "Q3", "Q4"]

# Column headings for each table.
HEADERS = {
    "income": ["Date", "Category", "Income with GST", "GST-Free Income", "Export Income",
               "Income Total", "Net GST", "GST", "Notes"],
    "expenses": ["Date", "Category", "Non-Capital", "Capital", "% Use",
                 "Business Cost", "Net GST", "GST Paid", "Notes"],
    "wages": ["Date", "Employee", "Total Wages", "PAYG Tax Withheld",
              "Withheld No ABN", "Withheld Other", "Total Amount Withheld",
              "Super", "Notes"],
}

# How each column sorts and aligns: date, text, money, pct.
COLUMN_TYPES = {
    "income": ("date", "text", "money", "money", "money", "money", "money", "money", "text"),
    "expenses": ("date", "text", "money", "money", "pct", "money", "money", "money", "text"),
    "wages": ("date", "text", "money", "money", "money", "money", "money", "money", "text"),
}
RIGHT_COLS = {kind: {i for i, t in enumerate(types) if t in ("money", "pct")}
              for kind, types in COLUMN_TYPES.items()}
TOTAL_COLS = {kind: {i for i, t in enumerate(types) if t == "money"}
              for kind, types in COLUMN_TYPES.items()}

CATEGORY_KEY = {"income": "income_category", "expenses": "expense_category",
                "wages": "employee"}
FILTER_LABEL = {"income": "All Categories", "expenses": "All Categories",
                "wages": "All Employees"}
NOUN = {"income": "income", "expenses": "expense", "wages": "wage"}

# Sentinel dates and spin values that mean "blank" in the entry panel.
BLANK_DATE = QDate(1900, 1, 1)
BLANK_BUSE = -1
HIGHLIGHT_LIGHT = (theme.CLASSIC_LIGHT["highlight_bg"],
                   theme.CLASSIC_LIGHT["highlight_fg"])
HIGHLIGHT_DARK = (theme.CLASSIC_DARK["highlight_bg"],
                  theme.CLASSIC_DARK["highlight_fg"])


# ---------------------------------------------------------------------------
# Text helpers and display rows
# ---------------------------------------------------------------------------
def money_text(v):
    try:
        return f"{float(v):,.2f}"
    except (TypeError, ValueError):
        return "" if v is None else str(v)


def _num(text):
    """Number from a display string such as ``1,234.50`` or ``100%``."""
    s = str(text or "").replace(",", "").replace("%", "").strip()
    try:
        return float(s)
    except ValueError:
        return 0.0


def date_text(value):
    """``2024-08-05`` -> ``05 Aug 2024``; anything unparseable is shown as-is."""
    return bas_mod.format_date(value, padded_day=True)


def income_display(r):
    t = (r.get("income_type") or "").lower()
    amt = _f(r.get("amount"))
    with_gst = amt if "with gst" in t else 0.0
    free = amt if ("gst-free" in t or "gst free" in t) else 0.0
    export = amt if "export" in t else 0.0
    return [date_text(r.get("entry_date")), r.get("income_category") or "",
            money_text(with_gst), money_text(free), money_text(export),
            money_text(amt), money_text(r.get("nett_gst")), money_text(r.get("gst")),
            r.get("notes") or ""]


def expense_display(r):
    t = (r.get("expense_type") or "").lower()
    amt = _f(r.get("amount"))
    is_cap = ("capital" in t) and ("non-capital" not in t) and ("non capital" not in t)
    buse = _f(r.get("business_use"), 100.0)
    return [date_text(r.get("entry_date")), r.get("expense_category") or "",
            money_text(0.0 if is_cap else amt), money_text(amt if is_cap else 0.0),
            f"{buse:g}%", money_text(r.get("business_amount")),
            money_text(r.get("nett_gst")), money_text(r.get("gst")),
            r.get("notes") or ""]


def wages_display(r):
    """Split a wage's withholding the same way ``bas.compute`` does.

    PAYG types count as W2 (the PAYG column), Withheld No ABN counts as W4
    (the Withheld No ABN column), and every other type (including the legacy
    ``Other Amounts Withheld``) counts as W3 (Withheld Other).
    """
    wage = _f(r.get("wage"))
    withheld = _f(r.get("withheld"))
    bucket = bas_mod.withheld_bucket(r.get("withheld_type"))
    payg = withheld if bucket == "W2" else 0.0
    no_abn = withheld if bucket == "W4" else 0.0
    other = withheld if bucket == "W3" else 0.0
    return [date_text(r.get("entry_date")), r.get("employee") or "",
            money_text(wage), money_text(payg), money_text(no_abn), money_text(other),
            money_text(payg + no_abn + other), money_text(r.get("superannuation")),
            r.get("notes") or ""]


DISPLAY = {"income": income_display, "expenses": expense_display, "wages": wages_display}


def cell_texts(kind, row):
    return DISPLAY[kind](row)


def category_of(kind, row):
    return row.get(CATEGORY_KEY[kind]) or ""


def category_names(kind, rows):
    return sorted({category_of(kind, r) for r in rows if category_of(kind, r)},
                  key=str.lower)


def cell_hits(kind, row, needle):
    """Column indexes whose displayed text contains ``needle`` (case-insensitive)."""
    needle = (needle or "").strip().lower()
    if not needle:
        return set()
    return {i for i, text in enumerate(cell_texts(kind, row)) if needle in text.lower()}


def filter_rows(kind, rows, tax_year, quarter=None, category=None, needle="",
                hide_others=False):
    """Rows the table shows: period and category always narrow the list.

    The search text only narrows the list when ``hide_others`` is on (the
    Filter toggle). Otherwise it is used for highlighting in the view.
    """
    needle = (needle or "").strip()
    out = []
    for r in rows:
        if quarter is not None and bas_mod.quarter_of(r.get("entry_date"), tax_year) != quarter:
            continue
        if category and category_of(kind, r) != category:
            continue
        if hide_others and needle and not cell_hits(kind, r, needle):
            continue
        out.append(r)
    return out


def sort_rows(kind, rows, col, descending=False):
    """Stable sort on one column. ``col`` None keeps the given order."""
    if col is None:
        return list(rows)
    kind_of = COLUMN_TYPES[kind][col]

    def key(r):
        if kind_of == "date":
            d = bas_mod.parse_date(r.get("entry_date"))
            return (0, d.toordinal()) if d else (1, 0)
        text = cell_texts(kind, r)[col]
        if kind_of in ("money", "pct"):
            return (0, _num(text))
        return (0, text.lower())

    return sorted(rows, key=key, reverse=descending)


def footer_cells(kind, rows, label):
    """TOTAL / FILTERED row: label, item count, and each money column summed."""
    cells = [""] * len(COLUMN_TYPES[kind])
    cells[0] = label
    cells[1] = f"ITEMS: {len(rows)}"
    for i in TOTAL_COLS[kind]:
        cells[i] = money_text(round(sum(_num(cell_texts(kind, r)[i]) for r in rows), 2))
    return cells


# ---------------------------------------------------------------------------
# Entry values -> database payloads
# ---------------------------------------------------------------------------
@dataclass
class EntryValues:
    """What the panel holds. ``None`` means blank (unchanged in a batch edit)."""
    date: object = None          # "yyyy-MM-dd"
    category: object = None      # category, or employee for wages
    kind_type: object = None     # income type, expense type or withheld type
    total: object = None         # total (income/expenses) or total wages
    includes_gst: object = True  # True / False / None (mixed, expenses only)
    business_use: object = None  # percent, expenses only
    withheld: object = None      # wages: amount withheld
    superannuation: object = None  # wages: super
    notes: object = None         # text; "" is a real empty note in single edits


def ex_gst_addition(expense_type, total, gst_rate):
    """GST added to a GST-exclusive expense total (zero for GST-free types)."""
    t = (expense_type or "").lower()
    if ("gst-free" in t) or ("gst free" in t):
        return 0.0
    return round(total * gst_rate, 2)


def build_payload(kind, values, base=None, gst_rate=0.10):
    """Database fields for one entry. ``None`` fields are left out.

    ``base`` is the stored row being edited (``{}`` for a new entry). It is used
    to find the expense type when a batch edit does not change the type.
    """
    base = base or {}
    out = {}
    if values.date:
        out["entry_date"] = values.date
    if kind == "income":
        if values.category:
            out["income_category"] = values.category
        if values.kind_type:
            out["income_type"] = values.kind_type
        if values.total is not None:
            out["amount"] = round(float(values.total), 2)
    elif kind == "expenses":
        if values.category:
            out["expense_category"] = values.category
        if values.kind_type:
            out["expense_type"] = values.kind_type
        etype = values.kind_type or base.get("expense_type") or ""
        if values.total is not None:
            total = round(float(values.total), 2)
            if values.includes_gst is False:
                out["amount"] = round(total + ex_gst_addition(etype, total, gst_rate), 2)
            else:
                out["amount"] = total
        elif values.includes_gst is False:
            raise ValueError("Enter a total before turning off Includes GST.")
        if values.business_use is not None:
            out["business_use"] = float(values.business_use)
    else:
        if values.category:
            out["employee"] = values.category
        if values.kind_type:
            out["withheld_type"] = values.kind_type
        if values.total is not None:
            out["wage"] = round(float(values.total), 2)
        if values.withheld is not None:
            out["withheld"] = round(float(values.withheld), 2)
        if values.superannuation is not None:
            out["superannuation"] = round(float(values.superannuation), 2)
    if values.notes is not None:
        out["notes"] = values.notes
    return out


def entry_error(kind, values):
    """Why a new or single-row entry cannot be saved yet, or None."""
    if not values.category:
        return "Choose an employee first." if kind == "wages" else "Choose a category first."
    if not values.kind_type:
        return "Choose a withheld type first." if kind == "wages" else "Choose a type first."
    if values.total is None:
        return "Enter the total wages first." if kind == "wages" else "Enter a total first."
    return None


# ---------------------------------------------------------------------------
# Export text (CSV / TSV) for exactly the rows on screen
# ---------------------------------------------------------------------------
def export_text(kind, rows, tsv=False):
    """CSV or TSV text for exactly the given rows, in the given order.

    Uses the same ``reports`` functions as the Reports tab and the CLI, so the
    format is identical everywhere.
    """
    if tsv:
        return reports.detail_tsv(kind, rows)
    return reports.detail_csv(kind, rows)


# ---------------------------------------------------------------------------
# Widgets
# ---------------------------------------------------------------------------
class PeriodBar(QWidget):
    """Segmented All | Q1 | Q2 | Q3 | Q4 control. Index 0 is the whole year."""

    currentIndexChanged = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(2)
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self._buttons = []
        self._index = 0
        for i, label in enumerate(PERIOD_LABELS):
            b = QPushButton(label)
            b.setCheckable(True)
            b.setToolTip("Whole financial year" if i == 0 else bas_mod.QUARTERS[i])
            b.clicked.connect(lambda _c=False, n=i: self.setCurrentIndex(n))
            self._group.addButton(b, i)
            h.addWidget(b)
            self._buttons.append(b)
        self._buttons[0].setChecked(True)
        self.buttons = self._buttons
        for i, (button, label) in enumerate(zip(self._buttons, PERIOD_LABELS)):
            button.setObjectName(f"recordPeriod_{label}")
            button.setProperty("periodIndex", i)
            button.setAccessibleName(f"{label} period filter")
        ui_tables.install_text_autofit(self)

    def restyle(self):
        """Re-fit the period buttons after a style/theme change."""
        ui_tables.refresh_text_fits(self)

    def currentIndex(self):
        return self._index

    def setCurrentIndex(self, index):
        if index < 0 or index >= len(self._buttons):
            return
        changed = index != self._index
        self._index = index
        self._buttons[index].setChecked(True)
        if changed:
            self.currentIndexChanged.emit(index)


class SearchBox(QLineEdit):
    """Search field where Escape clears the text."""

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape and self.text():
            self.clear()
            return
        super().keyPressEvent(event)


def _ensure_choice(combo, text):
    """Select ``text`` in a combo, adding it if the list lacks it (blank = index 0)."""
    if not text:
        combo.setCurrentIndex(0)
        return
    if combo.findText(text) < 0:
        combo.addItem(text)
    combo.setCurrentIndex(max(0, combo.findText(text)))


class EntryPanel(QWidget):
    """The New / Edit sidebar for one tab.

    Modes:
      new          blank form with Repeats; buttons Clear and Add
      edit         one highlighted row; buttons Cancel and Update, red delete
      batch        several rows (income/expenses); blank fields stay unchanged
      wages-batch  several wage rows; no batch edit, delete only
    """

    add_requested = Signal()
    update_requested = Signal()
    delete_requested = Signal()
    cancel_requested = Signal()

    def __init__(self, kind, button=None, parent=None):
        super().__init__(parent)
        self.kind = kind
        self.gst_rate = 0.10
        self.mode = "new"
        self.loaded_ids = ()
        self._count = 0
        self._loading = False
        self._cat_defaults = {}
        self.fields = {}
        f = self.fields
        make_button = button or (lambda _name, text: QPushButton(text))

        self.setMinimumWidth(248)
        self.setMaximumWidth(336)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 8, 0)
        self.title = QLabel("New")
        self.title.setObjectName("sectionTitle")
        self.subtitle = QLabel("")
        self.subtitle.setObjectName("muted")
        self.subtitle.setWordWrap(True)
        v.addWidget(self.title)
        v.addWidget(self.subtitle)

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        self._form = form

        f["date"] = QDateEdit(calendarPopup=True)
        f["date"].setDisplayFormat("dd/MM/yyyy")
        f["date"].setMinimumDate(BLANK_DATE)
        f["date"].setSpecialValueText(" ")
        form.addRow("Date", f["date"])

        f["category"] = QComboBox()
        form.addRow("Employee" if kind == "wages" else "Category", f["category"])

        f["type"] = QComboBox()
        types = {"income": INCOME_TYPES, "expenses": EXPENSE_TYPES,
                 "wages": WITHHELD_TYPES}[kind]
        f["type"].addItem("")
        f["type"].addItems(types)
        form.addRow("Withheld Type" if kind == "wages" else
                    ("Income type" if kind == "income" else "Expense type"), f["type"])

        f["total"] = QDoubleSpinBox()
        f["total"].setRange(0, 99999999.99)
        f["total"].setDecimals(2)
        f["total"].setGroupSeparatorShown(True)
        f["total"].setSpecialValueText(" ")
        form.addRow("Total Wages" if kind == "wages" else "Total", f["total"])

        if kind == "wages":
            f["withheld"] = self._money_spin()
            form.addRow("Amount Withheld", f["withheld"])
            f["super"] = self._money_spin()
            form.addRow("Superannuation", f["super"])
        elif kind == "income":
            f["gst"] = QLineEdit()
            f["gst"].setReadOnly(True)
            f["gst"].setAlignment(Qt.AlignmentFlag.AlignRight)
            form.addRow("GST", f["gst"])
        else:
            f["includes_gst"] = QCheckBox("Includes GST")
            f["includes_gst"].setTristate(True)
            f["includes_gst"].setCheckState(Qt.CheckState.Checked)
            form.addRow("", f["includes_gst"])
            f["business_use"] = QSpinBox()
            f["business_use"].setRange(BLANK_BUSE, 100)
            f["business_use"].setSpecialValueText(" ")
            f["business_use"].setSuffix(" %")
            f["business_use"].setValue(100)
            form.addRow("Business Use", f["business_use"])

        f["notes"] = QLineEdit()
        form.addRow("Notes", f["notes"])

        f["repeat"] = QComboBox()
        f["repeat"].addItems(REPEAT_CHOICES)
        form.addRow("Repeats", f["repeat"])
        f["every"] = QComboBox()
        form.addRow("Repeats Every", f["every"])
        f["until"] = QDateEdit(calendarPopup=True)
        f["until"].setDisplayFormat("dd/MM/yyyy")
        f["until"].setMinimumDate(BLANK_DATE)
        f["until"].setSpecialValueText(" ")
        form.addRow("Repeats Until", f["until"])
        v.addLayout(form)

        self.preview = QLabel("")
        self.preview.setObjectName("muted")
        self.preview.setWordWrap(True)
        v.addWidget(self.preview)

        btns = QHBoxLayout()
        self.cancel_btn = make_button("cancel", "Clear")
        self.add_btn = make_button("add", "Add")
        btns.addWidget(self.cancel_btn)
        btns.addWidget(self.add_btn)
        v.addLayout(btns)

        self.delete_btn = QPushButton("Delete This Entry")
        self._style_delete_button()
        v.addWidget(self.delete_btn)
        v.addStretch(1)

        # Wiring
        f["repeat"].currentIndexChanged.connect(self._on_repeat)
        f["date"].dateChanged.connect(lambda *_a: self._update_add_label())
        f["every"].currentIndexChanged.connect(lambda *_a: self._update_add_label())
        f["until"].dateChanged.connect(lambda *_a: self._update_add_label())
        f["total"].valueChanged.connect(self._recalc)
        f["type"].currentIndexChanged.connect(self._recalc)
        f["category"].currentIndexChanged.connect(self._on_category)
        if "includes_gst" in f:
            f["includes_gst"].stateChanged.connect(self._recalc)
            f["business_use"].valueChanged.connect(self._recalc)
        self.cancel_btn.clicked.connect(self._on_cancel)
        self.add_btn.clicked.connect(self._on_add)
        self.delete_btn.clicked.connect(self.delete_requested.emit)

        for name, widget in self.fields.items():
            widget.setObjectName(f"entryField_{kind}_{name}")
            widget.setAccessibleName(f"{name} field")
        self.title.setObjectName(f"entryTitle_{kind}")
        self.subtitle.setObjectName(f"entrySubtitle_{kind}")
        self.preview.setObjectName(f"entryPreview_{kind}")
        self.cancel_btn.setObjectName(f"entryCancel_{kind}")
        self.add_btn.setObjectName(f"entryAdd_{kind}")
        self.delete_btn.setObjectName(f"entryDelete_{kind}")
        self.setObjectName(f"entryPanel_{kind}")
        self.reset()

    @staticmethod
    def _money_spin():
        s = QDoubleSpinBox()
        s.setRange(0, 99999999.99)
        s.setDecimals(2)
        s.setGroupSeparatorShown(True)
        s.setSpecialValueText(" ")
        return s

    # ---- state -----------------------------------------------------------
    def count(self):
        return self._count

    def set_gst_rate(self, rate):
        self.gst_rate = rate
        self._recalc()

    def set_choices(self, names, defaults=None):
        """Fill the category (or employee) list, keeping the current text."""
        combo = self.fields["category"]
        cur = combo.currentText()
        self._cat_defaults = dict(defaults or {})
        combo.blockSignals(True)
        combo.clear()
        combo.addItem("")
        combo.addItems(list(names))
        if cur and combo.findText(cur) < 0:
            combo.addItem(cur)
        if cur:
            combo.setCurrentIndex(max(0, combo.findText(cur)))
        elif self.mode == "new" and combo.count() > 1:
            combo.setCurrentIndex(1)            # New: start on the first category
            self._on_category()
        combo.blockSignals(False)
        self._recalc()

    def clear_choices(self):
        """No worksheet: empty the category/employee list entirely."""
        self._cat_defaults = {}
        self.fields["category"].clear()

    def _style_delete_button(self):
        c = theme.colors()
        bg, fg = c["danger_bg"], c["danger_fg"]
        self.delete_btn.setStyleSheet(
            f"QPushButton {{ background-color: {bg}; color: {fg};"
            f" border-color: {bg}; }}"
            f"QPushButton:hover {{ background-color: {bg}; color: {fg};"
            f" border-color: {bg}; }}"
            f"QPushButton:pressed {{ background-color: {bg}; color: {fg}; }}")

    def restyle(self):
        self._style_delete_button()

    def reset(self):
        """New-entry state: today, the first category, no total."""
        self.load_rows([], force=True)

    def clear_entry(self):
        """The New-mode Clear button: total, notes and repeats only."""
        f = self.fields
        f["total"].setValue(0.0)
        f["notes"].clear()
        f["repeat"].setCurrentText("Never")
        self._on_repeat()

    def focus_total(self):
        self.fields["total"].setFocus()
        self.fields["total"].selectAll()

    def load_rows(self, rows, force=False):
        """Show the selection: nothing -> New, one row -> Edit, several -> batch."""
        ids = tuple(r.get("id") for r in rows)
        if ids == self.loaded_ids and not force:
            return
        self.loaded_ids = ids
        self._count = len(rows)
        self._loading = True
        try:
            if not rows:
                self.mode = "new"
                self._fill_new()
            elif len(rows) == 1:
                self.mode = "edit"
                self._fill_row(rows[0])
            else:
                self.mode = "wages-batch" if self.kind == "wages" else "batch"
                self._fill_blank()
        finally:
            self._loading = False
        self._apply_mode()
        self._recalc()

    def _fill_new(self):
        f = self.fields
        f["date"].setDate(QDate.currentDate())
        f["category"].setCurrentIndex(1 if f["category"].count() > 1 else 0)
        f["type"].setCurrentIndex(1)
        f["total"].setValue(0.0)
        if "includes_gst" in f:
            f["includes_gst"].setCheckState(Qt.CheckState.Checked)
            f["business_use"].setValue(int(self._cat_default(f["category"].currentText())))
        if "withheld" in f:
            f["withheld"].setValue(0.0)
            f["super"].setValue(0.0)
        if "gst" in f:
            f["gst"].clear()
        f["notes"].clear()
        f["repeat"].setCurrentText("Never")
        self._on_repeat()

    def _fill_blank(self):
        f = self.fields
        f["date"].setDate(BLANK_DATE)
        f["category"].setCurrentIndex(0)
        f["type"].setCurrentIndex(0)
        f["total"].setValue(0.0)
        if "includes_gst" in f:
            f["includes_gst"].setCheckState(Qt.CheckState.PartiallyChecked)
            f["business_use"].setValue(BLANK_BUSE)
        if "withheld" in f:
            f["withheld"].setValue(0.0)
            f["super"].setValue(0.0)
        f["notes"].clear()
        f["repeat"].setCurrentText("Never")
        self._on_repeat()

    def _fill_row(self, row):
        f = self.fields
        qd = QDate.fromString(str(row.get("entry_date") or "")[:10], "yyyy-MM-dd")
        f["date"].setDate(qd if qd.isValid() else QDate.currentDate())
        names = {"income": ("income_category", "income_type", "amount"),
                 "expenses": ("expense_category", "expense_type", "amount"),
                 "wages": ("employee", "withheld_type", "wage")}[self.kind]
        _ensure_choice(f["category"], str(row.get(names[0]) or ""))
        _ensure_choice(f["type"], str(row.get(names[1]) or ""))
        f["total"].setValue(_f(row.get(names[2])))
        f["notes"].setText(row.get("notes") or "")
        if self.kind == "wages":
            f["withheld"].setValue(_f(row.get("withheld")))
            f["super"].setValue(_f(row.get("superannuation")))
        if self.kind == "expenses":
            f["includes_gst"].setCheckState(Qt.CheckState.Checked)
            buse = row.get("business_use")
            f["business_use"].setValue(int(_f(buse, 100)) if buse is not None else 100)
        f["repeat"].setCurrentText("Never")

    def _cat_default(self, name):
        value = self._cat_defaults.get(name)
        return 100 if value is None else int(_f(value, 100))

    def _on_category(self, *_a):
        if self._loading or self.mode != "new" or self.kind != "expenses":
            return
        if "business_use" in self.fields:
            self.fields["business_use"].setValue(
                self._cat_default(self.fields["category"].currentText()))

    def _apply_mode(self):
        f = self.fields
        mode = self.mode
        noun = NOUN[self.kind]
        is_new = mode == "new"
        if is_new:
            self.title.setText("New")
            self.subtitle.setText(f"Enter a new {noun} entry.")
            self.cancel_btn.setText("Clear")
            self.add_btn.setText("Add")
            self.add_btn.setEnabled(True)
            self.delete_btn.hide()
        else:
            self.title.setText("Edit")
            n = self._count
            if mode == "edit":
                self.subtitle.setText(
                    "Modify this highlighted wage entry" if self.kind == "wages"
                    else "Modify this highlighted transaction")
            elif mode == "batch":
                self.subtitle.setText(
                    f"Modify {n} highlighted transactions. Blank fields stay unchanged.")
            else:
                self.subtitle.setText(
                    f"{n} wage entries are highlighted. Batch editing is for income "
                    "and expenses, so select one entry to edit.")
            self.cancel_btn.setText("Cancel")
            self.add_btn.setText("Update")
            self.add_btn.setEnabled(mode != "wages-batch")
            self.delete_btn.setText("Delete This Entry" if mode == "edit"
                                    else f"Delete {self._count} Entries")
            self.delete_btn.show()
        f["repeat"].setEnabled(is_new)
        self._on_repeat()

    def _on_repeat(self, *_a):
        f = self.fields
        mode = f["repeat"].currentText()
        on = mode != "Never" and self.mode == "new"
        f["every"].blockSignals(True)
        try:
            f["every"].clear()
            if on:
                f["every"].addItems(REPEAT_EVERY_OPTIONS.get(mode, []))
                f["every"].setCurrentIndex(0)
        finally:
            f["every"].blockSignals(False)
        f["every"].setEnabled(on)
        if not on:
            f["until"].blockSignals(True)
            try:
                f["until"].setDate(BLANK_DATE)
            finally:
                f["until"].blockSignals(False)
            f["until"].setEnabled(False)
        else:
            if f["until"].date() == BLANK_DATE:
                f["until"].blockSignals(True)
                try:
                    f["until"].setDate(QDate.currentDate().addMonths(1))
                finally:
                    f["until"].blockSignals(False)
            f["until"].setEnabled(True)
        self._update_add_label()

    def _update_add_label(self):
        if self.mode != "new":
            return
        n = len(self.repeat_dates())
        self.add_btn.setText(f"Add {n} Entries" if n > 1 else "Add")

    def repeat_dates(self):
        """Every date a New entry will be added on, as ``yyyy-MM-dd``."""
        f = self.fields
        start = f["date"].date()
        if self.mode != "new" or f["repeat"].currentText() == "Never" or start == BLANK_DATE:
            return [start.toString("yyyy-MM-dd")]
        mode = f["repeat"].currentText()
        until = f["until"].date()
        every_text = f["every"].currentText()
        parts = (every_text or "").split()
        count = int(parts[0]) if parts and parts[0].isdigit() else 1
        count = max(1, count)
        out, cur = [], start
        for _ in range(500):
            if cur > until:
                break
            out.append(cur.toString("yyyy-MM-dd"))
            if mode == "Daily":
                cur = cur.addDays(count)
            elif mode == "Weekly":
                cur = cur.addDays(7 * count)
            else:
                cur = cur.addMonths(count)
        return out or [start.toString("yyyy-MM-dd")]

    # ---- values ----------------------------------------------------------
    def values(self):
        """The panel as an EntryValues. Blank fields come back as None."""
        f = self.fields
        batch = self.mode in ("batch", "wages-batch")
        d = f["date"].date()
        date = None if d == BLANK_DATE else d.toString("yyyy-MM-dd")
        category = f["category"].currentText().strip() or None
        kind_type = f["type"].currentText().strip() or None
        total = f["total"].value()
        total = None if total <= 0 else total
        notes_text = f["notes"].text()
        notes = (notes_text or None) if batch else notes_text
        v = EntryValues(date=date, category=category, kind_type=kind_type,
                        total=total, notes=notes)
        if "includes_gst" in f:
            state = f["includes_gst"].checkState()
            if state == Qt.CheckState.PartiallyChecked:
                v.includes_gst = None
            else:
                v.includes_gst = state == Qt.CheckState.Checked
            buse = f["business_use"].value()
            v.business_use = None if buse == BLANK_BUSE else buse
        if "withheld" in f:
            v.withheld = f["withheld"].value()
            v.superannuation = f["super"].value()
        return v

    # ---- preview ---------------------------------------------------------
    def _recalc(self, *_a):
        f = self.fields
        rate = self.gst_rate
        if self.kind == "wages":
            self.preview.setText("")
            return
        total = f["total"].value()
        if self.kind == "income":
            if self.mode not in ("new", "edit") or total <= 0:
                f["gst"].setText("")
                self.preview.setText("")
                return
            d = DataFile.derive_income(total, f["type"].currentText(), gst_rate=rate)
            f["gst"].setText(f"${d['gst']:,.2f}")
            self.preview.setText(f"Net GST ${d['nett_gst']:,.2f}")
            return
        # expenses
        if self.mode not in ("new", "edit") or total <= 0:
            self.preview.setText("")
            return
        buse = f["business_use"].value()
        buse = 100 if buse == BLANK_BUSE else buse
        t = f["type"].currentText()
        if f["includes_gst"].checkState() == Qt.CheckState.Unchecked:
            gst = ex_gst_addition(t, total, rate)
            nett = total
            bcost = round((total + gst) * buse / 100.0, 2)
        else:
            d = DataFile.derive_expense(total, buse, t, gst_rate=rate)
            gst, nett, bcost = d["gst"], d["nett_gst"], d["business_amount"]
        self.preview.setText(f"GST ${gst:,.2f}   Net ${nett:,.2f}   Business ${bcost:,.2f}")

    # ---- button handlers -------------------------------------------------
    def _on_cancel(self):
        if self.mode == "new":
            self.clear_entry()
        else:
            self.cancel_requested.emit()

    def _on_add(self):
        if self.mode == "new":
            self.add_requested.emit()
        else:
            self.update_requested.emit()

    def after_add(self):
        self.clear_entry()


class RecordsView(QWidget):
    """One records tab body: top strip, table with footer, and the entry panel."""

    changed = Signal()             # period, category, search or Filter toggle
    sort_requested = Signal(int)   # header clicked
    selection_changed = Signal()
    edit_requested = Signal()      # double-click

    def __init__(self, kind, banner, button, parent=None):
        super().__init__(parent)
        self.kind = kind
        self.shown = []
        cols = HEADERS[kind]

        top = QHBoxLayout()
        top.setSpacing(8)
        top.addWidget(banner)
        self.period = PeriodBar(self)
        top.addWidget(self.period)
        self.category = QComboBox()
        self.category.setMinimumWidth(170)
        self.category.addItem(FILTER_LABEL[kind], None)
        top.addWidget(self.category)
        top.addStretch(1)
        self.search = SearchBox()
        self.search.setPlaceholderText("Search")
        self.search.setClearButtonEnabled(True)
        self.search.setMinimumWidth(170)
        self.search.setMaximumWidth(220)
        top.addWidget(self.search)
        self.filter_btn = QPushButton("Filter")
        self.filter_btn.setCheckable(True)
        self.filter_btn.setToolTip(
            "Show only the rows that match the search. Off: matches are highlighted.")
        top.addWidget(self.filter_btn)
        self.export_pdf = button("pdf", "Export PDF")
        self.export_csv = button("csv", "Export CSV")
        self.export_tsv = button("csv", "Export TSV")
        for b in (self.export_pdf, self.export_csv, self.export_tsv):
            top.addWidget(b)

        self.table = QTableWidget(0, len(cols))
        self.table.setHorizontalHeaderLabels(cols)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.setStyleSheet(theme.table_style(kind))
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setStretchLastSection(False)
        self.table.setMinimumHeight(240)

        self.footer = QTableWidget(1, len(cols))
        self.footer.horizontalHeader().setVisible(False)
        self.footer.verticalHeader().setVisible(False)
        self.footer.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.footer.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.footer.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.footer.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.footer.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.footer.setShowGrid(True)
        self.footer.setStyleSheet(theme.table_style(kind))
        self.footer.horizontalHeader().setStretchLastSection(False)
        row_h = self.table.verticalHeader().defaultSectionSize()
        self.footer.setFixedHeight(row_h + 2 * self.footer.frameWidth() + 2)
        self.footer.verticalHeader().setDefaultSectionSize(row_h)

        self.panel = EntryPanel(kind, button, self)

        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(0)
        right.addWidget(self.table, 1)
        right.addWidget(self.footer)
        body = QHBoxLayout()
        body.setSpacing(12)
        body.addWidget(self.panel, 0, Qt.AlignmentFlag.AlignTop)
        body.addLayout(right, 1)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addLayout(top)
        outer.addLayout(body, 1)

        self.period.currentIndexChanged.connect(lambda *_a: self.changed.emit())
        self.category.currentIndexChanged.connect(lambda *_a: self.changed.emit())
        self.search.textChanged.connect(lambda *_a: self.changed.emit())
        self.filter_btn.toggled.connect(lambda *_a: self.changed.emit())
        self.table.itemSelectionChanged.connect(self.selection_changed.emit)
        self.table.doubleClicked.connect(lambda _i: self.edit_requested.emit())
        self.table.horizontalHeader().sectionClicked.connect(self.sort_requested.emit)
        self.table.horizontalScrollBar().valueChanged.connect(
            self.footer.horizontalScrollBar().setValue)
        self.table.horizontalHeader().sectionResized.connect(self._copy_width)
        self.setObjectName(f"recordsView_{kind}")
        self.period.setObjectName(f"periodBar_{kind}")
        self.category.setObjectName(f"categoryFilter_{kind}")
        self.search.setObjectName(f"searchBox_{kind}")
        self.filter_btn.setObjectName(f"filterButton_{kind}")
        self.export_pdf.setObjectName(f"exportPdf_{kind}")
        self.export_csv.setObjectName(f"exportCsv_{kind}")
        self.export_tsv.setObjectName(f"exportTsv_{kind}")
        self.table.setObjectName(f"recordsTable_{kind}")
        self.footer.setObjectName(f"recordsFooter_{kind}")
        ui_tables.install_text_autofit(self)

    # ---- filter state ----------------------------------------------------
    def quarter(self):
        i = self.period.currentIndex()
        return None if i <= 0 else i

    def category_value(self):
        return self.category.currentData()

    def needle(self):
        return self.search.text().strip()

    def hiding(self):
        return self.filter_btn.isChecked()

    def set_category_choices(self, names):
        cur = self.category_value()
        self.category.blockSignals(True)
        try:
            self.category.clear()
            self.category.addItem(FILTER_LABEL[self.kind], None)
            for name in names:
                self.category.addItem(name, name)
            idx = self.category.findData(cur) if cur else 0
            self.category.setCurrentIndex(max(0, idx))
        finally:
            self.category.blockSignals(False)

    def set_sort(self, col, descending=False):
        hdr = self.table.horizontalHeader()
        hdr.setSortIndicatorShown(col is not None)
        if col is not None:
            order = (Qt.SortOrder.DescendingOrder if descending
                     else Qt.SortOrder.AscendingOrder)
            hdr.setSortIndicator(col, order)

    # ---- table -----------------------------------------------------------
    def show_rows(self, rows, needle="", hiding=False):
        """Fill the table and footer with ``rows`` in exactly this order."""
        self.shown = list(rows)
        needle = (needle or "").strip()
        highlight = needle and not hiding
        c = theme.colors()
        hl_bg, hl_fg = c["highlight_bg"], c["highlight_fg"]
        right = RIGHT_COLS[self.kind]
        t = self.table
        t.blockSignals(True)
        try:
            t.setRowCount(0)
            for r in self.shown:
                texts = cell_texts(self.kind, r)
                hits = cell_hits(self.kind, r, needle) if highlight else set()
                i = t.rowCount()
                t.insertRow(i)
                for j, text in enumerate(texts):
                    item = QTableWidgetItem(text)
                    if j in right:
                        item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                    if j in hits:
                        item.setBackground(QColor(hl_bg))
                        item.setForeground(QColor(hl_fg))
                    if j == 0:
                        item.setData(Qt.ItemDataRole.UserRole, r.get("id"))
                    t.setItem(i, j, item)
        finally:
            t.blockSignals(False)
        label = "FILTERED" if (needle and hiding) else "TOTAL"
        self._set_footer(footer_cells(self.kind, self.shown, label))
        self._fit_columns()

    def _set_footer(self, cells):
        f = self.footer
        bold = QFont(f.font())
        bold.setBold(True)
        right = TOTAL_COLS[self.kind] | RIGHT_COLS[self.kind]
        for j, text in enumerate(cells):
            item = QTableWidgetItem(text)
            item.setFont(bold)
            item.setFlags(Qt.ItemFlag.ItemIsEnabled)
            if j in right:
                item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            f.setItem(0, j, item)

    def _fit_columns(self):
        """Size columns to their content (header and footer included).

        Uses the shared table fitter. The last column is Notes on every tab:
        it is kept as wide as the longest note/header and also takes any
        leftover viewport space, so a short table still fills the view. When
        the longest note is wider than the window the table scrolls
        horizontally instead of cutting it off.
        """
        t, f = self.table, self.footer
        last = t.columnCount() - 1
        natural = ui_tables.natural_widths(t, f)
        if natural:
            self._notes_width = natural[last]
        self._fitting = True
        try:
            ui_tables.fit_table(
                t, footer=f, mode="flex_last", flex_col=last,
                natural=natural)
        finally:
            self._fitting = False

    def _fit_notes_column(self):
        """Notes column: as wide as the longest note, at least the free space."""
        if not hasattr(self, "_notes_width"):
            return
        last = self.table.columnCount() - 1
        ui_tables.fit_flex_column(
            self.table, self.footer, column=last,
            natural_width=self._notes_width)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit_notes_column()

    def _copy_width(self, index, _old, new):
        if index < self.footer.columnCount():
            self.footer.setColumnWidth(index, new)
        if index != self.table.columnCount() - 1 and not getattr(self, "_fitting", False):
            self._fit_notes_column()

    def selected_rows(self):
        idxs = sorted({i.row() for i in self.table.selectedIndexes()})
        return [self.shown[i] for i in idxs if i < len(self.shown)]

    def selected_ids(self):
        return [r.get("id") for r in self.selected_rows()]

    def select_ids(self, ids):
        """Select the shown rows whose ids are in ``ids`` (no selection signal)."""
        wanted = set(ids)
        t = self.table
        t.blockSignals(True)
        try:
            t.clearSelection()
            model = t.model()
            flags = (QItemSelectionModel.SelectionFlag.Select |
                     QItemSelectionModel.SelectionFlag.Rows)
            for i, r in enumerate(self.shown):
                if r.get("id") in wanted:
                    t.selectionModel().select(model.index(i, 0), flags)
        finally:
            t.blockSignals(False)

    def restyle(self):
        self.table.setStyleSheet(theme.table_style(self.kind))
        self.footer.setStyleSheet(theme.table_style(self.kind))
        self.period.restyle()
        ui_tables.refresh_text_fits(self)
        self._fit_columns()
        panel = getattr(self, "panel", None)
        if panel is not None and hasattr(panel, "restyle"):
            panel.restyle()
