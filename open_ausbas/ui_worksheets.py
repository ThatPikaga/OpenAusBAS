"""Worksheet Manager tab: create, edit, duplicate, complete, open and delete.

The manager works against the same .qbs data as the rest of the window. Each
action reloads the main window through the supplied callbacks so the top
selector, status bar and all worksheet views stay in sync.
"""
from datetime import datetime

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from . import abn as abn_mod
from . import theme


def _next_fy_year():
    today = datetime.now()
    return today.year if today.month <= 6 else today.year + 1


def _banner_style(size=15):
    c = theme.colors()
    m = theme.metrics()
    bg = theme.palette().get("bas_head", c["surface_alt"])
    scaled = max(8, int(round(size * m["font_scale"])))
    return (f"QLabel {{ background-color: {bg}; color: {c['text']};"
            f" font-size: {scaled}px; font-weight: 600; padding: {m['banner_padding']};"
            f" border-radius: {m['banner_radius']}px; }}")


class WorksheetsTab(QWidget):
    """Dedicated worksheet manager page."""

    def __init__(self, get_data=None, reload=None, import_qbs=None,
                 data_changed=None, status=None, parent=None):
        super().__init__(parent)
        self.get_data = get_data or (lambda: (None, None))
        self._reload = reload
        self._import_qbs = import_qbs
        self._data_changed = data_changed
        self._status = status
        self._all_ws = []
        self._preferred_select = None
        self.cat_edit_id = None  # unused; kept for symmetry with other pages

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        content = QWidget()
        v = QVBoxLayout(content)
        pad = theme.metrics()["page_margin"]
        v.setContentsMargins(pad, pad, pad, pad)
        scroll.setWidget(content)
        outer.addWidget(scroll)

        self.banner = QLabel("WORKSHEET MANAGER")
        self.banner.setStyleSheet(_banner_style())
        v.addWidget(self.banner)

        actions = QHBoxLayout()
        self.hide_completed_btn = QPushButton("Hide Completed")
        self.hide_completed_btn.setCheckable(True)
        self.hide_completed_btn.setToolTip(
            "Filter the worksheet list to hide completed worksheets")
        self.hide_completed_btn.toggled.connect(self._filter_toggled)
        actions.addWidget(self.hide_completed_btn)
        self.open_btn = QPushButton("Open")
        self.open_btn.clicked.connect(self.open_selected)
        actions.addWidget(self.open_btn)
        self.complete_btn = QPushButton("Mark Completed")
        self.complete_btn.clicked.connect(self.toggle_completed)
        actions.addWidget(self.complete_btn)
        self.delete_btn = QPushButton("Delete worksheet")
        self.delete_btn.clicked.connect(self.delete_selected)
        actions.addWidget(self.delete_btn)
        self.import_btn = QPushButton("Import .qbs")
        self.import_btn.clicked.connect(self._on_import)
        actions.addWidget(self.import_btn)
        actions.addStretch(1)
        v.addLayout(actions)

        # Common aliases for callers/tests.
        self.filter_btn = self.hide_completed_btn
        self.filter_toggle = self.hide_completed_btn
        self.hide_completed_toggle = self.hide_completed_btn
        self.completed_toggle = self.hide_completed_btn
        self.open_button = self.open_btn
        self.complete_button = self.complete_btn
        self.delete_button = self.delete_btn
        self.import_button = self.import_btn

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(
            ["Business name", "FY", "ABN", "Status"])
        self.table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.setStyleSheet(theme.table_style("reports"))
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch)
        for col in (1, 2, 3):
            self.table.horizontalHeader().setSectionResizeMode(
                col, QHeaderView.ResizeMode.ResizeToContents)
        self.table.itemSelectionChanged.connect(self._selection_changed)
        self.table.doubleClicked.connect(lambda _i: self.open_selected())
        self.table.setMinimumHeight(150)
        v.addWidget(self.table)
        self.worksheets_table = self.table
        self.ws_table = self.table

        self.empty_label = QLabel("")
        self.empty_label.setObjectName("muted")
        self.empty_label.setWordWrap(True)
        self.empty_label.hide()
        v.addWidget(self.empty_label)

        # ---- edit selected worksheet ------------------------------------
        self.edit_frame, edit_box = self._card("Edit selected worksheet")
        edit_form = QFormLayout()
        edit_form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        self.edit_business = QLineEdit()
        self.edit_business.setPlaceholderText("Business name")
        edit_form.addRow("Business name", self.edit_business)
        self.edit_abn = QLineEdit()
        self.edit_abn.setPlaceholderText("e.g. 51 824 753 556")
        self.edit_abn_status = QLabel("")
        self.edit_abn_status.setToolTip(
            "Checksum validates format only - it does not confirm the business "
            "is registered.")
        abn_row = QHBoxLayout()
        abn_row.addWidget(self.edit_abn, 1)
        abn_row.addWidget(self.edit_abn_status, 0)
        edit_form.addRow("ABN", abn_row)
        self.edit_year = QSpinBox()
        self.edit_year.setRange(2000, 2100)
        self.edit_year.setPrefix("FY ending 30 June ")
        edit_form.addRow("Tax year", self.edit_year)
        self.edit_gst = QDoubleSpinBox()
        self.edit_gst.setRange(0, 100)
        self.edit_gst.setDecimals(1)
        self.edit_gst.setSuffix(" %")
        edit_form.addRow("GST rate", self.edit_gst)
        edit_box.addLayout(edit_form)
        edit_buttons = QHBoxLayout()
        self.edit_save_btn = QPushButton("Save changes")
        self.edit_save_btn.clicked.connect(self.save_edit)
        edit_buttons.addWidget(self.edit_save_btn)
        edit_buttons.addStretch(1)
        edit_box.addLayout(edit_buttons)
        self.edit_save = self.edit_save_btn
        self.edit_abn.textChanged.connect(
            lambda _t: self._update_abn_status(self.edit_abn,
                                               self.edit_abn_status))
        v.addWidget(self.edit_frame)

        forms = QHBoxLayout()
        forms.setSpacing(12)

        # ---- new worksheet ----------------------------------------------
        self.new_frame, new_box = self._card("New worksheet")
        new_form = QFormLayout()
        new_form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        self.new_business = QLineEdit()
        self.new_business.setPlaceholderText("Business name")
        new_form.addRow("Business name", self.new_business)
        self.new_abn = QLineEdit()
        self.new_abn.setPlaceholderText("e.g. 51 824 753 556")
        self.new_abn_status = QLabel("")
        self.new_abn_status.setToolTip(
            "Checksum validates format only - it does not confirm the business "
            "is registered.")
        new_abn_row = QHBoxLayout()
        new_abn_row.addWidget(self.new_abn, 1)
        new_abn_row.addWidget(self.new_abn_status, 0)
        new_form.addRow("ABN", new_abn_row)
        self.new_year = QSpinBox()
        self.new_year.setRange(2000, 2100)
        self.new_year.setPrefix("FY ending 30 June ")
        self.new_year.setValue(_next_fy_year())
        new_form.addRow("Tax year", self.new_year)
        self.new_gst = QDoubleSpinBox()
        self.new_gst.setRange(0, 100)
        self.new_gst.setDecimals(1)
        self.new_gst.setSuffix(" %")
        self.new_gst.setValue(10.0)
        new_form.addRow("GST rate", self.new_gst)
        new_box.addLayout(new_form)
        new_buttons = QHBoxLayout()
        self.new_save_btn = QPushButton("Save")
        self.new_save_btn.clicked.connect(self.save_new)
        new_buttons.addWidget(self.new_save_btn)
        new_buttons.addStretch(1)
        new_box.addLayout(new_buttons)
        self.new_save = self.new_save_btn
        self.new_abn.textChanged.connect(
            lambda _t: self._update_abn_status(self.new_abn,
                                               self.new_abn_status))
        forms.addWidget(self.new_frame, 1)

        # ---- duplicate worksheet ----------------------------------------
        self.dup_frame, dup_box = self._card("Duplicate worksheet")
        dup_form = QFormLayout()
        dup_form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        self.dup_source = QComboBox()
        self.dup_source.currentIndexChanged.connect(self._dup_source_changed)
        dup_form.addRow("Source worksheet", self.dup_source)
        self.dup_year = QSpinBox()
        self.dup_year.setRange(2000, 2100)
        self.dup_year.setPrefix("FY ending 30 June ")
        self.dup_year.setValue(_next_fy_year())
        dup_form.addRow("New tax year", self.dup_year)
        self.dup_copy_cats = QCheckBox("Copy Income and Expense Categories")
        self.dup_copy_cats.setChecked(True)
        dup_form.addRow("", self.dup_copy_cats)
        dup_box.addLayout(dup_form)
        dup_buttons = QHBoxLayout()
        self.dup_save_btn = QPushButton("Save")
        self.dup_save_btn.clicked.connect(self.save_duplicate)
        dup_buttons.addWidget(self.dup_save_btn)
        dup_buttons.addStretch(1)
        dup_box.addLayout(dup_buttons)
        self.dup_save = self.dup_save_btn
        self.dup_copy_categories = self.dup_copy_cats
        self.dup_source_combo = self.dup_source
        forms.addWidget(self.dup_frame, 1)

        v.addLayout(forms)
        v.addStretch(1)

        self.new_business.setObjectName("newWorksheetBusinessName")
        self.new_abn.setObjectName("newWorksheetAbn")
        self.new_year.setObjectName("newWorksheetTaxYear")
        self.new_gst.setObjectName("newWorksheetGst")
        self.new_save_btn.setObjectName("newWorksheetSave")
        self.dup_source.setObjectName("duplicateWorksheetSource")
        self.dup_year.setObjectName("duplicateWorksheetTaxYear")
        self.dup_copy_cats.setObjectName("duplicateWorksheetCopyCategories")
        self.dup_save_btn.setObjectName("duplicateWorksheetSave")
        self.edit_business.setObjectName("editWorksheetBusinessName")
        self.edit_abn.setObjectName("editWorksheetAbn")
        self.edit_year.setObjectName("editWorksheetTaxYear")
        self.edit_gst.setObjectName("editWorksheetGst")
        self.edit_save_btn.setObjectName("editWorksheetSave")
        self.hide_completed_btn.setObjectName("hideCompletedWorksheets")
        self.table.setObjectName("worksheetsTable")

        self.refresh()

    # ---- construction helpers -------------------------------------------
    def _card(self, title):
        frame = QFrame()
        frame.setObjectName("worksheetCard")
        c = theme.colors()
        m = theme.metrics()
        frame.setStyleSheet(
            f"QFrame#worksheetCard {{ background-color: {c['surface']};"
            f" border: {m['border_width']}px solid {c['border']};"
            f" border-radius: {m['card_radius']}px; }}")
        box = QVBoxLayout(frame)
        box.setContentsMargins(12, 10, 12, 10)
        heading = QLabel(title)
        heading.setObjectName("sectionTitle")
        box.addWidget(heading)
        return frame, box

    def _update_abn_status(self, edit, label):
        text = edit.text().strip()
        if not text:
            label.setText("")
            return
        if abn_mod.valid_abn(text):
            label.setText("\u2713 ABN checksum valid")
            label.setStyleSheet(
                f"color:{theme.colors()['ok']}; font-weight:600")
        else:
            label.setText("\u2717 ABN checksum invalid")
            label.setStyleSheet(
                f"color:{theme.colors()['bad']}; font-weight:600")

    def apply_theme(self):
        self.banner.setStyleSheet(_banner_style())
        self.table.setStyleSheet(theme.table_style("reports"))
        self._update_abn_status(self.edit_abn, self.edit_abn_status)
        self._update_abn_status(self.new_abn, self.new_abn_status)

    # ---- state helpers ---------------------------------------------------
    def _state(self):
        try:
            db, active = self.get_data()
        except Exception:
            return None, None
        return db, active

    def _emit_data_changed(self):
        if callable(self._data_changed):
            try:
                self._data_changed()
            except Exception:
                pass

    def _show_status(self, message):
        if callable(self._status) and message:
            self._status(message)

    def _visible_ws(self):
        ws_list = list(self._all_ws)
        if self.hide_completed_btn.isChecked():
            ws_list = [w for w in ws_list if not w.complete]
        return ws_list

    def _selected_bas_name(self):
        row = self.table.currentRow()
        if row < 0:
            items = self.table.selectedItems()
            if items:
                row = items[0].row()
        if row < 0:
            return None
        item = self.table.item(row, 0)
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def selected_worksheet(self):
        name = self._selected_bas_name()
        if name is None:
            return None
        return next((w for w in self._all_ws if w.bas_name == name), None)

    def _source_worksheet(self):
        name = self.dup_source.currentData()
        if not name:
            return None
        return next((w for w in self._all_ws if w.bas_name == name), None)

    def _after_change(self, activate_bas_name=None, keep_active=False,
                      preferred_select=None, status=None):
        if preferred_select is not None:
            self._preferred_select = preferred_select
        elif activate_bas_name is not None:
            self._preferred_select = activate_bas_name
        else:
            self._preferred_select = None
        if callable(self._reload):
            try:
                self._reload(select_bas_name=activate_bas_name,
                             keep_active=keep_active)
            except Exception:
                pass
        # Always refresh, even if the callback did not do it itself.
        self.refresh()
        self._show_status(status)

    # ---- refresh / selection --------------------------------------------
    def refresh(self, select_bas_name=None):
        db, active = self._state()
        if db is None:
            self._all_ws = []
        else:
            try:
                self._all_ws = db.worksheets()
            except Exception:
                self._all_ws = []
        current = self._selected_bas_name()
        target = select_bas_name
        if target is None:
            target = self._preferred_select
        self._preferred_select = None
        if target is None:
            target = current
        if target is None and active is not None:
            target = active.bas_name

        # Source combo for duplicate: keep previous choice when still present.
        prev_source = self.dup_source.currentData()
        self.dup_source.blockSignals(True)
        self.dup_source.clear()
        for w in self._all_ws:
            self.dup_source.addItem(w.label, w.bas_name)
        src_names = [w.bas_name for w in self._all_ws]
        preferred_src = prev_source if prev_source in src_names else None
        if preferred_src is None and active is not None and active.bas_name in src_names:
            preferred_src = active.bas_name
        if preferred_src is not None:
            self.dup_source.setCurrentIndex(src_names.index(preferred_src))
        elif self._all_ws:
            self.dup_source.setCurrentIndex(0)
        self.dup_source.blockSignals(False)
        self._dup_source_changed()

        visible = self._visible_ws()
        visible_names = [w.bas_name for w in visible]
        if target not in visible_names:
            if active is not None and active.bas_name in visible_names:
                target = active.bas_name
            elif visible_names:
                target = visible_names[0]
            else:
                target = None

        self.table.blockSignals(True)
        self.table.setRowCount(0)
        for w in visible:
            row = self.table.rowCount()
            self.table.insertRow(row)
            values = [w.business_name, w.fy, w.abn,
                      "Completed" if w.complete else "Open"]
            for col, val in enumerate(values):
                item = QTableWidgetItem(str(val))
                if col == 0:
                    item.setData(Qt.ItemDataRole.UserRole, w.bas_name)
                self.table.setItem(row, col, item)
        if target is not None and target in visible_names:
            row = visible_names.index(target)
            self.table.setCurrentCell(row, 0)
            self.table.selectRow(row)
        else:
            self.table.clearSelection()
            self.table.setCurrentItem(None)
        self.table.blockSignals(False)

        if not self._all_ws:
            self.empty_label.setText(
                "No worksheets yet. Create a new worksheet or import a .qbs file.")
            self.empty_label.show()
        elif not visible:
            self.empty_label.setText(
                "No open worksheets. Choose Show All to see completed worksheets.")
            self.empty_label.show()
        else:
            self.empty_label.hide()

        self._dup_year_from_selection()
        self._selection_changed()

    def _populate_table_only(self):
        self.refresh()

    def _dup_source_changed(self, *a):
        self._dup_year_from_selection()

    def _dup_year_from_selection(self):
        src = self._source_worksheet()
        if src is not None:
            self.dup_year.setValue(min(self.dup_year.maximum(),
                                       max(self.dup_year.minimum(),
                                           src.tax_year + 1)))
        elif not self._all_ws:
            self.dup_year.setValue(_next_fy_year())

    def _selection_changed(self, *a):
        ws = self.selected_worksheet()
        has_selection = ws is not None
        self.open_btn.setEnabled(has_selection)
        self.delete_btn.setEnabled(has_selection)
        self.complete_btn.setEnabled(has_selection)
        self.edit_save_btn.setEnabled(has_selection)
        self.dup_save_btn.setEnabled(bool(self._all_ws))
        if ws is None:
            self.edit_business.clear()
            self.edit_abn.clear()
            self.edit_year.setValue(_next_fy_year())
            self.edit_gst.setValue(10.0)
            self._update_abn_status(self.edit_abn, self.edit_abn_status)
            self.complete_btn.setText("Mark Completed")
            return
        self.edit_business.setText(ws.business_name)
        self.edit_abn.setText(str(ws.abn or ""))
        self.edit_year.setValue(max(self.edit_year.minimum(),
                                    min(self.edit_year.maximum(), ws.tax_year)))
        self.edit_gst.setValue(max(self.edit_gst.minimum(),
                                   min(self.edit_gst.maximum(), ws.gst)))
        self._update_abn_status(self.edit_abn, self.edit_abn_status)
        self.complete_btn.setText("Reopen" if ws.complete else "Mark Completed")

    def _filter_toggled(self, checked):
        self.hide_completed_btn.setText("Show All" if checked else "Hide Completed")
        self.refresh()

    # ---- actions ---------------------------------------------------------
    def _on_import(self):
        if callable(self._import_qbs):
            self._import_qbs()

    def open_selected(self, *a):
        ws = self.selected_worksheet()
        if ws is None:
            return False
        self._after_change(activate_bas_name=ws.bas_name,
                           keep_active=False,
                           preferred_select=ws.bas_name)
        return True

    def open_worksheet(self, target=None, *a):
        """Open/activate a worksheet by Worksheet, bas_name or label."""
        if target is None:
            return self.open_selected()
        bas_name = getattr(target, "bas_name", None)
        if bas_name is None:
            text = str(target)
            match = next((w for w in self._all_ws
                          if w.bas_name == text or w.label == text), None)
            if match is None:
                return False
            bas_name = match.bas_name
        if not any(w.bas_name == bas_name for w in self._all_ws):
            return False
        self._after_change(activate_bas_name=bas_name,
                           keep_active=False,
                           preferred_select=bas_name)
        return True

    # Common aliases used by different callers.
    activate_selected = open_selected
    activate_worksheet = open_worksheet
    select_worksheet = open_worksheet

    def set_hide_completed(self, enabled):
        self.hide_completed_btn.setChecked(bool(enabled))

    def save_new(self, *a):
        db, _active = self._state()
        if db is None:
            return False
        business = self.new_business.text().strip()
        if not business:
            QMessageBox.information(
                self, "New worksheet", "Enter a business name.")
            return False
        abn = self.new_abn.text().strip()
        year = self.new_year.value()
        gst = self.new_gst.value()
        try:
            ws = db.create_worksheet(business, abn, year, gst,
                                     copy_categories=False)
        except Exception as exc:                                # noqa: BLE001
            QMessageBox.critical(self, "New worksheet", str(exc))
            return False
        self.new_business.clear()
        self.new_abn.clear()
        self.new_gst.setValue(10.0)
        self._update_abn_status(self.new_abn, self.new_abn_status)
        self._emit_data_changed()
        self._after_change(activate_bas_name=ws.bas_name,
                           keep_active=False,
                           preferred_select=ws.bas_name,
                           status=f"Created worksheet {ws.label}")
        return True

    create_worksheet = save_new
    save_new_worksheet = save_new

    def save_duplicate(self, *a):
        db, _active = self._state()
        if db is None:
            return False
        src = self._source_worksheet()
        if src is None:
            QMessageBox.information(
                self, "Duplicate worksheet",
                "Choose a source worksheet to duplicate.")
            return False
        year = self.dup_year.value()
        copy_cats = self.dup_copy_cats.isChecked()
        try:
            ws = db.duplicate_worksheet(
                src, tax_year=year, copy_categories=copy_cats)
        except Exception as exc:                                # noqa: BLE001
            QMessageBox.critical(self, "Duplicate worksheet", str(exc))
            return False
        self._emit_data_changed()
        self._after_change(activate_bas_name=ws.bas_name,
                           keep_active=False,
                           preferred_select=ws.bas_name,
                           status=f"Created worksheet {ws.label}")
        return True

    duplicate_worksheet = save_duplicate
    save_duplicate_worksheet = save_duplicate

    def save_edit(self, *a):
        db, _active = self._state()
        ws = self.selected_worksheet()
        if db is None or ws is None:
            QMessageBox.information(
                self, "Edit worksheet", "Select a worksheet to edit.")
            return False
        try:
            updated = db.update_worksheet(
                ws,
                business_name=self.edit_business.text().strip(),
                abn=self.edit_abn.text().strip(),
                tax_year=self.edit_year.value(),
                gst=self.edit_gst.value())
        except Exception as exc:                                # noqa: BLE001
            QMessageBox.critical(self, "Edit worksheet", str(exc))
            return False
        self._emit_data_changed()
        self._after_change(keep_active=True,
                           preferred_select=updated.bas_name)
        return True

    update_selected = save_edit
    save_worksheet_details = save_edit

    def toggle_completed(self, *a):
        db, _active = self._state()
        ws = self.selected_worksheet()
        if db is None or ws is None:
            return False
        try:
            updated = db.set_worksheet_complete(ws, not ws.complete)
        except Exception as exc:                                # noqa: BLE001
            QMessageBox.critical(self, "Worksheet status", str(exc))
            return False
        self._emit_data_changed()
        self._after_change(keep_active=True,
                           preferred_select=updated.bas_name)
        return True

    mark_completed = toggle_completed
    set_completed = toggle_completed
    toggle_selected_completed = toggle_completed

    def delete_selected(self, *a):
        db, active = self._state()
        ws = self.selected_worksheet()
        if db is None or ws is None:
            return False
        try:
            counts = db.worksheet_counts(ws)
        except Exception:
            counts = {"income": 0, "expenses": 0, "wages": 0, "categories": 0}
        msg = (f"Delete worksheet '{ws.label}'?\n\n"
               f"This permanently removes {counts['income']} income, "
               f"{counts['expenses']} expense, {counts['wages']} wage and "
               f"{counts['categories']} category rows from the .qbs file.\n\n"
               "A timestamped backup is saved in the backups/ folder.")
        if QMessageBox.question(
                self, "Delete worksheet",
                msg) != QMessageBox.StandardButton.Yes:
            return False
        was_active = active is not None and active.bas_name == ws.bas_name
        try:
            db.delete_worksheet(ws)
        except Exception as exc:                                # noqa: BLE001
            QMessageBox.critical(self, "Delete worksheet", str(exc))
            return False
        self._emit_data_changed()
        try:
            remaining = db.worksheets()
        except Exception:
            remaining = []
        deleted_status = ("Worksheet deleted. No worksheet open. "
                          "Create a new worksheet or open one from Manage worksheets."
                          if not remaining else "Worksheet deleted")
        if was_active:
            self._after_change(keep_active=False,
                               preferred_select=None,
                               status=deleted_status)
        else:
            preferred = active.bas_name if active is not None else None
            self._after_change(keep_active=True,
                               preferred_select=preferred,
                               status=deleted_status)
        return True

    delete_worksheet = delete_selected
    remove_selected = delete_selected


# Backwards/alternate name for callers that refer to the page by its role.
WorksheetManagerTab = WorksheetsTab
