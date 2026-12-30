"""The BAS tab: a BAS sheet laid out like a paper-style statement.

Every figure is read from the worksheet through ``bas.compute``. Transaction
figures (G, W, 1A, 1B) are never typed in. The amounts the ATO asks for as
extras (1C, 1E, 5A, 6A, 7, 7C and the owed side) are stored in the worksheet's
``extras`` table for the selected quarter with ``DataFile.set_extra``. In the
Annual view those extras are read-only.

The chosen BAS form (My BAS Form) and the GST option per quarter are stored in
the same extras table, so they travel with the .qbs file. The form only hides
fields on screen and in the PDF: every value is still calculated and counted.

No Qt-free logic lives here except the small helpers at the top; the
calculation itself stays in ``bas.py``.
"""
import csv
import io
import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from . import bas as bas_mod
from . import file_dialog, icons, paths, theme, ui_tables
from . import pdf as pdf_mod
from .util import format_currency

PERIOD_LABELS = ["Annual", "Q1 Jul-Sep", "Q2 Oct-Dec", "Q3 Jan-Mar", "Q4 Apr-Jun"]

GST_OPTIONS = [(num, bas_mod.GST_OPTION_LABELS[num]) for num in (1, 2, 3)]

# Fields in the order they appear in the copied summary and the CSV.
BAS_ORDER = bas_mod.BAS_ORDER

# Edit dialogs for the amount extras (5A has its own settings dialog).
EDIT_TITLES = {
    "1C": "Wine equalisation tax",
    "1D": "Wine equalisation tax refundable",
    "1E": "Luxury car tax",
    "1F": "Luxury car tax refundable",
    "5B": "Credit from PAYG instalment variation",
    "6A": "FBT instalment",
    "6B": "Credit from FBT instalment variation",
    "7": "Deferred company instalment",
    "7C": "Fuel tax credit over-claim",
    "7D": "Fuel tax credit",
    "W4": "Withheld, no ABN quoted",
}

TIPS_HTML = (
    "<b>Pick a quarter first.</b> Edit buttons save to the quarter shown "
    "in the period bar.<br><br>"
    "<b>Annual</b> adds the four quarters together and is read-only.<br><br>"
    "<b>Never type G or W figures.</b> They come from your income, expense "
    "and wage rows.<br><br>"
    "<b>Check before you lodge.</b> Data Health lists rows that need attention."
)

MONTHLY_NOTE = (
    "IMPORTANT: The main BAS sheet only does quarterly Activity Statements. This "
    "monthly view is for the small group of businesses that report GST and/or PAYG "
    "withholding monthly. These monthly figures are not part of the quarterly BAS. "
    "If you use them, add them to your own BAS manually."
)


# ---- pure helpers ----------------------------------------------------------
def money(v):
    return format_currency(v)


def bas_values(db, ws, quarter):
    """BAS values for a quarter (or the annual total when quarter is None)."""
    return bas_mod.compute(
        db.transactions(ws, "income"),
        db.transactions(ws, "expenses"),
        db.transactions(ws, "wages"),
        db.transactions(ws, "extras"),
        ws.tax_year, quarter)


def stored_total(extras, label, quarter):
    """Sum of stored extras for a label. quarter=None sums all four quarters."""
    quarters = (1, 2, 3, 4) if quarter is None else (quarter,)
    total = 0.0
    for r in extras or []:
        if r.get("label") == label and int(r.get("quarter") or 0) in quarters:
            try:
                total += float(r.get("amount") or 0)
            except (TypeError, ValueError):
                pass
    return total


def summary_text(ws, quarter, values):
    """Plain-text summary for Copy summary."""
    period = bas_mod.QUARTERS[quarter] if quarter else "Annual"
    lines = [f"BAS - {ws.business_name} - FY {ws.fy} - {period}"]
    for key in BAS_ORDER:
        lines.append(f"{bas_mod.BAS_LABELS[key]}: {money(values[key])}")
    nine = values["9"]
    if nine > 0:
        lines.append(f"Amount owing to ATO (9): {money(nine)}")
    elif nine < 0:
        lines.append(f"Refund due to you (9): {money(-nine)}")
    else:
        lines.append("Nothing owing or refundable (9): $0.00")
    return "\n".join(lines)


