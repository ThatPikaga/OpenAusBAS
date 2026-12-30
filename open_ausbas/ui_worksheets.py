"""Worksheet Manager page: create, edit, duplicate, complete, open and delete.

All worksheet management lives on this full-page manager. ``New`` and
``Duplicate`` live in the left sidebar (with an ``Edit`` mode that switches in
when a row's pencil action is pressed), while the right side is a clean table
with icon actions: Open, Done, Edit and Delete.  Actions reload the main
window through the supplied callbacks so the status bar, tabs and every
worksheet view stay in sync.
"""
from datetime import datetime

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from . import icons, theme, ui_common, ui_tables
from .util import format_fy

COL_CREATED = 0
COL_BUSINESS = 1
COL_TAX_YEAR = 2
COL_ABN = 3
COL_GST = 4
COL_OPEN = 5
COL_DONE = 6
COL_EDIT = 7
COL_DELETE = 8
ACTION_COLUMNS = {
    "open": COL_OPEN,
    "done": COL_DONE,
    "edit": COL_EDIT,
    "delete": COL_DELETE,
}


def _next_fy_year():
    today = datetime.now()
    return today.year if today.month <= 6 else today.year + 1


def _banner_style(size=15):
    return theme.banner_style(
        "bas_head", size=size, fallback=theme.colors()["surface_alt"])


def _manager_style():
    c = theme.colors()
    m = theme.metrics()
    return f"""
QFrame#worksheetSidebar {{
    background-color: {c['surface']};
    border: {m['border_width']}px solid {c['border']};
    border-radius: {m['card_radius']}px;
}}
QFrame#worksheetSidebar QLabel {{ background: transparent; }}
QLabel#modeCaption {{ color: {c['muted']}; }}
QPushButton[segment="true"] {{
    padding: 6px 12px;
    border-radius: {m['radius_small']}px;
    border: {m['border_width']}px solid {c['border']};
    background-color: {c['button_bg']};
    color: {c['text']};
}}
QPushButton[segment="true"]:hover {{
    background-color: {c['button_hover']};
    border-color: {c['accent']};
}}
QPushButton[segment="true"]:checked {{
    background-color: {c['selected_tab_bg']};
    border-color: {c['selected_tab_bg']};
    color: {c['selected_tab_fg']};
    font-weight: 600;
}}
QPushButton[segment="true"]:disabled {{
    color: {c['muted']};
    background-color: {c['disabled_bg']};
    border-color: {c['border_soft']};
}}
QPushButton#primaryButton {{
    background-color: {c['accent_dark']};
    border-color: {c['accent_dark']};
    color: {c['on_accent']};
    font-weight: 600;
}}
QPushButton#primaryButton:hover {{
    background-color: {c['accent_hover']};
    border-color: {c['accent_hover']};
}}
QPushButton#primaryButton:disabled {{
    background-color: {c['disabled_bg']};
    border-color: {c['border_soft']};
    color: {c['muted']};
}}
QPushButton#rowActionButton {{
    padding: 0px;
    border: none;
    background-color: transparent;
    border-radius: {m['radius_small']}px;
}}
QPushButton#rowActionButton:hover {{
    background-color: {c['button_hover']};
}}
QPushButton#rowActionButton:pressed {{
    background-color: {c['button_pressed']};
}}
QPushButton#rowActionButton[rowSelected="true"]:hover,
QPushButton#rowActionButton[rowSelected="true"]:pressed {{
    background-color: {c['selection_bg']};
}}
"""


def _action_colors(on_selection=False):
    return theme.action_colors(on_selection=on_selection)


def _created_display(ws):
    raw = str(getattr(ws, "created_date", "") or "").strip()
    if not raw:
        return "\u2014"
    return raw[:10]


def _fy_display(ws):
    return format_fy(ws.tax_year)


