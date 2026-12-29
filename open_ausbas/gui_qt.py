"""OpenAusBAS - PySide6 desktop GUI for the independent .qbs reader/editor.

Cross-platform: same code runs on macOS, Linux and Windows.
All files OpenAusBAS creates stay inside its own folder (see paths.py).
"""
import os
import sys
from datetime import datetime, timezone

from PySide6.QtCore import QDate, QEvent, QSettings, QSize, Qt, QThread, QTimer, Signal
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QFontMetrics,
    QIcon,
    QLinearGradient,
    QPainter,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDateEdit,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QStyleFactory,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from . import __app_name__, file_dialog, icons, paths, reports, theme, ui_tutorial
from . import abn as abn_mod
from . import bas as bas_mod
from . import pdf as pdf_mod
from . import rules as rules_mod
from .db import DataFile
from .sound import SoundPlayer
from .ui_calculator import CalculatorTab
from .ui_health import DataHealthTab
from .ui_settings import SettingsDialog
from .ui_worksheets import WorksheetsTab

SETTINGS_ORG = "OpenAusBAS"
SETTINGS_APP = __app_name__
# Older builds stored the same organisation with the "OpenAusBAS-Desktop"
# application name. Copy any values that are missing from the canonical store
# so existing preferences and Google sync details survive the rename back.
LEGACY_SETTINGS_APPS = ("OpenAusBAS-Desktop",)


def _make_settings():
    """QSettings for the app, migrating values from older app names."""
    settings = QSettings(SETTINGS_ORG, SETTINGS_APP)
    changed = False
    for legacy_app in LEGACY_SETTINGS_APPS:
        if legacy_app == SETTINGS_APP:
            continue
        try:
            legacy = QSettings(SETTINGS_ORG, legacy_app)
            legacy_keys = legacy.allKeys()
        except Exception:
            continue
        for key in legacy_keys:
            try:
                if not settings.contains(key):
                    settings.setValue(key, legacy.value(key))
                    changed = True
            except Exception:
                continue
    if changed:
        settings.sync()
    return settings


def _setting_bool(value, default=False):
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


def _cloud_state_path():
    config_dir = paths.config_dir()
    try:
        os.makedirs(config_dir, exist_ok=True)
    except OSError:
        pass
    return os.path.join(config_dir, "sync_state.json")


def available_qt_styles():
    """Return the Qt base widget styles this installation exposes."""
    try:
        return sorted({str(k) for k in QStyleFactory.keys() if str(k).strip()})
    except Exception:
        return []


def apply_qt_style(name):
    """Apply a Qt widget style by name; return the applied key or ''."""
    name = str(name or "").strip()
    if not name:
        return ""
    try:
        app = QApplication.instance()
        if app is None:
            return ""
        match = next((k for k in available_qt_styles()
                      if k.lower() == name.lower()), None)
        if match is None:
            return ""
        style = QStyleFactory.create(match)
        if style is None:
            return ""
        app.setStyle(style)
        return match
    except Exception:
        return ""


INCOME_TYPES = ["Income with GST", "GST-Free Income", "Export Income"]
EXPENSE_TYPES = ["Non-Capital Expense", "Capital Expense", "GST-Free Expense"]
WITHHELD_TYPES = ["PAYG Tax Withheld", "Other Amounts Withheld"]
QUARTER_FILTERS = ["All year", bas_mod.QUARTERS[1], bas_mod.QUARTERS[2],
                   bas_mod.QUARTERS[3], bas_mod.QUARTERS[4]]

TAB_TITLES = [("income", "Income"), ("expenses", "Expenses"), ("wages", "Wages")]

# Colour palette for the BAS screens lives in theme.py so the whole window
# can switch between the original light look and the dark theme.


def table_style(palette_key):
    return theme.table_style(palette_key)


class FancyText(QWidget):
    """Gradient app-name watermark (text only, no icon)."""

    def __init__(self, text=__app_name__, parent=None):
        super().__init__(parent)
        self._text = text
        f = QFont(self.font())
        f.setBold(True)
        f.setPointSize(16)
        f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 1.4)
        self._font = f
        fm = QFontMetrics(f)
        self.setFixedSize(fm.horizontalAdvance(text) + 28, fm.height() + 14)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        fm = QFontMetrics(self._font)
        x = (self.width() - fm.horizontalAdvance(self._text)) // 2
        y = (self.height() + fm.ascent() - fm.descent()) // 2
        p.setFont(self._font)
        p.setPen(QColor(0, 0, 0, 35))
        p.drawText(x + 1, y + 1, self._text)
        grad = QLinearGradient(0, 0, self.width(), 0)
        grad.setColorAt(0.0, QColor("#0a5a46"))
        grad.setColorAt(0.5, QColor("#1f9d78"))
        grad.setColorAt(1.0, QColor("#b87a2f"))
        p.setPen(QPen(QBrush(grad), 1))
        p.drawText(x, y, self._text)
        p.end()


def scroll_page():
    """A tab page whose content scrolls vertically instead of squeezing."""
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.Shape.NoFrame)
    content = QWidget()
    v = QVBoxLayout(content)
    pad = theme.metrics()["page_margin"]
    v.setContentsMargins(pad, pad, pad, pad)
    scroll.setWidget(content)
    return scroll, content, v


def banner_style(bg_key, fg=None, size=15):
    c = theme.colors()
    m = theme.metrics()
    bg = theme.palette().get(bg_key, bg_key)
    fg = fg or c["text"]
    scaled = max(8, int(round(size * m["font_scale"])))
    return (f"QLabel {{ background-color: {bg}; color: {fg}; font-size: {scaled}px;"
            f" font-weight: 600; padding: {m['banner_padding']};"
            f" border-radius: {m['banner_radius']}px; }}")


def _qss_path(path):
    """Style sheets want URL paths with forward slashes."""
    return path.replace(os.sep, "/")


def app_stylesheet():
    """The whole window look, rebuilt whenever the theme or layout changes."""
    c = theme.colors()
    m = theme.metrics()
    chevron = _qss_path(icons.chevron_png(c["chevron"]))
    chevron_up = _qss_path(icons.chevron_png(c["chevron_muted"], up=True))
    chevron_down = _qss_path(icons.chevron_png(c["chevron_muted"]))
    base_font = ""
    if m.get("base_font_px"):
        base_font = f"QWidget {{ font-size: {m['base_font_px']}px; }}\n"
    return f"""
QMainWindow, QDialog {{ background-color: {c['bg']}; }}
{base_font}QWidget {{ color: {c['text']}; }}
QLabel {{ color: {c['text']}; }}
QScrollArea {{ background: transparent; border: none; }}
QScrollArea > QWidget > QWidget {{ background-color: {c['bg']}; }}
QStatusBar {{ background-color: {c['surface']}; color: {c['muted']}; }}
QStatusBar::item {{ border: none; }}
QPushButton {{ color: {c['text']}; padding: {m['button_padding']};
    border-radius: {m['radius']}px; border: {m['border_width']}px solid {c['border']};
    background-color: {c['button_bg']}; }}
QPushButton:hover {{ background-color: {c['button_hover']}; border-color: {c['accent']}; }}
QPushButton:pressed {{ background-color: {c['button_pressed']}; }}
QPushButton:disabled {{ color: {c['muted']}; background-color: {c['disabled_bg']}; }}
QPushButton:checked {{ background-color: {c['accent_dark']}; color: #ffffff;
    border: {m['border_width']}px solid {c['accent_dark']}; }}
QPushButton#navButton {{ padding: 6px 10px; border-radius: {m['radius']}px;
    border: {m['border_width']}px solid transparent; background-color: transparent;
    color: {c['muted']}; font-weight: 600; }}
QPushButton#navButton:hover {{ background-color: {c['button_hover']};
    border-color: {c['border_soft']}; color: {c['text']}; }}
QPushButton#navButton:checked {{ background-color: {c['accent_dark']};
    border-color: {c['accent_dark']}; color: #ffffff; }}
QPushButton#themeSwitch, QPushButton#settingsSwitch {{ border-radius: 15px; padding: 2px;
    background-color: {c['button_bg']}; }}
QPushButton#themeSwitch:hover, QPushButton#settingsSwitch:hover {{
    background-color: {c['button_hover']}; border-color: {c['accent']}; }}
QTabWidget::pane {{ border: {m['border_width']}px solid {c['border']}; background-color: {c['surface']}; }}
QTabBar::tab {{ padding: {m['tab_padding']};
    border-top-left-radius: {m['radius']}px; border-top-right-radius: {m['radius']}px;
    margin-right: 2px; color: {c['muted']}; background-color: {c['tab_bg']}; }}
QTabBar::tab:selected {{ background-color: {c['tab_selected']};
    color: {c['text']}; font-weight: 600; }}
QLineEdit, QDateEdit, QSpinBox, QDoubleSpinBox {{
    color: {c['text']}; background-color: {c['input_bg']};
    border: {m['border_width']}px solid {c['border']}; border-radius: {m['radius_small']}px;
    padding: {m['input_padding']}; }}
QDateEdit {{ padding-right: 22px; }}
QSpinBox, QDoubleSpinBox {{ padding-right: 20px; }}
QDateEdit::drop-down {{ subcontrol-origin: padding;
    subcontrol-position: center right; width: 20px; border: none;
    background: transparent; }}
QDateEdit::down-arrow {{ image: url({chevron}); width: 10px; height: 10px; }}
QSpinBox::up-button, QDoubleSpinBox::up-button {{
    subcontrol-origin: border; subcontrol-position: top right; width: 18px;
    margin: 2px 3px 0 0; border: none; background: transparent; }}
QSpinBox::down-button, QDoubleSpinBox::down-button {{
    subcontrol-origin: border; subcontrol-position: bottom right; width: 18px;
    margin: 0 3px 2px 0; border: none; background: transparent; }}
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {{
    image: url({chevron_up}); width: 9px; height: 9px; }}
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {{
    image: url({chevron_down}); width: 9px; height: 9px; }}
QComboBox {{
    color: {c['text']}; border: {m['border_width']}px solid {c['border']}; border-radius: {m['radius']}px;
    padding: {m['combo_padding']}; background-color: {c['button_bg']};
    min-height: {m['combo_min_height']}px; }}
QComboBox:hover {{ background-color: {c['button_hover']}; border-color: {c['accent']}; }}
QComboBox:on, QComboBox:focus {{ background-color: {c['input_bg']};
    border-color: {c['accent']}; }}
QComboBox:disabled {{ color: {c['muted']}; background-color: {c['disabled_bg']};
    border-color: {c['border_soft']}; }}
QComboBox QLineEdit {{ border: none; background: transparent; padding: 0; }}
QComboBox::drop-down {{ subcontrol-origin: padding;
    subcontrol-position: center right; width: 24px; border: none;
    background: transparent; }}
QComboBox::down-arrow {{ image: url({chevron}); width: 11px; height: 11px; }}
QComboBox QAbstractItemView {{ background-color: {c['input_bg']};
    color: {c['text']}; border: {m['border_width']}px solid {c['border']}; padding: 3px; outline: none;
    selection-background-color: {c['selection_bg']}; selection-color: {c['selection_text']}; }}
QCheckBox, QRadioButton {{ color: {c['text']}; }}
QMenu {{ background-color: {c['surface']}; color: {c['text']};
    border: {m['border_width']}px solid {c['border']}; }}
QMenu::item:selected {{ background-color: {c['selection_bg']};
    color: {c['selection_text']}; }}
QToolTip {{ background-color: {c['surface']}; color: {c['text']};
    border: {m['border_width']}px solid {c['border']}; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 0; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 0; }}
QScrollBar::handle:vertical {{ background: {c['scroll']}; border-radius: 5px;
    min-height: 26px; }}
QScrollBar::handle:horizontal {{ background: {c['scroll']}; border-radius: 5px;
    min-width: 26px; }}
QScrollBar::handle:hover {{ background: {c['accent']}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0;
    border: none; background: none; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: none; }}
QLabel#muted {{ color: {c['muted']}; }}
QLabel#sectionTitle {{ color: {c['text']}; font-weight: 700;
    font-size: {m['section_title_px']}px; }}
QLabel#warn {{ color: {c['warning_fg']}; }}
QLabel#warningBanner {{ background-color: {c['warning_bg']};
    color: {c['warning_fg']}; padding: {m['warning_padding']};
    border-radius: {m['banner_radius']}px; font-weight: 600; }}
QLabel#ok {{ color: {c['ok']}; font-weight: 600; }}
QLabel#bad {{ color: {c['bad']}; font-weight: 600; }}
QFrame#calcCard {{ background-color: {c['surface']};
    border: {m['border_width']}px solid {c['border']}; border-radius: {m['card_radius']}px; }}
QLabel#calcHeading {{ color: {c['text']}; font-weight: 800;
    font-size: {m['calc_heading_px']}px; }}
QLabel#calcTitle {{ color: {c['text']}; font-weight: 700;
    font-size: {m['calc_title_px']}px; }}
QLabel#calcSection {{ color: {c['accent_dark']}; font-weight: 800;
    font-size: {m['calc_section_px']}px; }}
QLabel#calcBig {{ color: {c['text']}; font-weight: 700;
    font-size: {m['calc_big_px']}px; }}
QLabel#calcValue {{ color: {c['text']}; font-weight: 700;
    font-size: {m['calc_value_px']}px; }}
QLabel#calcHint {{ color: {c['muted']}; }}
QLabel#calcCode {{ color: {c['text']}; font-weight: 700; }}
QLabel#calcError {{ color: {c['bad']}; font-weight: 600; }}
QLabel#calcWorking {{ color: {c['text']}; font-family: monospace; }}
"""

def dot_icon(color):
    pm = QPixmap(10, 10)
    pm.fill(QColor(color))
    return QIcon(pm)

# Column headings shown in the tables (split columns).
TABLE_COLS = {
    "categories": ["Category", "Category Type", "Includes GST", "Super Percent", "Business Use"],
    "income": ["Date", "Category", "Income with GST", "GST-Free Income", "Export Income",
               "Income Total", "Net GST", "GST", "Notes"],
    "expenses": ["Date", "Category", "Non-Capital", "Capital", "% Use", "Business Cost",
                 "Net GST", "GST Paid", "Notes"],
    "wages": ["Date", "Employee", "Wage", "Withheld Type", "Withheld", "Super", "Notes"],
}
MONEY = {"amount", "nett_gst", "gst", "business_amount", "wage", "withheld",
         "superannuation", "business_use", "super_percent"}
RIGHT = {"amount", "nett_gst", "gst", "business_amount", "wage", "withheld",
         "superannuation", "business_use", "super_percent", "id"}


def _f(v, d=0.0):
    try:
        return float(v)
    except (TypeError, ValueError):
        return d


