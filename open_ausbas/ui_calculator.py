"""BAS Calculator tab (PySide6 UI over calculator.calculate).

The screen uses a classic BAS/GST/PAYG calculator panel: a GST column, a PAYG
column, the "amounts you owe" and "amounts the ATO owes" summaries, then the
payment or refund at the bottom. Styling comes from the application theme so
the same screen works in light and dark mode.
"""
import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QComboBox,
    QDoubleSpinBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from . import bas as bas_mod
from . import calculator, file_dialog, paths, theme
from . import pdf as pdf_mod

GST_FIELDS = [
    ("G1", "G1", "Total sales"),
    ("G2", "G2", "Export sales"),
    ("G3", "G3", "Other GST-free sales"),
    ("G10", "G10", "Capital purchases"),
    ("G11", "G11", "Non-capital purchases"),
]
PAYG_FIELDS = [
    ("W1", "W1", "Total wages and salary"),
    ("W2", "W2", "Amount withheld from W1"),
    ("W4", "W4", "Withheld, no ABN quoted"),
    ("W3", "W3", "Other amounts withheld"),
]
OWE_FIELDS = [
    ("1C", "1C", "Wine equalisation tax"),
    ("1E", "1E", "Luxury car tax"),
    ("5A", "5A", "PAYG income tax instalment"),
    ("6A", "6A", "FBT instalment"),
    ("7", "7", "Deferred company instalment"),
    ("7C", "7C", "Fuel tax credit over-claim"),
]
OWES_FIELDS = [
    ("1D", "1D", "Wine equalisation tax refundable"),
    ("1F", "1F", "Luxury car tax refundable"),
    ("5B", "5B", "Credit from PAYG variation"),
    ("6B", "6B", "Credit from FBT variation"),
    ("7D", "7D", "Fuel tax credit"),
]
ALL_EDIT_FIELDS = GST_FIELDS + PAYG_FIELDS + OWE_FIELDS + OWES_FIELDS
OUTPUT_FIELDS = [
    ("1A", "GST on sales"),
    ("1B", "GST on purchases"),
    ("W5", "Total withheld"),
    ("8A", "Amounts you owe"),
    ("8B", "Amounts the ATO owes"),
    ("9", "Payment or refund"),
]


