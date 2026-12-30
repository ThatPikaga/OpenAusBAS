"""OpenAusBAS - PySide6 desktop GUI for the independent .qbs reader/editor.

Cross-platform: same code runs on macOS, Linux and Windows.
All files OpenAusBAS creates stay inside its own folder (see paths.py).
"""
import os
import sqlite3
import sys
from dataclasses import replace
from datetime import datetime, timezone

from PySide6.QtCore import QDate, QSettings, QSize, Qt, QThread, QTimer, Signal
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
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from . import (
    __app_name__,
    file_dialog,
    icons,
    paths,
    reports,
    theme,
    ui_common,
    ui_tables,
    ui_tutorial,
)
from . import bas as bas_mod
from . import pdf as pdf_mod
from . import rules as rules_mod
from .db import DataFile
from .sound import SoundPlayer
from .ui_bas_sheet import BasSheet, bas_csv, bas_values
from .ui_health import DataHealthTab
from .ui_records import (
    EXPENSE_TYPES,
    HEADERS,
    INCOME_TYPES,
    WITHHELD_TYPES,
    RecordsView,
    build_payload,
    category_names,
    entry_error,
    export_text,
    filter_rows,
    sort_rows,
)
from .ui_settings import SettingsDialog
from .ui_worksheets import WorksheetsTab
from .util import as_bool as _setting_bool
from .util import to_float as _f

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


def _cloud_state_path():
    config_dir = paths.config_dir()
    try:
        os.makedirs(config_dir, exist_ok=True)
    except OSError:
        pass
    return os.path.join(config_dir, "sync_state.json")


def _cloud_provider_from_settings(settings):
    from . import cloud_sync
    value = str(settings.value("cloud_provider", "google") or "google").lower()
    return value if value in cloud_sync.CLOUD_PROVIDERS else "google"


def _cloud_label(provider):
    from . import cloud_sync
    return cloud_sync.CLOUD_PROVIDER_LABELS.get(provider, "Google Drive")


def _cloud_client_for(provider, google_config=None):
    from . import cloud_sync
    if provider == "dropbox":
        return cloud_sync.DropboxClient(paths.config_dir())
    if provider == "nextcloud":
        return cloud_sync.NextcloudClient(paths.config_dir())
    return cloud_sync.GoogleDriveClient(
        paths.config_dir(), oauth_config=google_config
    )


def _cloud_email_key(provider):
    return "cloud_email" if provider == "google" else f"cloud_email_{provider}"


TAB_TITLES = [("income", "Income"), ("expenses", "Expenses"), ("wages", "Wages")]

# Colour palette for the BAS screens lives in theme.py so the whole window
# can switch between the original light look and the dark theme.
table_style = theme.table_style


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
        c = theme.colors()
        p.setFont(self._font)
        shadow = QColor(c["text"])
        shadow.setAlpha(35)
        p.setPen(shadow)
        p.drawText(x + 1, y + 1, self._text)
        grad = QLinearGradient(0, 0, self.width(), 0)
        grad.setColorAt(0.0, QColor(c["watermark_start"]))
        grad.setColorAt(0.5, QColor(c["watermark_mid"]))
        grad.setColorAt(1.0, QColor(c["watermark_end"]))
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


banner_style = theme.banner_style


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
QPushButton:checked {{ background-color: {c['selected_tab_bg']};
    color: {c['selected_tab_fg']};
    border: {m['border_width']}px solid {c['selected_tab_bg']}; }}
QPushButton#navButton {{ padding: 6px 10px; border-radius: {m['radius']}px;
    border: {m['border_width']}px solid transparent; background-color: transparent;
    color: {c['muted']}; font-weight: 600; }}
QPushButton#navButton:hover {{ background-color: {c['button_hover']};
    border-color: {c['border_soft']}; color: {c['text']}; }}
QPushButton#navButton:checked {{ background-color: {c['selected_tab_bg']};
    border-color: {c['selected_tab_bg']}; color: {c['selected_tab_fg']}; }}
QWidget#navBar, QWidget#navScrollContent {{ background: transparent; }}
QScrollArea#navScroll {{ background: transparent; border: none; }}
QScrollArea#navScroll > QWidget > QWidget {{ background: transparent; }}
QPushButton#navScrollButton {{ padding: 2px 4px; font-size: 16px; font-weight: 700; }}
QPushButton#navScrollButton:disabled {{ color: {c['muted']}; background-color: {c['disabled_bg']}; }}
QPushButton#themeSwitch, QPushButton#settingsSwitch {{ border-radius: 15px; padding: 2px;
    background-color: {c['button_bg']}; }}
QPushButton#themeSwitch:hover, QPushButton#settingsSwitch:hover {{
    background-color: {c['button_hover']}; border-color: {c['accent']}; }}
QTabWidget::pane {{ border: {m['border_width']}px solid {c['border']}; background-color: {c['surface']}; }}
QTabBar::tab {{ padding: {m['tab_padding']};
    border-top-left-radius: {m['radius']}px; border-top-right-radius: {m['radius']}px;
    margin-right: 2px; color: {c['muted']}; background-color: {c['tab_bg']}; }}
QTabBar::tab:selected {{ background-color: {c['selected_tab_bg']};
    color: {c['selected_tab_fg']}; font-weight: 600; }}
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
QFrame#basCard, QFrame#basSidebar, QFrame#basTips {{ background-color: {c['surface']};
    border: {m['border_width']}px solid {c['border']}; border-radius: {m['card_radius']}px; }}
QLabel#basSection {{ color: {c['accent_text']}; font-weight: 800;
    font-size: {m['calc_section_px']}px; }}
QLabel#basSideTitle {{ color: {c['accent_text']}; font-weight: 800;
    font-size: {m['calc_title_px']}px; }}
QLabel#basSideSub {{ color: {c['bad']}; font-weight: 600; }}
QLabel#basBig {{ color: {c['text']}; font-weight: 700;
    font-size: {m['calc_big_px']}px; }}
QLabel#basValue {{ color: {c['text']}; font-weight: 700;
    font-size: {m['calc_value_px']}px; }}