def income_display(r):
    t = (r.get("income_type") or "").lower()
    amt = _f(r.get("amount"))
    with_gst = amt if "with gst" in t else 0.0
    free = amt if ("gst-free" in t or "gst free" in t) else 0.0
    export = amt if "export" in t else 0.0
    return [r.get("entry_date") or "", r.get("income_category") or "",
            _money(with_gst), _money(free), _money(export), _money(amt),
            _money(r.get("nett_gst")), _money(r.get("gst")), r.get("notes") or ""]


def expense_display(r):
    t = (r.get("expense_type") or "").lower()
    amt = _f(r.get("amount"))
    is_cap = ("capital" in t) and ("non-capital" not in t) and ("non capital" not in t)
    buse = _f(r.get("business_use"), 100.0)
    return [r.get("entry_date") or "", r.get("expense_category") or "",
            _money(0.0 if is_cap else amt), _money(amt if is_cap else 0.0),
            f"{buse:g}%", _money(r.get("business_amount")),
            _money(r.get("nett_gst")), _money(r.get("gst")), r.get("notes") or ""]


def wages_display(r):
    return [r.get("entry_date") or "", r.get("employee") or "", _money(r.get("wage")),
            r.get("withheld_type") or "", _money(r.get("withheld")),
            _money(r.get("superannuation")), r.get("notes") or ""]


def categories_display(r):
    return [r.get("category") or "", r.get("category_type") or "",
            "" if r.get("includes_gst") is None else str(r.get("includes_gst")),
            "" if r.get("super_percent") is None else f"{_f(r.get('super_percent')):g}",
            "" if r.get("business_use") is None else f"{_f(r.get('business_use')):g}"]


DISPLAY = {"income": income_display, "expenses": expense_display,
           "wages": wages_display, "categories": categories_display}
RIGHT_COLS = {"income": {2, 3, 4, 5, 6, 7}, "expenses": {2, 3, 4, 5, 6, 7},
              "wages": {2, 4, 5}, "categories": set()}


def _money(v):
    try:
        return f"{float(v):,.2f}"
    except (TypeError, ValueError):
        return "" if v is None else str(v)


# ---------------------------------------------------------------------------
class TransactionDialog(QDialog):
    def __init__(self, kind, categories, row=None, parent=None):
        super().__init__(parent)
        self.kind = kind
        self.row = row or {}
        self.setWindowTitle({"income": "Income", "expenses": "Expense", "wages": "Wage"}[kind]
                            + (" - Edit" if row else " - Add"))
        self.setMinimumWidth(420)
        form = QFormLayout(self)

        self.date = QDateEdit(calendarPopup=True)
        self.date.setDisplayFormat("yyyy-MM-dd")
        d = self.row.get("entry_date")
        if d:
            qd = QDate.fromString(str(d)[:10], "yyyy-MM-dd")
            self.date.setDate(qd if qd.isValid() else QDate.currentDate())
        else:
            self.date.setDate(QDate.currentDate())
        form.addRow("Date", self.date)

        self.amount = QDoubleSpinBox()
        self.amount.setRange(0, 99999999.99)
        self.amount.setDecimals(2)
        self.amount.setGroupSeparatorShown(True)
        form.addRow("Amount (GST-inclusive)" if kind != "wages" else "Wage", self.amount)

        self.notes = QLineEdit(self.row.get("notes") or "")
        self.preview = QLabel("")
        self.preview.setObjectName("muted")

        if kind == "income":
            names = [c["category"] for c in categories if (c.get("category_type") or "").upper() == "INCOME"]
            self.cat = self._combo(names, self.row.get("income_category"))
            form.addRow("Category", self.cat)
            self.type = self._combo(INCOME_TYPES, self.row.get("income_type"), editable=True)
            form.addRow("Income type", self.type)
            self.amount.setValue(float(self.row.get("amount") or 0))
            self.type.currentTextChanged.connect(self._upd)
            self.amount.valueChanged.connect(self._upd)
            form.addRow("", self.preview)
        elif kind == "expenses":
            names = [c["category"] for c in categories if (c.get("category_type") or "").upper() == "EXPENSE"]
            self.cat = self._combo(names, self.row.get("expense_category"))
            form.addRow("Category", self.cat)
            self.type = self._combo(EXPENSE_TYPES, self.row.get("expense_type"), editable=True)
            form.addRow("Expense type", self.type)
            self.buse = QSpinBox()
            self.buse.setRange(0, 100)
            self.buse.setSuffix(" %")
            self.buse.setValue(int(self.row.get("business_use") if self.row.get("business_use") is not None else 100))
            form.addRow("Business use", self.buse)
            self.amount.setValue(float(self.row.get("amount") or 0))
            self.type.currentTextChanged.connect(self._upd)
            self.amount.valueChanged.connect(self._upd)
            self.buse.valueChanged.connect(self._upd)
            form.addRow("", self.preview)
        else:  # wages
            self.emp = self._combo(self._employees(categories), self.row.get("employee"), editable=True)
            form.addRow("Employee", self.emp)
            self.wtype = self._combo(WITHHELD_TYPES, self.row.get("withheld_type"), editable=True)
            form.addRow("Withheld type", self.wtype)
            self.withheld = QDoubleSpinBox()
            self.withheld.setRange(0, 99999999.99)
            self.withheld.setDecimals(2)
            self.withheld.setValue(float(self.row.get("withheld") or 0))
            form.addRow("Tax withheld", self.withheld)
            self.super_amt = QDoubleSpinBox()
            self.super_amt.setRange(0, 99999999.99)
            self.super_amt.setDecimals(2)
            self.super_amt.setValue(float(self.row.get("superannuation") or 0))
            form.addRow("Superannuation", self.super_amt)
            self.amount.setValue(float(self.row.get("wage") or 0))

        form.addRow("Notes", self.notes)

        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok
                              | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        form.addRow(bb)
        self._upd()

    @staticmethod
    def _employees(categories):
        # categories table has no employees; the caller may pass employee names from wages
        return []

    def _combo(self, items, current=None, editable=False):
        cb = QComboBox()
        cb.setEditable(editable)
        for it in items:
            if it:
                cb.addItem(str(it))
        if current:
            i = cb.findText(str(current))
            if i >= 0:
                cb.setCurrentIndex(i)
            elif editable:
                cb.setCurrentText(str(current))
        return cb

    def _upd(self):
        ws = getattr(self.parent(), "ws", None)
        rate = DataFile._gst_rate(ws) if ws is not None else 0.10
        if self.kind == "income":
            f = DataFile.derive_income(self.amount.value(), self.type.currentText(),
                                       gst_rate=rate)
            self.preview.setText(f"Net GST ${f['nett_gst']:,.2f}   GST ${f['gst']:,.2f}")
        elif self.kind == "expenses":
            f = DataFile.derive_expense(self.amount.value(), self.buse.value(),
                                        self.type.currentText(), gst_rate=rate)
            self.preview.setText(f"Business ${f['business_amount']:,.2f}   "
                                 f"Net GST ${f['nett_gst']:,.2f}   GST ${f['gst']:,.2f}")

    def data(self):
        d = self.date.date().toString("yyyy-MM-dd")
        notes = self.notes.text()
        if self.kind == "income":
            return {"entry_date": d, "income_category": self.cat.currentText(),
                    "income_type": self.type.currentText(), "amount": self.amount.value(), "notes": notes}
        if self.kind == "expenses":
            return {"entry_date": d, "expense_category": self.cat.currentText(),
                    "expense_type": self.type.currentText(), "amount": self.amount.value(),
                    "business_use": self.buse.value(), "notes": notes}
        return {"entry_date": d, "employee": self.emp.currentText(),
                "withheld_type": self.wtype.currentText(), "wage": self.amount.value(),
                "withheld": self.withheld.value(), "superannuation": self.super_amt.value(),
                "notes": notes}


class RulesUpdateThread(QThread):
    """Fetch the project rules table off the UI thread."""

    done = Signal(object)

    def run(self):
        try:
            path = rules_mod.check_for_update()
        except Exception:
            path = None
        self.done.emit(path)


class CloudUploadThread(QThread):
    """Push a consistent SQLite snapshot to Google Drive off the UI thread."""

    done = Signal(object, object)

    def __init__(self, local_path, state_path, backup_dir, parent=None):
        super().__init__(parent)
        self.local_path = local_path
        self.state_path = state_path
        self.backup_dir = backup_dir

    def run(self):
        snapshot = None
        try:
            from . import cloud_sync
            client = cloud_sync.GoogleDriveClient(paths.config_dir())
            if not client.is_connected:
                self.done.emit(None, None)
                return
            engine = cloud_sync.SyncEngine(
                client, self.local_path, self.state_path, self.backup_dir)
            snapshot = engine.make_snapshot()
            result = engine.sync(on_conflict="ask", snapshot_path=snapshot)
            self.done.emit(result, None)
        except Exception as exc:                                # noqa: BLE001
            self.done.emit(None, exc)
        finally:
            if snapshot:
                try:
                    os.unlink(snapshot)
                except OSError:
                    pass