class CalculatorTab(QWidget):
    def __init__(self, get_worksheet=None, get_data=None, get_quarter=None,
                 parent=None):
        super().__init__(parent)
        self.get_worksheet = get_worksheet or (lambda: None)
        self.get_data = get_data or (lambda: (None, None))
        self.get_quarter = get_quarter or (lambda: None)
        self.inputs = {}
        self.outputs = {}
        self.output_labels = {}
        self.option_widgets = []
        self._card_layouts = []

        outer = QVBoxLayout(self)
        self._outer = outer
        self._apply_metrics()

        top = QHBoxLayout()
        heading = QLabel("BAS CALCULATOR")
        heading.setObjectName("calcHeading")
        top.addWidget(heading)
        top.addSpacing(16)
        self.hint = QLabel("")
        self.hint.setObjectName("calcHint")
        top.addWidget(self.hint)
        top.addStretch(1)
        load = QPushButton("Load from worksheet")
        load.clicked.connect(self._load_from_worksheet)
        top.addWidget(load)
        clear = QPushButton("Clear")
        clear.clicked.connect(self._clear)
        top.addWidget(clear)
        export = QPushButton("Export PDF")
        export.clicked.connect(self._export_pdf)
        top.addWidget(export)
        copy = QPushButton("Copy summary")
        copy.clicked.connect(self._copy_summary)
        top.addWidget(copy)
        outer.addLayout(top)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        content = QWidget()
        cards = QGridLayout(content)
        cards.setContentsMargins(0, 0, 0, 0)
        cards.setSpacing(12)
        cards.setColumnStretch(0, 1)
        cards.setColumnStretch(1, 1)
        cards.addWidget(self._build_gst_card(), 0, 0)
        cards.addWidget(self._build_payg_card(), 0, 1)
        cards.addWidget(self._build_owe_card(), 1, 0)
        cards.addWidget(self._build_owes_card(), 1, 1)
        scroll.setWidget(content)
        outer.addWidget(scroll, 1)

        outer.addWidget(self._build_payment_card())
        self._recalc()

    # ---- card helpers ----------------------------------------------------
    def _card(self, title):
        frame = QFrame()
        frame.setObjectName("calcCard")
        v = QVBoxLayout(frame)
        v.setContentsMargins(14, 12, 14, 12)
        v.setSpacing(7)
        heading = QLabel(title)
        heading.setObjectName("calcSection")
        v.addWidget(heading)
        self._card_layouts.append(v)
        return frame, v

    def _apply_metrics(self):
        m = theme.metrics()
        pad = m["page_margin"]
        if hasattr(self, "_outer"):
            self._outer.setContentsMargins(pad, pad, pad, pad)
        for card_layout in getattr(self, "_card_layouts", []):
            card_layout.setContentsMargins(m["card_pad_h"], m["card_pad_v"],
                                           m["card_pad_h"], m["card_pad_v"])
            card_layout.setSpacing(m["card_spacing"])

    def _spin(self, key):
        spin = QDoubleSpinBox()
        spin.setRange(0, 99999999.99)
        spin.setDecimals(2)
        spin.setPrefix("$ ")
        spin.setGroupSeparatorShown(True)
        spin.setMinimumWidth(130)
        spin.valueChanged.connect(self._recalc)
        self.inputs[key] = spin
        return spin

    def _row(self, grid, row, label, code, widget):
        lbl = QLabel(label)
        lbl.setObjectName("calcHint")
        lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        code_lbl = QLabel(code)
        code_lbl.setObjectName("calcCode")
        grid.addWidget(lbl, row, 0)
        grid.addWidget(code_lbl, row, 1)
        grid.addWidget(widget, row, 2)

    def _value(self, key):
        label = QLabel("$ 0.00")
        label.setObjectName("calcValue")
        label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.output_labels.setdefault(key, []).append(label)
        self.outputs.setdefault(key, label)
        return label

    def _build_gst_card(self):
        frame, v = self._card("GST")
        head = QHBoxLayout()
        head.addStretch(1)
        self.option = QComboBox()
        self.option.addItem("Option 1: calculate GST and report quarterly", 1)
        self.option.addItem("Option 3: use instalment amount", 3)
        self.option.currentIndexChanged.connect(self._option_changed)
        head.addWidget(self.option)
        v.addLayout(head)

        grid = QGridLayout()
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(2, 1)
        self._row(grid, 0, "Total sales", "G1", self._spin("G1"))

        include = QWidget()
        ih = QHBoxLayout(include)
        ih.setContentsMargins(0, 0, 0, 0)
        ih.setSpacing(4)
        self.gst_yes = QPushButton("Yes")
        self.gst_no = QPushButton("No")
        self.gst_group = QButtonGroup(self)
        for btn in (self.gst_yes, self.gst_no):
            btn.setCheckable(True)
            btn.setMaximumWidth(52)
            self.gst_group.addButton(btn)
            ih.addWidget(btn)
        self.gst_yes.setChecked(True)
        self.gst_group.buttonToggled.connect(lambda *_: self._recalc())
        ih.addStretch(1)
        self._row(grid, 1, "Does G1 include GST?", "", include)

        for i, (key, code, label) in enumerate(GST_FIELDS[1:], start=2):
            self._row(grid, i, label, code, self._spin(key))
        row = len(GST_FIELDS) + 1
        for key in ("G21", "G23"):
            spin = self._spin(key)
            self._row(grid, row, "Instalment amount" if key == "G21"
                      else "Varied instalment amount", key, spin)
            self.option_widgets.extend([spin, grid.itemAtPosition(row, 0).widget(),
                                        grid.itemAtPosition(row, 1).widget()])
            row += 1
        for widget in self.option_widgets:
            widget.setVisible(False)
        v.addLayout(grid)
        return frame

    def _build_payg_card(self):
        frame, v = self._card("PAYG TAX WITHHELD")
        grid = QGridLayout()
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(2, 1)
        for i, (key, code, label) in enumerate(PAYG_FIELDS):
            self._row(grid, i, label, code, self._spin(key))
        self._row(grid, len(PAYG_FIELDS), "Total withheld", "W5", self._value("W5"))
        v.addLayout(grid)
        return frame

    def _build_owe_card(self):
        frame, v = self._card("SUMMARY - AMOUNTS YOU OWE THE ATO")
        grid = QGridLayout()
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(2, 1)
        self._row(grid, 0, "GST on sales", "1A", self._value("1A"))
        for i, (key, code, label) in enumerate(OWE_FIELDS[:2], start=1):
            self._row(grid, i, label, code, self._spin(key))
        self._row(grid, 3, "PAYG tax withheld", "W5", self._value("W5"))
        for i, (key, code, label) in enumerate(OWE_FIELDS[2:], start=4):
            self._row(grid, i, label, code, self._spin(key))
        self._row(grid, len(OWE_FIELDS) + 2, "Total owed", "8A", self._value("8A"))
        v.addLayout(grid)
        return frame

    def _build_owes_card(self):
        frame, v = self._card("SUMMARY - AMOUNTS THE ATO OWES YOU")
        grid = QGridLayout()
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(2, 1)
        self._row(grid, 0, "GST on purchases", "1B", self._value("1B"))
        for i, (key, code, label) in enumerate(OWES_FIELDS, start=1):
            self._row(grid, i, label, code, self._spin(key))
        self._row(grid, len(OWES_FIELDS) + 1, "Total owing to you", "8B",
                  self._value("8B"))
        v.addLayout(grid)
        return frame

    def _build_payment_card(self):
        frame, v = self._card("PAYMENT OR REFUND?")
        row = QHBoxLayout()
        self.payment_note = QLabel("")
        self.payment_note.setObjectName("calcHint")
        self.payment_note.setWordWrap(True)
        row.addWidget(self.payment_note, 1)
        row.addWidget(QLabel("9"))
        amount = self._value("9")
        amount.setObjectName("calcBig")
        row.addWidget(amount)
        v.addLayout(row)
        self.error_label = QLabel("")
        self.error_label.setObjectName("calcError")
        self.error_label.setWordWrap(True)
        self.error_label.hide()
        v.addWidget(self.error_label)
        self.workings = QLabel("")
        self.workings.setObjectName("calcWorking")
        self.workings.setWordWrap(True)
        v.addWidget(self.workings)
        return frame

    # ---- inputs / outputs ------------------------------------------------
    def _values(self):
        return {k: s.value() for k, s in self.inputs.items()}

    def _recalc(self, *a):
        vals = self._values()
        r = calculator.calculate(
            g1=vals.get("G1", 0), g2=vals.get("G2", 0), g3=vals.get("G3", 0),
            g10=vals.get("G10", 0), g11=vals.get("G11", 0),
            w1=vals.get("W1", 0), w2=vals.get("W2", 0), w3=vals.get("W3", 0),
            w4=vals.get("W4", 0), payg_5a=vals.get("5A", 0),
            gst_option=self.option.currentData(),
            g21=vals.get("G21", 0), g23=vals.get("G23", 0),
            g1_includes_gst=self.gst_yes.isChecked(),
            wet_1c=vals.get("1C", 0), wet_refund_1d=vals.get("1D", 0),
            luxury_1e=vals.get("1E", 0), luxury_refund_1f=vals.get("1F", 0),
            payg_credit_5b=vals.get("5B", 0), fbt_6a=vals.get("6A", 0),
            fbt_credit_6b=vals.get("6B", 0), deferred_7=vals.get("7", 0),
            fuel_over_7c=vals.get("7C", 0), fuel_credit_7d=vals.get("7D", 0),
            gst_rate=0.10)

        if r["error"]:
            self.error_label.setText(r["error"])
            self.error_label.show()
        else:
            self.error_label.hide()

        for key, labels in self.output_labels.items():
            for label in labels:
                label.setText(f"$ {r[key]:,.2f}")

        if r["9"] > 0:
            self.payment_note.setText(
                "8A is more than 8B: the amount is payable to the ATO.")
            color = theme.colors()["bad"]
        elif r["9"] < 0:
            self.payment_note.setText(
                "8B is more than 8A: the amount is refundable to you.")
            color = theme.colors()["ok"]
        else:
            self.payment_note.setText("8A and 8B are equal: nothing payable or refundable.")
            color = theme.colors()["muted"]
        self.payment_note.setStyleSheet(f"color:{color}; font-weight:600")
        self.outputs["9"].setStyleSheet(
            f"color:{color}; font-size:22px; font-weight:700")

        w = r["workings"]
        self.workings.setText(
            f"1A = {w['one_a']}\n"
            f"1B = {w['one_b']}\n"
            f"W5 = {w['w5']}\n"
            f"9 = 8A {r['8A']:,.2f} - 8B {r['8B']:,.2f} = {r['9']:,.2f}")

    def _option_changed(self, *a):
        show = self.option.currentData() == 3
        for widget in self.option_widgets:
            widget.setVisible(show)
        self._recalc()

    def _clear(self):
        for spin in self.inputs.values():
            spin.setValue(0.0)
        self.option.setCurrentIndex(0)
        self.gst_yes.setChecked(True)
        self.hint.setText("")
        self._recalc()

    # ---- worksheet integration ------------------------------------------
    def _load_from_worksheet(self):
        db, ws = self.get_data()
        ws = self.get_worksheet() or ws
        if ws is None or db is None:
            QMessageBox.information(self, "Calculator", "Open a worksheet first.")
            return
        q = self.get_quarter()
        values = bas_mod.compute(
            db.transactions(ws, "income"), db.transactions(ws, "expenses"),
            db.transactions(ws, "wages"), db.transactions(ws, "extras"),
            ws.tax_year, q)
        for key, _code, _label in ALL_EDIT_FIELDS:
            self.inputs[key].setValue(values.get(key, 0.0))
        self.gst_yes.setChecked(True)

        extras = db.transactions(ws, "extras")
        self.option.setCurrentIndex(0)
        if q is not None:
            for r in extras:
                if r.get("label") == "gst_option" and int(r.get("quarter") or 0) == q:
                    if int(r.get("amount") or 0) == 3:
                        self.option.setCurrentIndex(1)
                        for key in ("G21", "G23"):
                            val = next((x.get("amount") for x in extras
                                        if x.get("label") == key
                                        and int(x.get("quarter") or 0) == q), 0.0)
                            self.inputs[key].setValue(float(val or 0))
        self._recalc()
        period = bas_mod.QUARTERS.get(q, "Annual") if q else "Annual"
        self.hint.setText(f"Loaded {ws.label} - {period}")

    def _summary_lines(self):
        lines = [f"BAS calculator - {self.hint.text() or 'scratch'}"]
        for key, _code, label in ALL_EDIT_FIELDS:
            lines.append(f"{key} {label}: ${self.inputs[key].value():,.2f}")
        if self.option.currentData() == 3:
            lines.append(f"G21: ${self.inputs['G21'].value():,.2f}")
            lines.append(f"G23: ${self.inputs['G23'].value():,.2f}")
        for key, label in OUTPUT_FIELDS:
            lines.append(f"{label} ({key}): {self.outputs[key].text()}")
        return "\n".join(lines)

    def _copy_summary(self):
        QApplication.clipboard().setText(self._summary_lines())
        self.hint.setText("Copied summary to the clipboard")

    def _export_pdf(self):
        ws = self.get_worksheet()
        subtitle = (f"{ws.business_name}  ABN {ws.abn}  FY {ws.fy}"
                    if ws else "Scratch calculation")
        default = os.path.join(paths.exports_dir(), "BAS_calculator.pdf")
        path = file_dialog.get_save_file_name(
            self, "Export calculator PDF", default, "PDF (*.pdf)")
        if not path:
            return
        if not path.lower().endswith(".pdf"):
            path += ".pdf"
        rows = []
        for key, _code, label in ALL_EDIT_FIELDS:
            rows.append([label, self.inputs[key].text()])
        if self.option.currentData() == 3:
            rows += [["G21 instalment", self.inputs["G21"].text()],
                     ["G23 varied instalment", self.inputs["G23"].text()]]
        for key, label in OUTPUT_FIELDS:
            rows.append([label, self.outputs[key].text()])
        pdf_mod.table_pdf("BAS calculator", subtitle,
                          ["Field", "Amount"], rows, path,
                          widths=[4, 2], right_cols={1},
                          note="Scratch calculator - not financial advice.")
        self.hint.setText("Wrote " + path)

    def apply_theme(self):
        self._apply_metrics()
        if hasattr(self, "payment_note"):
            self._recalc()