QLabel#basHint {{ color: {c['muted']}; }}
QLabel#basCode {{ color: {c['text']}; font-weight: 700; }}
QLabel#basWorking {{ color: {c['muted']}; font-family: monospace; font-size: 11px; }}
QFrame#basRule {{ color: {c['border']}; }}
QPushButton#basPeriod {{ padding: 4px 8px; }}
QPushButton#basEdit {{ padding: 2px 6px; }}
"""

def dot_icon(color):
    pm = QPixmap(10, 10)
    pm.fill(QColor(color))
    return QIcon(pm)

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
            wtype = self.row.get("withheld_type")
            if wtype == "Other Amounts Withheld":
                wtype = "Withheld Other"      # normalise the legacy label on edit
            self.wtype = self._combo(WITHHELD_TYPES, wtype, editable=True)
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

    progress = Signal(int, int)
    done = Signal(object)

    def run(self):
        def on_progress(downloaded, total):
            try:
                self.progress.emit(int(downloaded or 0), int(total or 0))
            except RuntimeError:
                pass

        try:
            try:
                path = rules_mod.check_for_update(progress=on_progress)
            except TypeError as exc:
                # Backwards compatibility for tests/older hooks that only
                # accept the original url/timeout arguments.
                if "progress" not in str(exc):
                    raise
                path = rules_mod.check_for_update()
        except Exception as exc:
            self.done.emit({"status": "error", "path": None,
                            "error": str(exc)})
            return
        if path:
            self.done.emit({"status": "updated", "path": path,
                            "error": None})
        else:
            self.done.emit({"status": "up_to_date", "path": None,
                            "error": None})


class CloudUploadThread(QThread):
    """Push a consistent SQLite snapshot to the active cloud off the UI thread."""

    done = Signal(object, object)

    def __init__(self, local_path, state_path, backup_dir, client,
                 provider_name="Google Drive", parent=None):
        super().__init__(parent)
        self.local_path = local_path
        self.state_path = state_path
        self.backup_dir = backup_dir
        self.client = client
        self.provider_name = provider_name

    def run(self):
        snapshot = None
        try:
            from . import cloud_sync
            if not self.client.is_connected:
                self.done.emit(None, None)
                return
            engine = cloud_sync.SyncEngine(
                self.client, self.local_path, self.state_path, self.backup_dir,
                provider_name=self.provider_name)
            snapshot = engine.make_snapshot()
            result = engine.sync(on_conflict="ask", snapshot_path=snapshot,
                                 upload_only=True)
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
        self._load_appearance_settings()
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

    def _load_appearance_settings(self):
        """Load split colour theme, layout, UI style and light/dark settings.

        Older builds stored the combined palette/layout name in ``layout`` and
        the light/dark mode in ``theme``. Migrate those values in place, and
        drop the retired ``qt_style`` preference so Qt uses its system style.
        """
        settings = self.settings
        saved_layout = str(settings.value("layout", "") or "").strip().lower()
        raw_theme = str(settings.value("theme", "") or "").strip().lower()
        raw_color = str(settings.value("color_theme", "") or "").strip().lower()
        raw_mode = str(settings.value("mode", "") or "").strip().lower()

        mode = "light"
        if raw_mode in ("light", "dark"):
            mode = raw_mode
        elif raw_theme in ("light", "dark"):
            mode = raw_theme

        color = None
        if raw_color in theme.COLOR_THEMES:
            color = raw_color
        elif raw_theme in theme.COLOR_THEMES:
            color = raw_theme

        migrated = False
        if saved_layout in ("emerald", "ocean", "sunset", "violet",
                            "contrast") or saved_layout == "compact":
            mapped_color, mapped_layout = theme.migrate_legacy_layout(
                saved_layout, color)
            if color is None or saved_layout == "compact":
                color = mapped_color if color is None else color
            if saved_layout in ("emerald", "ocean", "sunset", "violet",
                                "contrast") and raw_color not in theme.COLOR_THEMES:
                color = mapped_color
                migrated = True
            layout = mapped_layout
            if saved_layout == "compact" and raw_color not in theme.COLOR_THEMES:
                migrated = True
        elif saved_layout in theme.LAYOUT_METRICS:
            layout = saved_layout
        else:
            layout = "classic"
        if color is None:
            color = "classic"

        saved_ui_style = str(settings.value("ui_style", "rounded") or "rounded")
        had_qt_style = settings.contains("qt_style")
        theme.set_theme(mode)
        theme.set_color_theme(color)
        theme.set_layout(layout)
        theme.set_ui_style(saved_ui_style)
        # Persist the split settings and clean the removed Qt style preference.
        if had_qt_style:
            settings.remove("qt_style")
        settings.setValue("mode", mode)
        settings.setValue("theme", theme.color_theme_name())
        settings.setValue("color_theme", theme.color_theme_name())
        settings.setValue("layout", theme.layout_name())
        settings.setValue("ui_style", theme.ui_style_name())
        if migrated or had_qt_style:
            settings.sync()

    # ---- chrome ---------------------------------------------------------
    def _build(self):
        central = QWidget()
        self.setCentralWidget(central)
        lay = QVBoxLayout(central)

        # Single top navigation row: Worksheets first, then every other tab,
        # with the OpenAusBAS watermark at the far right. Populated by
        # _build_nav() once the tab pages exist.
        self.nav_bar_container = QWidget()
        self.nav_bar_container.setObjectName("navBar")
        self.nav_bar = QHBoxLayout(self.nav_bar_container)
        self.nav_bar.setContentsMargins(0, 0, 0, 0)
        self.nav_bar.setSpacing(4)
        lay.addWidget(self.nav_bar_container)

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
        self.records = {}
        self._shown = {}
        self._sort_state = {}
        for kind, title in TAB_TITLES:
            page, _content, v = scroll_page()
            banner = QLabel(title.upper())
            banner.setStyleSheet(banner_style(kind + "_head"))
            self.banners.append((banner, kind + "_head"))
            view = RecordsView(kind, banner, self._action_button)
            self.records[kind] = view
            self.tables[kind] = (view.table, HEADERS[kind])
            self.filter_boxes[kind] = view.period
            self.search_boxes[kind] = view.search
            self.entry_panels[kind] = view.panel
            self.entries[kind] = view.panel.fields
            panel = view.panel
            panel.add_requested.connect(lambda k=kind: self._add(k))
            panel.update_requested.connect(lambda k=kind: self._panel_update(k))
            panel.delete_requested.connect(lambda k=kind: self._delete(k))
            panel.cancel_requested.connect(lambda k=kind: self.records[k].table.clearSelection())
            view.changed.connect(self._refresh_table)
            view.sort_requested.connect(lambda col, k=kind: self._sort_column(k, col))
            view.selection_changed.connect(lambda k=kind: self._sync_panel(k))
            view.edit_requested.connect(lambda k=kind: self._edit(k))
            view.export_pdf.clicked.connect(lambda _c=False, k=kind: self._export_table_pdf(k))
            view.export_csv.clicked.connect(lambda _c=False, k=kind: self._export_table_csv(k))
            view.export_tsv.clicked.connect(lambda _c=False, k=kind: self._export_table_tsv(k))
            v.addWidget(view)
            self.tabs.addTab(page, icons.tab_icon(kind), title)

        self._build_bas_tab()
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
        self.settings_btn.setAccessibleName("Settings")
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
        self.theme_btn.setAccessibleName("Toggle light or dark mode")
        self.theme_btn.clicked.connect(self._toggle_theme)
        bottom.addWidget(self.theme_btn)
        lay.addLayout(bottom)
        ui_tables.install_text_autofit(self)

    def _build_bas_tab(self):
        page, _content, v = scroll_page()
        self.bas_sheet = BasSheet(
            get_data=lambda: (self.db, self.ws),
            on_changed=self._bas_changed,
            status=lambda msg: self.statusBar().showMessage(msg, 6000),
            on_export_pdf=self._export_bas_pdf,
            on_export_html=self._export_bas_html,
            on_export_csv=self._export_bas_csv)
        v.addWidget(self.bas_sheet)
        # Handles used by the rate check, the tutorial and the tests.
        self.rules_banner = self.bas_sheet.rules_banner
        self.auto_update_rules = self.bas_sheet.auto_update_rules
        self.rules_check_btn = self.bas_sheet.rules_check_btn
        self.rules_progress = self.bas_sheet.rules_progress
        self.rules_status = self.bas_sheet.rules_status
        self.rules_check_btn.clicked.connect(self._check_rules_now)
        self.tabs.addTab(page, icons.tab_icon("bas"), "BAS")

    def _build_health_tab(self):
        self.health_tab = DataHealthTab(get_data=lambda: (self.db, self.ws))
        self.tabs.addTab(self.health_tab, icons.tab_icon("health"), "Data Health")

    def _build_worksheets_tab(self):
        page, _content, v = scroll_page()
        self.worksheets_tab = WorksheetsTab(
            get_data=lambda: (self.db, self.ws),
            reload=self._worksheet_manager_reload,
            import_qbs=self._import_qbs,
            data_changed=self._mark_data_changed,
            status=lambda msg: self.statusBar().showMessage(msg),
        )
        self.worksheets_tab.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        v.addWidget(self.worksheets_tab, 1)
        self.ws_manager = self.worksheets_tab
        self.worksheet_manager = self.worksheets_tab
        self.worksheets_page = page
        self.tabs.addTab(page, icons.tab_icon("worksheets"), "Worksheets")

    def _build_nav(self):
        """Move Worksheets to the far left and build the single nav row."""
        ws_idx = self.tabs.indexOf(self.worksheets_page)
        if ws_idx > 0:
            widget = self.tabs.widget(ws_idx)
            icon = self.tabs.tabIcon(ws_idx)
            title = self.tabs.tabText(ws_idx)
            tip = self.tabs.tabToolTip(ws_idx)
            self.tabs.removeTab(ws_idx)
            self.tabs.insertTab(0, widget, icon, title)
            if tip:
                self.tabs.setTabToolTip(0, tip)
        # The custom row is the only navigation strip. Buttons live in a
        # horizontally scrollable strip with arrow buttons when the window is
        # too narrow; the watermark stays pinned at the right and is always
        # fully visible.
        self.tabs.tabBar().hide()
        self.nav_buttons = {}
        self.nav_order = []
        self.nav_button_group = QButtonGroup(self)
        self.nav_button_group.setExclusive(True)
        icon_size = max(16, int(theme.metrics()["tab_icon"]))

        self.nav_scroll = QScrollArea()
        self.nav_scroll.setObjectName("navScroll")
        self.nav_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.nav_scroll.setWidgetResizable(False)
        self.nav_scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.nav_scroll.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.nav_scroll.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.nav_scroll_content = QWidget()
        self.nav_scroll_content.setObjectName("navScrollContent")
        self.nav_buttons_layout = QHBoxLayout(self.nav_scroll_content)
        self.nav_buttons_layout.setContentsMargins(0, 0, 0, 0)
        self.nav_buttons_layout.setSpacing(4)
        self.nav_scroll.setWidget(self.nav_scroll_content)

        self.nav_left_btn = QPushButton("‹")
        self.nav_left_btn.setObjectName("navScrollButton")
        self.nav_left_btn.setToolTip("Scroll tabs left")
        self.nav_left_btn.setAccessibleName("Scroll tabs left")
        self.nav_left_btn.clicked.connect(lambda _c=False: self._scroll_nav(-1))
        self.nav_right_btn = QPushButton("›")
        self.nav_right_btn.setObjectName("navScrollButton")
        self.nav_right_btn.setToolTip("Scroll tabs right")
        self.nav_right_btn.setAccessibleName("Scroll tabs right")
        self.nav_right_btn.clicked.connect(lambda _c=False: self._scroll_nav(1))

        for i in range(self.tabs.count()):
            title = self.tabs.tabText(i)
            button = QPushButton(title)
            button.setObjectName("navButton")
            button.setCheckable(True)
            button.setIcon(self.tabs.tabIcon(i))
            button.setIconSize(QSize(icon_size, icon_size))
            button.setToolTip(f"{title} tab")
            button.setAccessibleName(title)
            button.setProperty("tabTitle", title)
            button.clicked.connect(
                lambda _c=False, idx=i: self.tabs.setCurrentIndex(idx))
            self.nav_button_group.addButton(button, i)
            self.nav_buttons[title] = button
            self.nav_order.append(title)
            self.nav_buttons_layout.addWidget(button)

        self.nav_bar.addWidget(self.nav_left_btn)
        self.nav_bar.addWidget(self.nav_scroll, 1)
        self.nav_bar.addWidget(self.nav_right_btn)
        self.nav_bar.addWidget(self._make_watermark())
        hbar = self.nav_scroll.horizontalScrollBar()
        hbar.rangeChanged.connect(lambda *_a: self._update_nav_arrow_state())
        hbar.valueChanged.connect(lambda *_a: self._update_nav_arrow_state())
        QTimer.singleShot(0, self._update_nav_overflow)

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
        current_button = None
        for i in range(self.tabs.count()):
            button = self.nav_buttons.get(self.tabs.tabText(i))
            if button is not None:
                button.setChecked(i == current)
                if i == current:
                    current_button = button
        if (current_button is not None and hasattr(self, "nav_scroll")
                and self.nav_left_btn.isVisible()):
            self.nav_scroll.ensureWidgetVisible(current_button, 8, 0)

    def _nav_button_widgets(self):
        buttons = getattr(self, "nav_buttons", {})
        return [buttons[title] for title in getattr(self, "nav_order", [])
                if title in buttons]

    def _update_nav_overflow(self, *_a):
        """Fit the nav strip and show scroll arrows when it overflows.

        Buttons never overlap: when their natural widths do not fit, the
        strip scrolls horizontally with left/right arrows, and the watermark
        always keeps its own fixed area on the right.
        """
        if not hasattr(self, "nav_scroll") or not hasattr(self, "nav_buttons"):
            return
        buttons = self._nav_button_widgets()
        if not buttons:
            return
        try:
            for button in buttons:
                ui_tables.fit_text_control(button)
            self.nav_buttons_layout.activate()
            widths = [max(int(b.sizeHint().width()), int(b.minimumWidth()))
                      for b in buttons]
            heights = [int(b.sizeHint().height()) for b in buttons]
            heights += [int(self.nav_left_btn.sizeHint().height()),
                        int(self.nav_right_btn.sizeHint().height())]
            height = max(20, max(heights))
            spacing = int(self.nav_buttons_layout.spacing())
            content_w = sum(widths) + spacing * max(0, len(buttons) - 1)
            self.nav_scroll_content.setFixedSize(max(1, content_w), height)
            self.nav_scroll.setFixedHeight(height)
            self.nav_left_btn.setFixedHeight(height)
            self.nav_right_btn.setFixedHeight(height)
            self.nav_buttons_layout.activate()

            arrow_w = max(26, int(self.nav_left_btn.sizeHint().width()),
                          int(self.nav_right_btn.sizeHint().width()))
            outer_w = self.nav_bar_container.width()
            watermark_w = (self.watermark.width()
                           if hasattr(self, "watermark") else 0)
            outer_spacing = int(self.nav_bar.spacing())
            available = outer_w - watermark_w - outer_spacing * 3 - 2 * arrow_w
            overflow = content_w > max(1, available)
            self.nav_left_btn.setVisible(overflow)
            self.nav_right_btn.setVisible(overflow)
            if not overflow:
                self.nav_scroll.horizontalScrollBar().setValue(0)
            self._update_nav_arrow_state()
        except Exception:
            pass

    def _update_nav_arrow_state(self):
        if not hasattr(self, "nav_scroll"):
            return
        hbar = self.nav_scroll.horizontalScrollBar()
        if not self.nav_left_btn.isVisible() and not self.nav_right_btn.isVisible():
            return
        self.nav_left_btn.setEnabled(hbar.value() > hbar.minimum())
        self.nav_right_btn.setEnabled(hbar.value() < hbar.maximum())

    def _scroll_nav(self, direction):
        if not hasattr(self, "nav_scroll"):
            return
        hbar = self.nav_scroll.horizontalScrollBar()
        step = max(120, int(self.nav_scroll.viewport().width() * 0.6))
        hbar.setValue(hbar.value() + int(direction) * step)
        self._update_nav_arrow_state()

    def _show_worksheets_tab(self):
        idx = self.tabs.indexOf(self.worksheets_page)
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
        ui_tables.install_text_autofit(dlg)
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

    def preview_theme(self, name):
        theme.set_color_theme(name)
        self._apply_theme()

    def preview_layout(self, name):
        theme.set_layout(name)
        self._apply_theme()

    def preview_ui_style(self, name):
        theme.set_ui_style(name)
        self._apply_theme()

    def apply_settings(self, theme_name, layout, ui_style, sound_enabled,
                       cloud_auto):
        theme.set_color_theme(theme_name)
        theme.set_layout(layout)
        theme.set_ui_style(ui_style)
        self.settings.setValue("theme", theme.color_theme_name())
        self.settings.setValue("color_theme", theme.color_theme_name())
        self.settings.setValue("layout", theme.layout_name())
        self.settings.setValue("ui_style", theme.ui_style_name())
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

    def cloud_provider(self):
        return _cloud_provider_from_settings(self.settings)

    def set_cloud_provider(self, provider):
        from . import cloud_sync
        provider = str(provider or "google").lower()
        if provider not in cloud_sync.CLOUD_PROVIDERS:
            provider = "google"
        if provider == self.cloud_provider():
            return
        self.settings.setValue("cloud_provider", provider)
        self.settings.sync()
        self.reset_cloud_state()

    def cloud_label(self):
        return _cloud_label(self.cloud_provider())

    def _cloud_client(self):
        return _cloud_client_for(self.cloud_provider(), self.cloud_oauth_config())

    def save_cloud_email(self, email):
        provider = self.cloud_provider()
        self.settings.setValue(_cloud_email_key(provider), email or "")
        if provider == "google":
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

    # ---- Cloud sync (Google Drive / Dropbox / Nextcloud) ---------------
    def cloud_status_info(self):
        provider = self.cloud_provider()
        label = _cloud_label(provider)
        try:
            from . import cloud_sync
            client = self._cloud_client()
            connected = bool(client.is_connected)
            if provider == "dropbox":
                configured = bool(
                    cloud_sync.load_dropbox_oauth_config().configured
                )
            elif provider == "nextcloud":
                configured = True
            else:
                configured = bool(self.cloud_oauth_config().configured)
        except Exception as exc:                                # noqa: BLE001
            return {"available": False, "configured": False, "connected": False,
                    "email": None, "provider": provider, "label": label,
                    "detail": f"{label} sync is unavailable: {exc}"}
        email = str(
            self.settings.value(_cloud_email_key(provider), "") or ""
        ) or None
        if email is None and provider == "google":
            email = str(self.settings.value("cloud_email", "") or "") or None
        return {"available": True, "configured": configured,
                "connected": connected, "email": email, "provider": provider,
                "label": label, "detail": None}

    def cloud_disconnect(self):
        provider = self.cloud_provider()
        label = _cloud_label(provider)
        if hasattr(self, "_cloud_upload_timer"):
            self._cloud_upload_timer.stop()
        thread = getattr(self, "_cloud_upload_thread", None)
        if thread is not None and thread.isRunning():
            thread.wait(5000)
        try:
            client = self._cloud_client()
            client.disconnect()
        except Exception as exc:                                # noqa: BLE001
            return False, str(exc)
        self.reset_cloud_state()
        self.settings.remove(_cloud_email_key(provider))
        self.settings.sync()
        self.statusBar().showMessage(f"Disconnected from {label}", 6000)
        return True, f"Disconnected from {label}"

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
        provider = self.cloud_provider()
        label = _cloud_label(provider)
        if self._cloud_uploading or self._cloud_syncing:
            return False, f"A {label} sync is already running.", None
        try:
            from . import cloud_sync
        except Exception as exc:                                # noqa: BLE001
            return False, f"{label} sync is unavailable: {exc}", None
        try:
            client = self._cloud_client()
            if not client.is_connected:
                return False, f"{label} is not connected.", None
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
                    client, self.path, _cloud_state_path(), paths.backups_dir(),
                    provider_name=label)
                result = engine.sync(on_conflict="ask")
            except Exception as exc:                            # noqa: BLE001
                error = exc
            finally:
                QApplication.restoreOverrideCursor()
            if (error is None and engine is not None
                    and getattr(result, "action", "") == "conflict"):
                choice = _ask_cloud_conflict(self, result, label)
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
            self.statusBar().showMessage(f"{label} sync failed: " + msg, 8000)
            return False, msg, None
        if cancelled:
            msg = (
                f"{label} sync cancelled. Both copies and the sync state "
                "were left unchanged."
            )
            self.statusBar().showMessage(msg, 8000)
            return False, msg, None
        msg = _cloud_result_text(result, label)
        conflict = getattr(result, "conflict_path", None)
        self.statusBar().showMessage(msg, 8000)
        return True, msg, conflict

    def _cloud_resolve_conflict(self, choice):
        """Apply a user's conflict choice from the main thread."""
        provider = self.cloud_provider()
        label = _cloud_label(provider)
        if self._cloud_uploading or self._cloud_syncing:
            return False, f"A {label} sync is already running.", None
        try:
            from . import cloud_sync
            client = self._cloud_client()
            if not client.is_connected:
                return False, f"{label} is not connected.", None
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
                    client, self.path, _cloud_state_path(), paths.backups_dir(),
                    provider_name=label)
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
            self.statusBar().showMessage(f"{label} sync failed: " + msg, 8000)
            return False, msg, None
        msg = _cloud_result_text(result, label)
        conflict = getattr(result, "conflict_path", None)
        self.statusBar().showMessage(msg, 8000)
        return True, msg, conflict

    def _mark_data_changed(self):
        if not getattr(self, "_cloud_auto_sync", True):
            return
        try:
            client = self._cloud_client()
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
        provider = self.cloud_provider()
        label = _cloud_label(provider)
        try:
            client = self._cloud_client()
            if not client.is_connected:
                return
        except Exception:
            return
        self._cloud_uploading = True
        self._cloud_upload_pending = False
        self._cloud_upload_thread = CloudUploadThread(
            self.path, _cloud_state_path(), paths.backups_dir(),
            client, label, self)
        self._cloud_upload_thread.done.connect(self._cloud_upload_finished)
        self._cloud_upload_thread.finished.connect(
            self._cloud_upload_thread.deleteLater)
        self._cloud_upload_thread.start()

    def _cloud_upload_finished(self, result, error):
        self._cloud_upload_thread = None
        self._cloud_uploading = False
        label = self.cloud_label()
        if error is not None:
            self.statusBar().showMessage(
                f"{label} upload failed: " + str(error), 8000)
        elif result is not None:
            if getattr(result, "action", "") == "conflict":
                self._cloud_upload_pending = False
                choice = _ask_cloud_conflict(self, result, label)
                if choice is None:
                    self.statusBar().showMessage(
                        f"{label} sync postponed. Both copies and the sync "
                        "state were left unchanged.", 8000)
                    return
                ok, msg, _conflict = self._cloud_resolve_conflict(choice)
                if not ok:
                    self.statusBar().showMessage(
                        f"{label} sync failed: " + msg, 8000)
                return
            if getattr(result, "action", "") == "needs_download":
                # Only the main thread may replace the open ledger.
                self._cloud_upload_pending = False
                self.cloud_sync_now(manual=False)
                return
            self.statusBar().showMessage(
                result.message or f"Uploaded to {label}", 6000)
        if self._cloud_upload_pending:
            self._cloud_upload_pending = False
            if self._cloud_auto_sync:
                self._cloud_upload_timer.start()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._update_nav_overflow()

    def showEvent(self, event):
        super().showEvent(event)
        QTimer.singleShot(0, self._update_nav_overflow)

    def closeEvent(self, event):
        if hasattr(self, "_cloud_upload_timer"):
            self._cloud_upload_timer.stop()
        thread = getattr(self, "_cloud_upload_thread", None)
        if thread is not None and thread.isRunning():
            thread.wait(3000)
        rules_thread = getattr(self, "_rules_thread", None)
        if rules_thread is not None and rules_thread.isRunning():
            rules_thread.wait(2000)
        super().closeEvent(event)

    def _toggle_theme(self):
        name = theme.toggle_name()
        theme.set_theme(name)
        self.settings.setValue("mode", name)
        self.settings.setValue("theme", theme.color_theme_name())
        self.settings.setValue("color_theme", theme.color_theme_name())
        self.settings.sync()
        self._apply_theme()

    def _apply_theme(self):
        c = theme.colors()
        m = theme.metrics()
        self.setStyleSheet(app_stylesheet())
        self.tabs.setIconSize(QSize(m["tab_icon"], m["tab_icon"]))
        icon_size = max(16, int(m["tab_icon"]))
        tab_icon_kinds = {
            "Worksheets": "worksheets", "Categories": "categories",
            "Income": "income", "Expenses": "expenses", "Wages": "wages",
            "BAS": "bas", "Data Health": "health", "Reports": "reports",
        }
        for i in range(self.tabs.count()):
            title = self.tabs.tabText(i)
            kind = tab_icon_kinds.get(title)
            if kind is None:
                continue
            icon = icons.tab_icon(kind)
            self.tabs.setTabIcon(i, icon)
            button = getattr(self, "nav_buttons", {}).get(title)
            if button is not None:
                button.setIcon(icon)
                button.setIconSize(QSize(icon_size, icon_size))
        for button in getattr(self, "nav_buttons", {}).values():
            button.setIconSize(QSize(icon_size, icon_size))
        for view in self.records.values():
            view.restyle()
        for ctype, table in self.cat_tables.items():
            table.setStyleSheet(table_style(self.cat_palette[ctype]))
            ui_tables.fit_table(table, mode="even")
        self.report_table.setStyleSheet(table_style("reports"))
        ui_tables.fit_table(self.report_table, mode="even")
        for label, key in self.banners:
            label.setStyleSheet(banner_style(key, size=13 if key in
                                             ("income_head", "expenses_head",
                                              "wages_head") else 15))
        for button, name, size in self._icon_buttons:
            button.setIcon(icons.action_icon(name, size, c["text"]))
        self.theme_btn.setIcon(icons.theme_toggle_icon(c["text"]))
        self.theme_btn.setToolTip(
            "Switch to light mode" if theme.is_dark() else "Switch to dark mode")
        watermark = getattr(self, "watermark", None)
        if watermark is not None:
            watermark.update()
        pad = m["page_margin"]
        for area in self.findChildren(QScrollArea):
            if area is getattr(self, "nav_scroll", None):
                continue
            content = area.widget()
            if content is not None and content.layout() is not None:
                content.layout().setContentsMargins(pad, pad, pad, pad)
        if hasattr(self, "bas_sheet"):
            self.bas_sheet.apply_theme()
        if hasattr(self, "health_tab"):
            self.health_tab.apply_theme()
        if hasattr(self, "worksheets_tab"):
            self.worksheets_tab.apply_theme()
        ui_tables.refresh_text_fits(self)
        self._update_nav_overflow()
        overlay = getattr(self, "_tutorial_overlay", None)
        if overlay is not None:
            try:
                overlay.apply_theme()
            except RuntimeError:
                self._tutorial_overlay = None
        self.update()

    def _make_watermark(self):
        self.watermark = FancyText(__app_name__)
        return self.watermark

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
        self.cat_panel = panel
        panel.setObjectName("categoryPanel")
        self.cat_title = QLabel("New")
        self.cat_title.setObjectName("sectionTitle")
        pv.addWidget(self.cat_title)
        self.cat_sub = QLabel("Add a new category or employee")
        self.cat_sub.setWordWrap(True)
        pv.addWidget(self.cat_sub)

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        self.cat_type = QComboBox()
        self.cat_type.setObjectName("categoryType")
        self.cat_type.addItems(["Income", "Expense", "Employee"])
        form.addRow("Category Type", self.cat_type)
        self.cat_name = QLineEdit()
        self.cat_name.setObjectName("categoryName")
        self.cat_name_lbl = QLabel("Category Name")
        form.addRow(self.cat_name_lbl, self.cat_name)
        self.cat_buse = QSpinBox()
        self.cat_buse.setObjectName("categoryBusinessUse")
        self.cat_buse.setRange(0, 100)
        self.cat_buse.setSuffix(" %")
        self.cat_buse.setValue(100)
        self.cat_buse_lbl = QLabel("Business Use %")
        form.addRow(self.cat_buse_lbl, self.cat_buse)
        self.cat_gst = QCheckBox("Includes GST")
        self.cat_gst.setObjectName("categoryIncludesGst")
        self.cat_gst.setChecked(True)
        form.addRow("", self.cat_gst)
        self.cat_capital = QCheckBox("Capital Expense")
        self.cat_capital.setObjectName("categoryCapital")
        form.addRow("", self.cat_capital)
        self.cat_super = QDoubleSpinBox()
        self.cat_super.setObjectName("categorySuper")
        self.cat_super.setRange(0, 100)
        self.cat_super.setDecimals(1)
        self.cat_super.setSuffix(" %")
        self.cat_super_lbl = QLabel("Super %")
        form.addRow(self.cat_super_lbl, self.cat_super)
        pv.addLayout(form)

        btns = QHBoxLayout()
        self.cat_cancel = self._action_button("cancel", "Cancel")
        self.cat_cancel.setObjectName("categoryCancel")
        self.cat_save = self._action_button("save", "Update")
        self.cat_save.setObjectName("categorySave")
        btns.addWidget(self.cat_cancel)
        btns.addWidget(self.cat_save)
        pv.addLayout(btns)
        self.cat_delete = self._action_button("delete", "Delete Category")
        self.cat_delete.setObjectName("categoryDelete")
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
            t.setObjectName(f"categoryTable_{ctype}")
            t.setAccessibleName(heading)
            t.setHorizontalHeaderLabels(cols)
            t.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
            t.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
            t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
            t.setAlternatingRowColors(True)
            t.setStyleSheet(table_style(pkey))
            t.verticalHeader().setVisible(False)
            t.itemSelectionChanged.connect(lambda c=ctype: self._cat_selected(c))
            ui_tables.attach_table_autofit(t, mode="even")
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
                ui_tables.fit_table(t, mode="even")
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
            ui_tables.fit_table(t, mode="even")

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
        self.report_panel = panel
        panel.setObjectName("reportPanel")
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
            b.setObjectName(f"reportKind_{kind}")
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
            b.setObjectName(f"reportPeriod_{key}")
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
            b.setObjectName(f"reportMode_{key}")
            b.setCheckable(True)
            self.report_mode_group.addButton(b)
            b.clicked.connect(lambda _c=False, k=key: self._set_report_mode(k))
            mrow.addWidget(b)
            self.report_mode_buttons[key] = b
        pv.addLayout(mrow)

        self.pl_period_label = QLabel("Choose a time period...")
        self.pl_period = QComboBox()
        self.pl_period.setObjectName("reportPeriodPicker")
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
        self.export_btn.setObjectName("reportExportButton")
        self.export_btn.setToolTip("Export this report as PDF, CSV, TSV or HTML")
        self.export_btn.clicked.connect(self._report_export_menu)
        header.addWidget(self.export_btn, 0, Qt.AlignmentFlag.AlignTop)
        right.addLayout(header)
        self.report_table = QTableWidget(0, 1)
        self.report_table.setObjectName("reportTable")
        self.report_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.report_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.report_table.setAlternatingRowColors(True)
        self.report_table.setStyleSheet(table_style("reports"))
        self.report_table.verticalHeader().setVisible(False)
        self.report_table.horizontalHeader().setStretchLastSection(False)
        ui_tables.attach_table_autofit(self.report_table, mode="even")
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
            ui_tables.fit_text_control(b)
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
        ui_tables.fit_table(t, mode="even")

    def _report_export_menu(self):
        if not self.ws or not hasattr(self, "report_data"):
            return
        menu = QMenu(self)
        a_pdf = menu.addAction("Export as PDF...")
        a_csv = menu.addAction("Export as CSV...")
        a_tsv = menu.addAction("Export as TSV...")
        a_html = menu.addAction("Export as HTML...")
        pos = self.export_btn.mapToGlobal(self.export_btn.rect().bottomLeft())
        chosen = menu.exec(pos)
        if chosen == a_pdf:
            self._export_report_pdf()
        elif chosen == a_csv:
            self._export_report_csv()
        elif chosen == a_tsv:
            self._export_report_tsv()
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
        if not path.lower().endswith(".html"):
            path += ".html"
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
                              bold_rows=rep.get("bold_rows"),
                              note="Generated from your own .qbs data. Not financial advice.")
        self.statusBar().showMessage("Wrote " + path)

    def _export_report_csv(self):
        self._export_report_text("csv", "CSV (*.csv)", ",")

    def _export_report_tsv(self):
        self._export_report_text("tsv", "TSV (*.tsv)", "\t")

    def _export_report_text(self, ext, flt, delimiter):
        if not self.ws or not hasattr(self, "report_data"):
            return
        rep = self.report_data
        safe = rep["title"].replace(" ", "_").replace("/", "_")
        path = self._asksave(f"{self.ws.fy}_{safe}.{ext}", flt)
        if not path:
            return
        if not path.lower().endswith("." + ext):
            path += "." + ext
        with open(path, "w", newline="", encoding="utf-8") as f:
            f.write(reports.table_text(rep["headers"], rep["rows"], delimiter))
        self.statusBar().showMessage("Wrote " + path)

    # ---- inline new-transaction panels ----------------------------------


    def _refresh_entry_categories(self):
        """Refill the category, type and employee choices from the worksheet."""
        if not self.ws:
            for panel in self.entry_panels.values():
                panel.clear_choices()
            return
        cats = self.db.transactions(self.ws, "categories")
        for kind, ctype in (("income", "INCOME"), ("expenses", "EXPENSE")):
            rows = [c for c in cats if (c.get("category_type") or "").upper() == ctype
                    and c.get("category")]
            defaults = {c["category"]: c.get("business_use") for c in rows}
            self.entry_panels[kind].set_choices(
                [c["category"] for c in rows], defaults=defaults)
        names = list(category_names(
            "wages", self.db.transactions(self.ws, "wages")))
        seen = {n.strip().lower() for n in names}
        for c in cats:
            name = str(c.get("category") or "").strip()
            if ((c.get("category_type") or "").upper() == "EMPLOYEE"
                    and name and name.lower() not in seen):
                seen.add(name.lower())
                names.append(name)
        self.entry_panels["wages"].set_choices(sorted(names, key=str.lower))

    # ---- data -----------------------------------------------------------
    def _clear_table_selection(self, table):
        if table is None:
            return
        table.clearSelection()
        table.setCurrentItem(None)

    def _clear_worksheet_views(self):
        """Empty every worksheet-dependent view when no worksheet is open."""
        self._shown = {}
        for view in self.records.values():
            view.show_rows([])
        for table in self.cat_tables.values():
            table.blockSignals(True)
            table.setRowCount(0)
            self._clear_table_selection(table)
            table.blockSignals(False)
        self.cat_edit_id = None
        if hasattr(self, "cat_title"):
            self._cat_new_mode()
        if hasattr(self, "bas_sheet"):
            self.bas_sheet.refresh()
        if hasattr(self, "report_table"):
            self.report_table.setRowCount(0)
            self._clear_table_selection(self.report_table)
        if hasattr(self, "report_title"):
            self.report_title.setText("No worksheet open")
        self.report_data = None
        for panel in self.entry_panels.values():
            panel.clear_choices()
            panel.reset()
        if hasattr(self, "health_tab"):
            self.health_tab.refresh()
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
        # The editor holds a rowid from the previous worksheet/database.
        if hasattr(self, "cat_title"):
            self._cat_new_mode()
        if hasattr(self, "no_worksheet_banner"):
            self.no_worksheet_banner.hide()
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
        if not hasattr(self, "bas_sheet"):
            return None
        return self.bas_sheet.quarter()


    def _visible_table_rows(self, kind):
        """The exact rows on screen for a records tab, in screen order."""
        if not self.ws:
            return []
        return list(self._shown.get(kind, []))

    def _refresh_table(self, *a):
        """Rebuild every records tab from the database and the filter controls."""
        if not self.ws:
            self._shown = {}
            for view in self.records.values():
                view.set_category_choices([])
                view.show_rows([])
            return
        self._refresh_entry_categories()
        for kind, view in self.records.items():
            rows = self.db.transactions(self.ws, kind)
            view.set_category_choices(category_names(kind, rows))
            needle = view.needle()
            hiding = view.hiding()
            shown = filter_rows(kind, rows, self.ws.tax_year, view.quarter(),
                                view.category_value(), needle, hiding)
            sort = self._sort_state.get(kind)
            if sort is None:
                view.set_sort(None)
            else:
                shown = sort_rows(kind, shown, sort[0], sort[1])
                view.set_sort(sort[0], sort[1])
            self._shown[kind] = shown
            ids = view.selected_ids()
            view.show_rows(shown, needle=needle, hiding=hiding)
            view.select_ids(ids)
            self._sync_panel(kind)

    def _selected_ids(self, kind):
        view = self.records.get(kind)
        return view.selected_ids() if view is not None else []

    def _selected_id(self, kind):
        ids = self._selected_ids(kind)
        return ids[0] if ids else None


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
        if kind in self.records:
            self._panel_add(kind)

    def _panel_add(self, kind):
        """Add the New panel's entry, once per repeat date (duplicates asked first)."""
        if not self.ws:
            return
        panel = self.entry_panels[kind]
        values = panel.values()
        problem = entry_error(kind, values)
        if problem:
            QMessageBox.information(self, "Add", problem)
            return
        rate = DataFile._gst_rate(self.ws)
        try:
            payloads = [build_payload(kind, replace(values, date=ds), {}, rate)
                        for ds in panel.repeat_dates()]
        except ValueError as e:
            QMessageBox.information(self, "Add", str(e))
            return
        added = skipped = 0
        try:
            # Ask about duplicates first: no write lock while a dialog is open.
            wanted = [data for data in payloads
                      if self._confirm_duplicate(kind, data)]
            skipped = len(payloads) - len(wanted)
            if wanted:
                with self.db.transaction():
                    for data in wanted:
                        self.db.add_transaction(self.ws, kind, data)
            added = len(wanted)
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
        panel.after_add()

    def _edit(self, kind):
        """Double-click: the row is already highlighted, so jump to Total."""
        if not self.ws or kind not in self.records or self._selected_id(kind) is None:
            return
        self.entry_panels[kind].focus_total()

    def _delete(self, kind):
        """Delete every highlighted entry (one or several), after confirming."""
        if not self.ws or kind not in self.records:
            return
        ids = self._selected_ids(kind)
        if not ids:
            return
        n = len(ids)
        text = "Delete this entry?" if n == 1 else f"Delete these {n} entries?"
        if QMessageBox.question(self, "Delete", text) != QMessageBox.StandardButton.Yes:
            return
        ok = True
        try:
            self.db.delete_transactions(self.ws, kind, ids)
        except Exception as e:
            ok = False
            QMessageBox.critical(self, "Error", str(e))
        self._refresh_table()
        self._refresh_bas()
        self._refresh_report()
        if ok:
            self.sound.play("delete")
            self._mark_data_changed()

    def _panel_update(self, kind):
        """Update the highlighted entry, or every highlighted income/expense entry.

        Blank panel fields keep each entry's own value. Batch edits ask first.
        """
        if not self.ws or kind not in self.records:
            return
        panel = self.entry_panels[kind]
        rows = self._selected_rows(kind)
        if not rows or panel.mode == "wages-batch":
            return
        values = panel.values()
        if panel.mode == "edit":
            problem = entry_error(kind, values)
            if problem:
                QMessageBox.information(self, "Update", problem)
                return
        rate = DataFile._gst_rate(self.ws)
        try:
            plan = [(row, build_payload(kind, values, row, rate)) for row in rows]
        except ValueError as e:
            QMessageBox.information(self, "Update", str(e))
            return
        n = len(plan)
        if n > 1:
            question = (f"Update {n} entries? Only the fields you filled in change. "
                        "Blank fields keep each entry's current value.")
            if QMessageBox.question(self, "Update entries", question) != QMessageBox.StandardButton.Yes:
                return
        dupes = [(row, data) for row, data in plan
                 if self.db.find_duplicate_transaction(
                     self.ws, kind, {**row, **data}, exclude_id=row.get("id")) is not None]
        if len(dupes) and n == 1:
            row, data = plan[0]
            if not self._confirm_duplicate(kind, {**row, **data}, exclude_id=row.get("id")):
                return
        elif len(dupes):
            if QMessageBox.question(
                    self, "Possible duplicates",
                    f"{len(dupes)} of these entries would match another entry with the "
                    "same date, category and amount. Update them anyway?",
            ) != QMessageBox.StandardButton.Yes:
                return
        ok = True
        try:
            with self.db.transaction():
                for row, data in plan:
                    self.db.update_transaction(
                        self.ws, kind, row.get("id"), data)
        except Exception as e:
            ok = False
            QMessageBox.critical(self, "Error", str(e))
        self._refresh_table()
        self._refresh_bas()
        self._sync_panel(kind, force=True)
        if ok:
            self.sound.play("success")
            self._mark_data_changed()

    def _selected_rows(self, kind):
        view = self.records.get(kind)
        return view.selected_rows() if view is not None else []

    def _sync_panel(self, kind, force=False):
        """Show the table selection in the entry panel (New, Edit or batch)."""
        if kind in self.records:
            self.entry_panels[kind].load_rows(self._selected_rows(kind), force=force)

    def _sort_column(self, kind, col):
        """Header click: sort ascending, then descending on the next click."""
        cur = self._sort_state.get(kind)
        descending = bool(cur and cur[0] == col and not cur[1])
        self._sort_state[kind] = (col, descending)
        self._refresh_table()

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
        try:
            self.bas_sheet.rules_check_started()
        except RuntimeError:
            pass
        self._rules_thread = RulesUpdateThread(self)
        if hasattr(self._rules_thread, "progress"):
            self._rules_thread.progress.connect(self._rules_progress)
        self._rules_thread.done.connect(self._rules_checked)
        self._rules_thread.start()

    def _rules_progress(self, downloaded, total):
        try:
            self.bas_sheet.rules_check_progress(downloaded, total)
        except RuntimeError:
            pass

    def _rules_checked(self, result):
        # New threads emit a structured dict; older callers/tests may pass a
        # path string (updated) or None (already up to date).
        structured = isinstance(result, dict)
        status = result.get("status") if structured else None
        if structured:
            path = result.get("path")
            if status == "error":
                try:
                    self.bas_sheet.rules_check_failed()
                except RuntimeError:
                    pass
                try:
                    self.statusBar().showMessage("Could not reach ATO rates", 6000)
                except RuntimeError:
                    pass
                return
            updated = status == "updated" or (status is None and bool(path))
        else:
            path = result
            updated = bool(path)
        checked_on = "unknown"
        try:
            data = rules_mod.load(path) if path else rules_mod.load()
            checked_on = data.get("checked_on", "unknown")
        except Exception:
            pass
        try:
            self.bas_sheet.rules_check_finished(
                updated=updated, checked_on=checked_on)
        except RuntimeError:
            pass
        try:
            if updated:
                self.statusBar().showMessage(
                    f"ATO rates updated - checked {checked_on}", 8000)
            else:
                self.statusBar().showMessage(
                    f"ATO rates up to date - checked {checked_on}", 6000)
            if not structured or updated or status == "up_to_date":
                self._refresh_rules_banner()
        except RuntimeError:
            pass

    # ---- BAS ------------------------------------------------------------
    def _values(self, quarter):
        return bas_values(self.db, self.ws, quarter)

    def _bas_changed(self):
        self._refresh_bas()
        self._mark_data_changed()

    def _refresh_bas(self, *a):
        self._refresh_rules_banner()
        if hasattr(self, "bas_sheet"):
            self.bas_sheet.refresh()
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
        # Open the new file first so a failure leaves the current one in use.
        try:
            new_db = DataFile(path, read_only=False)
        except (ValueError, OSError, sqlite3.Error) as exc:
            QMessageBox.warning(self, "Open a .qbs file",
                                f"Not a .qbs file: {exc}")
            return
        self.db.close()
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
        settings = bas_mod.export_settings(self.db.transactions(self.ws, "extras"), q)
        pdf_mod.bas_pdf(self.ws, self._values(q), q,
                        form=settings["form"],
                        gst_options=settings["gst_options"],
                        payg_set=settings["payg_set"],
                        path=p)
        self.statusBar().showMessage("Wrote " + p)

    def _export_bas_html(self):
        if not self.ws:
            return
        q = self._quarter()
        path = self._asksave(f"BAS_{self.ws.fy}.html", "HTML (*.html)")
        if not path:
            return
        if not path.lower().endswith(".html"):
            path += ".html"
        with open(path, "w", encoding="utf-8") as f:
            f.write(reports.bas_html(self.ws, self._values(q), q))
        self.statusBar().showMessage("Wrote " + path)

    def _export_bas_csv(self):
        if not self.ws:
            return
        q = self._quarter()
        path = self._asksave(f"BAS_{self.ws.fy}.csv", "CSV (*.csv)")
        if not path:
            return
        p = path if path.lower().endswith(".csv") else path + ".csv"
        with open(p, "w", newline="", encoding="utf-8") as f:
            f.write(bas_csv(self._values(q)))
        self.statusBar().showMessage("Wrote " + p)

    def _export_suffix(self, kind):
        """Filter description for exported titles, e.g. 'Q2 Oct-Dec - Sales'."""
        view = self.records[kind]
        parts = []
        if view.quarter():
            parts.append(bas_mod.QUARTERS[view.quarter()])
        if view.category_value():
            parts.append(view.category_value())
        if view.hiding() and view.needle():
            parts.append(f'search "{view.needle()}"')
        return " - ".join(parts) or None

    def _export_table_pdf(self, kind):
        if not self.ws:
            return
        path = self._asksave(f"{self.ws.fy}_{kind}.pdf", "PDF (*.pdf)")
        if not path:
            return
        p = path if path.lower().endswith(".pdf") else path + ".pdf"
        rows = self._visible_table_rows(kind)
        self._write_table_pdf(kind, rows, p, self._export_suffix(kind))
        self.statusBar().showMessage("Wrote " + p)

    def _write_table_pdf(self, kind, rows, path, suffix=None):
        w = self.ws
        rep = reports.build_detail_report(kind, rows, w.tax_year, title_suffix=suffix)
        pdf_mod.detail_pdf(
            rep["title"],
            [w.business_name, f"ABN: {w.abn or 'n/a'}"],
            rep["headers"], rep["rows"], path,
            rep["widths"], right_cols=rep.get("right_cols"),
            bold_rows=rep.get("bold_rows"),
            note="Generated from your own .qbs data. Not financial advice.")

    def _export_table_csv(self, kind):
        self._export_text_file(kind, tsv=False)

    def _export_table_tsv(self, kind):
        self._export_text_file(kind, tsv=True)

    def _export_text_file(self, kind, tsv):
        if not self.ws:
            return
        ext = "tsv" if tsv else "csv"
        path = self._asksave(f"{self.ws.fy}_{kind}.{ext}", f"{ext.upper()} (*.{ext})")
        if not path:
            return
        p = path if path.lower().endswith("." + ext) else path + "." + ext
        rows = self._visible_table_rows(kind)
        with open(p, "w", newline="", encoding="utf-8") as f:
            f.write(export_text(kind, rows, tsv=tsv))
        self.statusBar().showMessage("Wrote " + p)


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
        self.abn_status.setToolTip(ui_common.ABN_STATUS_TOOLTIP)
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
        hint = ui_common.muted_label(
            "Columns are cloned from an existing worksheet so the file stays "
            "compatible with other BAS software.")
        form.addRow("", hint)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok
                              | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        form.addRow(bb)

    def _update_abn_status(self, *a):
        ui_common.update_abn_status(self.abn.text(), self.abn_status)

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
        except (OSError, ValueError) as e:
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