# ---------------------------------------------------------------------------
class App(QMainWindow):
    def __init__(self, path, startup_cloud_message=None):
        super().__init__()
        self.path = path
        self.setWindowTitle(__app_name__ + " - " + os.path.basename(path))
        self.resize(1180, 760)
        self.setMinimumSize(860, 540)
        self.settings = _make_settings()
        saved = str(self.settings.value("theme", "light") or "light")
        theme.set_theme(saved if saved in ("light", "dark") else "light")
        saved_layout = str(self.settings.value("layout", "classic") or "classic")
        theme.set_layout(saved_layout)
        saved_ui_style = str(self.settings.value("ui_style", "rounded") or "rounded")
        theme.set_ui_style(saved_ui_style)
        saved_qt_style = str(self.settings.value("qt_style", "") or "")
        app_instance = QApplication.instance()
        self._base_qt_style = app_instance.style() if app_instance is not None else None
        self._qt_style = ""
        self._apply_qt_style(saved_qt_style)
        sound_enabled = _setting_bool(
            self.settings.value("sound_effects", True), True)
        self._cloud_auto_sync = _setting_bool(
            self.settings.value("cloud_auto_sync", True), True)
        self.sound = SoundPlayer(sound_enabled)
        self._cloud_uploading = False
        self._cloud_upload_pending = False
        self._cloud_syncing = False
        self._cloud_upload_thread = None
        self._cloud_upload_timer = QTimer(self)
        self._cloud_upload_timer.setSingleShot(True)
        self._cloud_upload_timer.setInterval(1500)
        self._cloud_upload_timer.timeout.connect(self._cloud_upload_now)
        self.setStyleSheet(app_stylesheet())
        self.db = DataFile(path, read_only=False)
        self.ws_list = []
        self.ws = None
        self._rules_thread = None
        self._icon_buttons = []
        self._build()
        self._load_worksheets()
        self.tabs.currentChanged.connect(self._on_tab_changed)
        if startup_cloud_message:
            self.statusBar().showMessage(str(startup_cloud_message), 8000)
        QTimer.singleShot(1500, self._start_rules_check)
        QTimer.singleShot(4000, self._start_update_check)

    # ---- chrome ---------------------------------------------------------
    def _build(self):
        central = QWidget()
        self.setCentralWidget(central)
        lay = QVBoxLayout(central)

        # Single top navigation row: Worksheets first, then every other tab,
        # with the OpenAusBAS watermark at the far right. Populated by
        # _build_nav() once the tab pages exist.
        self.nav_bar = QHBoxLayout()
        self.nav_bar.setContentsMargins(0, 0, 0, 0)
        self.nav_bar.setSpacing(4)
        lay.addLayout(self.nav_bar)

        self.no_worksheet_banner = QLabel(
            "No worksheet open. Create a new worksheet or import a .qbs file "
            "from Worksheet Manager.")
        self.no_worksheet_banner.setObjectName("warningBanner")
        self.no_worksheet_banner.setWordWrap(True)
        self.no_worksheet_banner.hide()
        lay.addWidget(self.no_worksheet_banner)

        self.tabs = QTabWidget()
        icon_size = theme.metrics()["tab_icon"]
        self.tabs.setIconSize(QSize(icon_size, icon_size))
        lay.addWidget(self.tabs)
        self.tables = {}
        self.entry_panels = {}
        self.filter_boxes = {}
        self.search_boxes = {}
        self.entries = {}
        self.cat_tables = {}
        self.cat_edit_id = None
        self.banners = []
        self.report_kind = "income"
        self.report_period = "quarterly"
        self.report_mode = "inc"
        self._build_categories_tab()
        for kind, title in TAB_TITLES:
            cols = TABLE_COLS[kind]
            page, _content, v = scroll_page()
            banner = QLabel(title.upper())
            banner.setStyleSheet(banner_style(kind + "_head"))
            self.banners.append((banner, kind + "_head"))
            v.addWidget(banner)
            top = QHBoxLayout()
            top.addWidget(QLabel("Period:"))
            fb = QComboBox()
            fb.addItems(QUARTER_FILTERS)
            fb.currentIndexChanged.connect(self._refresh_table)
            top.addWidget(fb)
            self.filter_boxes[kind] = fb
            search = QLineEdit()
            search.setPlaceholderText("search")
            search.setMaximumWidth(180)
            search.textChanged.connect(self._refresh_table)
            top.addWidget(search)
            self.search_boxes[kind] = search
            if kind == "wages":
                add = self._action_button("add", "Add")
                add.clicked.connect(lambda _c=False, k=kind: self._add(k))
                top.addWidget(add)
            rm = self._action_button("delete", "Delete")
            rm.clicked.connect(lambda _c=False, k=kind: self._delete(k))
            top.addWidget(rm)
            exp = self._action_button("pdf", "Export PDF")
            exp.clicked.connect(lambda _c=False, k=kind: self._export_table_pdf(k))
            top.addWidget(exp)
            csvb = self._action_button("csv", "Export CSV")
            csvb.clicked.connect(lambda _c=False, k=kind: self._export_table_csv(k))
            top.addWidget(csvb)
            top.addStretch(1)
            v.addLayout(top)

            body = QHBoxLayout()
            if kind in ("income", "expenses"):
                panel = self._make_entry_panel(kind)
                self.entry_panels[kind] = panel
                body.addWidget(panel)
            t = QTableWidget(0, len(cols))
            t.setHorizontalHeaderLabels(cols)
            t.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
            t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
            t.setAlternatingRowColors(True)
            t.setStyleSheet(table_style(kind))
            t.verticalHeader().setVisible(False)
            t.horizontalHeader().setStretchLastSection(True)
            t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
            t.horizontalHeader().setSectionResizeMode(len(cols) - 1, QHeaderView.ResizeMode.Stretch)
            t.doubleClicked.connect(lambda _i, k=kind: self._edit(k))
            body.addWidget(t, 1)
            v.addLayout(body)
            self.tables[kind] = (t, cols)
            self.tabs.addTab(page, icons.tab_icon(kind), title)

        self._build_bas_tab()
        self._build_calculator_tab()
        self._build_health_tab()
        self._build_reports_tab()
        self._build_worksheets_tab()
        self._build_nav()
        self.statusBar()
        self.safety = QLabel(f"All {__app_name__} files stay in " + paths.root() +
                             "  |  backups go to backups/ before the first change.")
        self.safety.setObjectName("muted")
        self.safety.setContentsMargins(8, 4, 8, 4)
        bottom = QHBoxLayout()
        bottom.addWidget(self.safety, 1)
        self.settings_btn = QPushButton()
        self.settings_btn.setObjectName("settingsSwitch")
        self.settings_btn.setFixedSize(30, 30)
        self.settings_btn.setIcon(icons.action_icon("settings", 20, theme.colors()["text"]))
        self.settings_btn.setIconSize(QSize(20, 20))
        self.settings_btn.setToolTip("Settings")
        self.settings_btn.clicked.connect(self._open_settings)
        bottom.addWidget(self.settings_btn)
        self._icon_buttons.append((self.settings_btn, "settings", 20))
        self.theme_btn = QPushButton()
        self.theme_btn.setObjectName("themeSwitch")
        self.theme_btn.setFixedSize(30, 30)
        self.theme_btn.setIcon(icons.theme_toggle_icon(theme.colors()["text"]))
        self.theme_btn.setIconSize(QSize(20, 20))
        self.theme_btn.setToolTip(
            "Switch to light mode" if theme.is_dark() else "Switch to dark mode")
        self.theme_btn.clicked.connect(self._toggle_theme)
        bottom.addWidget(self.theme_btn)
        lay.addLayout(bottom)

    def _build_bas_tab(self):
        page, _content, v = scroll_page()
        banner = QLabel("BAS")
        banner.setStyleSheet(banner_style("bas_head"))
        self.banners.append((banner, "bas_head"))
        v.addWidget(banner)
        top = QHBoxLayout()
        top.addWidget(QLabel("Period:"))
        self.period = QComboBox()
        self.period.addItems(["Annual"] + [bas_mod.QUARTERS[q] for q in (1, 2, 3, 4)])
        self.period.currentIndexChanged.connect(self._refresh_bas)
        top.addWidget(self.period)
        top.addStretch(1)
        b = self._action_button("pdf", "Export BAS PDF")
        b.clicked.connect(self._export_bas_pdf)
        top.addWidget(b)
        h = self._action_button("export", "Export BAS HTML")
        h.clicked.connect(self._export_bas_html)
        top.addWidget(h)
        v.addLayout(top)

        self.rules_banner = QLabel("")
        self.rules_banner.setWordWrap(True)
        self.rules_banner.setObjectName("warningBanner")
        self.rules_banner.hide()
        v.addWidget(self.rules_banner)

        rate_row = QHBoxLayout()
        self.auto_update_rules = QCheckBox("Check for ATO rate updates on launch")
        self.auto_update_rules.setChecked(True)
        rate_row.addWidget(self.auto_update_rules)
        self.rules_check_btn = QPushButton("Check now")
        self.rules_check_btn.clicked.connect(self._check_rules_now)
        rate_row.addWidget(self.rules_check_btn)
        rate_row.addStretch(1)
        v.addLayout(rate_row)

        self.bas_table = QTableWidget(0, 2)
        self.bas_table.setHorizontalHeaderLabels(["BAS field", "Amount"])
        self.bas_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.bas_table.setAlternatingRowColors(True)
        self.bas_table.setStyleSheet(table_style("bas"))
        self.bas_table.verticalHeader().setVisible(False)
        self.bas_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.bas_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        v.addWidget(self.bas_table)

        note = QLabel("Calculated from your data and rules.json (ATO rates). Not financial advice. "
                      "This app does not lodge anything - verify every figure against the ATO "
                      "or your accountant before submitting a BAS.")
        note.setWordWrap(True)
        note.setObjectName("warn")
        v.addWidget(note)
        self.tabs.addTab(page, icons.tab_icon("bas"), "BAS")

    def _build_calculator_tab(self):
        self.calc_tab = CalculatorTab(
            get_worksheet=self._current_worksheet,
            get_data=lambda: (self.db, self.ws),
            get_quarter=self._quarter)
        self.tabs.addTab(self.calc_tab, icons.tab_icon("calculator"), "Calculator")

    def _build_health_tab(self):
        self.health_tab = DataHealthTab(get_data=lambda: (self.db, self.ws))
        self.tabs.addTab(self.health_tab, icons.tab_icon("categories"), "Data Health")

    def _build_worksheets_tab(self):
        self.worksheets_tab = WorksheetsTab(
            get_data=lambda: (self.db, self.ws),
            reload=self._worksheet_manager_reload,
            import_qbs=self._import_qbs,
            data_changed=self._mark_data_changed,
            status=lambda msg: self.statusBar().showMessage(msg),
        )
        self.ws_manager = self.worksheets_tab
        self.worksheet_manager = self.worksheets_tab
        self.worksheets_page = self.worksheets_tab
        self.tabs.addTab(self.worksheets_tab, icons.tab_icon("worksheets"),
                         "Worksheets")

    def _build_nav(self):
        """Move Worksheets to the far left and build the single nav row."""
        ws_idx = self.tabs.indexOf(self.worksheets_tab)
        if ws_idx > 0:
            widget = self.tabs.widget(ws_idx)
            icon = self.tabs.tabIcon(ws_idx)
            title = self.tabs.tabText(ws_idx)
            tip = self.tabs.tabToolTip(ws_idx)
            self.tabs.removeTab(ws_idx)
            self.tabs.insertTab(0, widget, icon, title)
            if tip:
                self.tabs.setTabToolTip(0, tip)
        # The custom row is the only navigation strip.
        self.tabs.tabBar().hide()
        self.nav_buttons = {}
        self.nav_order = []
        self.nav_button_group = QButtonGroup(self)
        self.nav_button_group.setExclusive(True)
        icon_size = max(16, int(theme.metrics()["tab_icon"]))
        for i in range(self.tabs.count()):
            title = self.tabs.tabText(i)
            button = QPushButton(title)
            button.setObjectName("navButton")
            button.setCheckable(True)
            button.setIcon(self.tabs.tabIcon(i))
            button.setIconSize(QSize(icon_size, icon_size))
            button.setToolTip(f"{title} tab")
            button.setAccessibleName(title)
            button.clicked.connect(
                lambda _c=False, idx=i: self.tabs.setCurrentIndex(idx))
            self.nav_button_group.addButton(button, i)
            self.nav_buttons[title] = button
            self.nav_order.append(title)
            self.nav_bar.addWidget(button)
        self.nav_bar.addStretch(1)
        self.nav_bar.addWidget(self._make_watermark())
        # Compatibility handles used by the in-app tutorial spotlights and
        # automation. They point at the new nav/manager controls, not old
        # top-bar widgets.
        self.manage_btn = self.nav_buttons.get("Worksheets")
        self.manage_worksheets_btn = self.manage_btn
        self.import_btn = self.worksheets_tab.import_btn
        self.new_btn = self.worksheets_tab.new_business
        self.tabs.setCurrentIndex(0)
        self._sync_nav_buttons()

    def _sync_nav_buttons(self, *a):
        if not hasattr(self, "nav_buttons"):
            return
        current = self.tabs.currentIndex()
        for i in range(self.tabs.count()):
            button = self.nav_buttons.get(self.tabs.tabText(i))
            if button is not None:
                button.setChecked(i == current)

    def _show_worksheets_tab(self):
        idx = self.tabs.indexOf(self.worksheets_tab)
        if idx >= 0:
            self.tabs.setCurrentIndex(idx)

    def _show_bas_tab(self):
        for i in range(self.tabs.count()):
            if self.tabs.tabText(i) == "BAS":
                self.tabs.setCurrentIndex(i)
                return

    def _worksheet_manager_reload(self, select_bas_name=None, keep_active=False,
                                  switch_to_bas=False):
        active_name = (self.ws.bas_name
                       if (keep_active and self.ws is not None) else None)
        target = select_bas_name if select_bas_name is not None else active_name
        self._load_worksheets(select_bas_name=target, keep_active=keep_active)
        if switch_to_bas:
            self._show_bas_tab()

    def _current_worksheet(self):
        return self.ws

    def _action_button(self, name, text="", size=32):
        button = QPushButton(
            icons.action_icon(name, size, theme.colors()["text"]), text)
        self._icon_buttons.append((button, name, size))
        return button

    def _on_tab_changed(self, *a):
        self._sync_nav_buttons()
        self.sound.play("tap")

    def _open_settings(self):
        dlg = SettingsDialog(self)
        dlg.exec()

    def show_tutorial(self):
        """Replay the in-app coach-mark tour."""
        return ui_tutorial.show_tutorial(self, self.settings)

    def _maybe_show_tutorial(self):
        try:
            return ui_tutorial.maybe_show_tutorial(self, self.settings)
        except Exception as exc:                                # noqa: BLE001
            print(f"{__app_name__}: tutorial skipped: {exc}", file=sys.stderr)
            return None

    def _start_update_check(self):
        """Check GitHub releases in the background, after any tour is closed."""
        if getattr(self, "_tutorial_overlay", None) is not None:
            QTimer.singleShot(3000, self._start_update_check)
            return
        try:
            from .ui_update import check_for_updates_on_startup
            check_for_updates_on_startup(self)
        except Exception as exc:                                # noqa: BLE001
            print(f"{__app_name__}: update check skipped: {exc}", file=sys.stderr)

    def _confirm_duplicate(self, kind, data, exclude_id=None):
        if not self.ws:
            return True
        dup = self.db.find_duplicate_transaction(
            self.ws, kind, data, exclude_id=exclude_id)
        if dup is None:
            return True
        label = {"income": "income", "expenses": "expense",
                 "wages": "wage"}.get(kind, kind)
        date = str(dup.get("entry_date") or data.get("entry_date") or "").strip()
        if kind == "wages":
            name = dup.get("employee") or data.get("employee") or ""
            amount = dup.get("wage")
        elif kind == "expenses":
            name = dup.get("expense_category") or data.get("expense_category") or ""
            amount = dup.get("amount")
        else:
            name = dup.get("income_category") or data.get("income_category") or ""
            amount = dup.get("amount")
        money = f"${_f(amount):,.2f}"
        verb = "save" if exclude_id is not None else "add"
        message = (f"You've already entered this {label}:\n\n"
                   f"{date} · {name} · {money}\n\n"
                   f"Do you still want to {verb} this duplicate?")
        answer = QMessageBox.question(
            self, "Possible duplicate", message,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
        return answer == QMessageBox.StandardButton.Yes

    def _confirm_duplicate_category(self, name, category_type, exclude_rowid=None):
        if not self.ws:
            return True
        dup = self.db.find_duplicate_category(
            self.ws, name, category_type, exclude_rowid=exclude_rowid)
        if dup is None:
            return True
        ctype = str(category_type or "").strip().upper()
        message = (f'You\'ve already got a category named "{name}" ({ctype}).\n\n'
                   "Do you still want to add this duplicate?")
        answer = QMessageBox.question(
            self, "Possible duplicate", message,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
        return answer == QMessageBox.StandardButton.Yes

    def preview_layout(self, name):
        theme.set_layout(name)
        self._apply_theme()

    def preview_ui_style(self, name):
        theme.set_ui_style(name)
        self._apply_theme()

    def qt_style_name(self):
        return getattr(self, "_qt_style", "")

    def _apply_qt_style(self, name):
        name = str(name or "").strip()
        if not name:
            try:
                app = QApplication.instance()
                if app is not None and getattr(self, "_base_qt_style", None) is not None:
                    app.setStyle(self._base_qt_style)
            except Exception:
                pass
            self._qt_style = ""
            return ""
        applied = apply_qt_style(name)
        if not applied:
            try:
                app = QApplication.instance()
                if app is not None and getattr(self, "_base_qt_style", None) is not None:
                    app.setStyle(self._base_qt_style)
            except Exception:
                pass
        self._qt_style = applied
        return applied

    def apply_settings(self, layout, ui_style, qt_style, sound_enabled, cloud_auto):
        theme.set_layout(layout)
        theme.set_ui_style(ui_style)
        self.settings.setValue("layout", theme.layout_name())
        self.settings.setValue("ui_style", theme.ui_style_name())
        self._apply_qt_style(qt_style)
        self.settings.setValue("qt_style", getattr(self, "_qt_style", ""))
        self._set_sound_enabled(sound_enabled)
        self._set_cloud_auto_sync(cloud_auto, persist=False)
        self.settings.setValue("cloud_auto_sync", bool(cloud_auto))
        self.settings.sync()
        self._apply_theme()

    def _set_sound_enabled(self, enabled, persist=True):
        self.sound.set_enabled(bool(enabled))
        self.settings.setValue("sound_effects", bool(enabled))
        if persist:
            self.settings.sync()

    def _set_cloud_auto_sync(self, enabled, persist=True):
        self._cloud_auto_sync = bool(enabled)
        if persist:
            self.settings.setValue("cloud_auto_sync", self._cloud_auto_sync)
            self.settings.sync()
        if not self._cloud_auto_sync and hasattr(self, "_cloud_upload_timer"):
            self._cloud_upload_timer.stop()

    def reset_cloud_state(self):
        """Forget sync markers after disconnect or an account/client change."""
        try:
            state_file = _cloud_state_path()
            if os.path.exists(state_file):
                os.unlink(state_file)
        except OSError:
            pass

    def save_cloud_email(self, email):
        self.settings.setValue("cloud_email", email or "")
        self.settings.sync()

    def cloud_oauth_config(self):
        """App-owned Google OAuth config, with legacy QSettings fallback."""
        from . import cloud_sync
        cfg = cloud_sync.load_google_oauth_config()
        if cfg.configured:
            return cfg
        legacy_id = str(self.settings.value("cloud_client_id", "") or "").strip()
        legacy_secret = str(self.settings.value("cloud_client_secret", "") or "").strip()
        if legacy_id:
            return cloud_sync.GoogleOAuthConfig(legacy_id, legacy_secret)
        return cfg

    # ---- Google Drive sync ----------------------------------------------
    def cloud_status_info(self):
        try:
            from . import cloud_sync
        except Exception as exc:                                # noqa: BLE001
            return {"available": False, "configured": False, "connected": False,
                    "email": None,
                    "detail": "Google Drive sync is unavailable: " + str(exc)}
        try:
            client = cloud_sync.GoogleDriveClient(paths.config_dir())
            connected = bool(client.is_connected)
            configured = bool(self.cloud_oauth_config().configured)
        except Exception as exc:                                # noqa: BLE001
            return {"available": True, "configured": False, "connected": False,
                    "email": None,
                    "detail": "Google Drive status error: " + str(exc)}
        email = str(self.settings.value("cloud_email", "") or "") or None
        return {"available": True, "configured": configured,
                "connected": connected, "email": email, "detail": None}

    def cloud_disconnect(self):
        if hasattr(self, "_cloud_upload_timer"):
            self._cloud_upload_timer.stop()
        thread = getattr(self, "_cloud_upload_thread", None)
        if thread is not None and thread.isRunning():
            thread.wait(5000)
        try:
            from . import cloud_sync
            client = cloud_sync.GoogleDriveClient(paths.config_dir())
            client.disconnect()
        except Exception as exc:                                # noqa: BLE001
            return False, str(exc)
        self.reset_cloud_state()
        self.settings.remove("cloud_email")
        self.settings.sync()
        self.statusBar().showMessage("Disconnected from Google Drive", 6000)
        return True, "Disconnected from Google Drive"

    def _reopen_db_after_cloud(self, error=None):
        try:
            self.db = DataFile(self.path, read_only=False)
        except Exception as exc:                                # noqa: BLE001
            self.db = None
            if error is None:
                error = exc
        else:
            self._load_worksheets()
        return error

    def cloud_sync_now(self, manual=False):
        if self._cloud_uploading or self._cloud_syncing:
            return False, "A Google Drive sync is already running.", None
        try:
            from . import cloud_sync
        except Exception as exc:                                # noqa: BLE001
            return False, "Google Drive sync is unavailable: " + str(exc), None
        try:
            client = cloud_sync.GoogleDriveClient(paths.config_dir())
            if not client.is_connected:
                return False, "Google Drive is not connected.", None
        except Exception as exc:                                # noqa: BLE001
            return False, str(exc), None
        self._cloud_upload_timer.stop()
        self._cloud_syncing = True
        error = None
        result = None
        cancelled = False
        try:
            thread = getattr(self, "_cloud_upload_thread", None)
            if thread is not None and thread.isRunning():
                thread.wait(5000)
            try:
                self.db.close()
            except Exception:
                pass
            engine = None
            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
            try:
                engine = cloud_sync.SyncEngine(
                    client, self.path, _cloud_state_path(), paths.backups_dir())
                result = engine.sync(on_conflict="ask")
            except Exception as exc:                            # noqa: BLE001
                error = exc
            finally:
                QApplication.restoreOverrideCursor()
            if (error is None and engine is not None
                    and getattr(result, "action", "") == "conflict"):
                choice = _ask_cloud_conflict(self, result)
                if choice is None:
                    cancelled = True
                else:
                    QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
                    try:
                        result = engine.resolve_conflict(choice)
                    except Exception as exc:                    # noqa: BLE001
                        error = exc
                    finally:
                        QApplication.restoreOverrideCursor()
            error = self._reopen_db_after_cloud(error)
        finally:
            self._cloud_syncing = False
        if error is not None:
            msg = str(error)
            self.statusBar().showMessage("Google Drive sync failed: " + msg, 8000)
            return False, msg, None
        if cancelled:
            msg = (
                "Google Drive sync cancelled. Both copies and the sync state "
                "were left unchanged."
            )
            self.statusBar().showMessage(msg, 8000)
            return False, msg, None
        msg = _cloud_result_text(result)
        conflict = getattr(result, "conflict_path", None)
        self.statusBar().showMessage(msg, 8000)
        return True, msg, conflict

    def _cloud_resolve_conflict(self, choice):
        """Apply a user's conflict choice from the main thread."""
        if self._cloud_uploading or self._cloud_syncing:
            return False, "A Google Drive sync is already running.", None
        try:
            from . import cloud_sync
            client = cloud_sync.GoogleDriveClient(paths.config_dir())
            if not client.is_connected:
                return False, "Google Drive is not connected.", None
        except Exception as exc:                                # noqa: BLE001
            return False, str(exc), None
        self._cloud_upload_timer.stop()
        self._cloud_syncing = True
        error = None
        result = None
        try:
            thread = getattr(self, "_cloud_upload_thread", None)
            if thread is not None and thread.isRunning():
                thread.wait(5000)
            try:
                self.db.close()
            except Exception:
                pass
            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
            try:
                engine = cloud_sync.SyncEngine(
                    client, self.path, _cloud_state_path(), paths.backups_dir())
                result = engine.resolve_conflict(choice)
            except Exception as exc:                            # noqa: BLE001
                error = exc
            finally:
                QApplication.restoreOverrideCursor()
            error = self._reopen_db_after_cloud(error)
        finally:
            self._cloud_syncing = False
        if error is not None:
            msg = str(error)
            self.statusBar().showMessage("Google Drive sync failed: " + msg, 8000)
            return False, msg, None
        msg = _cloud_result_text(result)
        conflict = getattr(result, "conflict_path", None)
        self.statusBar().showMessage(msg, 8000)
        return True, msg, conflict

    def _mark_data_changed(self):
        if not getattr(self, "_cloud_auto_sync", True):
            return
        try:
            from . import cloud_sync
            client = cloud_sync.GoogleDriveClient(paths.config_dir())
            connected = bool(client.is_connected)
        except Exception:
            return
        if connected and hasattr(self, "_cloud_upload_timer"):
            self._cloud_upload_timer.start()

    def _cloud_upload_now(self):
        if not getattr(self, "_cloud_auto_sync", True):
            return
        if self._cloud_uploading or self._cloud_syncing:
            self._cloud_upload_pending = True
            return
        try:
            from . import cloud_sync
            client = cloud_sync.GoogleDriveClient(paths.config_dir())
            if not client.is_connected:
                return
        except Exception:
            return
        self._cloud_uploading = True
        self._cloud_upload_pending = False
        self._cloud_upload_thread = CloudUploadThread(
            self.path, _cloud_state_path(), paths.backups_dir(), self)
        self._cloud_upload_thread.done.connect(self._cloud_upload_finished)
        self._cloud_upload_thread.finished.connect(
            self._cloud_upload_thread.deleteLater)
        self._cloud_upload_thread.start()

    def _cloud_upload_finished(self, result, error):
        self._cloud_upload_thread = None
        self._cloud_uploading = False
        if error is not None:
            self.statusBar().showMessage(
                "Google Drive upload failed: " + str(error), 8000)
        elif result is not None:
            if getattr(result, "action", "") == "conflict":
                self._cloud_upload_pending = False
                choice = _ask_cloud_conflict(self, result)
                if choice is None:
                    self.statusBar().showMessage(
                        "Google Drive sync postponed. Both copies and the sync "
                        "state were left unchanged.", 8000)
                    return
                ok, msg, _conflict = self._cloud_resolve_conflict(choice)
                if not ok:
                    self.statusBar().showMessage(
                        "Google Drive sync failed: " + msg, 8000)
                return
            self.statusBar().showMessage(
                result.message or "Uploaded to Google Drive", 6000)
        if self._cloud_upload_pending:
            self._cloud_upload_pending = False
            if self._cloud_auto_sync:
                self._cloud_upload_timer.start()

    def closeEvent(self, event):
        if hasattr(self, "_cloud_upload_timer"):
            self._cloud_upload_timer.stop()
        thread = getattr(self, "_cloud_upload_thread", None)
        if thread is not None and thread.isRunning():
            thread.wait(3000)
        super().closeEvent(event)

    def _toggle_theme(self):
        name = theme.toggle_name()
        theme.set_theme(name)
        self.settings.setValue("theme", name)
        self.settings.sync()
        self._apply_theme()

    def _apply_theme(self):
        c = theme.colors()
        m = theme.metrics()
        self.setStyleSheet(app_stylesheet())
        self.tabs.setIconSize(QSize(m["tab_icon"], m["tab_icon"]))
        icon_size = max(16, int(m["tab_icon"]))
        for button in getattr(self, "nav_buttons", {}).values():
            button.setIconSize(QSize(icon_size, icon_size))
        for kind, (table, _cols) in self.tables.items():
            table.setStyleSheet(table_style(kind))
        for ctype, table in self.cat_tables.items():
            table.setStyleSheet(table_style(self.cat_palette[ctype]))
        self.bas_table.setStyleSheet(table_style("bas"))
        self.report_table.setStyleSheet(table_style("reports"))
        for label, key in self.banners:
            label.setStyleSheet(banner_style(key, size=13 if key in
                                             ("income_head", "expenses_head",
                                              "wages_head") else 15))
        for button, name, size in self._icon_buttons:
            button.setIcon(icons.action_icon(name, size, c["text"]))
        self.theme_btn.setIcon(icons.theme_toggle_icon(c["text"]))
        self.theme_btn.setToolTip(
            "Switch to light mode" if theme.is_dark() else "Switch to dark mode")
        pad = m["page_margin"]
        for area in self.findChildren(QScrollArea):
            content = area.widget()
            if content is not None and content.layout() is not None:
                content.layout().setContentsMargins(pad, pad, pad, pad)
        if hasattr(self, "calc_tab"):
            self.calc_tab.apply_theme()
        if hasattr(self, "health_tab"):
            self.health_tab.apply_theme()
        if hasattr(self, "worksheets_tab"):
            self.worksheets_tab.apply_theme()
        overlay = getattr(self, "_tutorial_overlay", None)
        if overlay is not None:
            try:
                overlay.apply_theme()
            except RuntimeError:
                self._tutorial_overlay = None
        self.update()

    def _make_watermark(self):
        return FancyText(__app_name__)

    # ---- categories tab --------------------------------------------------
    def _build_categories_tab(self):
        page, _content, v = scroll_page()
        banner = QLabel("CATEGORIES")
        banner.setStyleSheet(banner_style("categories_head"))
        self.banners.append((banner, "categories_head"))
        v.addWidget(banner)

        body = QHBoxLayout()

        # left: new / edit panel
        panel = QWidget()
        panel.setMinimumWidth(240)
        panel.setMaximumWidth(340)
        panel.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        pv = QVBoxLayout(panel)
        pv.setContentsMargins(0, 0, 8, 0)
        self.cat_title = QLabel("New")
        self.cat_title.setObjectName("sectionTitle")
        pv.addWidget(self.cat_title)
        self.cat_sub = QLabel("Add a new category or employee")
        self.cat_sub.setWordWrap(True)
        pv.addWidget(self.cat_sub)

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        self.cat_type = QComboBox()
        self.cat_type.addItems(["Income", "Expense", "Employee"])
        form.addRow("Category Type", self.cat_type)
        self.cat_name = QLineEdit()
        self.cat_name_lbl = QLabel("Category Name")
        form.addRow(self.cat_name_lbl, self.cat_name)
        self.cat_buse = QSpinBox()
        self.cat_buse.setRange(0, 100)
        self.cat_buse.setSuffix(" %")
        self.cat_buse.setValue(100)
        self.cat_buse_lbl = QLabel("Business Use %")
        form.addRow(self.cat_buse_lbl, self.cat_buse)
        self.cat_gst = QCheckBox("Includes GST")
        self.cat_gst.setChecked(True)
        form.addRow("", self.cat_gst)
        self.cat_capital = QCheckBox("Capital Expense")
        form.addRow("", self.cat_capital)
        self.cat_super = QDoubleSpinBox()
        self.cat_super.setRange(0, 100)
        self.cat_super.setDecimals(1)
        self.cat_super.setSuffix(" %")
        self.cat_super_lbl = QLabel("Super %")
        form.addRow(self.cat_super_lbl, self.cat_super)
        pv.addLayout(form)

        btns = QHBoxLayout()
        self.cat_cancel = self._action_button("cancel", "Cancel")
        self.cat_save = self._action_button("save", "Update")
        btns.addWidget(self.cat_cancel)
        btns.addWidget(self.cat_save)
        pv.addLayout(btns)
        self.cat_delete = self._action_button("delete", "Delete Category")
        pv.addWidget(self.cat_delete)
        pv.addStretch(1)
        body.addWidget(panel)

        # three colour-coded tables
        specs = [
            ("INCOME", "income", "INCOME CATEGORIES",
             ["Business Income Categories", "GST"]),
            ("EXPENSE", "expenses", "EXPENSE CATEGORIES",
             ["Expense Categories", "GST", "Bus %", "Capital"]),
            ("EMPLOYEE", "wages", "EMPLOYEES", ["Employee Name", "Super %"]),
        ]
        self.cat_palette = {}
        for ctype, pkey, heading, cols in specs:
            self.cat_palette[ctype] = pkey
            col = QVBoxLayout()
            lbl = QLabel(heading)
            lbl.setStyleSheet(banner_style(pkey + "_head", size=13))
            self.banners.append((lbl, pkey + "_head"))
            col.addWidget(lbl)
            t = QTableWidget(0, len(cols))
            t.setHorizontalHeaderLabels(cols)
            t.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
            t.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
            t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
            t.setAlternatingRowColors(True)
            t.setStyleSheet(table_style(pkey))
            t.verticalHeader().setVisible(False)
            t.horizontalHeader().setStretchLastSection(False)
            t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
            t.installEventFilter(self)
            t.itemSelectionChanged.connect(lambda c=ctype: self._cat_selected(c))
            col.addWidget(t, 1)
            body.addLayout(col, 1)
            self.cat_tables[ctype] = t

        v.addLayout(body, 1)
        self.cat_type.currentTextChanged.connect(lambda _t: self._cat_type_changed())
        self.cat_capital.toggled.connect(self._cat_capital_toggled)
        self.cat_cancel.clicked.connect(self._cat_new_mode)
        self.cat_save.clicked.connect(self._cat_save)
        self.cat_delete.clicked.connect(self._cat_delete)
        self.tabs.addTab(page, icons.tab_icon("categories"), "Categories")
        self._cat_new_mode()

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.Resize:
            for t in getattr(self, "cat_tables", {}).values():
                if t is obj:
                    self._fit_category_table(t)
                    break
        return super().eventFilter(obj, event)

    def _fit_category_table(self, t):
        """Name column takes the remaining width; Yes/No columns stay compact."""
        if t is None or t.columnCount() < 2:
            return
        hdr = t.horizontalHeader()
        compact = []
        for ci in range(1, t.columnCount()):
            try:
                head_w = hdr.sectionSizeHint(ci)
            except Exception:
                head_w = 0
            compact.append(max(t.sizeHintForColumn(ci), head_w) + 12)
        try:
            head0 = hdr.sectionSizeHint(0)
        except Exception:
            head0 = 0
        first_min = max(t.sizeHintForColumn(0), head0) + 16
        avail = t.viewport().width() - sum(compact) - 2
        for i, ci in enumerate(range(1, t.columnCount())):
            t.setColumnWidth(ci, compact[i])
        t.setColumnWidth(0, max(first_min, avail))

    def _cat_ctype(self):
        return {"Income": "INCOME", "Expense": "EXPENSE",
                "Employee": "EMPLOYEE"}.get(self.cat_type.currentText(), "INCOME")

    def _cat_type_changed(self, *a):
        ct = self._cat_ctype()
        is_emp = ct == "EMPLOYEE"
        is_exp = ct == "EXPENSE"
        self.cat_name_lbl.setVisible(True)
        self.cat_name.setVisible(True)
        self.cat_name_lbl.setText("Employee Name" if is_emp else "Category Name")
        self.cat_buse_lbl.setVisible(is_exp)
        self.cat_buse.setVisible(is_exp)
        self.cat_gst.setVisible(not is_emp)
        self.cat_capital.setVisible(is_exp)
        self.cat_super_lbl.setVisible(is_emp)
        self.cat_super.setVisible(is_emp)

    def _cat_capital_toggled(self, checked):
        if self._cat_ctype() != "EXPENSE":
            return
        t = self.cat_tables.get("EXPENSE")
        if t is None:
            return
        row = t.currentRow()
        if row < 0:
            return
        item = t.item(row, 3)
        if item is not None:
            item.setText("Yes" if checked else "No")

    def _cat_new_mode(self, *a):
        self.cat_edit_id = None
        self.cat_title.setText("New")
        self.cat_sub.setText("Add a new category or employee")
        self.cat_name.clear()
        self.cat_gst.setChecked(True)
        self.cat_buse.setValue(100)
        self.cat_capital.setChecked(False)
        self.cat_super.setValue(0.0)
        self.cat_save.setText("Save")
        self.cat_delete.setEnabled(False)
        for t in self.cat_tables.values():
            t.blockSignals(True)
            t.clearSelection()
            t.blockSignals(False)
        self._cat_type_changed()

    def _cat_selected(self, ctype):
        if not self.ws:
            return
        t = self.cat_tables.get(ctype)
        if t is None:
            return
        row = t.currentRow()
        if row < 0:
            return
        item = t.item(row, 0)
        if item is None:
            return
        cid = item.data(Qt.ItemDataRole.UserRole)
        rows = self.db.transactions(self.ws, "categories")
        data = next((c for c in rows if c.get("_rowid") == cid), None)
        if data is None:
            return
        for k, tt in self.cat_tables.items():
            if k != ctype:
                tt.blockSignals(True)
                tt.clearSelection()
                tt.blockSignals(False)
        self.cat_edit_id = cid
        ct = (data.get("category_type") or "INCOME").upper()
        self.cat_type.setCurrentText({"INCOME": "Income", "EXPENSE": "Expense",
                                      "EMPLOYEE": "Employee"}.get(ct, "Income"))
        self._cat_type_changed()
        self.cat_title.setText("Edit")
        self.cat_sub.setText({"INCOME": "Edit this income category",
                              "EXPENSE": "Edit this expense category",
                              "EMPLOYEE": "Edit this employee"}.get(ct, "Edit"))
        self.cat_name.setText(data.get("category") or "")
        self.cat_gst.setChecked(str(data.get("includes_gst") or "").lower().startswith("y"))
        self.cat_buse.setValue(int(_f(data.get("business_use"), 100)))
        self.cat_capital.setChecked(str(data.get("capital") or "").lower().startswith("y"))
        self.cat_super.setValue(_f(data.get("super_percent"), 0.0))
        self.cat_save.setText("Update")
        self.cat_delete.setEnabled(True)

    def _cat_save(self):
        if not self.ws:
            return
        ct = self._cat_ctype()
        name = self.cat_name.text().strip()
        if not name:
            QMessageBox.information(self, "Category", "Enter a name.")
            return
        data = {"category": name, "category_type": ct}
        if ct == "EMPLOYEE":
            data["super_percent"] = self.cat_super.value()
            data["includes_gst"] = None
            data["business_use"] = None
            data["capital"] = None
        else:
            data["includes_gst"] = "Yes" if self.cat_gst.isChecked() else "No"
            data["super_percent"] = None
            if ct == "EXPENSE":
                data["business_use"] = self.cat_buse.value()
                data["capital"] = "Yes" if self.cat_capital.isChecked() else "No"
            else:
                data["business_use"] = None
                data["capital"] = None
        if not self._confirm_duplicate_category(
                name, ct, exclude_rowid=self.cat_edit_id):
            return
        try:
            if self.cat_edit_id is not None:
                n = self.db.update_category(self.ws, self.cat_edit_id, data)
                msg = (f"Category updated ({n} transaction{'s' if n != 1 else ''} renamed)"
                       if n else "Category updated")
            else:
                self.db.add_category(self.ws, data)
                msg = "Category added"
        except Exception as e:
            QMessageBox.critical(self, "Category", str(e))
            return
        self._refresh_categories()
        self._refresh_entry_categories()
        self._refresh_table()
        self._refresh_bas()
        self._cat_new_mode()
        self.statusBar().showMessage(msg)
        self.sound.play("success")
        self._mark_data_changed()

    def _cat_delete(self):
        if self.cat_edit_id is None or not self.ws:
            return
        if QMessageBox.question(self, "Delete", "Delete this category?") != QMessageBox.StandardButton.Yes:
            return
        try:
            self.db.delete_category(self.ws, self.cat_edit_id)
        except Exception as e:
            QMessageBox.critical(self, "Category", str(e))
            return
        self._refresh_categories()
        self._refresh_entry_categories()
        self._refresh_table()
        self._refresh_bas()
        self._cat_new_mode()
        self.statusBar().showMessage("Category deleted")
        self.sound.play("delete")
        self._mark_data_changed()

    def _refresh_categories(self):
        if not self.ws:
            for t in self.cat_tables.values():
                t.blockSignals(True)
                t.setRowCount(0)
                t.clearSelection()
                t.setCurrentItem(None)
                t.blockSignals(False)
            return
        rows = self.db.transactions(self.ws, "categories")
        for ct, t in self.cat_tables.items():
            items = [c for c in rows if (c.get("category_type") or "").upper() == ct]
            t.blockSignals(True)
            t.setRowCount(0)
            for c in items:
                i = t.rowCount()
                t.insertRow(i)
                if ct == "EMPLOYEE":
                    sp = c.get("super_percent")
                    vals = [c.get("category") or "",
                            "" if sp is None else f"{_f(sp):g}%"]
                elif ct == "INCOME":
                    vals = [c.get("category") or "", str(c.get("includes_gst") or "")]
                else:
                    bu = c.get("business_use")
                    vals = [c.get("category") or "", str(c.get("includes_gst") or ""),
                            "" if bu is None else f"{_f(bu):g}%",
                            str(c.get("capital") or "No")]
                for j, val in enumerate(vals):
                    it = QTableWidgetItem(str(val))
                    if j == 0:
                        it.setData(Qt.ItemDataRole.UserRole, c.get("_rowid"))
                    t.setItem(i, j, it)
            t.blockSignals(False)
            self._fit_category_table(t)

    # ---- reports tab -----------------------------------------------------
    def _build_reports_tab(self):
        page, _content, v = scroll_page()
        body = QHBoxLayout()

        panel = QWidget()
        panel.setMinimumWidth(240)
        panel.setMaximumWidth(340)
        panel.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        pv = QVBoxLayout(panel)
        pv.setContentsMargins(0, 0, 8, 0)
        title = QLabel("Choose a Report to Run")
        title.setObjectName("sectionTitle")
        pv.addWidget(title)
        self.report_kind_buttons = {}
        for kind, label in [("income", "Income"), ("expenses", "Expenses"),
                            ("wages", "Wages"), ("super", "Superannuation"),
                            ("pl", "Profit and Loss"),
                            ("income_transactions", "Income Transactions"),
                            ("expenses_transactions", "Expenses Transactions"),
                            ("wages_transactions", "Wages Transactions")]:
            b = QPushButton(label)
            b.setCheckable(True)
            b.clicked.connect(lambda _c=False, k=kind: self._set_report_kind(k))
            pv.addWidget(b)
            self.report_kind_buttons[kind] = b

        opt = QLabel("Options")
        opt.setObjectName("sectionTitle")
        pv.addWidget(opt)
        prow = QHBoxLayout()
        self.report_period_group = QButtonGroup(self)
        self.report_period_buttons = {}
        for key, label in [("monthly", "Monthly"), ("quarterly", "Quarterly"),
                           ("annual", "Annual")]:
            b = QPushButton(label)
            b.setCheckable(True)
            self.report_period_group.addButton(b)
            b.clicked.connect(lambda _c=False, k=key: self._set_report_period(k))
            prow.addWidget(b)
            self.report_period_buttons[key] = b
        pv.addLayout(prow)

        mrow = QHBoxLayout()
        self.report_mode_group = QButtonGroup(self)
        self.report_mode_buttons = {}
        for key in ("inc", "ex", "gst"):
            b = QPushButton("Inc. GST")
            b.setCheckable(True)
            self.report_mode_group.addButton(b)
            b.clicked.connect(lambda _c=False, k=key: self._set_report_mode(k))
            mrow.addWidget(b)
            self.report_mode_buttons[key] = b
        pv.addLayout(mrow)

        self.pl_period_label = QLabel("Choose a time period...")
        self.pl_period = QComboBox()
        self.pl_period.addItems(["Full year", "Jul-Sep", "Oct-Dec", "Jan-Mar", "Apr-Jun"])
        self.pl_period.currentIndexChanged.connect(self._refresh_report)
        pv.addWidget(self.pl_period_label)
        pv.addWidget(self.pl_period)
        pv.addStretch(1)
        body.addWidget(panel)

        right = QVBoxLayout()
        header = QHBoxLayout()
        self.report_title = QLabel("")
        self.report_title.setStyleSheet(banner_style("reports_head", size=15))
        self.banners.append((self.report_title, "reports_head"))
        self.report_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.report_title.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        header.addWidget(self.report_title, 1)
        self.export_btn = self._action_button("exportall", "Export")
        self.export_btn.setToolTip("Export this report as PDF, CSV or HTML")
        self.export_btn.clicked.connect(self._report_export_menu)
        header.addWidget(self.export_btn, 0, Qt.AlignmentFlag.AlignTop)
        self.full_export_btn = self._action_button("exportall", "Full export")
        self.full_export_btn.setToolTip(
            "Export all income, expense and wage transactions as PDF or CSV")
        self.full_export_btn.clicked.connect(self._full_export_menu)
        header.addWidget(self.full_export_btn, 0, Qt.AlignmentFlag.AlignTop)
        right.addLayout(header)
        self.report_table = QTableWidget(0, 1)
        self.report_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.report_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.report_table.setAlternatingRowColors(True)
        self.report_table.setStyleSheet(table_style("reports"))
        self.report_table.verticalHeader().setVisible(False)
        self.report_table.horizontalHeader().setStretchLastSection(True)
        right.addWidget(self.report_table, 1)
        body.addLayout(right, 1)
        v.addLayout(body)
        self.tabs.addTab(page, icons.tab_icon("reports"), "Reports")
        self._sync_report_buttons()

    def _set_report_kind(self, kind):
        self.report_kind = kind
        if kind == "pl":
            self.report_mode = "ex"
        self._sync_report_buttons()
        self._refresh_report()

    def _set_report_period(self, period):
        self.report_period = period
        self._sync_report_buttons()
        self._refresh_report()

    def _set_report_mode(self, mode):
        self.report_mode = mode
        self._sync_report_buttons()
        self._refresh_report()

    def _sync_report_buttons(self):
        for k, b in self.report_kind_buttons.items():
            b.setChecked(k == self.report_kind)
        for k, b in self.report_period_buttons.items():
            b.setChecked(k == self.report_period)
        labels = {"inc": "Inc. GST", "ex": "Ex. GST", "gst": "GST"}
        if self.report_kind == "wages":
            labels = {"inc": "Inc. Tax", "ex": "Ex. Tax", "gst": "Tax"}
        for k, b in self.report_mode_buttons.items():
            b.setText(labels[k])
            b.setChecked(k == self.report_mode)
            b.setEnabled(self.report_kind != "super")
        is_pl = self.report_kind == "pl"
        is_detail = self.report_kind in reports.DETAIL_REPORT_KINDS
        self.pl_period_label.setVisible(is_pl or is_detail)
        self.pl_period.setVisible(is_pl or is_detail)

    def _report_period_quarter(self):
        i = self.pl_period.currentIndex()
        if i <= 0:
            return None
        label = self.pl_period.currentText()
        for q in (1, 2, 3, 4):
            if label in (bas_mod.QUARTERS[q], reports.QUARTERS[q - 1]):
                return q
        return None

    def _refresh_report(self, *a):
        if not self.ws:
            self.report_data = None
            if hasattr(self, "report_title"):
                self.report_title.setText("No worksheet open")
            if hasattr(self, "report_table"):
                self.report_table.setRowCount(0)
                self.report_table.clearSelection()
            return
        kind, period, mode = self.report_kind, self.report_period, self.report_mode
        pl_period = None
        if kind == "pl" or kind in reports.DETAIL_REPORT_KINDS:
            i = self.pl_period.currentIndex()
            pl_period = None if i <= 0 else self.pl_period.currentText()
        if kind == "pl":
            mode = "ex"
        income = self.db.transactions(self.ws, "income")
        expenses = self.db.transactions(self.ws, "expenses")
        wages = self.db.transactions(self.ws, "wages")
        categories = self.db.transactions(self.ws, "categories")
        if kind in reports.DETAIL_REPORT_KINDS:
            base = reports.DETAIL_REPORT_KINDS[kind]
            q = self._report_period_quarter()
            rows = {"income": income, "expenses": expenses, "wages": wages}[base]
            rows = reports.period_rows(rows, self.ws.tax_year, q)
            period_label = bas_mod.QUARTERS[q] if q else None
            rep = reports.build_detail_report(base, rows, self.ws.tax_year,
                                              title_suffix=period_label)
        else:
            rep = reports.build_report(
                kind, mode, period, self.ws.tax_year,
                income, expenses, wages, categories,
                pl_period=pl_period)
        self.report_data = rep
        self.report_title.setText(rep["title"])
        t = self.report_table
        t.setColumnCount(len(rep["headers"]))
        t.setHorizontalHeaderLabels(rep["headers"])
        t.setRowCount(0)
        right_cols = rep.get("right_cols")
        if right_cols is None:
            right_cols = set(range(1, len(rep["headers"])))
        for ri, row in enumerate(rep["rows"]):
            t.insertRow(ri)
            for ci, val in enumerate(row):
                it = QTableWidgetItem(str(val))
                if ci in right_cols:
                    it.setTextAlignment(int(Qt.AlignmentFlag.AlignRight |
                                            Qt.AlignmentFlag.AlignVCenter))
                if ri in rep.get("bold_rows", set()):
                    f = it.font()
                    f.setBold(True)
                    it.setFont(f)
                t.setItem(ri, ci, it)
        if t.columnCount() > 1:
            if rep.get("detail"):
                for ci in range(t.columnCount()):
                    t.horizontalHeader().setSectionResizeMode(
                        ci, QHeaderView.ResizeMode.ResizeToContents)
                t.horizontalHeader().setSectionResizeMode(
                    t.columnCount() - 1, QHeaderView.ResizeMode.Stretch)
            else:
                t.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
                for ci in range(1, t.columnCount()):
                    t.horizontalHeader().setSectionResizeMode(
                        ci, QHeaderView.ResizeMode.ResizeToContents)

    def _report_export_menu(self):
        if not self.ws or not hasattr(self, "report_data"):
            return
        menu = QMenu(self)
        a_pdf = menu.addAction("Export as PDF...")
        a_csv = menu.addAction("Export as CSV...")
        a_html = menu.addAction("Export as HTML...")
        pos = self.export_btn.mapToGlobal(self.export_btn.rect().bottomLeft())
        chosen = menu.exec(pos)
        if chosen == a_pdf:
            self._export_report_pdf()
        elif chosen == a_csv:
            self._export_report_csv()
        elif chosen == a_html:
            self._export_report_html()

    def _export_report_html(self):
        if not self.ws or not hasattr(self, "report_data"):
            return
        rep = self.report_data
        safe = rep["title"].replace(" ", "_").replace("/", "_")
        path = self._asksave(f"{self.ws.fy}_{safe}.html", "HTML (*.html)")
        if not path:
            return
        with open(path, "w", encoding="utf-8") as f:
            f.write(reports.report_html(
                rep["title"],
                f"{self.ws.business_name}  ABN {self.ws.abn}  FY {self.ws.fy}",
                rep["headers"], rep["rows"], rep.get("bold_rows"),
                right_cols=rep.get("right_cols")))
        self.statusBar().showMessage("Wrote " + path)

    def _export_report_pdf(self):
        if not self.ws or not hasattr(self, "report_data"):
            return
        rep = self.report_data
        safe = rep["title"].replace(" ", "_").replace("/", "_")
        path = self._asksave(f"{self.ws.fy}_{safe}.pdf", "PDF (*.pdf)")
        if not path:
            return
        if not path.lower().endswith(".pdf"):
            path += ".pdf"
        if rep.get("detail"):
            pdf_mod.detail_pdf(
                rep["title"],
                [self.ws.business_name, f"ABN: {self.ws.abn or 'n/a'}"],
                rep["headers"], rep["rows"], path,
                rep["widths"], right_cols=rep.get("right_cols"),
                bold_rows=rep.get("bold_rows"),
                note="Generated from your own .qbs data. Not financial advice.")
        else:
            widths = [28] + [12] * max(0, len(rep["headers"]) - 1)
            pdf_mod.table_pdf(rep["title"],
                              f"{self.ws.business_name}  ABN {self.ws.abn}  FY {self.ws.fy}",
                              rep["headers"], rep["rows"], path, widths,
                              right_cols=set(range(1, len(rep["headers"]))),
                              note="Generated from your own .qbs data. Not financial advice.")
        self.statusBar().showMessage("Wrote " + path)

    def _export_report_csv(self):
        if not self.ws or not hasattr(self, "report_data"):
            return
        import csv
        rep = self.report_data
        safe = rep["title"].replace(" ", "_").replace("/", "_")
        path = self._asksave(f"{self.ws.fy}_{safe}.csv", "CSV (*.csv)")
        if not path:
            return
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(rep["headers"])
            for row in rep["rows"]:
                w.writerow(row)
        self.statusBar().showMessage("Wrote " + path)

    def _full_export_sections(self):
        return reports.build_full_export(
            self.db.transactions(self.ws, "income"),
            self.db.transactions(self.ws, "expenses"),
            self.db.transactions(self.ws, "wages"),
            self.ws.tax_year, self._report_period_quarter())

    def _full_export_menu(self):
        if not self.ws:
            return
        menu = QMenu(self)
        a_pdf = menu.addAction("Full export as PDF...")
        a_csv = menu.addAction("Full export as CSV...")
        pos = self.full_export_btn.mapToGlobal(self.full_export_btn.rect().bottomLeft())
        chosen = menu.exec(pos)
        if chosen == a_pdf:
            self._export_full_pdf()
        elif chosen == a_csv:
            self._export_full_csv()

    def _export_full_pdf(self):
        if not self.ws:
            return
        ws = self.ws
        sections = self._full_export_sections()
        q = self._report_period_quarter()
        suffix = f"_{bas_mod.QUARTERS[q].split()[0]}" if q else ""
        path = self._asksave(f"{ws.fy}_full_export{suffix}.pdf", "PDF (*.pdf)")
        if not path:
            return
        if not path.lower().endswith(".pdf"):
            path += ".pdf"
        pdf_mod.sections_pdf(
            sections, path,
            doc_title=f"OpenAusBAS Full Export {ws.fy}",
            subtitle=[ws.business_name, f"ABN: {ws.abn or 'n/a'}"],
            note="Generated from your own .qbs data. Not financial advice.")
        self.statusBar().showMessage("Wrote " + path)

    def _export_full_csv(self):
        if not self.ws:
            return
        ws = self.ws
        sections = self._full_export_sections()
        q = self._report_period_quarter()
        suffix = f"_{bas_mod.QUARTERS[q].split()[0]}" if q else ""
        path = self._asksave(f"{ws.fy}_full_export{suffix}.csv", "CSV (*.csv)")
        if not path:
            return
        with open(path, "w", newline="", encoding="utf-8") as f:
            f.write(reports.sections_csv(sections, business_name=ws.business_name,
                                         abn=ws.abn))
        self.statusBar().showMessage("Wrote " + path)

    # ---- inline new-transaction panels ----------------------------------
    def _make_entry_panel(self, kind):
        box = QWidget()
        box.setMinimumWidth(248)
        box.setMaximumWidth(336)
        box.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        v = QVBoxLayout(box)
        v.setContentsMargins(0, 0, 8, 0)
        title = QLabel("New")
        title.setObjectName("sectionTitle")
        v.addWidget(title)
        sub = QLabel("Enter a new Income Transaction" if kind == "income"
                     else "Enter a new Expense Transaction")
        v.addWidget(sub)

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        d = {}

        d["date"] = QDateEdit(calendarPopup=True)
        d["date"].setDisplayFormat("dd/MM/yyyy")
        d["date"].setDate(QDate.currentDate())
        form.addRow("Date", d["date"])

        d["category"] = QComboBox()
        form.addRow("Category", d["category"])

        d["type"] = QComboBox()
        d["type"].addItems(INCOME_TYPES if kind == "income" else EXPENSE_TYPES)
        form.addRow("Type", d["type"])

        d["total"] = QDoubleSpinBox()
        d["total"].setRange(0, 99999999.99)
        d["total"].setDecimals(2)
        d["total"].setGroupSeparatorShown(True)
        form.addRow("Total", d["total"])

        if kind == "income":
            d["gst"] = QLineEdit()
            d["gst"].setReadOnly(True)
            d["gst"].setAlignment(Qt.AlignmentFlag.AlignRight)
            form.addRow("GST", d["gst"])
            d["nett"] = QLabel("")
            d["nett"].setObjectName("muted")
            form.addRow("Net GST", d["nett"])
        else:
            d["includes_gst"] = QCheckBox("Includes GST")
            d["includes_gst"].setChecked(True)
            form.addRow("", d["includes_gst"])
            d["buse"] = QSpinBox()
            d["buse"].setRange(0, 100)
            d["buse"].setSuffix(" %")
            d["buse"].setValue(100)
            form.addRow("Business Use", d["buse"])
            d["preview"] = QLabel("")
            d["preview"].setObjectName("muted")
            d["preview"].setWordWrap(True)
            form.addRow("", d["preview"])

        d["notes"] = QLineEdit()
        form.addRow("Notes", d["notes"])

        d["repeat"] = QComboBox()
        d["repeat"].addItems(["Never", "Daily", "Weekly", "Monthly"])
        form.addRow("Repeats", d["repeat"])
        d["every"] = QSpinBox()
        d["every"].setRange(1, 365)
        d["every"].setValue(1)
        d["every"].setEnabled(False)
        form.addRow("Repeats Every", d["every"])
        d["until"] = QDateEdit(calendarPopup=True)
        d["until"].setDisplayFormat("dd/MM/yyyy")
        d["until"].setDate(QDate.currentDate().addMonths(1))
        d["until"].setEnabled(False)
        form.addRow("Repeats Until", d["until"])
        v.addLayout(form)

        btns = QHBoxLayout()
        clear = self._action_button("cancel", "Clear")
        add = self._action_button("add", "Add")
        btns.addWidget(clear)
        btns.addWidget(add)
        v.addLayout(btns)
        v.addStretch(1)
        self.entries[kind] = d

        def on_repeat():
            on = d["repeat"].currentText() != "Never"
            d["every"].setEnabled(on)
            d["until"].setEnabled(on)

        def recalc():
            if not self.ws:
                return
            rate = DataFile._gst_rate(self.ws) if self.ws else 0.10
            if kind == "income":
                f = DataFile.derive_income(d["total"].value(), d["type"].currentText(),
                                           gst_rate=rate)
                d["gst"].setText(f"${f['gst']:,.2f}")
                d["nett"].setText(f"${f['nett_gst']:,.2f}")
            else:
                total = d["total"].value()
                t = d["type"].currentText()
                buse = d["buse"].value()
                if d["includes_gst"].isChecked():
                    f = DataFile.derive_expense(total, buse, t, gst_rate=rate)
                    gst = f["gst"]
                    nett = f["nett_gst"]
                    bcost = f["business_amount"]
                else:
                    no_gst = ("gst-free" in t.lower()) or ("gst free" in t.lower())
                    gst = 0.0 if no_gst else round(total * rate, 2)
                    nett = total
                    bcost = round((total + gst) * buse / 100.0, 2)
                d["preview"].setText(f"GST ${gst:,.2f}   Net ${nett:,.2f}   Business ${bcost:,.2f}")

        def on_cat():
            if kind != "expenses" or not self.ws:
                return
            name = d["category"].currentText()
            for c in self.db.transactions(self.ws, "categories"):
                if c.get("category") == name and c.get("business_use") is not None:
                    d["buse"].setValue(int(_f(c["business_use"], 100)))
                    break

        def on_clear():
            d["total"].setValue(0.0)
            d["notes"].clear()
            d["repeat"].setCurrentText("Never")

        def on_add():
            if not self.ws:
                return
            if not d["category"].currentText().strip():
                QMessageBox.information(self, "Add", "Choose a category first.")
                return
            dates = self._panel_dates(d)
            added = 0
            skipped = 0
            try:
                for ds in dates:
                    if kind == "income":
                        data = {"entry_date": ds,
                                "income_category": d["category"].currentText(),
                                "income_type": d["type"].currentText(),
                                "amount": d["total"].value(),
                                "notes": d["notes"].text()}
                    else:
                        data = self._expense_from_panel(d, ds)
                    if not self._confirm_duplicate(kind, data):
                        skipped += 1
                        continue
                    self.db.add_transaction(self.ws, kind, data)
                    added += 1
            except Exception as e:
                QMessageBox.critical(self, "Add", str(e))
                return
            if added:
                self._refresh_table()
                self._refresh_bas()
                if skipped:
                    msg = (f"Added {added} {kind} transaction"
                           f"{'s' if added != 1 else ''} ({skipped} duplicate"
                           f"{'s' if skipped != 1 else ''} skipped)")
                else:
                    msg = (f"Added {added} {kind} transaction"
                           f"{'s' if added != 1 else ''}")
                self.statusBar().showMessage(msg)
                self.sound.play("success")
                self._mark_data_changed()
            else:
                self.statusBar().showMessage(
                    "No transactions added (duplicates skipped)" if skipped
                    else "No transactions added")
            d["total"].setValue(0.0)
            d["notes"].clear()

        d["repeat"].currentTextChanged.connect(on_repeat)
        d["total"].valueChanged.connect(recalc)
        d["type"].currentTextChanged.connect(recalc)
        if kind == "income":
            pass
        else:
            d["includes_gst"].toggled.connect(recalc)
            d["buse"].valueChanged.connect(recalc)
            d["category"].currentTextChanged.connect(on_cat)
        clear.clicked.connect(on_clear)
        add.clicked.connect(on_add)
        d["_recalc"] = recalc
        d["_add"] = on_add
        d["_clear"] = on_clear
        recalc()
        return box

    def _panel_dates(self, d):
        mode = d["repeat"].currentText()
        start = d["date"].date()
        if mode == "Never":
            return [start.toString("yyyy-MM-dd")]
        until = d["until"].date()
        every = max(1, d["every"].value())
        out, cur = [], start
        for _ in range(500):
            if cur > until:
                break
            out.append(cur.toString("yyyy-MM-dd"))
            if mode == "Daily":
                cur = cur.addDays(every)
            elif mode == "Weekly":
                cur = cur.addDays(7 * every)
            else:
                cur = cur.addMonths(every)
        return out or [start.toString("yyyy-MM-dd")]

    def _expense_from_panel(self, d, ds):
        total = d["total"].value()
        t = d["type"].currentText()
        buse = d["buse"].value()
        if d["includes_gst"].isChecked():
            amount = total
        else:
            no_gst = ("gst-free" in t.lower()) or ("gst free" in t.lower())
            rate = DataFile._gst_rate(self.ws) if self.ws else 0.10
            gst = 0.0 if no_gst else round(total * rate, 2)
            amount = round(total + gst, 2)
        return {"entry_date": ds, "expense_category": d["category"].currentText(),
                "expense_type": t, "amount": amount, "business_use": buse,
                "notes": d["notes"].text()}

    def _refresh_entry_categories(self):
        if not self.ws:
            for kind in ("income", "expenses"):
                d = self.entries.get(kind)
                if not d:
                    continue
                cb = d.get("category")
                if cb is not None:
                    cb.blockSignals(True)
                    cb.clear()
                    cb.blockSignals(False)
            return
        cats = self.db.transactions(self.ws, "categories")
        inc = [c.get("category") for c in cats
               if (c.get("category_type") or "").upper() == "INCOME" and c.get("category")]
        exp = [c.get("category") for c in cats
               if (c.get("category_type") or "").upper() == "EXPENSE" and c.get("category")]
        for kind, names in (("income", inc), ("expenses", exp)):
            d = self.entries.get(kind)
            if not d:
                continue
            cb = d["category"]
            cur = cb.currentText()
            cb.blockSignals(True)
            cb.clear()
            cb.addItems(names)
            if cur and cur in names:
                cb.setCurrentText(cur)
            cb.blockSignals(False)
            if "_recalc" in d:
                d["_recalc"]()

    # ---- data -----------------------------------------------------------
    def _clear_table_selection(self, table):
        if table is None:
            return
        table.clearSelection()
        table.setCurrentItem(None)

    def _set_calc_load_enabled(self, enabled):
        if not hasattr(self, "calc_tab"):
            return
        for button in self.calc_tab.findChildren(QPushButton):
            if button.text() == "Load from worksheet":
                button.setEnabled(bool(enabled))
                break

    def _clear_worksheet_views(self):
        """Empty every worksheet-dependent view when no worksheet is open."""
        for table, _cols in self.tables.values():
            table.blockSignals(True)
            table.setRowCount(0)
            self._clear_table_selection(table)
            table.blockSignals(False)
        for table in self.cat_tables.values():
            table.blockSignals(True)
            table.setRowCount(0)
            self._clear_table_selection(table)
            table.blockSignals(False)
        self.cat_edit_id = None
        if hasattr(self, "cat_title"):
            self._cat_new_mode()
        self.bas_table.setRowCount(0)
        if hasattr(self, "report_table"):
            self.report_table.setRowCount(0)
            self._clear_table_selection(self.report_table)
        if hasattr(self, "report_title"):
            self.report_title.setText("No worksheet open")
        self.report_data = None
        for kind, d in self.entries.items():
            cb = d.get("category")
            if cb is not None:
                cb.blockSignals(True)
                cb.clear()
                cb.blockSignals(False)
            if "_clear" in d:
                d["_clear"]()
            else:
                if d.get("total") is not None:
                    d["total"].setValue(0.0)
                if d.get("notes") is not None:
                    d["notes"].clear()
            if kind == "income":
                if d.get("gst") is not None:
                    d["gst"].setText("")
                if d.get("nett") is not None:
                    d["nett"].setText("")
            else:
                if d.get("preview") is not None:
                    d["preview"].setText("")
        if hasattr(self, "health_tab"):
            self.health_tab.refresh()
        if hasattr(self, "calc_tab"):
            try:
                self.calc_tab._clear()
            except Exception:
                pass
            if hasattr(self.calc_tab, "hint"):
                self.calc_tab.hint.setText("")
        self._set_calc_load_enabled(False)
        if hasattr(self, "no_worksheet_banner"):
            self.no_worksheet_banner.show()
        self.statusBar().showMessage(
            "No worksheet open. Create a new worksheet or import a .qbs file "
            "from Worksheet Manager.")

    def _load_worksheets(self, select_bas_name=None, keep_active=False):
        """Reload worksheets and keep or choose the active one."""
        try:
            self.ws_list = self.db.worksheets()
        except Exception:
            self.ws_list = []
        current_name = self.ws.bas_name if self.ws is not None else None
        target = select_bas_name
        if target is None and keep_active and current_name:
            target = current_name
        if target is None:
            if current_name and any(w.bas_name == current_name
                                    for w in self.ws_list):
                target = current_name
            elif self.ws_list:
                target = self.ws_list[-1].bas_name
        self.set_active_worksheet(target)
        if hasattr(self, "worksheets_tab"):
            try:
                self.worksheets_tab.refresh()
            except Exception:
                pass

    def set_active_worksheet(self, target, switch_to_bas=False):
        """Activate a worksheet by bas_name/Worksheet and refresh every view."""
        bas_name = target if isinstance(target, str) else getattr(
            target, "bas_name", None)
        ws = None
        if bas_name:
            ws = next((w for w in self.ws_list if w.bas_name == bas_name), None)
            if ws is None:
                try:
                    self.ws_list = self.db.worksheets()
                except Exception:
                    self.ws_list = []
                ws = next((w for w in self.ws_list
                           if w.bas_name == bas_name), None)
        if ws is None:
            self.ws = None
            self._clear_worksheet_views()
            return False
        self.ws = ws
        if hasattr(self, "no_worksheet_banner"):
            self.no_worksheet_banner.hide()
        self._set_calc_load_enabled(True)
        self._refresh_entry_categories()
        self._refresh_categories()
        self._refresh_table()
        self._refresh_bas()
        self._refresh_report()
        if hasattr(self, "health_tab"):
            self.health_tab.refresh()
        self.statusBar().showMessage(
            f"{self.ws.business_name}  |  FY {self.ws.fy}  |  ABN {self.ws.abn}  |  "
            f"{'complete' if self.ws.complete else 'open'}")
        if switch_to_bas:
            self._show_bas_tab()
        return True

    def _quarter(self):
        i = self.period.currentIndex()
        return None if i <= 0 else i

    def _filter_quarter(self, kind):
        fb = self.filter_boxes.get(kind)
        if fb is None:
            return None
        i = fb.currentIndex()
        return None if i <= 0 else i

    def _filtered_table_rows(self, kind):
        """Rows matching the data tab's current period and search filters."""
        if not self.ws:
            return []
        rows = self.db.transactions(self.ws, kind)
        if kind != "categories":
            q = self._filter_quarter(kind)
            if q is not None:
                rows = [r for r in rows
                        if bas_mod.quarter_of(r.get("entry_date"), self.ws.tax_year) == q]
        needle = ""
        sb = self.search_boxes.get(kind)
        if sb is not None:
            needle = sb.text().strip().lower()
        disp = DISPLAY[kind]
        if needle:
            rows = [r for r in rows
                    if any(needle in str(v).lower() for v in disp(r))]
        return rows

    def _visible_table_rows(self, kind):
        """Return the exact rows the user currently sees on a data tab."""
        if not self.ws:
            return []
        table_info = self.tables.get(kind)
        if table_info is None:
            return self._filtered_table_rows(kind)
        t, _cols = table_info
        by_id = {r.get("id"): r for r in self.db.transactions(self.ws, kind)}
        out = []
        for i in range(t.rowCount()):
            item = t.item(i, 0)
            rid = item.data(Qt.ItemDataRole.UserRole) if item else None
            row = by_id.get(rid)
            if row is not None:
                out.append(row)
        return out

    def _refresh_table(self, *a):
        if not self.ws:
            for t, _cols in self.tables.values():
                t.blockSignals(True)
                t.setRowCount(0)
                self._clear_table_selection(t)
                t.blockSignals(False)
            return
        for kind, (t, cols) in self.tables.items():
            rows = self._filtered_table_rows(kind)
            disp = DISPLAY[kind]
            right_idx = RIGHT_COLS.get(kind, set())
            t.setRowCount(0)
            for r in rows:
                values = disp(r)
                i = t.rowCount()
                t.insertRow(i)
                for j, v in enumerate(values):
                    item = QTableWidgetItem("" if v is None else str(v))
                    if j in right_idx:
                        item.setTextAlignment(int(Qt.AlignmentFlag.AlignRight |
                                                  Qt.AlignmentFlag.AlignVCenter))
                    if j == 0:
                        item.setData(Qt.ItemDataRole.UserRole, r.get("id"))
                    t.setItem(i, j, item)
            self._clear_table_selection(t)

    def _selected_id(self, kind):
        t, _ = self.tables[kind]
        row = t.currentRow()
        if row < 0:
            items = t.selectedItems()
            if items:
                row = items[0].row()
        if row < 0:
            return None
        item = t.item(row, 0)
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def _row_by_id(self, kind, rid):
        if not self.ws:
            return None
        for r in self.db.transactions(self.ws, kind):
            if r.get("id") == rid:
                return r
        return None

    def _add(self, kind):
        if not self.ws:
            return
        if kind == "categories":
            dlg = CategoryDialog(self)
            if dlg.exec() == QDialog.DialogCode.Accepted:
                data = dlg.data()
                if not self._confirm_duplicate_category(
                        data.get("category") or "", data.get("category_type") or ""):
                    return
                ok = True
                try:
                    self.db.add_category(self.ws, data)
                except Exception as e:
                    ok = False
                    QMessageBox.critical(self, "Error", str(e))
                self._refresh_table()
                if ok:
                    self.sound.play("success")
                    self._mark_data_changed()
            return
        cats = self.db.transactions(self.ws, "categories")
        if kind == "wages":
            dlg = TransactionDialog(kind, cats, parent=self)
            # populate employees from existing wages
            emps = sorted({r.get("employee") for r in self.db.transactions(self.ws, "wages")
                           if r.get("employee")})
            dlg.emp.blockSignals(True)
            dlg.emp.clear()
            for e in emps:
                dlg.emp.addItem(e)
            dlg.emp.blockSignals(False)
        else:
            dlg = TransactionDialog(kind, cats, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            data = dlg.data()
            if not self._confirm_duplicate(kind, data):
                return
            ok = True
            try:
                self.db.add_transaction(self.ws, kind, data)
            except Exception as e:
                ok = False
                QMessageBox.critical(self, "Error", str(e))
            self._refresh_table()
            self._refresh_bas()
            if ok:
                self.sound.play("success")
                self._mark_data_changed()

    def _edit(self, kind):
        if not self.ws or kind == "categories":
            return
        rid = self._selected_id(kind)
        if rid is None:
            return
        row = self._row_by_id(kind, rid)
        if row is None:
            return
        cats = self.db.transactions(self.ws, "categories")
        dlg = TransactionDialog(kind, cats, row=row, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            data = dlg.data()
            if not self._confirm_duplicate(kind, data, exclude_id=rid):
                return
            ok = True
            try:
                self.db.update_transaction(self.ws, kind, rid, data)
            except Exception as e:
                ok = False
                QMessageBox.critical(self, "Error", str(e))
            self._refresh_table()
            self._refresh_bas()
            if ok:
                self.sound.play("success")
                self._mark_data_changed()

    def _delete(self, kind):
        if not self.ws:
            return
        rid = self._selected_id(kind)
        if rid is None:
            return
        if QMessageBox.question(self, "Delete", "Delete this entry?") != QMessageBox.StandardButton.Yes:
            return
        ok = True
        try:
            if kind == "categories":
                self.db.delete_category(self.ws, rid)
            else:
                self.db.delete_transaction(self.ws, kind, rid)
        except Exception as e:
            ok = False
            QMessageBox.critical(self, "Error", str(e))
        self._refresh_table()
        if kind in self.tables:
            self._clear_table_selection(self.tables[kind][0])
        self._refresh_bas()
        self._refresh_report()
        if ok:
            self.sound.play("delete")
            self._mark_data_changed()

    # ---- ATO rate table updates -----------------------------------------
    def _refresh_rules_banner(self):
        if not hasattr(self, "rules_banner"):
            return
        try:
            data = rules_mod.load()
            days = rules_mod.days_since_checked(data)
        except Exception:
            self.rules_banner.hide()
            return
        if days is not None and days > 365:
            checked = data.get("checked_on", "unknown")
            self.rules_banner.setText(
                f"Rates last verified {checked} - re-check the ATO before lodging.")
            self.rules_banner.show()
        else:
            self.rules_banner.hide()

    def _start_rules_check(self):
        if hasattr(self, "auto_update_rules") and not self.auto_update_rules.isChecked():
            return
        self._check_rules_now()

    def _check_rules_now(self):
        if self._rules_thread is not None and self._rules_thread.isRunning():
            self.statusBar().showMessage("ATO rate check already running")
            return
        self._rules_thread = RulesUpdateThread(self)
        self._rules_thread.done.connect(self._rules_checked)
        self._rules_thread.start()

    def _rules_checked(self, path):
        if path:
            try:
                checked = rules_mod.load(path).get("checked_on", "unknown")
            except Exception:
                checked = "unknown"
            self.statusBar().showMessage(f"ATO rates updated - checked {checked}", 8000)
            self._refresh_rules_banner()

    # ---- BAS ------------------------------------------------------------
    def _values(self, quarter):
        return bas_mod.compute(
            self.db.transactions(self.ws, "income"),
            self.db.transactions(self.ws, "expenses"),
            self.db.transactions(self.ws, "wages"),
            self.db.transactions(self.ws, "extras"),
            self.ws.tax_year, quarter)

    def _refresh_bas(self, *a):
        self._refresh_rules_banner()
        if not self.ws:
            self.bas_table.setRowCount(0)
            self._refresh_report()
            return
        q = self._quarter()
        v = self._values(q)
        t = self.bas_table
        t.setRowCount(0)
        for k in ["G1", "G2", "G3", "G10", "G11", "1A", "1B", "W1", "W2", "W3", "W4", "W5",
                  "5A", "5B", "6A", "6B", "7", "1C", "1D", "1E", "1F", "7C", "7D",
                  "8A", "8B", "9"]:
            if abs(v[k]) > 1e-9 or k in ("8A", "8B", "9"):
                i = t.rowCount()
                t.insertRow(i)
                t.setItem(i, 0, QTableWidgetItem(bas_mod.BAS_LABELS[k]))
                it = QTableWidgetItem(f"${v[k]:,.2f}")
                it.setTextAlignment(int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter))
                t.setItem(i, 1, it)
        sup = bas_mod.super_estimate(self.db.transactions(self.ws, "wages"), self.ws.tax_year)
        if sup:
            i = t.rowCount()
            t.insertRow(i)
            t.setItem(i, 0, QTableWidgetItem(f"Super estimate @ {sup[1] * 100:.1f}%"))
            t.setItem(i, 1, QTableWidgetItem(f"${sup[0]:,.2f}"))
        if hasattr(self, "report_table"):
            self._refresh_report()

    # ---- exports --------------------------------------------------------
    def _import_qbs(self):
        start = paths.data_dir()
        src = file_dialog.get_open_file_name(
            self, f"Import a .qbs into {__app_name__}/data", start, "BAS data (*.qbs)")
        if not src:
            return
        try:
            dst = paths.import_qbs(src)
        except Exception as e:
            QMessageBox.critical(self, "Import", str(e))
            return
        self.open_path(dst)

    def open_path(self, path):
        old_path = self.path
        old_db = self.db
        old_db.close()
        try:
            new_db = DataFile(path, read_only=False)
        except ValueError as exc:
            QMessageBox.warning(self, "Open a .qbs file",
                                f"Not a .qbs file: {exc}")
            self.db = DataFile(old_path, read_only=False)
            return
        self.db = new_db
        self.path = path
        self.setWindowTitle(__app_name__ + " - " + os.path.basename(path))
        self._load_worksheets()
        self.statusBar().showMessage("Opened " + path)
        self.sound.play("success")
        self._mark_data_changed()

    def _asksave(self, default_name, flt):
        start = os.path.join(paths.exports_dir(), default_name)
        return file_dialog.get_save_file_name(self, "Save", start, flt)

    def _export_bas_pdf(self):
        if not self.ws:
            return
        q = self._quarter()
        path = self._asksave(f"BAS_{self.ws.fy}.pdf", "PDF (*.pdf)")
        if not path:
            return
        p = path if path.lower().endswith(".pdf") else path + ".pdf"
        pdf_mod.bas_pdf(self.ws, self._values(q), q,
                        bas_mod.options(self.db.transactions(self.ws, "extras"), q),
                        bas_mod.super_estimate(self.db.transactions(self.ws, "wages"), self.ws.tax_year),
                        p)
        self.statusBar().showMessage("Wrote " + p)

    def _export_bas_html(self):
        if not self.ws:
            return
        q = self._quarter()
        path = self._asksave(f"BAS_{self.ws.fy}.html", "HTML (*.html)")
        if not path:
            return
        with open(path, "w", encoding="utf-8") as f:
            f.write(reports.bas_html(self.ws, self._values(q), q))
        self.statusBar().showMessage("Wrote " + path)

    def _export_table_pdf(self, kind):
        if not self.ws:
            return
        q = self._filter_quarter(kind)
        path = self._asksave(f"{self.ws.fy}_{kind}.pdf", "PDF (*.pdf)")
        if not path:
            return
        p = path if path.lower().endswith(".pdf") else path + ".pdf"
        rows = self._visible_table_rows(kind)
        self._write_table_pdf(kind, rows, p, q)

    def _write_table_pdf(self, kind, rows, path, q=None):
        w = self.ws
        suffix = bas_mod.QUARTERS[q] if q else None
        rep = reports.build_detail_report(kind, rows, w.tax_year,
                                          title_suffix=suffix)
        pdf_mod.detail_pdf(
            rep["title"],
            [w.business_name, f"ABN: {w.abn or 'n/a'}"],
            rep["headers"], rep["rows"], path,
            rep["widths"], right_cols=rep.get("right_cols"),
            bold_rows=rep.get("bold_rows"),
            note="Generated from your own .qbs data. Not financial advice.")

    def _export_table_csv(self, kind):
        if not self.ws:
            return
        path = self._asksave(f"{self.ws.fy}_{kind}.csv", "CSV (*.csv)")
        if not path:
            return
        rows = self._visible_table_rows(kind)
        with open(path, "w", newline="", encoding="utf-8") as f:
            f.write(reports.detail_csv(kind, rows))
        self.statusBar().showMessage("Wrote " + path)


class NewWorksheetDialog(QDialog):
    def __init__(self, parent=None, current=None):
        super().__init__(parent)
        self.setWindowTitle("New worksheet")
        self.setMinimumWidth(420)
        form = QFormLayout(self)
        self.business = QLineEdit(
            str(current.business_name or "") if current else "")
        self.business.setPlaceholderText("Business name")
        form.addRow("Business name", self.business)
        self.abn = QLineEdit(str(current.abn or "") if current else "")
        self.abn.setPlaceholderText("e.g. 51 824 753 556")
        self.abn_status = QLabel("")
        self.abn_status.setToolTip(
            "Checksum validates format only - it does not confirm the business "
            "is registered.")
        abn_row = QHBoxLayout()
        abn_row.addWidget(self.abn, 1)
        abn_row.addWidget(self.abn_status, 0)
        self.abn.textChanged.connect(self._update_abn_status)
        self._update_abn_status()
        form.addRow("ABN", abn_row)
        self.year = QSpinBox()
        self.year.setRange(2000, 2100)
        self.year.setPrefix("FY ending 30 June ")
        today = QDate.currentDate()
        next_fy = today.year() if today.month() <= 6 else today.year() + 1
        self.year.setValue((current.tax_year + 1) if current else next_fy)
        form.addRow("Tax year", self.year)
        self.gst = QDoubleSpinBox()
        self.gst.setRange(0, 100)
        self.gst.setDecimals(1)
        self.gst.setSuffix(" %")
        self.gst.setValue(current.gst if current else 10.0)
        form.addRow("GST rate", self.gst)
        self.copy_cats = QCheckBox("Copy categories from the current worksheet")
        self.copy_cats.setChecked(current is not None)
        self.copy_cats.setEnabled(current is not None)
        form.addRow("", self.copy_cats)
        hint = QLabel("Columns are cloned from an existing worksheet so the file stays "
                      "compatible with other BAS software.")
        hint.setWordWrap(True)
        hint.setObjectName("muted")
        form.addRow("", hint)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok
                              | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        form.addRow(bb)

    def _update_abn_status(self, *a):
        text = self.abn.text().strip()
        if not text:
            self.abn_status.setText("")
            return
        if abn_mod.valid_abn(text):
            self.abn_status.setText("\u2713 ABN checksum valid")
            self.abn_status.setStyleSheet(
                f"color:{theme.colors()['ok']}; font-weight:600")
        else:
            self.abn_status.setText("\u2717 ABN checksum invalid")
            self.abn_status.setStyleSheet(
                f"color:{theme.colors()['bad']}; font-weight:600")

    def data(self):
        return {"business_name": self.business.text().strip(), "abn": self.abn.text().strip(),
                "tax_year": self.year.value(), "gst": self.gst.value(),
                "copy_categories": self.copy_cats.isChecked()}


class CategoryDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Add category")
        self.setMinimumWidth(360)
        form = QFormLayout(self)
        self.name = QLineEdit()
        form.addRow("Name", self.name)
        self.type = QComboBox()
        self.type.addItems(["EXPENSE", "INCOME"])
        form.addRow("Type", self.type)
        self.gst = QComboBox()
        self.gst.addItems(["Yes", "No"])
        form.addRow("Includes GST", self.gst)
        self.buse = QSpinBox()
        self.buse.setRange(0, 100)
        self.buse.setValue(100)
        self.buse.setSuffix(" %")
        form.addRow("Default business use", self.buse)
        self.super_pct = QDoubleSpinBox()
        self.super_pct.setRange(0, 100)
        self.super_pct.setDecimals(1)
        form.addRow("Super %", self.super_pct)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok
                              | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        form.addRow(bb)

    def data(self):
        return {"category": self.name.text().strip(), "category_type": self.type.currentText(),
                "includes_gst": self.gst.currentText(), "business_use": self.buse.value(),
                "super_percent": self.super_pct.value()}


def _first_run_box():
    """The welcome prompt shown when there is no data file yet.

    Returns (box, buttons) so the dialog can be built without running it.
    """
    box = QMessageBox()
    box.setIcon(QMessageBox.Icon.Question)
    box.setWindowTitle(f"Welcome to {__app_name__}")
    box.setText(f"{__app_name__} has no data file yet.")
    box.setInformativeText(
        f"Choose a folder where {__app_name__} should keep your .qbs data, backups "
        "and exports, or open an existing .qbs file.\n\n"
        f"Current folder: {paths.root()}")
    choose_btn = box.addButton("Choose data folder...",
                               QMessageBox.ButtonRole.AcceptRole)
    default_btn = box.addButton("Use default folder",
                                QMessageBox.ButtonRole.ActionRole)
    open_btn = box.addButton("Open existing .qbs",
                             QMessageBox.ButtonRole.ActionRole)
    quit_btn = box.addButton("Quit", QMessageBox.ButtonRole.RejectRole)
    box.setDefaultButton(choose_btn)
    return box, choose_btn, default_btn, open_btn, quit_btn


def _first_run_path():
    """No data file yet: let the user pick a folder, create, or open one.

    Returns the .qbs path to open, or None if the user quits.
    """
    box, choose_btn, default_btn, open_btn, quit_btn = _first_run_box()
    box.exec()
    clicked = box.clickedButton()
    if clicked is None or clicked is quit_btn:
        return None
    if clicked is choose_btn:
        folder = file_dialog.get_existing_directory(
            None, f"Choose a folder for {__app_name__} data", os.path.expanduser("~"))
        if not folder:
            return None
        paths.set_saved_root(folder)
    elif clicked is open_btn:
        src = file_dialog.get_open_file_name(
            None, "Open a .qbs file", paths.data_dir(), "BAS data (*.qbs)")
        if not src:
            return None
        try:
            return paths.import_qbs(src)
        except OSError as e:
            QMessageBox.critical(None, "Open a .qbs file", str(e))
            return None
    # Pointing at an existing OpenAusBAS data folder should open its data, not
    # overwrite it with a blank file.
    existing = paths.default_qbs()
    if existing:
        return existing
    p = paths.default_qbs_path()
    with DataFile(p, read_only=False):
        pass
    return p


def _format_sync_time(value):
    """Format an RFC3339/ISO timestamp for the conflict prompt."""
    if not value:
        return "unknown time"
    text = str(value).strip()
    if text.endswith("Z") or text.endswith("z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return str(value)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc).strftime("%d %b %Y %H:%M UTC")


def _format_sync_size(value):
    return f"{int(value):,} bytes" if value is not None else "size unknown"


def _conflict_prompt_box(result):
    """Build the Drive conflict chooser.

    Returns (box, local_btn, remote_btn, cancel_btn) so it can be inspected
    by offscreen tests without blocking on exec().
    """
    box = QMessageBox()
    box.setIcon(QMessageBox.Icon.Warning)
    box.setWindowTitle("Google Drive sync conflict")
    box.setText(
        "Both this device and Google Drive have changed since the last sync."
    )
    local_time = _format_sync_time(
        getattr(result, "local_modified_time", None))
    local_size = _format_sync_size(getattr(result, "local_size", None))
    remote_time = _format_sync_time(
        getattr(result, "remote_modified_time", None))
    remote_size = _format_sync_size(getattr(result, "remote_size", None))
    box.setInformativeText(
        "This device: " + local_time + " (" + local_size + ")\n"
        "Google Drive: " + remote_time + " (" + remote_size + ")\n\n"
        "Choose which copy to keep. The copy that is not kept is saved as a "
        "timestamped backup in the backups folder before anything is "
        "replaced or uploaded.\n\n"
        "Not now leaves both copies and the sync state unchanged."
    )
    local_btn = box.addButton(
        "Use this device (upload)", QMessageBox.ButtonRole.AcceptRole)
    remote_btn = box.addButton(
        "Use Google Drive (download)", QMessageBox.ButtonRole.AcceptRole)
    cancel_btn = box.addButton("Not now", QMessageBox.ButtonRole.RejectRole)
    box.setDefaultButton(cancel_btn)
    box.setEscapeButton(cancel_btn)
    return box, local_btn, remote_btn, cancel_btn


def _conflict_choice_from_clicked(clicked, local_btn, remote_btn):
    if clicked is local_btn:
        return "local"
    if clicked is remote_btn:
        return "remote"
    return None


def _ask_cloud_conflict(parent, result):
    """Show the conflict prompt and return 'local', 'remote' or None."""
    if QApplication.instance() is None:
        return None
    box, local_btn, remote_btn, _cancel = _conflict_prompt_box(result)
    if parent is not None:
        box.setParent(parent)
    box.exec()
    return _conflict_choice_from_clicked(
        box.clickedButton(), local_btn, remote_btn)


def _cloud_result_text(result):
    msg = getattr(result, "message", "") or "Google Drive sync complete."
    conflict = getattr(result, "conflict_path", None)
    if conflict and conflict not in msg:
        msg = msg + f" Conflict copy saved to {conflict}."
    return msg


def _cloud_startup_sync(path):
    """Pull remote changes before the App opens the .qbs file."""
    try:
        settings = _make_settings()
        if not _setting_bool(settings.value("cloud_auto_sync", True), True):
            return None
        from . import cloud_sync
        client = cloud_sync.GoogleDriveClient(paths.config_dir())
        if not client.is_connected:
            return None
        engine = cloud_sync.SyncEngine(
            client, path, _cloud_state_path(), paths.backups_dir())
        result = engine.sync(on_conflict="ask")
        if getattr(result, "action", "") == "conflict":
            choice = _ask_cloud_conflict(None, result)
            if choice is None:
                return (
                    "Google Drive: sync postponed. Both this device and "
                    "Google Drive have changes; nothing was replaced."
                )
            result = engine.resolve_conflict(choice)
        msg = _cloud_result_text(result)
        return ("Google Drive: " + msg) if msg else None
    except Exception as exc:                                    # noqa: BLE001
        print(f"{__app_name__}: Google Drive startup sync skipped: {exc}",
              file=sys.stderr)
        return "Google Drive sync skipped: " + str(exc)


def main(path=None):
    app = QApplication(sys.argv)
    app.setApplicationName(__app_name__)
    app.setApplicationDisplayName(__app_name__)
    icon_file = paths.resource_path("open_ausbas", "assets", "icon_512.png")
    if os.path.exists(icon_file):
        app.setWindowIcon(QIcon(icon_file))
    p = path or (sys.argv[1] if len(sys.argv) > 1 else None)
    if not p:
        p = paths.default_qbs()
    startup_cloud = None
    cloud_checked = False
    if not p:
        # Before first-run creates an empty local workbook, give Google Drive
        # a chance to restore an existing backup (e.g. a fresh desktop install
        # signing in to an account already used on mobile).
        candidate = paths.default_qbs_path()
        startup_cloud = _cloud_startup_sync(candidate)
        cloud_checked = True
        if os.path.exists(candidate) and os.path.getsize(candidate) > 0:
            p = candidate
    if not p:
        p = _first_run_path()
        if not p:
            return
    elif not cloud_checked:
        startup_cloud = _cloud_startup_sync(p)
    try:
        win = App(p, startup_cloud_message=startup_cloud)
    except ValueError as exc:
        QMessageBox.warning(None, "Open a .qbs file", f"Not a .qbs file: {exc}")
        return
    screen = app.primaryScreen()
    if screen is not None:
        avail = screen.availableGeometry()
        w = max(860, min(1400, int(avail.width() * 0.92)))
        h = max(540, min(900, int(avail.height() * 0.90)))
        win.resize(w, h)
        win.move(avail.x() + max(0, (avail.width() - w) // 2),
                 avail.y() + max(0, (avail.height() - h) // 2))
    win.show()
    if not win.ws:
        # Fresh data file (or empty workbook): the Worksheet Manager is the
        # first page, with the no-worksheet banner and New form ready.
        win._show_worksheets_tab()
        QTimer.singleShot(250, win._maybe_show_tutorial)
    else:
        # Non-blocking first-launch tour; persists tutorial_seen once dismissed.
        QTimer.singleShot(400, win._maybe_show_tutorial)
    app.exec()


if __name__ == "__main__":
    main()