class WorksheetsTab(QWidget):
    """Dedicated full-page worksheet manager."""

    def __init__(self, get_data=None, reload=None, import_qbs=None,
                 data_changed=None, status=None, parent=None):
        super().__init__(parent)
        self.get_data = get_data or (lambda: (None, None))
        self._reload = reload
        self._import_qbs = import_qbs
        self._data_changed = data_changed
        self._status = status
        self._all_ws = []
        self._visible_names = []
        self._preferred_select = None
        self._mode = "new"
        self.cat_edit_id = None  # unused; kept for symmetry with other pages

        outer = QVBoxLayout(self)
        # Page margins are supplied by the surrounding scroll page in gui_qt,
        # matching every other tab.
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(10)

        # ---- header row: title, filter segmented toggle, import ----------
        header = QHBoxLayout()
        header.setSpacing(8)
        self.banner = QLabel("WORKSHEET MANAGER")
        self.banner.setObjectName("worksheetManagerBanner")
        self.banner.setStyleSheet(_banner_style())
        header.addWidget(self.banner, 1)

        filter_bar = QWidget()
        filter_layout = QHBoxLayout(filter_bar)
        filter_layout.setContentsMargins(0, 0, 0, 0)
        filter_layout.setSpacing(4)
        self.filter_group = QButtonGroup(self)
        self.filter_group.setExclusive(True)
        self.show_all_btn = QPushButton("Show All")
        self.show_all_btn.setObjectName("showAllWorksheets")
        self.show_all_btn.setProperty("segment", True)
        self.show_all_btn.setCheckable(True)
        self.show_all_btn.setToolTip("Show every worksheet, including completed ones")
        self.hide_completed_btn = QPushButton("Hide Completed")
        self.hide_completed_btn.setObjectName("hideCompletedWorksheets")
        self.hide_completed_btn.setProperty("segment", True)
        self.hide_completed_btn.setCheckable(True)
        self.hide_completed_btn.setToolTip(
            "Filter the worksheet list to hide completed worksheets")
        self.filter_group.addButton(self.show_all_btn)
        self.filter_group.addButton(self.hide_completed_btn)
        self.show_all_btn.setChecked(True)
        self.show_all_btn.clicked.connect(lambda: self._set_hide_completed(False))
        self.hide_completed_btn.clicked.connect(lambda: self._set_hide_completed(True))
        filter_layout.addWidget(self.show_all_btn)
        filter_layout.addWidget(self.hide_completed_btn)
        header.addWidget(filter_bar)

        self.import_btn = QPushButton("Import .qbs")
        self.import_btn.setIcon(icons.action_icon(
            "import", 18, theme.colors()["text"]))
        self.import_btn.setIconSize(QSize(18, 18))
        self.import_btn.setToolTip("Import another .qbs workbook into data/ and open it")
        self.import_btn.clicked.connect(self._on_import)
        header.addWidget(self.import_btn)
        outer.addLayout(header)

        # Common aliases for callers/tests.
        self.filter_btn = self.hide_completed_btn
        self.filter_toggle = self.hide_completed_btn
        self.hide_completed_toggle = self.hide_completed_btn
        self.completed_toggle = self.hide_completed_btn
        self.show_all_button = self.show_all_btn
        self.hide_completed_button = self.hide_completed_btn
        self.import_button = self.import_btn

        body = QHBoxLayout()
        body.setSpacing(12)
        outer.addLayout(body, 1)

        # ---- left sidebar: new / duplicate / edit ------------------------
        sidebar = QFrame()
        sidebar.setObjectName("worksheetSidebar")
        sidebar.setMinimumWidth(260)
        sidebar.setMaximumWidth(300)
        self.sidebar = sidebar
        sb = QVBoxLayout(sidebar)
        sb.setContentsMargins(14, 12, 14, 12)
        sb.setSpacing(10)

        mode_row = QHBoxLayout()
        mode_row.setSpacing(4)
        self.mode_group = QButtonGroup(self)
        self.mode_group.setExclusive(True)
        self.new_mode_btn = QPushButton("New")
        self.new_mode_btn.setObjectName("newWorksheetMode")
        self.new_mode_btn.setProperty("segment", True)
        self.new_mode_btn.setCheckable(True)
        self.dup_mode_btn = QPushButton("Duplicate")
        self.dup_mode_btn.setObjectName("duplicateWorksheetMode")
        self.dup_mode_btn.setProperty("segment", True)
        self.dup_mode_btn.setCheckable(True)
        self.edit_mode_btn = QPushButton("Edit")
        self.edit_mode_btn.setObjectName("editWorksheetMode")
        self.edit_mode_btn.setProperty("segment", True)
        self.edit_mode_btn.setCheckable(True)
        for button in (self.new_mode_btn, self.dup_mode_btn, self.edit_mode_btn):
            self.mode_group.addButton(button)
            mode_row.addWidget(button, 1)
        self.new_mode_btn.setChecked(True)
        self.new_mode_btn.clicked.connect(lambda: self.set_mode("new"))
        self.dup_mode_btn.clicked.connect(lambda: self.set_mode("duplicate"))
        self.edit_mode_btn.clicked.connect(lambda: self.set_mode("edit"))
        self.new_tab_btn = self.new_mode_btn
        self.duplicate_tab_btn = self.dup_mode_btn
        sb.addLayout(mode_row)

        self.mode_caption = QLabel("")
        self.mode_caption.setObjectName("modeCaption")
        self.mode_caption.setWordWrap(True)
        sb.addWidget(self.mode_caption)

        self.form_stack = QStackedWidget()
        sb.addWidget(self.form_stack)

        # ---- new worksheet form ------------------------------------------
        self.new_page = QWidget()
        new_layout = QVBoxLayout(self.new_page)
        new_layout.setContentsMargins(0, 0, 0, 0)
        new_form = QFormLayout()
        new_form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        new_form.setFormAlignment(Qt.AlignmentFlag.AlignTop)
        new_form.setVerticalSpacing(7)
        self.new_business = QLineEdit()
        self.new_business.setPlaceholderText("Business name")
        new_form.addRow("New business", self.new_business)
        self.new_year = QSpinBox()
        self.new_year.setRange(2000, 2100)
        self.new_year.setPrefix("FY ending 30 June ")
        self.new_year.setValue(_next_fy_year())
        new_form.addRow("Tax year", self.new_year)
        self.new_abn = QLineEdit()
        self.new_abn.setPlaceholderText("e.g. 51 824 753 556")
        self.new_abn_status = QLabel("")
        self.new_abn_status.setWordWrap(True)
        self.new_abn_status.setToolTip(ui_common.ABN_STATUS_TOOLTIP)
        new_form.addRow("A.B.N.", self.new_abn)
        new_form.addRow("", self.new_abn_status)
        self.new_gst = QDoubleSpinBox()
        self.new_gst.setRange(0, 100)
        self.new_gst.setDecimals(1)
        self.new_gst.setSuffix(" %")
        self.new_gst.setValue(10.0)
        new_form.addRow("GST %", self.new_gst)
        new_layout.addLayout(new_form)
        new_buttons = QHBoxLayout()
        new_buttons.addStretch(1)
        self.new_cancel_btn = QPushButton("Cancel")
        self.new_cancel_btn.clicked.connect(self.reset_new_form)
        new_buttons.addWidget(self.new_cancel_btn)
        self.new_save_btn = QPushButton("Save")
        self.new_save_btn.setObjectName("primaryButton")
        self.new_save_btn.clicked.connect(self.save_new)
        new_buttons.addWidget(self.new_save_btn)
        new_layout.addLayout(new_buttons)
        new_layout.addStretch(1)
        self.new_abn.textChanged.connect(
            lambda _t: self._update_abn_status(self.new_abn,
                                               self.new_abn_status))
        self.form_stack.addWidget(self.new_page)
        self.new_frame = self.new_page
        self.new_save = self.new_save_btn
        self.new_cancel = self.new_cancel_btn

        # ---- duplicate worksheet form ------------------------------------
        self.dup_page = QWidget()
        dup_layout = QVBoxLayout(self.dup_page)
        dup_layout.setContentsMargins(0, 0, 0, 0)
        dup_form = QFormLayout()
        dup_form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        dup_form.setFormAlignment(Qt.AlignmentFlag.AlignTop)
        dup_form.setVerticalSpacing(7)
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
        dup_layout.addLayout(dup_form)
        dup_buttons = QHBoxLayout()
        dup_buttons.addStretch(1)
        self.dup_cancel_btn = QPushButton("Cancel")
        self.dup_cancel_btn.clicked.connect(self._reset_dup_form)
        dup_buttons.addWidget(self.dup_cancel_btn)
        self.dup_save_btn = QPushButton("Save")
        self.dup_save_btn.setObjectName("primaryButton")
        self.dup_save_btn.clicked.connect(self.save_duplicate)
        dup_buttons.addWidget(self.dup_save_btn)
        dup_layout.addLayout(dup_buttons)
        dup_layout.addStretch(1)
        self.form_stack.addWidget(self.dup_page)
        self.dup_frame = self.dup_page
        self.dup_save = self.dup_save_btn
        self.dup_cancel = self.dup_cancel_btn
        self.dup_copy_categories = self.dup_copy_cats
        self.dup_source_combo = self.dup_source

        # ---- edit worksheet form -----------------------------------------
        self.edit_page = QWidget()
        edit_layout = QVBoxLayout(self.edit_page)
        edit_layout.setContentsMargins(0, 0, 0, 0)
        self.edit_selected_label = QLabel("")
        self.edit_selected_label.setObjectName("modeCaption")
        self.edit_selected_label.setWordWrap(True)
        edit_layout.addWidget(self.edit_selected_label)
        edit_form = QFormLayout()
        edit_form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        edit_form.setFormAlignment(Qt.AlignmentFlag.AlignTop)
        edit_form.setVerticalSpacing(7)
        self.edit_business = QLineEdit()
        self.edit_business.setPlaceholderText("Business name")
        edit_form.addRow("Business name", self.edit_business)
        self.edit_year = QSpinBox()
        self.edit_year.setRange(2000, 2100)
        self.edit_year.setPrefix("FY ending 30 June ")
        edit_form.addRow("Tax year", self.edit_year)
        self.edit_abn = QLineEdit()
        self.edit_abn.setPlaceholderText("e.g. 51 824 753 556")
        self.edit_abn_status = QLabel("")
        self.edit_abn_status.setWordWrap(True)
        self.edit_abn_status.setToolTip(ui_common.ABN_STATUS_TOOLTIP)
        edit_form.addRow("A.B.N.", self.edit_abn)
        edit_form.addRow("", self.edit_abn_status)
        self.edit_gst = QDoubleSpinBox()
        self.edit_gst.setRange(0, 100)
        self.edit_gst.setDecimals(1)
        self.edit_gst.setSuffix(" %")
        edit_form.addRow("GST %", self.edit_gst)
        edit_layout.addLayout(edit_form)
        edit_buttons = QHBoxLayout()
        edit_buttons.addStretch(1)
        self.edit_cancel_btn = QPushButton("Cancel")
        self.edit_cancel_btn.clicked.connect(self._cancel_edit)
        edit_buttons.addWidget(self.edit_cancel_btn)
        self.edit_save_btn = QPushButton("Save")
        self.edit_save_btn.setObjectName("primaryButton")
        self.edit_save_btn.clicked.connect(self.save_edit)
        edit_buttons.addWidget(self.edit_save_btn)
        edit_layout.addLayout(edit_buttons)
        edit_layout.addStretch(1)
        self.edit_abn.textChanged.connect(
            lambda _t: self._update_abn_status(self.edit_abn,
                                               self.edit_abn_status))
        self.form_stack.addWidget(self.edit_page)
        self.edit_frame = self.edit_page
        self.edit_save = self.edit_save_btn
        self.edit_cancel = self.edit_cancel_btn

        sb.addStretch(1)
        body.addWidget(sidebar)

        # ---- right: worksheet table with per-row icon actions ------------
        self.table = QTableWidget(0, 9)
        self.table.setHorizontalHeaderLabels([
            "Created", "Business Name", "Tax Year", "ABN", "GST",
            "Open", "Done", "Edit", "Delete",
        ])
        self.table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.setStyleSheet(theme.table_style("reports"))
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(38)
        hdr = self.table.horizontalHeader()
        hdr.setStretchLastSection(False)
        ui_tables.attach_table_autofit(self.table, mode="even")
        self.table.itemSelectionChanged.connect(self._selection_changed)
        self.table.doubleClicked.connect(lambda _i: self.open_selected())
        self.table.setMinimumHeight(160)
        body.addWidget(self.table, 1)
        self.worksheets_table = self.table
        self.ws_table = self.table

        self.empty_label = QLabel("")
        self.empty_label.setObjectName("muted")
        self.empty_label.setWordWrap(True)
        self.empty_label.hide()
        outer.addWidget(self.empty_label)

        # Object names for styling/tests/accessibility.
        self.new_business.setObjectName("newWorksheetBusinessName")
        self.new_abn.setObjectName("newWorksheetAbn")
        self.new_year.setObjectName("newWorksheetTaxYear")
        self.new_gst.setObjectName("newWorksheetGst")
        self.new_save_btn.setObjectName("newWorksheetSave")
        self.new_cancel_btn.setObjectName("newWorksheetCancel")
        self.dup_source.setObjectName("duplicateWorksheetSource")
        self.dup_year.setObjectName("duplicateWorksheetTaxYear")
        self.dup_copy_cats.setObjectName("duplicateWorksheetCopyCategories")
        self.dup_save_btn.setObjectName("duplicateWorksheetSave")
        self.edit_business.setObjectName("editWorksheetBusinessName")
        self.edit_abn.setObjectName("editWorksheetAbn")
        self.edit_year.setObjectName("editWorksheetTaxYear")
        self.edit_gst.setObjectName("editWorksheetGst")
        self.edit_save_btn.setObjectName("editWorksheetSave")
        self.table.setObjectName("worksheetsTable")
        self.import_btn.setObjectName("importWorksheetButton")
        self.banner.setAccessibleName("Worksheet Manager")
        self.table.setAccessibleName("Worksheets")

        ui_tables.install_text_autofit(self)
        self.set_mode("new")
        self.refresh()

    # ---- construction/theme helpers -------------------------------------
    def _update_abn_status(self, edit, label):
        ui_common.update_abn_status(edit.text(), label)

    def apply_theme(self):
        self.setStyleSheet(_manager_style())
        self.banner.setStyleSheet(_banner_style())
        self.table.setStyleSheet(theme.table_style("reports"))
        self.import_btn.setIcon(icons.action_icon(
            "import", 18, theme.colors()["text"]))
        self._update_abn_status(self.edit_abn, self.edit_abn_status)
        self._update_abn_status(self.new_abn, self.new_abn_status)
        ui_tables.refresh_text_fits(self)
        self.refresh()

    # ---- sidebar mode ----------------------------------------------------
    def set_mode(self, mode):
        if mode not in ("new", "duplicate", "edit"):
            mode = "new"
        if mode == "edit" and self.selected_worksheet() is None:
            mode = "new"
        self._mode = mode
        button = {
            "new": self.new_mode_btn,
            "duplicate": self.dup_mode_btn,
            "edit": self.edit_mode_btn,
        }[mode]
        for b in (self.new_mode_btn, self.dup_mode_btn, self.edit_mode_btn):
            b.setChecked(b is button)
        page = {
            "new": self.new_page,
            "duplicate": self.dup_page,
            "edit": self.edit_page,
        }[mode]
        self.form_stack.setCurrentWidget(page)
        captions = {
            "new": ("Create a worksheet from scratch. It works even when no "
                    "worksheet exists yet."),
            "duplicate": ("Copy an existing worksheet into a new tax year. "
                          "Tick the box to bring its income, expense and "
                          "employee categories across."),
            "edit": ("Change the selected worksheet's business name, ABN, tax "
                     "year or GST rate. Its tables and transactions are kept."),
        }
        self.mode_caption.setText(captions[mode])
        if mode == "edit":
            self._load_edit_form()

    mode = property(lambda self: self._mode)

    def _load_edit_form(self):
        ws = self.selected_worksheet()
        if ws is None:
            self.edit_selected_label.setText("")
            self.edit_business.clear()
            self.edit_abn.clear()
            self.edit_year.setValue(_next_fy_year())
            self.edit_gst.setValue(10.0)
            self._update_abn_status(self.edit_abn, self.edit_abn_status)
            return
        self.edit_selected_label.setText(f"Editing {ws.label}")
        self.edit_business.setText(ws.business_name)
        self.edit_abn.setText(str(ws.abn or ""))
        self.edit_year.setValue(max(self.edit_year.minimum(),
                                    min(self.edit_year.maximum(), ws.tax_year)))
        self.edit_gst.setValue(max(self.edit_gst.minimum(),
                                   min(self.edit_gst.maximum(), ws.gst)))
        self._update_abn_status(self.edit_abn, self.edit_abn_status)

    def reset_new_form(self, *a):
        self.new_business.clear()
        self.new_abn.clear()
        self.new_year.setValue(_next_fy_year())
        self.new_gst.setValue(10.0)
        self._update_abn_status(self.new_abn, self.new_abn_status)

    close_new_form = reset_new_form
    cancel_new_form = reset_new_form

    def _reset_dup_form(self, *a):
        self._dup_year_from_selection()
        self._dup_source_changed()

    def _cancel_edit(self, *a):
        self._load_edit_form()
        self.set_mode("new")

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

    def _ws_by_name(self, bas_name):
        if not bas_name:
            return None
        return next((w for w in self._all_ws
                     if w.bas_name == bas_name), None)

    def _selected_bas_name(self):
        row = self.table.currentRow()
        if row < 0:
            items = self.table.selectedItems()
            if items:
                row = items[0].row()
        if row < 0:
            return None
        if 0 <= row < len(self._visible_names):
            return self._visible_names[row]
        item = self.table.item(row, COL_BUSINESS)
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def selected_worksheet(self):
        return self._ws_by_name(self._selected_bas_name())

    def _source_worksheet(self):
        name = self.dup_source.currentData()
        return self._ws_by_name(name)

    def _after_change(self, activate_bas_name=None, keep_active=False,
                      preferred_select=None, status=None, switch_to_bas=False):
        if preferred_select is not None:
            self._preferred_select = preferred_select
        elif activate_bas_name is not None:
            self._preferred_select = activate_bas_name
        else:
            self._preferred_select = None
        if callable(self._reload):
            try:
                self._reload(select_bas_name=activate_bas_name,
                             keep_active=keep_active,
                             switch_to_bas=switch_to_bas)
            except TypeError:
                try:
                    self._reload(select_bas_name=activate_bas_name,
                                 keep_active=keep_active)
                except Exception:
                    pass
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
        if target is None and active is not None:
            target = active.bas_name
        if target is None:
            target = current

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
        self._visible_names = visible_names
        if target not in visible_names:
            if active is not None and active.bas_name in visible_names:
                target = active.bas_name
            elif visible_names:
                target = visible_names[0]
            else:
                target = None

        colors = _action_colors()
        self.table.blockSignals(True)
        self.table.setRowCount(0)
        for w in visible:
            row = self.table.rowCount()
            self.table.insertRow(row)
            values = [
                _created_display(w),
                w.business_name,
                _fy_display(w),
                str(w.abn or ""),
                f"{float(w.gst or 0):g}%",
            ]
            for col, val in enumerate(values):
                item = QTableWidgetItem(str(val))
                item.setData(Qt.ItemDataRole.UserRole, w.bas_name)
                if w.complete and col < 5:
                    item.setForeground(QColor(theme.colors()["muted"]))
                if col == COL_CREATED:
                    raw = getattr(w, "created_date", "") or ""
                    if raw:
                        item.setToolTip(f"Created {raw}")
                self.table.setItem(row, col, item)
            for action, col in ACTION_COLUMNS.items():
                self._set_row_button(
                    row, col, action, self._make_row_button(action, w, colors))
            if w.complete:
                status_tip = "Completed"
            else:
                status_tip = "Open"
            for col in range(5):
                item = self.table.item(row, col)
                if item is not None:
                    item.setToolTip(item.toolTip() or status_tip)
        if target is not None and target in visible_names:
            row = visible_names.index(target)
            self.table.setCurrentCell(row, 0)
            self.table.selectRow(row)
        else:
            self.table.clearSelection()
            self.table.setCurrentItem(None)
        self.table.blockSignals(False)
        self._refresh_row_action_icons()

        if not self._all_ws:
            self.empty_label.setText(
                "No worksheets yet. Create a new worksheet or import a .qbs "
                "file from above.")
            self.empty_label.show()
        elif not visible:
            self.empty_label.setText(
                "No open worksheets. Choose Show All to see completed worksheets.")
            self.empty_label.show()
        else:
            self.empty_label.hide()

        fitter = getattr(self.table, "_auto_fitter", None)
        if fitter is not None:
            fitter.fit()
        else:
            ui_tables.fit_table(self.table, mode="even")

        self._dup_year_from_selection()
        self._selection_changed()

    def _set_row_button(self, row, col, action, button):
        """Put a fixed-size icon button centred inside its table cell."""
        cell = QWidget()
        cell.setProperty("rowAction", action)
        lay = QHBoxLayout(cell)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(button, 0, Qt.AlignmentFlag.AlignCenter)
        self.table.setCellWidget(row, col, cell)

    @staticmethod
    def _row_action_icon(action, ink, completed=False):
        if action == "open":
            return icons.action_icon("folder", 24, ink)
        if action == "done":
            icon_name = "checkbox_checked" if completed else "checkbox"
            return icons.action_icon(icon_name, 24, ink)
        if action == "edit":
            return icons.action_icon("edit", 24, ink)
        return icons.action_icon("delete", 24, ink)

    def _refresh_row_action_icons(self):
        """Recolour row actions for the selection background.

        Unselected rows keep their semantic action colours; selected rows use
        ``selection_text`` so they stay readable on the selected surface (black
        on yellow in High Contrast rather than yellow/white on yellow).
        """
        try:
            rows = self.table.selectionModel().selectedRows()
            selected_rows = {idx.row() for idx in rows}
        except Exception:
            selected_rows = set()
        normal = _action_colors()
        selected = _action_colors(on_selection=True)
        for row in range(self.table.rowCount()):
            is_selected = row in selected_rows
            colors = selected if is_selected else normal
            for action in ACTION_COLUMNS:
                button = self.row_button(row, action)
                if button is None:
                    continue
                completed = bool(button.property("completed"))
                button.setIcon(self._row_action_icon(
                    action, colors[action], completed))
                if bool(button.property("rowSelected")) != is_selected:
                    button.setProperty("rowSelected", is_selected)
                    style = button.style()
                    style.unpolish(button)
                    style.polish(button)

    def _make_row_button(self, action, ws, colors):
        button = QPushButton()
        button.setObjectName("rowActionButton")
        button.setProperty("rowAction", action)
        button.setProperty("basName", ws.bas_name)
        button.setProperty("rowSelected", False)
        button.setFixedSize(30, 30)
        button.setIconSize(QSize(18, 18))
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        if action == "done":
            button.setProperty("completed", bool(ws.complete))
            icon = self._row_action_icon(action, colors[action], ws.complete)
            tip = "Reopen worksheet" if ws.complete else "Mark completed"
            button.setAccessibleName(f"{tip}: {ws.label}")
            button.clicked.connect(
                lambda _c=False, n=ws.bas_name: self._row_done(n))
        elif action == "open":
            icon = self._row_action_icon(action, colors[action])
            tip = "Open worksheet"
            button.setAccessibleName(f"Open {ws.label}")
            button.clicked.connect(
                lambda _c=False, n=ws.bas_name: self._row_open(n))
        elif action == "edit":
            icon = self._row_action_icon(action, colors[action])
            tip = "Edit worksheet"
            button.setAccessibleName(f"Edit {ws.label}")
            button.clicked.connect(
                lambda _c=False, n=ws.bas_name: self._row_edit(n))
        else:
            icon = self._row_action_icon(action, colors[action])
            tip = "Delete worksheet"
            button.setAccessibleName(f"Delete {ws.label}")
            button.clicked.connect(
                lambda _c=False, n=ws.bas_name: self._row_delete(n))
        button.setIcon(icon)
        button.setToolTip(tip)
        return button

    def row_button(self, row, action):
        """Return the action-icon button in ``row`` for tests/automation."""
        if row < 0 or row >= self.table.rowCount():
            return None
        col = ACTION_COLUMNS.get(action)
        if col is None:
            return None
        cell = self.table.cellWidget(row, col)
        if cell is None:
            return None
        if isinstance(cell, QPushButton):
            return cell
        return cell.findChild(QPushButton)

    def _select_name(self, bas_name):
        if bas_name in self._visible_names:
            row = self._visible_names.index(bas_name)
            self.table.blockSignals(True)
            self.table.setCurrentCell(row, 0)
            self.table.selectRow(row)
            self.table.blockSignals(False)
            self._selection_changed()
        return self.selected_worksheet()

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
        self._refresh_row_action_icons()
        ws = self.selected_worksheet()
        has_selection = ws is not None
        self.edit_mode_btn.setEnabled(has_selection)
        self.edit_save_btn.setEnabled(has_selection)
        self.dup_save_btn.setEnabled(bool(self._all_ws))
        if not has_selection and self._mode == "edit":
            self._mode = "new"
            self.new_mode_btn.setChecked(True)
            self.form_stack.setCurrentWidget(self.new_page)
            self.mode_caption.setText(
                "Create a worksheet from scratch. It works even when no "
                "worksheet exists yet.")
        self._load_edit_form()

    def _set_hide_completed(self, enabled):
        enabled = bool(enabled)
        self.show_all_btn.setChecked(not enabled)
        self.hide_completed_btn.setChecked(enabled)
        self.refresh()

    _filter_toggled = _set_hide_completed

    def set_hide_completed(self, enabled):
        self._set_hide_completed(enabled)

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
                           preferred_select=ws.bas_name,
                           switch_to_bas=True)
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
                           preferred_select=bas_name,
                           switch_to_bas=True)
        return True

    # Common aliases used by different callers.
    activate_selected = open_selected
    activate_worksheet = open_worksheet
    select_worksheet = open_worksheet

    def _row_open(self, bas_name):
        ws = self._select_name(bas_name)
        if ws is None:
            return False
        self._after_change(activate_bas_name=ws.bas_name,
                           keep_active=False,
                           preferred_select=ws.bas_name,
                           switch_to_bas=True)
        return True

    def _row_done(self, bas_name):
        self._select_name(bas_name)
        return self.toggle_completed(bas_name=bas_name)

    def _row_edit(self, bas_name):
        ws = self._select_name(bas_name)
        if ws is None:
            return False
        self.set_mode("edit")
        self._load_edit_form()
        self.edit_business.setFocus()
        return True

    def _row_delete(self, bas_name):
        self._select_name(bas_name)
        return self.delete_selected(bas_name=bas_name)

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
        self.reset_new_form()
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

    def toggle_completed(self, *a, bas_name=None):
        db, _active = self._state()
        ws = self._ws_by_name(bas_name) if bas_name else self.selected_worksheet()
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

    def delete_selected(self, *a, bas_name=None):
        db, active = self._state()
        ws = self._ws_by_name(bas_name) if bas_name else self.selected_worksheet()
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
                          "Create a new worksheet or open one from the "
                          "Worksheet Manager."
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
