"""BAS Calculator tab (PyQt6 UI over calculator.calculate)."""
import os

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QApplication,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from . import bas as bas_mod
from . import calculator, paths
from . import pdf as pdf_mod

INPUT_FIELDS = [
    ("G1", "G1 Total sales"),
    ("G2", "G2 Export sales"),
    ("G3", "G3 Other GST-free sales"),
    ("G10", "G10 Capital purchases"),
    ("G11", "G11 Non-capital purchases"),
    ("W1", "W1 Total salary and wages"),
    ("W2", "W2 Withheld from W1"),
    ("W3", "W3 Other amounts withheld"),
    ("W4", "W4 Withheld, no ABN"),
    ("5A", "5A PAYG instalment"),
]
OUTPUT_FIELDS = [
    ("1A", "GST on sales (1A)"),
    ("1B", "GST on purchases (1B)"),
    ("W5", "Total withheld (W5)"),
    ("8A", "Amounts you owe (8A)"),
    ("8B", "Amounts the ATO owes (8B)"),
    ("9", "Payment or refund (9)"),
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

        self.setStyleSheet("""
QFrame#calcCard { background: #ffffff; border: 1px solid #d9cfbd;
                  border-radius: 10px; }
QLabel#calcTitle { color: #24324a; font-weight: 700; font-size: 13px; }
QLabel#calcBig   { color: #24324a; font-weight: 700; font-size: 22px; }
QLabel#calcHint  { color: #6b7280; }
""")

        outer = QVBoxLayout(self)
        outer.setContentsMargins(8, 8, 8, 8)

        top = QHBoxLayout()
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
        top.addStretch(1)
        self.hint = QLabel("")
        self.hint.setObjectName("calcHint")
        top.addWidget(self.hint)
        outer.addLayout(top)

        cards = QHBoxLayout()
        outer.addLayout(cards, 1)

        left = QFrame()
        left.setObjectName("calcCard")
        lv = QVBoxLayout(left)
        t = QLabel("What you know")
        t.setObjectName("calcTitle")
        lv.addWidget(t)
        grid = QGridLayout()
        for i, (key, label) in enumerate(INPUT_FIELDS):
            lbl = QLabel(label)
            lbl.setObjectName("calcHint")
            spin = QDoubleSpinBox()
            spin.setRange(0, 99999999.99)
            spin.setDecimals(2)
            spin.setPrefix("$ ")
            spin.setGroupSeparatorShown(True)
            spin.setMinimumWidth(120)
            spin.valueChanged.connect(self._recalc)
            self.inputs[key] = spin
            row, col = divmod(i, 2)
            grid.addWidget(lbl, row, col * 2)
            grid.addWidget(spin, row, col * 2 + 1)
        lv.addLayout(grid)

        lv.addWidget(QLabel("GST option"))
        self.option = QComboBox()
        self.option.addItem("1 - calculate GST from sales", 1)
        self.option.addItem("3 - use instalment amount", 3)
        self.option.currentIndexChanged.connect(self._option_changed)
        lv.addWidget(self.option)

        self.option_extra = QWidget()
        oh = QHBoxLayout(self.option_extra)
        oh.setContentsMargins(0, 0, 0, 0)
        for key in ("G21", "G23"):
            oh.addWidget(QLabel(key))
            spin = QDoubleSpinBox()
            spin.setRange(0, 99999999.99)
            spin.setDecimals(2)
            spin.setPrefix("$ ")
            spin.setGroupSeparatorShown(True)
            spin.valueChanged.connect(self._recalc)
            self.inputs[key] = spin
            oh.addWidget(spin)
        self.option_extra.setVisible(False)
        lv.addWidget(self.option_extra)

        self.error_label = QLabel("")
        self.error_label.setStyleSheet("color:#b3261e; font-weight:600")
        self.error_label.setWordWrap(True)
        self.error_label.hide()
        lv.addWidget(self.error_label)
        lv.addStretch(1)
        cards.addWidget(left, 1)

        right = QFrame()
        right.setObjectName("calcCard")
        rv = QVBoxLayout(right)
        t2 = QLabel("What it means")
        t2.setObjectName("calcTitle")
        rv.addWidget(t2)
        for key, label in OUTPUT_FIELDS:
            row = QHBoxLayout()
            lbl = QLabel(label)
            lbl.setObjectName("calcHint")
            row.addWidget(lbl)
            row.addStretch(1)
            val = QLabel("$ 0.00")
            val.setObjectName("calcBig")
            val.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            row.addWidget(val)
            rv.addLayout(row)
            self.outputs[key] = val
        rv.addStretch(1)
        cards.addWidget(right, 1)

        workings = QFrame()
        workings.setObjectName("calcCard")
        wv = QVBoxLayout(workings)
        wt = QLabel("Working")
        wt.setObjectName("calcTitle")
        wv.addWidget(wt)
        self.workings = QLabel("")
        self.workings.setWordWrap(True)
        self.workings.setStyleSheet("font-family: monospace; color:#24324a")
        wv.addWidget(self.workings)
        outer.addWidget(workings)

        self._recalc()

    # ---- inputs / outputs ------------------------------------------------
    def _values(self):
        return {k: s.value() for k, s in self.inputs.items()}

    def _recalc(self, *a):
        vals = self._values()
        self.inputs["G21"].setValue(vals.get("G21", 0.0))
        self.inputs["G23"].setValue(vals.get("G23", 0.0))
        r = calculator.calculate(
            g1=vals.get("G1", 0), g2=vals.get("G2", 0), g3=vals.get("G3", 0),
            g10=vals.get("G10", 0), g11=vals.get("G11", 0),
            w1=vals.get("W1", 0), w2=vals.get("W2", 0), w3=vals.get("W3", 0),
            w4=vals.get("W4", 0), payg_5a=vals.get("5A", 0),
            gst_option=self.option.currentData(),
            g21=vals.get("G21", 0), g23=vals.get("G23", 0),
            gst_rate=0.10)

        if r["error"]:
            self.error_label.setText(r["error"])
            self.error_label.show()
        else:
            self.error_label.hide()

        for key, label in self.outputs.items():
            label.setText(f"$ {r[key]:,.2f}")
        nine = self.outputs["9"]
        if r["9"] < 0:
            nine.setStyleSheet("color:#1f7d4d")
        elif r["9"] > 0:
            nine.setStyleSheet("color:#b3261e")
        else:
            nine.setStyleSheet("color:#24324a")

        w = r["workings"]
        self.workings.setText(
            f"1A = {w['one_a']}\n"
            f"1B = {w['one_b']}\n"
            f"W5 = {w['w5']}\n"
            f"9 = 8A {r['8A']:,.2f} - 8B {r['8B']:,.2f} = {r['9']:,.2f}")

    def _option_changed(self, *a):
        self.option_extra.setVisible(self.option.currentData() == 3)
        self._recalc()

    def _clear(self):
        for spin in self.inputs.values():
            spin.setValue(0.0)
        self.option.setCurrentIndex(0)
        self.hint.setText("")

    # ---- worksheet integration ------------------------------------------
    def _load_from_worksheet(self):
        ws = self.get_worksheet()
        db, ws2 = self.get_data()
        ws = ws or ws2
        if ws is None or db is None:
            QMessageBox.information(self, "Calculator", "Open a worksheet first.")
            return
        q = self.get_quarter()
        values = bas_mod.compute(
            db.transactions(ws, "income"), db.transactions(ws, "expenses"),
            db.transactions(ws, "wages"), db.transactions(ws, "extras"),
            ws.tax_year, q)
        for key, _label in INPUT_FIELDS:
            self.inputs[key].setValue(values.get(key, 0.0))
        self.option.setCurrentIndex(0)
        extras = db.transactions(ws, "extras")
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
        for key, _label in INPUT_FIELDS:
            lines.append(f"{key}: ${self.inputs[key].value():,.2f}")
        if self.option.currentData() == 3:
            lines.append(f"G21: ${self.inputs['G21'].value():,.2f}")
            lines.append(f"G23: ${self.inputs['G23'].value():,.2f}")
        for key, label in OUTPUT_FIELDS:
            lines.append(f"{label}: {self.outputs[key].text()}")
        return "\n".join(lines)

    def _copy_summary(self):
        QApplication.clipboard().setText(self._summary_lines())
        self.hint.setText("Copied summary to the clipboard")

    def _export_pdf(self):
        ws = self.get_worksheet()
        subtitle = f"{ws.business_name}  ABN {ws.abn}  FY {ws.fy}" if ws else "Scratch calculation"
        default = os.path.join(paths.exports_dir(), "BAS_calculator.pdf")
        path, _ = QFileDialog.getSaveFileName(self, "Export calculator PDF", default,
                                              "PDF (*.pdf)")
        if not path:
            return
        if not path.lower().endswith(".pdf"):
            path += ".pdf"
        rows = [[label, self.outputs[key].text()] for key, label in OUTPUT_FIELDS]
        rows += [["Working: 1A", self.workings.text().splitlines()[0]]]
        pdf_mod.table_pdf("BAS calculator", subtitle,
                          ["Field", "Amount"], rows, path,
                          widths=[4, 2], right_cols={1},
                          note="Scratch calculator - not financial advice.")
        self.hint.setText("Wrote " + path)