def _conflict_prompt_box(result, provider_name="Google Drive", parent=None):
    """Build the cloud conflict chooser.

    Returns (box, local_btn, remote_btn, cancel_btn) so it can be inspected
    by offscreen tests without blocking on exec().
    """
    box = QMessageBox(parent)
    box.setIcon(QMessageBox.Icon.Warning)
    box.setWindowTitle(f"{provider_name} sync conflict")
    box.setText(
        f"Both this device and {provider_name} have changed since the last "
        "sync."
    )
    local_time = _format_sync_time(
        getattr(result, "local_modified_time", None))
    local_size = _format_sync_size(getattr(result, "local_size", None))
    remote_time = _format_sync_time(
        getattr(result, "remote_modified_time", None))
    remote_size = _format_sync_size(getattr(result, "remote_size", None))
    box.setInformativeText(
        "This device: " + local_time + " (" + local_size + ")\n"
        f"{provider_name}: " + remote_time + " (" + remote_size + ")\n\n"
        "Choose which copy to keep. The copy that is not kept is saved as a "
        "timestamped backup in the backups folder before anything is "
        "replaced or uploaded.\n\n"
        "Not now leaves both copies and the sync state unchanged."
    )
    local_btn = box.addButton(
        "Use this device (upload)", QMessageBox.ButtonRole.AcceptRole)
    remote_btn = box.addButton(
        f"Use {provider_name} (download)", QMessageBox.ButtonRole.AcceptRole)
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