def bas_csv(values):
    """CSV of every BAS field shown on the sheet."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Code", "Label", "Amount"])
    for key in BAS_ORDER:
        writer.writerow([key, bas_mod.BAS_LABELS[key], f"{values[key]:.2f}"])
    return buf.getvalue()


def _banner_qss(key, size=15):
    return theme.banner_style(key, size=size)


def _spin(value=0.0):
    """A money input in the same style as the rest of the sheet."""
    spin = QDoubleSpinBox()
    spin.setRange(0, 99999999.99)
    spin.setDecimals(2)
    spin.setPrefix("$ ")
    spin.setGroupSeparatorShown(True)
    spin.setValue(float(value or 0.0))
    return spin


# ---- dialogs ---------------------------------------------------------------
class AmountDialog(QDialog):
    """Edit one amount for the selected quarter."""

    def __init__(self, title, heading, current, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        v = QVBoxLayout(self)
        head = QLabel(heading)
        head.setObjectName("sectionTitle")
        v.addWidget(head)
        self.spin = _spin(current)
        form = QFormLayout()
        form.addRow("Amount", self.spin)
        v.addLayout(form)
        note = QLabel("Saved for this quarter only. Set 0 to clear it.")
        note.setObjectName("muted")
        v.addWidget(note)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save
                                   | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        v.addWidget(buttons)

    def value(self):
        return float(self.spin.value())


class PaymentSettingsDialog(QDialog):
    """PAYG income tax instalment settings for one quarter (5A)."""

    def __init__(self, quarter, t7, t8, t9, t4, direct_5a=0.0, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"PAYG income tax instalment settings - Quarter {quarter}")
        self.resize(460, 0)
        v = QVBoxLayout(self)
        head = QLabel("PAYG income tax instalment")
        head.setObjectName("sectionTitle")
        v.addWidget(head)
        tip = QLabel("Enter the instalment the ATO supplied (T7). If you vary it, "
                     "enter T8 or T9. 5A uses T9 if it is set, then T8, then T7.")
        tip.setWordWrap(True)
        tip.setObjectName("muted")
        v.addWidget(tip)

        self.t7 = self._money_spin(t7)
        self.t8 = self._money_spin(t8)
        self.t9 = self._money_spin(t9)
        self.t4 = QDoubleSpinBox()
        self.t4.setRange(0, 99999)
        self.t4.setDecimals(0)
        self.t4.setValue(float(t4 or 0))
        self.t4.setToolTip("Reason code number from your variation notice. 0 means none.")

        form = QFormLayout()
        form.addRow("PAYG income tax instalment (T7)", self.t7)
        or_label = QLabel("or")
        or_label.setObjectName("muted")
        form.addRow("", or_label)
        form.addRow("Estimated tax for year (T8)", self.t8)
        form.addRow("Varied amount for quarter (T9)", self.t9)
        form.addRow("Reason code for variation (T4)", self.t4)
        v.addLayout(form)

        if direct_5a:
            warn = QLabel(f"A direct 5A amount of {money(direct_5a)} is stored for "
                          "this quarter. Saving replaces it with these settings.")
            warn.setWordWrap(True)
            warn.setObjectName("warn")
            v.addWidget(warn)
        self.direct_5a = float(direct_5a or 0.0)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save
                                   | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        v.addWidget(buttons)

    @staticmethod
    def _money_spin(value):
        return _spin(value)

    def values(self):
        return {"T7": float(self.t7.value()), "T8": float(self.t8.value()),
                "T9": float(self.t9.value()), "T4": float(self.t4.value())}


class MonthlyDialog(QDialog):
    """Monthly GST and PAYG figures, one month at a time. Read-only.

    The months are tabs (July to June, as on the quarterly BAS year). Each month
    shows two cards and can be exported to its own PDF. These figures are not
    part of the quarterly BAS.
    """

    GST_ROWS = [
        ("G1", "Total sales"), ("INC", "Does G1 include GST?"),
        ("G2", "Export sales"), ("G3", "Other GST-free sales"),
        ("G10", "Capital purchases"), ("G11", "Non-capital purchases"),
        ("1A", "GST on sales"), ("1B", "GST on purchases"),
    ]
    PAYG_ROWS = [
        ("W1", "Total wages and salary"), ("W2", "Amount withheld from W1"),
        ("W4", "Withheld, no ABN quoted"), ("W3", "Other amounts withheld"),
        ("W5", "Total withheld (W2+W4+W3)"),
    ]

    def __init__(self, ws, months, annual=None, parent=None):
        super().__init__(parent)
        self.ws = ws
        self.months = list(months)          # [(short name, values)] July first
        self.setWindowTitle("Monthly")
        self.resize(820, 480)
        first_year = ws.tax_year - 1
        v = QVBoxLayout(self)

        bar = QHBoxLayout()
        head = QLabel("Monthly")
        head.setObjectName("sectionTitle")
        bar.addWidget(head)
        bar.addWidget(QLabel(str(first_year)))
        self.month_group = QButtonGroup(self)
        self.month_group.setExclusive(True)
        self.month_buttons = []
        for i, (short, _vals) in enumerate(self.months):
            button = QPushButton(short)
            button.setCheckable(True)
            button.setObjectName("basPeriod")
            year = first_year if i < 6 else ws.tax_year
            full = bas_mod.MONTH_FULL[i]
            button.setToolTip(f"{full} {year}")
            self.month_group.addButton(button, i)
            self.month_buttons.append(button)
            bar.addWidget(button)
        bar.addStretch(1)
        bar.addWidget(QLabel(str(ws.tax_year)))
        v.addLayout(bar)
        self.month_group.idToggled.connect(self._on_month_toggled)

        note = QLabel(MONTHLY_NOTE)
        note.setWordWrap(True)
        note.setObjectName("warn")
        v.addWidget(note)

        cards = QHBoxLayout()
        cards.setSpacing(12)
        self._value_labels = {}
        gst_frame, gst_v = self._month_card()
        self.gst_title = QLabel("")
        self.gst_title.setObjectName("basSection")
        gst_v.insertWidget(0, self.gst_title)
        self._fill_rows(gst_v, self.GST_ROWS)
        payg_frame, payg_v = self._month_card()
        self.payg_title = QLabel("")
        self.payg_title.setObjectName("basSection")
        payg_v.insertWidget(0, self.payg_title)
        self._fill_rows(payg_v, self.PAYG_ROWS)
        cards.addWidget(gst_frame, 1)
        cards.addWidget(payg_frame, 1)
        v.addLayout(cards, 1)

        bar2 = QHBoxLayout()
        export = QPushButton("Export PDF")
        export.clicked.connect(self._export_pdf)
        bar2.addWidget(export)
        bar2.addStretch(1)
        done = QPushButton("Done")
        done.setDefault(True)
        done.clicked.connect(self.accept)
        bar2.addWidget(done)
        v.addLayout(bar2)

        self.select_month(0)
        ui_tables.install_text_autofit(self)

    @staticmethod
    def _month_card():
        frame = QFrame()
        frame.setObjectName("basCard")
        v = QVBoxLayout(frame)
        return frame, v

    def _fill_rows(self, v, rows):
        grid = QGridLayout()
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(2, 1)
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(5)
        v.addLayout(grid)
        for r, (code, label) in enumerate(rows):
            name = QLabel(label)
            name.setObjectName("basHint")
            name.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            code_lbl = QLabel("" if code == "INC" else code)
            code_lbl.setObjectName("basCode")
            value = QLabel("$0.00")
            value.setObjectName("basValue")
            value.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            value.setMinimumWidth(110)
            grid.addWidget(name, r, 0)
            grid.addWidget(code_lbl, r, 1)
            grid.addWidget(value, r, 2)
            self._value_labels[code] = value
        v.addStretch(1)

    def select_month(self, index):
        button = self.month_buttons[index]
        if not button.isChecked():
            button.setChecked(True)
        self._show(index)

    def current_month(self):
        return self.month_group.checkedId()

    def _on_month_toggled(self, idx, checked):
        if checked:
            self._show(idx)

    def _show(self, index):
        _short, vals = self.months[index]
        full = bas_mod.MONTH_FULL[index]
        self.gst_title.setText(f"GST Summary for {full}")
        self.payg_title.setText(f"PAYG Withholding for {full}")
        for code, value in self._value_labels.items():
            if code == "INC":
                value.setText("Yes")  # G1 is stored GST-inclusive
            else:
                value.setText(money(vals.get(code, 0.0)))

    def _export_pdf(self):
        index = self.current_month()
        if index < 0:
            return
        full = bas_mod.MONTH_FULL[index]
        start = os.path.join(paths.exports_dir(),
                             f"BAS_monthly_{full}_{self.ws.fy}.pdf")
        path = file_dialog.get_save_file_name(
            self, "Export monthly BAS PDF", start, "PDF (*.pdf)")
        if not path:
            return
        if not path.lower().endswith(".pdf"):
            path += ".pdf"
        pdf_mod.monthly_pdf(self.ws, full, self.months[index][1], path)


# ---- the sheet -------------------------------------------------------------
class BasSheet(QWidget):
    """BAS tab content. Reads values through bas.compute and writes extras."""

    def __init__(self, get_data, on_changed=None, status=None,
                 on_export_pdf=None, on_export_html=None, on_export_csv=None,
                 parent=None):
        super().__init__(parent)
        self.get_data = get_data
        self.on_changed = on_changed or (lambda: None)
        self.status = status or (lambda _msg: None)
        self._value_labels = {}     # key -> [QLabel]
        self._edit_buttons = {}     # key -> QPushButton
        self._field_widgets = {}    # form token -> widgets hidden by the form
        self._opt3_auto = 0.0       # G23 worked out from G22 (shown as a hint)
        self._card_layouts = []
        self._icon_buttons = []
        self._values = None
        self._build(on_export_pdf, on_export_html, on_export_csv)
        self.refresh()

    # ---- building -------------------------------------------------------
    def _build(self, on_pdf, on_html, on_csv):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self._outer = outer

        top = QHBoxLayout()
        self.heading = QLabel("BAS")
        top.addWidget(self.heading)
        top.addSpacing(10)
        self.period_group = QButtonGroup(self)
        self.period_group.setExclusive(True)
        self.period_buttons = {}
        for idx, text in enumerate(PERIOD_LABELS):
            button = QPushButton(text)
            button.setCheckable(True)
            button.setObjectName("basPeriod")
            button.setProperty("periodKey", ["annual", "q1", "q2", "q3", "q4"][idx])
            button.setAccessibleName(f"BAS period {text}")
            button.setToolTip("Show the whole year" if idx == 0
                              else f"Show {bas_mod.QUARTERS[idx]}")
            self.period_group.addButton(button, idx)
            self.period_buttons[idx] = button
            top.addWidget(button)
        self.period_buttons[0].setChecked(True)
        self.period_group.idToggled.connect(self._on_period_toggled)
        self.monthly_btn = QPushButton("Monthly")
        self.monthly_btn.setObjectName("basPeriod")
        self.monthly_btn.setToolTip("GST and PAYG summary for each month")
        self.monthly_btn.clicked.connect(self.show_monthly)
        top.addWidget(self.monthly_btn)
        top.addStretch(1)
        self.export_pdf_btn = self._button("Export BAS PDF", "pdf", on_pdf)
        top.addWidget(self.export_pdf_btn)
        self.export_html_btn = self._button("Export BAS HTML", "export", on_html)
        top.addWidget(self.export_html_btn)
        self.copy_btn = self._button("Copy summary", None, self.copy_summary)
        top.addWidget(self.copy_btn)
        self.export_csv_btn = self._button("Export CSV", "csv", on_csv)
        top.addWidget(self.export_csv_btn)
        self.monthly_btn.setProperty("periodKey", "monthly")
        self.monthly_btn.setAccessibleName("Monthly BAS summary")
        self.export_pdf_btn.setObjectName("basExportPdf")
        self.export_html_btn.setObjectName("basExportHtml")
        self.copy_btn.setObjectName("basCopySummary")
        self.export_csv_btn.setObjectName("basExportCsv")
        outer.addLayout(top)

        self.rules_banner = QLabel("")
        self.rules_banner.setWordWrap(True)
        self.rules_banner.setObjectName("warningBanner")
        self.rules_banner.hide()
        outer.addWidget(self.rules_banner)

        rate_row = QHBoxLayout()
        self.auto_update_rules = QCheckBox("Check for ATO rate updates on launch")
        self.auto_update_rules.setChecked(True)
        rate_row.addWidget(self.auto_update_rules)
        self.rules_check_btn = QPushButton("Check now")
        rate_row.addWidget(self.rules_check_btn)
        self.rules_progress = QProgressBar()
        self.rules_progress.setObjectName("rulesProgress")
        self.rules_progress.setFixedWidth(140)
        self.rules_progress.setTextVisible(False)
        self.rules_progress.setRange(0, 0)
        self.rules_progress.hide()
        rate_row.addWidget(self.rules_progress)
        self.auto_update_rules.setObjectName("autoUpdateRules")
        self.rules_check_btn.setObjectName("rulesCheckButton")
        self.rules_status = QLabel("")
        self.rules_status.setObjectName("rulesStatus")
        self.rules_status.hide()
        rate_row.addWidget(self.rules_status)
        rate_row.addStretch(1)
        outer.addLayout(rate_row)
        self._rules_state = "idle"

        self.edit_hint = QLabel("Choose a quarter to edit the amounts marked Edit. "
                                "Annual shows the four quarters added together.")
        self.edit_hint.setObjectName("warn")
        self.edit_hint.setWordWrap(True)
        outer.addWidget(self.edit_hint)

        body = QHBoxLayout()
        body.setSpacing(12)
        body.addWidget(self._build_sidebar())

        grid = QGridLayout()
        grid.setSpacing(12)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        self.gst_card = self._gst_card()
        self.payg_card = self._payg_card()
        self.owe_card = self._owe_card()
        self.owed_card = self._owed_card()
        self.payment_card = self._payment_card()
        for card, key in ((self.gst_card, "gstCard"), (self.payg_card, "paygCard"),
                          (self.owe_card, "oweCard"), (self.owed_card, "owedCard"),
                          (self.payment_card, "paymentCard")):
            card.setProperty("basCardKey", key)
        for card in (self.gst_card, self.payg_card, self.owe_card, self.owed_card):
            # Keep titles at the top when a neighbouring card is taller.
            card.layout().addStretch(1)
        grid.addWidget(self.gst_card, 0, 0)
        grid.addWidget(self.payg_card, 0, 1)
        grid.addWidget(self.owe_card, 1, 0)
        grid.addWidget(self.owed_card, 1, 1)
        grid.addWidget(self.payment_card, 2, 0, 1, 2)
        main = QVBoxLayout()
        main.addLayout(grid)
        note = QLabel("Calculated from your data and rules.json (ATO rates). Not "
                      "financial advice. This app does not lodge anything - verify "
                      "every figure against the ATO or your accountant before "
                      "submitting a BAS.")
        note.setWordWrap(True)
        note.setObjectName("warn")
        main.addWidget(note)
        body.addLayout(main, 1)
        outer.addLayout(body, 1)
        self._apply_metrics()
        self._apply_rules_styles()
        ui_tables.install_text_autofit(self)

    def _button(self, text, icon_name, callback):
        button = QPushButton(text)
        if icon_name:
            button.setIcon(icons.action_icon(icon_name, 32, theme.colors()["text"]))
            self._icon_buttons.append((button, icon_name, 32))
        if callback is not None:
            button.clicked.connect(lambda _c=False, cb=callback: cb())
        return button

    def _build_sidebar(self):
        side = QFrame()
        self.sidebar = side
        side.setObjectName("basSidebar")
        side.setFixedWidth(210)
        v = QVBoxLayout(side)
        self._card_layouts.append(v)
        self.side_title = QLabel("Business Activity Statement")
        self.side_title.setObjectName("basSideTitle")
        self.side_title.setWordWrap(True)
        self.side_sub = QLabel("")
        self.side_sub.setObjectName("basSideSub")
        self.side_sub.setWordWrap(True)
        self.side_name = QLabel("")
        self.side_name.setObjectName("basHint")
        self.side_name.setWordWrap(True)
        v.addWidget(self.side_title)
        v.addWidget(self.side_sub)
        v.addWidget(self.side_name)
        v.addSpacing(12)
        form_label = QLabel("My BAS Form")
        form_label.setObjectName("basCode")
        v.addWidget(form_label)
        self.form_picker = QComboBox()
        for code, name in bas_mod.FORM_CHOICES:
            self.form_picker.addItem(name, code)
        self.form_picker.setObjectName("basFormPicker")
        self.form_picker.setAccessibleName("My BAS Form")
        self.form_picker.setToolTip("The BAS form you lodge. Fields it does not use "
                                    "are hidden here and left out of the PDF. "
                                    "Every figure is still calculated.")
        self.form_picker.currentIndexChanged.connect(self._form_changed)
        v.addWidget(self.form_picker)
        self.form_note = QLabel("")
        self.form_note.setObjectName("muted")
        self.form_note.setWordWrap(True)
        self.form_note.hide()
        v.addWidget(self.form_note)
        v.addStretch(1)
        tips = QFrame()
        tips.setObjectName("basTips")
        tv = QVBoxLayout(tips)
        tv.setContentsMargins(10, 8, 10, 8)
        tips_head = QLabel("Quick tips")
        tips_head.setObjectName("basCode")
        tv.addWidget(tips_head)
        tips_body = QLabel(TIPS_HTML)
        tips_body.setTextFormat(Qt.TextFormat.RichText)
        tips_body.setWordWrap(True)
        tips_body.setObjectName("basHint")
        tv.addWidget(tips_body)
        v.addWidget(tips)
        return side

    def _card(self, title):
        frame = QFrame()
        frame.setObjectName("basCard")
        v = QVBoxLayout(frame)
        head = QLabel(title)
        head.setObjectName("basSection")
        v.addWidget(head)
        self._card_layouts.append(v)
        return frame, v

    @staticmethod
    def _grid(v):
        grid = QGridLayout()
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(2, 1)
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(5)
        v.addLayout(grid)
        return grid

    @staticmethod
    def _box(v):
        """A container so a whole group of rows can be shown or hidden at once."""
        box = QWidget()
        lay = QVBoxLayout(box)
        lay.setContentsMargins(0, 0, 0, 0)
        v.addWidget(box)
        return box, lay

    def _line(self, grid, row, key, code, label, editable=False, token=None):
        """One figure: label, code, value and an Edit button when editable.

        ``token`` is the form field this row belongs to (see bas.FORM_FIELDS);
        rows without a token are always shown.
        """
        name = QLabel(label)
        name.setObjectName("basHint")
        name.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        code_lbl = QLabel(code)
        code_lbl.setObjectName("basCode")
        value = QLabel("$0.00")
        value.setObjectName("basValue")
        value.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        value.setMinimumWidth(110)
        self._value_labels.setdefault(key, []).append(value)
        grid.addWidget(name, row, 0)
        grid.addWidget(code_lbl, row, 1)
        grid.addWidget(value, row, 2)
        widgets = [name, code_lbl, value]
        if editable:
            button = QPushButton("Edit")
            button.setObjectName("basEdit")
            button.setProperty("basEditKey", key)
            button.setAccessibleName(f"Edit {code}")
            button.setToolTip(f"Edit {code} for the selected quarter")
            button.clicked.connect(lambda _c=False, k=key: self._edit_key(k))
            grid.addWidget(button, row, 3)
            self._edit_buttons[key] = button
            widgets.append(button)
        if token:
            self._field_widgets.setdefault(token, []).extend(widgets)
        return widgets

    def _rule(self, grid, row, token=None):
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setObjectName("basRule")
        grid.addWidget(line, row, 0, 1, 4)
        if token:
            self._field_widgets.setdefault(token, []).append(line)
        return line

    def _gst_card(self):
        frame, v = self._card("GST")
        self.gst_option = QComboBox()
        for num, text in GST_OPTIONS:
            self.gst_option.addItem(text, num)
        self.gst_option.setObjectName("basGstOption")
        self.gst_option.setAccessibleName("GST reporting option")
        self.gst_option.setToolTip("GST reporting option for the selected quarter")
        self.gst_option.currentIndexChanged.connect(self._gst_option_changed)
        v.addWidget(self.gst_option)

        # Option 1: the G1 to G11 figures.
        self._gst_box, gst_lay = self._box(v)
        grid = self._grid(gst_lay)
        self._line(grid, 0, "G1", "G1", "Total sales")
        yn = QWidget()
        yh = QHBoxLayout(yn)
        yh.setContentsMargins(0, 0, 0, 0)
        self.gst_yes = QLabel("Yes")
        self.gst_yes.setObjectName("basCode")
        self.gst_no = QLabel("No")
        self.gst_no.setObjectName("basHint")
        yh.addWidget(self.gst_yes)
        yh.addWidget(self.gst_no)
        yh.addStretch(1)
        yn.setToolTip("Income rows are stored with GST included, so G1 includes GST.")
        name = QLabel("Does G1 include GST?")
        name.setObjectName("basHint")
        name.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        grid.addWidget(name, 1, 0)
        grid.addWidget(yn, 1, 2)
        self._line(grid, 2, "G2", "G2", "Export sales")
        self._line(grid, 3, "G3", "G3", "Other GST-free sales")
        self._line(grid, 4, "G10", "G10", "Capital purchases")
        self._line(grid, 5, "G11", "G11", "Non-capital purchases")

        # Option 2: no G1 to G11 on the BAS, just the explanation.
        self._option2_box, opt2_lay = self._box(v)
        title = QLabel(bas_mod.GST_OPTION2_TITLE)
        title.setObjectName("basSection")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setWordWrap(True)
        opt2_lay.addWidget(title)
        for text in bas_mod.GST_OPTION2_NOTES:
            para = QLabel(text)
            para.setObjectName("basHint")
            para.setWordWrap(True)
            opt2_lay.addWidget(para)
        opt2_lay.addStretch(1)

        # Option 3: pay the GST instalment amount quarterly (G21 to G24).
        self._option3_box, opt3_lay = self._box(v)
        grid3 = self._grid(opt3_lay)
        self.opt3_g21 = _spin()
        self.opt3_g22 = _spin()
        self.opt3_g23 = _spin()
        self.opt3_g21.setObjectName("basG21")
        self.opt3_g22.setObjectName("basG22")
        self.opt3_g23.setObjectName("basG23")
        self.opt3_reason = QComboBox()
        self.opt3_reason.setObjectName("basG24")
        self.opt3_reason.addItem("", 0)
        for code, text in bas_mod.REASON_CODES:
            self.opt3_reason.addItem(text, code)
        self.opt3_reason.setToolTip("Choose a reason code for varying the GST amount.")
        self.opt3_help = QPushButton("?")
        self.opt3_help.setToolTip("How G23 is worked out")
        self.opt3_help.clicked.connect(self._show_option3_help)
        self.opt3_save = QPushButton("Save")
        self.opt3_save.clicked.connect(self._save_option3)
        rows = [
            ("GST Instalment", "G21", self.opt3_g21),
            ("OR", "", None),
            ("Est. GST for year", "G22", self.opt3_g22),
            ("Varied amount", "G23", self.opt3_g23),
            ("Reason code for variation", "G24", self.opt3_reason),
        ]
        for r, (label, code, widget) in enumerate(rows):
            name = QLabel(label)
            name.setObjectName("muted" if code == "" else "basHint")
            name.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            grid3.addWidget(name, r, 0)
            if code:
                code_lbl = QLabel(code)
                code_lbl.setObjectName("basCode")
                grid3.addWidget(code_lbl, r, 1)
                grid3.addWidget(widget, r, 2)
        grid3.addWidget(self.opt3_help, 3, 3)
        grid3.addWidget(self.opt3_save, 5, 2, Qt.AlignmentFlag.AlignRight)
        self.opt3_note = QLabel("")
        self.opt3_note.setObjectName("warn")
        self.opt3_note.setWordWrap(True)
        self.opt3_note.hide()
        grid3.addWidget(self.opt3_note, 6, 0, 1, 4)
        self.opt3_g21.valueChanged.connect(self._option3_note_changed)
        self.opt3_g22.valueChanged.connect(self._option3_note_changed)
        self.opt3_g23.valueChanged.connect(self._option3_note_changed)
        return frame

    def _payg_card(self):
        frame, v = self._card("PAYG Tax Withheld")
        grid = self._grid(v)
        # The PAYG income tax line 5A is always shown; its wording depends on the
        # view. It is edited on the amounts-you-owe card.
        self._payg_5a = self._line(grid, 0, "5A", "5A", "Annual PAYG income tax")
        self._line(grid, 1, "W1", "W1", "Total wages and salary", token="W1")
        self._line(grid, 2, "W2", "W2", "Amount withheld from W1", token="W2")
        self._line(grid, 3, "W4", "W4", "Withheld, no ABN quoted", editable=True,
                   token="W4")
        self._line(grid, 4, "W3", "W3", "Other amounts withheld", token="W3")
        self._rule(grid, 5, token="W5")
        self._line(grid, 6, "W5", "W5", "Total withheld (W2+W4+W3)", token="W5")
        return frame

    def _owe_card(self):
        frame, v = self._card("Summary - amounts you owe the ATO")
        grid = self._grid(v)
        self._name_1a = self._line(grid, 0, "1A", "1A", "GST on sales")[0]
        self._line(grid, 1, "1C", "1C", "Wine equalisation tax", editable=True,
                   token="1C")
        self._line(grid, 2, "1E", "1E", "Luxury car tax", editable=True, token="1E")
        self._line(grid, 3, "W5", "4", "PAYG tax withheld", token="4")
        self._line(grid, 4, "5A", "5A", "PAYG income tax instalment", editable=True,
                   token="5A")
        self._line(grid, 5, "6A", "6A", "FBT instalment", editable=True, token="6A")
        self._line(grid, 6, "7", "7", "Deferred company instalment", editable=True,
                   token="7")
        self._line(grid, 7, "7C", "7C", "Fuel tax credit over-claim", editable=True,
                   token="7C")
        self._rule(grid, 8)
        self._line(grid, 9, "8A", "8A", "Total amounts you owe")
        return frame

    def _owed_card(self):
        frame, v = self._card("Summary - amounts the ATO owes you")
        grid = self._grid(v)
        self._line(grid, 0, "1B", "1B", "GST on purchases")
        self._line(grid, 1, "1D", "1D", "Wine equalisation tax refundable",
                   editable=True, token="1D")
        self._line(grid, 2, "1F", "1F", "Luxury car tax refundable", editable=True,
                   token="1F")
        self._line(grid, 3, "5B", "5B", "Credit from PAYG instalment variation",
                   editable=True, token="5B")
        self._line(grid, 4, "6B", "6B", "Credit from FBT instalment variation",
                   editable=True, token="6B")
        self._line(grid, 5, "7D", "7D", "Fuel tax credit", editable=True, token="7D")
        self._rule(grid, 6)
        self._line(grid, 7, "8B", "8B", "Total amounts the ATO owes you")
        return frame

    def _payment_card(self):
        frame, v = self._card("Payment or refund?")
        row = QHBoxLayout()
        left = QVBoxLayout()
        question = QLabel("Is 8A more than 8B?")
        question.setObjectName("basHint")
        left.addWidget(question)
        self.yes_lbl = QLabel("Yes. 8A - 8B is shown at 9 and is payable to the ATO.")
        self.no_lbl = QLabel("No. 8B - 8A is shown at 9 and is refundable to you.")
        left.addWidget(self.yes_lbl)
        left.addWidget(self.no_lbl)
        row.addLayout(left, 1)
        right = QVBoxLayout()
        self.nine_title = QLabel("Amount owing to ATO")
        self.nine_title.setObjectName("basHint")
        self.nine_title.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.nine_value = QLabel("$0.00")
        self.nine_value.setObjectName("basBig")
        self.nine_value.setAlignment(Qt.AlignmentFlag.AlignRight)
        right.addWidget(self.nine_title)
        right.addWidget(self.nine_value)
        row.addLayout(right)
        nine_code = QLabel("9")
        nine_code.setObjectName("basCode")
        row.addWidget(nine_code, 0, Qt.AlignmentFlag.AlignTop)
        v.addLayout(row)
        self.workings = QLabel("")
        self.workings.setObjectName("basWorking")
        self.workings.setWordWrap(True)
        v.addWidget(self.workings)
        return frame

    # ---- state ----------------------------------------------------------
    def quarter(self):
        i = self.period_group.checkedId()
        return None if i <= 0 else i

    def _data(self):
        db, ws = self.get_data()
        return db, ws

    def refresh(self):
        """Recalculate every figure from the worksheet's current rows."""
        db, ws = self._data()
        has = db is not None and ws is not None
        q = self.quarter()
        self._values = bas_values(db, ws, q) if has else None
        vals = self._values or {}
        for key, labels in self._value_labels.items():
            for label in labels:
                label.setText(money(vals.get(key, 0.0)) if has else "$0.00")

        editable = has and q is not None
        for button in self._edit_buttons.values():
            button.setEnabled(editable)
        self.edit_hint.setVisible(has and q is None)
        self.monthly_btn.setEnabled(has)
        self.export_pdf_btn.setEnabled(has)
        self.export_html_btn.setEnabled(has)
        self.export_csv_btn.setEnabled(has)
        self.copy_btn.setEnabled(has)

        extras = db.transactions(ws, "extras") if has else []
        form = bas_mod.form_for(extras) if has else bas_mod.DEFAULT_FORM
        used = bas_mod.gst_options_used(extras, q) if has else [1]
        self._sync_pickers(has, form, extras, q, editable)
        self._apply_visibility(form, used)
        payg_set = bas_mod.payg_option_set(extras, q) if (has and q is not None) else True
        self._refresh_payg_line(q, payg_set)
        self._refresh_option3(has, q, extras, vals, editable)
        self._refresh_hidden(has, form, vals)
        self._refresh_payment(vals if has else None)
        self._refresh_sidebar(ws if has else None, q)
        self.workings.setText(self._workings_text(vals, has, q, 3 in used))

    def _sync_pickers(self, has, form, extras, q, editable):
        """Set the form and GST option pickers from the stored values."""
        self.form_picker.blockSignals(True)
        self.form_picker.setCurrentIndex(bas_mod.FORM_CODES.index(form))
        self.form_picker.blockSignals(False)
        self.form_picker.setEnabled(has)

        self.gst_option.blockSignals(True)
        if q is None:
            distinct = set(bas_mod.gst_options_used(extras)) if has else {1}
            cur = distinct.pop() if len(distinct) == 1 else -1
            self.gst_option.setCurrentIndex(self.gst_option.findData(cur) if cur != -1 else -1)
        else:
            cur = bas_mod.gst_option_for(extras, q) if has else 1
            self.gst_option.setCurrentIndex(self.gst_option.findData(cur))
        self.gst_option.blockSignals(False)
        self.gst_option.setEnabled(editable)

    def _apply_visibility(self, form, used):
        """Show the GST block for the options in use and the fields the form uses."""
        self._gst_box.setVisible(1 in used)
        self._option2_box.setVisible(2 in used)
        self._option3_box.setVisible(3 in used)
        self._name_1a.setText("GST Instalment" if 3 in used else "GST on sales")
        for token, widgets in self._field_widgets.items():
            shown = bas_mod.form_shows(form, token)
            for widget in widgets:
                widget.setVisible(shown)

    def _refresh_payg_line(self, q, payg_set):
        tip = ""
        if q is None:
            text = "Annual PAYG income tax"
        elif payg_set:
            text = "PAYG Income Tax Instalment"
        else:
            # Short enough to fit the card; the PDF prints the full wording.
            text = "No PAYG instalment set"
            tip = ("No PAYG tax instalment option set for this quarter. Use Edit on "
                   "5A in the amounts-you-owe card to set one.")
        self._payg_5a[0].setText(text)
        self._payg_5a[0].setToolTip(tip)

    def _refresh_option3(self, has, q, extras, vals, editable):
        """Fill the GST option 3 inputs: stored values for a quarter, sums for the year."""
        if q is None:
            g21 = float(vals.get("G21", 0.0) or 0.0)
            g22 = float(vals.get("G22", 0.0) or 0.0)
            g23 = float(vals.get("G23", 0.0) or 0.0)
            reasons = {int(stored_total(extras, "G24", qq))
                       for qq in (1, 2, 3, 4)} - {0}
            g24 = reasons.pop() if len(reasons) == 1 else 0
            g23_entered = g23
        else:
            g21 = stored_total(extras, "G21", q)
            g22 = stored_total(extras, "G22", q)
            g23_entered = stored_total(extras, "G23", q)
            g24 = int(stored_total(extras, "G24", q))
            g23 = float(vals.get("G23", 0.0) or 0.0) if has else 0.0
        for spin, amount in ((self.opt3_g21, g21), (self.opt3_g22, g22),
                             (self.opt3_g23, g23_entered)):
            spin.blockSignals(True)
            spin.setValue(float(amount or 0.0))
            spin.blockSignals(False)
            spin.setEnabled(editable)
        self.opt3_reason.blockSignals(True)
        self.opt3_reason.setCurrentIndex(max(0, self.opt3_reason.findData(g24)))
        self.opt3_reason.blockSignals(False)
        self.opt3_reason.setEnabled(editable)
        self.opt3_save.setEnabled(editable)
        self._opt3_auto = g23 if (q is not None and g23_entered == 0 and g22) else 0.0
        self._option3_note_changed()

    def _option3_note_changed(self, *_a):
        """Warn when G21 is set alongside G22/G23, and show an auto-calculated G23."""
        notes = []
        g21, g22, g23 = (self.opt3_g21.value(), self.opt3_g22.value(),
                         self.opt3_g23.value())
        if g21 and (g22 or g23):
            notes.append("G21 and G22 or G23 are both set. G21 is not used when "
                         "G23 or G22 is set.")
        if self._opt3_auto and not g23 and g22:
            notes.append(f"Varied amount is worked out from G22: {money(self._opt3_auto)}")
        self.opt3_note.setText("\n".join(notes))
        self.opt3_note.setVisible(bool(notes))

    def _refresh_hidden(self, has, form, vals):
        hidden = bas_mod.hidden_values(form, vals) if has else []
        if hidden:
            text = ("Hidden by this form but still counted: "
                    + ", ".join(f"{token} {money(amount)}" for token, amount in hidden))
        else:
            text = ""
        self.form_note.setText(text)
        self.form_note.setVisible(bool(hidden))

    def _refresh_sidebar(self, ws, q):
        if ws is None:
            self.side_sub.setText("No worksheet open")
            self.side_name.setText("")
            return
        if q is None:
            self.side_sub.setText(f"Tax Year Summary {ws.fy}")
        else:
            months = bas_mod.QUARTERS[q].split(" ", 1)[1]
            self.side_sub.setText(f"Quarter {q} {months}")
        self.side_name.setText(f"{ws.business_name}\nABN {ws.abn or 'n/a'}")

    def _refresh_payment(self, vals):
        nine = (vals or {}).get("9", 0.0)
        active_bad = theme.label_style("bad", weight=700)
        active_ok = theme.label_style("ok", weight=700)
        muted = theme.label_style("muted")
        muted_bold = theme.label_style("muted", weight=700)
        if nine > 0.005:
            self.yes_lbl.setStyleSheet(active_bad)
            self.no_lbl.setStyleSheet(muted)
            self.nine_title.setText("Amount owing to ATO")
            self.nine_value.setStyleSheet(active_bad)
        elif nine < -0.005:
            self.yes_lbl.setStyleSheet(muted)
            self.no_lbl.setStyleSheet(active_ok)
            self.nine_title.setText("Refund due to you")
            self.nine_value.setStyleSheet(active_ok)
        else:
            self.yes_lbl.setStyleSheet(muted)
            self.no_lbl.setStyleSheet(muted)
            self.nine_title.setText("Nothing owing or refundable")
            self.nine_value.setStyleSheet(muted_bold)
        self.nine_value.setText(money(abs(nine)) if vals else "$0.00")

    def _workings_text(self, vals, has, q, option3):
        if not has or not vals:
            return "No worksheet open."
        if option3:
            one_a = f"1A = GST instalment for the quarter = {money(vals['1A'])}"
        else:
            one_a = f"1A = GST on income rows = {money(vals['1A'])}"
        lines = [
            one_a,
            f"1B = GST on expense rows at business use = {money(vals['1B'])}",
            f"W5 = W2 + W3 + W4 = {vals['W2']:,.2f} + {vals['W3']:,.2f} + "
            f"{vals['W4']:,.2f} = {vals['W5']:,.2f}",
            f"9 = 8A - 8B = {vals['8A']:,.2f} - {vals['8B']:,.2f} = {vals['9']:,.2f}",
        ]
        return "\n".join(lines)

    def apply_theme(self):
        self._apply_metrics()
        self.heading.setStyleSheet(_banner_qss("bas_head"))
        self._apply_rules_styles()
        for button, name, size in self._icon_buttons:
            button.setIcon(icons.action_icon(name, size, theme.colors()["text"]))
        ui_tables.refresh_text_fits(self)
        self.refresh()

    def _apply_rules_styles(self):
        c = theme.colors()
        self.rules_progress.setStyleSheet(
            f"QProgressBar {{ background-color: {c['border_soft']}; border: none;"
            f" border-radius: 4px; max-height: 10px; }}"
            f"QProgressBar::chunk {{ background-color: {c['ok']};"
            f" border-radius: 4px; }}")
        if self._rules_state == "ok":
            color, weight = c["ok"], 700
        elif self._rules_state == "error":
            color, weight = c["bad"], 700
        elif self._rules_state == "checking":
            color, weight = c["muted"], 600
        else:
            color, weight = c["muted"], 400
        self.rules_status.setStyleSheet(
            f"QLabel {{ color: {color}; font-weight: {weight}; }}")

    # ---- ATO rate check status -----------------------------------------
    def rules_check_started(self):
        self._rules_state = "checking"
        self._apply_rules_styles()
        self.rules_progress.setRange(0, 0)
        self.rules_progress.setValue(0)
        self.rules_progress.show()
        self.rules_status.setText("Checking ATO rates…")
        self.rules_status.setToolTip(
            "Downloading the online ATO rate table (rules.json)")
        self.rules_status.show()

    def rules_check_progress(self, downloaded, total=0):
        if self._rules_state != "checking":
            self.rules_check_started()
        downloaded = max(0, int(downloaded or 0))
        total = max(0, int(total or 0))
        if total > 0:
            self.rules_progress.setRange(0, total)
            self.rules_progress.setValue(min(downloaded, total))
        else:
            self.rules_progress.setRange(0, 0)
        self.rules_progress.show()

    def rules_check_finished(self, updated=False, checked_on=None):
        self._rules_state = "ok"
        self.rules_progress.setRange(0, 100)
        self.rules_progress.setValue(100)
        self.rules_progress.hide()
        self.rules_status.setText("✓ Up to Date")
        if updated:
            tip = "Updated from the online ATO rate table"
            if checked_on:
                tip += f" (checked {checked_on})"
        else:
            tip = "ATO rates are already up to date"
            if checked_on:
                tip += f" (checked {checked_on})"
        self.rules_status.setToolTip(tip)
        self._apply_rules_styles()
        self.rules_status.show()

    def rules_check_failed(self, message="Could not reach ATO rates"):
        self._rules_state = "error"
        self.rules_progress.hide()
        self.rules_status.setText(message or "Could not reach ATO rates")
        self.rules_status.setToolTip(
            "The online ATO rate table could not be downloaded. "
            "Check your internet connection and try again.")
        self._apply_rules_styles()
        self.rules_status.show()

    def _apply_metrics(self):
        m = theme.metrics()
        for layout in self._card_layouts:
            layout.setContentsMargins(m["card_pad_h"], m["card_pad_v"],
                                      m["card_pad_h"], m["card_pad_v"])
            layout.setSpacing(m["card_spacing"])

    # ---- actions --------------------------------------------------------
    def _on_period_toggled(self, idx, checked):
        if checked:
            self.refresh()

    def _form_changed(self, _idx=0):
        db, ws = self._data()
        code = self.form_picker.currentData()
        if db is None or ws is None or code is None:
            return
        if bas_mod.form_for(db.transactions(ws, "extras")) == code:
            return
        db.set_extra(ws, bas_mod.FORM_LABEL, 0, float(bas_mod.FORM_CODES.index(code)))
        self._saved(f"BAS form set to {bas_mod.FORM_NAMES[code]}")

    def _gst_option_changed(self, *_a):
        db, ws = self._data()
        q = self.quarter()
        if db is None or ws is None or q is None:
            return
        num = self.gst_option.currentData()
        if num is None:
            return
        db.set_extra(ws, "gst_option", q, float(num))
        self._saved(f"GST reporting option saved for Quarter {q}")

    def _show_option3_help(self):
        QMessageBox.information(self, "Varied GST instalment (G23)",
                                bas_mod.OPTION3_HELP)

    def _save_option3(self):
        db, ws = self._data()
        q = self.quarter()
        if db is None or ws is None or q is None:
            return
        db.set_extra(ws, "G21", q, float(self.opt3_g21.value()))
        db.set_extra(ws, "G22", q, float(self.opt3_g22.value()))
        db.set_extra(ws, "G23", q, float(self.opt3_g23.value()))
        db.set_extra(ws, "G24", q, float(self.opt3_reason.currentData() or 0))
        self._saved(f"GST instalment details saved for Quarter {q}")

    def _edit_key(self, key):
        db, ws = self._data()
        q = self.quarter()
        if db is None or ws is None or q is None:
            return
        if key == "5A":
            self._edit_payg(db, ws, q)
            return
        title = EDIT_TITLES[key]
        current = stored_total(db.transactions(ws, "extras"), key, q)
        dlg = AmountDialog(f"Edit {key}", f"{key} {title} - Quarter {q}",
                           current, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            db.set_extra(ws, key, q, dlg.value())
            self._saved(f"{key} saved for Quarter {q}")

    def _edit_payg(self, db, ws, q):
        extras = db.transactions(ws, "extras")
        dlg = PaymentSettingsDialog(
            q,
            t7=stored_total(extras, "T7", q),
            t8=stored_total(extras, "T8", q),
            t9=stored_total(extras, "T9", q),
            t4=stored_total(extras, "T4", q),
            direct_5a=stored_total(extras, "5A", q),
            parent=self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        for label, amount in dlg.values().items():
            db.set_extra(ws, label, q, amount)
        if dlg.direct_5a:
            db.set_extra(ws, "5A", q, 0.0)
        self._saved(f"PAYG instalment settings saved for Quarter {q}")

    def _saved(self, message):
        self.status(message)
        self.refresh()
        self.on_changed()

    def copy_summary(self):
        db, ws = self._data()
        if db is None or ws is None or self._values is None:
            return
        QApplication.clipboard().setText(
            summary_text(ws, self.quarter(), self._values))
        self.status("Copied BAS summary to the clipboard")

    def show_monthly(self):
        db, ws = self._data()
        if db is None or ws is None:
            return
        income = db.transactions(ws, "income")
        expenses = db.transactions(ws, "expenses")
        wages = db.transactions(ws, "wages")
        months = bas_mod.monthly(income, expenses, wages, ws.tax_year)
        annual = bas_mod.compute(income, expenses, wages,
                                 db.transactions(ws, "extras"), ws.tax_year, None)
        MonthlyDialog(ws, months, annual, parent=self).exec()
