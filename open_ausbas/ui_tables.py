"""Shared table column auto-fit and text-control sizing helpers.

Tables sized through this module always fit their headings and cell contents.
Spare viewport width is shared evenly between columns by default, while the
Records tabs can keep their flexible Notes column via ``mode="flex_last"``.
Long content grows a column and lets the table scroll horizontally instead of
truncating it.  A small event filter re-fits after resize, style, font and
theme changes.
"""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import (
    QAbstractButton,
    QComboBox,
    QHeaderView,
    QPushButton,
    QTabBar,
)

from . import theme

# Extra breathing room around text, on top of the style's own padding.
HEADER_PADDING = 24
CELL_PADDING = 14
CELL_WIDGET_PADDING = 8
MIN_COLUMN_WIDTH = 28

_REFIT_EVENTS = {
    QEvent.Type.Resize,
    QEvent.Type.Show,
    QEvent.Type.StyleChange,
    QEvent.Type.FontChange,
    QEvent.Type.Polish,
    QEvent.Type.PolishRequest,
}
_TEXT_EVENTS = {
    QEvent.Type.StyleChange,
    QEvent.Type.FontChange,
    QEvent.Type.Polish,
    QEvent.Type.PolishRequest,
    QEvent.Type.Show,
}


# ---------------------------------------------------------------------------
# Table column fitting
# ---------------------------------------------------------------------------
def _header_required_width(table, column):
    hdr = table.horizontalHeader()
    try:
        hint = int(hdr.sectionSizeHint(column))
    except Exception:
        hint = 0
    item = table.horizontalHeaderItem(column)
    text = item.text() if item is not None else ""
    fm = hdr.fontMetrics()
    bold_font = hdr.font()
    bold_font.setBold(True)
    bold_w = QFontMetrics(bold_font).horizontalAdvance(text)
    text_w = max(fm.horizontalAdvance(text), bold_w)
    return max(hint, text_w + HEADER_PADDING)


def _item_width(fm, text):
    if not text:
        return 0
    return fm.horizontalAdvance(str(text)) + CELL_PADDING


def _content_width(table, column, footer=None):
    width = max(0, int(table.sizeHintForColumn(column)))
    fm = table.fontMetrics()
    base_bold = table.font().bold()
    for row in range(table.rowCount()):
        item = table.item(row, column)
        if item is not None and item.text():
            item_font = item.font()
            if item_font.bold() != base_bold:
                width = max(width, _item_width(QFontMetrics(item_font), item.text()))
            else:
                width = max(width, _item_width(fm, item.text()))
        cell = table.cellWidget(row, column)
        if cell is not None:
            cell_w = max(
                cell.sizeHint().width(),
                cell.minimumSizeHint().width(),
            )
            width = max(width, int(cell_w) + CELL_WIDGET_PADDING)
    if footer is not None and column < footer.columnCount():
        width = max(width, int(footer.sizeHintForColumn(column)))
        ffm = footer.fontMetrics()
        footer_bold = footer.font().bold()
        for row in range(footer.rowCount()):
            item = footer.item(row, column)
            if item is not None and item.text():
                item_font = item.font()
                if item_font.bold() != footer_bold:
                    width = max(width,
                                _item_width(QFontMetrics(item_font), item.text()))
                else:
                    width = max(width, _item_width(ffm, item.text()))
    return width


def natural_widths(table, footer=None):
    """Minimum width needed by every column (heading, cells and footer)."""
    if table is None or table.columnCount() <= 0:
        return []
    widths = []
    for column in range(table.columnCount()):
        widths.append(max(
            MIN_COLUMN_WIDTH,
            _header_required_width(table, column),
            _content_width(table, column, footer),
        ))
    return widths


def _apply_widths(table, footer, widths):
    hdr = table.horizontalHeader()
    hdr.setStretchLastSection(False)
    old_block = hdr.blockSignals(True)
    try:
        for column, width in enumerate(widths):
            if hdr.sectionResizeMode(column) != QHeaderView.ResizeMode.Interactive:
                hdr.setSectionResizeMode(column, QHeaderView.ResizeMode.Interactive)
            table.setColumnWidth(column, int(width))
            if footer is not None and column < footer.columnCount():
                footer.setColumnWidth(column, int(width))
        try:
            # Refresh the scroll range immediately when columns exceed the
            # viewport instead of waiting for another layout pass.
            table.doItemsLayout()
        except Exception:
            pass
    finally:
        hdr.blockSignals(old_block)


