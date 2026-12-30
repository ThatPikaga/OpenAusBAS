"""Data Health tab: rows that cannot be placed cleanly in the BAS."""
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from . import bas as bas_mod
from . import theme, ui_tables


class DataHealthTab(QWidget):
    def __init__(self, get_data=None, parent=None):
        super().__init__(parent)
        self.get_data = get_data or (lambda: (None, None))

        outer = QVBoxLayout(self)
        self._outer = outer
        self._apply_metrics()

        top = QHBoxLayout()
        self.summary = QLabel("")
        self.summary.setWordWrap(True)
        self.summary.setStyleSheet("font-weight:700; font-size:14px; padding:6px 0")
        top.addWidget(self.summary, 1)
        refresh = QPushButton("Refresh")
        refresh.clicked.connect(self.refresh)
        top.addWidget(refresh)
        outer.addLayout(top)

        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["", "Issue"])
        self.table.setStyleSheet(theme.table_style("reports"))
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setStretchLastSection(False)
        ui_tables.attach_table_autofit(self.table, mode="even")
        outer.addWidget(self.table, 1)

        ui_tables.install_text_autofit(self)
        self.refresh()

    def _apply_metrics(self):
        m = theme.metrics()
        pad = m["page_margin"]
        self._outer.setContentsMargins(pad, pad, pad, pad)

    def apply_theme(self):
        self._apply_metrics()
        self.table.setStyleSheet(theme.table_style("reports"))
        ui_tables.refresh_text_fits(self)
        ui_tables.fit_table(self.table, mode="even")
        self.refresh()

    def refresh(self):
        db, ws = self.get_data()
        self.table.setRowCount(0)
        if ws is None or db is None:
            self.summary.setText("No worksheet open")
            self.summary.setStyleSheet(
                f"color:{theme.colors()['muted']}; font-weight:700")
            ui_tables.fit_table(self.table, mode="even")
            return

        income = db.transactions(ws, "income")
        expenses = db.transactions(ws, "expenses")
        wages = db.transactions(ws, "wages")
        extras = db.transactions(ws, "extras")
        warnings = bas_mod.data_warnings(income, expenses, wages, ws.tax_year)
        check = bas_mod.annual_check(income, expenses, wages, extras, ws.tax_year)
        if check["ok"]:
            self.summary.setText("annual = sum of quarters \u2713")
            self.summary.setStyleSheet(
                f"color:{theme.colors()['ok']}; font-weight:700; font-size:14px")
        else:
            n = len(check["differences"])
            self.summary.setText(
                f"annual = sum of quarters \u2717 - {n} difference"
                f"{'s' if n != 1 else ''}")
            self.summary.setStyleSheet(
                f"color:{theme.colors()['bad']}; font-weight:700; font-size:14px")
            for key, diff in sorted(check["differences"].items()):
                warnings.append(f"annual vs quarters: {key} differs by {diff:,.2f}")

        if not warnings:
            warnings = ["No data problems found"]
        for warning in warnings:
            i = self.table.rowCount()
            self.table.insertRow(i)
            icon = "\u26a0" if warnings != ["No data problems found"] else "\u2713"
            self.table.setItem(i, 0, QTableWidgetItem(icon))
            self.table.setItem(i, 1, QTableWidgetItem(warning))
        self.table.resizeRowsToContents()
        ui_tables.fit_table(self.table, mode="even")