def _ask_cloud_conflict(parent, result, provider_name="Google Drive"):
    """Show the conflict prompt and return 'local', 'remote' or None."""
    if QApplication.instance() is None:
        return None
    box, local_btn, remote_btn, _cancel = _conflict_prompt_box(
        result, provider_name,
        parent=QApplication.activeModalWidget() or parent,
    )
    box.exec()
    return _conflict_choice_from_clicked(
        box.clickedButton(), local_btn, remote_btn)


def _cloud_result_text(result, provider_name="Google Drive"):
    msg = getattr(result, "message", "") or f"{provider_name} sync complete."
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
        provider = _cloud_provider_from_settings(settings)
        label = _cloud_label(provider)
        from . import cloud_sync
        if provider == "google":
            client = cloud_sync.GoogleDriveClient(paths.config_dir())
        elif provider == "dropbox":
            client = cloud_sync.DropboxClient(paths.config_dir())
        else:
            client = cloud_sync.NextcloudClient(paths.config_dir())
        if not client.is_connected:
            return None
        engine = cloud_sync.SyncEngine(
            client, path, _cloud_state_path(), paths.backups_dir(),
            provider_name=label)
        result = engine.sync(on_conflict="ask")
        if getattr(result, "action", "") == "conflict":
            choice = _ask_cloud_conflict(None, result, label)
            if choice is None:
                return (
                    f"{label}: sync postponed. Both this device and "
                    f"{label} have changes; nothing was replaced."
                )
            result = engine.resolve_conflict(choice)
        msg = _cloud_result_text(result, label)
        return (f"{label}: " + msg) if msg else None
    except Exception as exc:                                    # noqa: BLE001
        print(f"{__app_name__}: cloud startup sync skipped: {exc}",
              file=sys.stderr)
        return "Cloud sync skipped: " + str(exc)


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