def fit_table(table, footer=None, mode="even", flex_col=None, natural=None):
    """Fit all columns to headings/content and distribute spare width.

    ``mode="even"`` shares leftover viewport width evenly across every column
    after natural widths are met.  ``mode="flex_last"`` (or an explicit
    ``flex_col``) gives leftover width to one flexible column, as the Records
    Notes columns require.  Columns are never narrowed below their natural
    width; the table scrolls horizontally instead.
    """
    if table is None or table.columnCount() <= 0:
        return []
    if natural is None:
        natural = natural_widths(table, footer)
    else:
        natural = list(natural)
    count = len(natural)
    widths = list(natural)
    try:
        viewport = int(table.viewport().width())
    except Exception:
        viewport = 0
    if viewport > 0:
        used = sum(natural)
        spare = max(0, viewport - used)
        if spare:
            if mode == "even" and not isinstance(flex_col, int):
                share, extra = divmod(spare, count)
                widths = [w + share + (1 if i < extra else 0)
                          for i, w in enumerate(natural)]
            else:
                col = flex_col if isinstance(flex_col, int) else count - 1
                if 0 <= col < count:
                    used_others = used - natural[col]
                    widths[col] = max(natural[col], viewport - used_others)
    _apply_widths(table, footer, widths)
    return widths


def fit_flex_column(table, footer=None, column=None, natural_width=0):
    """Keep one flexible column at least natural_width and fill spare width."""
    if table is None or table.columnCount() <= 0:
        return 0
    if column is None:
        column = table.columnCount() - 1
    if not (0 <= column < table.columnCount()):
        return 0
    used = sum(table.columnWidth(j) for j in range(column))
    leftover = table.viewport().width() - used
    width = max(int(natural_width), int(leftover))
    if table.columnWidth(column) != width:
        table.setColumnWidth(column, width)
    if (footer is not None and column < footer.columnCount()
            and footer.columnWidth(column) != width):
        footer.setColumnWidth(column, width)
    return width


class TableAutoFitter(QObject):
    """Event filter that refreshes column widths when a table changes size."""

    def __init__(self, table, footer=None, mode="even", flex_col=None):
        super().__init__(table)
        self.table = table
        self.footer = footer
        self.mode = mode
        self.flex_col = flex_col
        self._busy = False
        self._pending = False
        self._watched = [table]
        viewport = table.viewport()
        if viewport is not None and viewport is not table:
            self._watched.append(viewport)
        for widget in self._watched:
            widget.installEventFilter(self)

    def configure(self, footer=None, mode=None, flex_col=None, _unset=object()):
        self.footer = footer
        if mode is not None:
            self.mode = mode
        if flex_col is not _unset:
            self.flex_col = flex_col

    def fit(self):
        if self._busy:
            self._pending = True
            return []
        result = []
        # A resize can arrive while the first fit is still running (the table
        # resize event precedes the viewport resize). Repeat once the layout
        # has settled so the final widths use the real viewport.
        for _attempt in range(4):
            self._pending = False
            self._busy = True
            try:
                result = fit_table(self.table, footer=self.footer,
                                   mode=self.mode, flex_col=self.flex_col)
            finally:
                self._busy = False
            if not self._pending:
                break
        return result

    def eventFilter(self, obj, event):
        if event.type() in _REFIT_EVENTS:
            if self._busy:
                self._pending = True
            else:
                self.fit()
        return False


def attach_table_autofit(table, footer=None, mode="even", flex_col=None):
    """Attach (or update) the shared resize/style auto-fitter for a table."""
    fitter = getattr(table, "_auto_fitter", None)
    if fitter is None:
        fitter = TableAutoFitter(table, footer=footer, mode=mode,
                                 flex_col=flex_col)
        table._auto_fitter = fitter
    else:
        fitter.configure(footer=footer, mode=mode, flex_col=flex_col)
    fitter.fit()
    return fitter


# ---------------------------------------------------------------------------
# Text-bearing controls (buttons, combos, tabs)
# ---------------------------------------------------------------------------
def _px_values(spec):
    values = []
    for token in str(spec or "").replace(",", " ").split():
        token = token.strip().lower().replace("px", "")
        try:
            values.append(float(token))
        except ValueError:
            continue
    return values


def _horizontal_padding(spec, default=12):
    values = _px_values(spec)
    if not values:
        return default * 2
    if len(values) == 1:
        return values[0] * 2
    if len(values) == 2:
        return values[1] * 2
    if len(values) == 3:
        return values[1] * 2
    return values[1] + values[3]


def _control_chrome(widget):
    """Horizontal padding, border and icon room needed around control text."""
    m = theme.metrics()
    border = float(m.get("border_width", 1) or 1)
    if isinstance(widget, QComboBox):
        pad = _horizontal_padding(m.get("combo_padding"), 12)
        return pad + 2 * border + 8
    pad = _horizontal_padding(m.get("button_padding"), 12)
    return pad + 2 * border + 6


def text_control_width(widget):
    """Minimum width that keeps a text-bearing control's label unclipped."""
    if widget is None:
        return 0
    if isinstance(widget, QComboBox):
        text = widget.currentText() or ""
    elif isinstance(widget, QAbstractButton):
        text = widget.text() or ""
        if not text and widget.icon().isNull():
            return 0
    elif isinstance(widget, QTabBar):
        return 0
    else:
        text = getattr(widget, "text", lambda: "")() or ""
    if not text and not (isinstance(widget, QAbstractButton)
                         and not widget.icon().isNull()):
        return 0
    widget.ensurePolished()
    fm = widget.fontMetrics()
    text_w = fm.horizontalAdvance(text)
    icon_w = 0
    if isinstance(widget, QAbstractButton) and not widget.icon().isNull():
        size = widget.iconSize()
        icon_w = max(16, size.width()) + (8 if text else 0)
    needed = text_w + icon_w + _control_chrome(widget)
    try:
        needed = max(needed, int(widget.sizeHint().width()))
    except Exception:
        pass
    return int(needed + 0.999)


def fit_text_control(widget):
    """Give a text-bearing button/combo enough minimum width for its label."""
    if widget is None:
        return 0
    needed = text_control_width(widget)
    if needed <= 0:
        return 0
    if isinstance(widget, QTabBar):
        return 0
    base_min = getattr(widget, "_base_min_width", None)
    if base_min is None:
        base_min = widget.minimumWidth()
        widget._base_min_width = base_min
    max_w = widget.maximumWidth()
    if max_w < needed:
        # A maximum width smaller than the label would clip it.
        widget.setMaximumWidth(16777215)
    minimum = max(int(base_min), int(needed))
    if widget.minimumWidth() != minimum:
        widget.setMinimumWidth(minimum)
    widget.updateGeometry()
    return minimum


def fit_tab_bar(tabbar):
    """Keep tab labels at their natural width, scrolling instead of clipping."""
    if tabbar is None:
        return
    tabbar.setElideMode(Qt.TextElideMode.ElideNone)
    tabbar.setUsesScrollButtons(True)
    tabbar.setExpanding(False)
    tabbar.updateGeometry()


class _TextAutoSizer(QObject):
    def __init__(self, widget, is_tabbar=False):
        super().__init__(widget)
        self.widget = widget
        self.is_tabbar = is_tabbar
        self._busy = False
        widget.installEventFilter(self)

    def _apply(self):
        if self._busy:
            return
        self._busy = True
        try:
            if self.is_tabbar:
                fit_tab_bar(self.widget)
            else:
                fit_text_control(self.widget)
        finally:
            self._busy = False

    def eventFilter(self, obj, event):
        if self._busy:
            return False
        if event.type() in _TEXT_EVENTS:
            self._apply()
        return False


def _iter_text_controls(root):
    if root is None:
        return
    controls = []
    if isinstance(root, (QPushButton, QComboBox, QTabBar)):
        controls.append(root)
    controls.extend(root.findChildren(QPushButton))
    controls.extend(root.findChildren(QComboBox))
    controls.extend(root.findChildren(QTabBar))
    seen = set()
    for control in controls:
        ident = id(control)
        if ident in seen:
            continue
        seen.add(ident)
        yield control


def install_text_autofit(root):
    """Install/refresh auto-sizing on all text controls below ``root``."""
    for control in _iter_text_controls(root):
        if isinstance(control, QTabBar):
            if not hasattr(control, "_text_auto_sizer"):
                control._text_auto_sizer = _TextAutoSizer(control, is_tabbar=True)
            fit_tab_bar(control)
        elif isinstance(control, QComboBox):
            if not getattr(control, "_text_auto_sizer", None):
                control._text_auto_sizer = _TextAutoSizer(control)
            fit_text_control(control)
        elif isinstance(control, QPushButton):
            if not control.text():
                continue
            if not getattr(control, "_text_auto_sizer", None):
                control._text_auto_sizer = _TextAutoSizer(control)
            fit_text_control(control)


def refresh_text_fits(root):
    """Re-fit text controls after a stylesheet/layout/theme change."""
    install_text_autofit(root)


# Convenience alias for callers that only need the button case.
def fit_button(button):
    return fit_text_control(button)
