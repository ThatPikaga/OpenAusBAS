"""First-run coach-mark tour for the OpenAusBAS desktop window.

The tour is a non-modal child overlay so it never blocks startup or requires a
compositor, and it works under ``QT_QPA_PLATFORM=offscreen``.  The spotlight
targets real widgets from the main window and the tooltip card follows the
active light/dark theme.
"""
import weakref

from PySide6.QtCore import QEvent, QPoint, QRect, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from . import theme

TUTORIAL_SEEN_KEY = "tutorial_seen"


def _as_bool(value, default=False):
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


def tutorial_seen(settings):
    """Return True once the user has skipped or finished the tour."""
    if settings is None:
        return False
    try:
        return _as_bool(settings.value(TUTORIAL_SEEN_KEY, False), False)
    except Exception:
        return False


def mark_tutorial_seen(settings):
    if settings is None:
        return
    try:
        settings.setValue(TUTORIAL_SEEN_KEY, True)
        settings.sync()
    except Exception:
        pass


def should_show_tutorial(settings):
    return not tutorial_seen(settings)


def _tab_index(win, label):
    tabs = getattr(win, "tabs", None)
    if tabs is None:
        return -1
    for i in range(tabs.count()):
        if tabs.tabText(i) == label:
            return i
    return -1


def _tab_page(win, label):
    tabs = getattr(win, "tabs", None)
    idx = _tab_index(win, label)
    if tabs is None or idx < 0:
        return None
    return tabs.widget(idx)


def build_steps(win):
    """Coach-mark steps targeting the real widgets on the main window."""
    return [
        {
            "key": "worksheet",
            "title": "Worksheet and navigation",
            "body": (
                "Choose the worksheet you are working on at the top, or use "
                "New worksheet, Delete worksheet and Import .qbs to manage "
                "your data files."
            ),
            "tab": None,
            "target": lambda w: [
                getattr(w, "pick", None),
                getattr(w, "new_btn", None),
                getattr(w, "del_btn", None),
                getattr(w, "import_btn", None),
            ],
        },
        {
            "key": "entry",
            "title": "Entry and editing",
            "body": (
                "Use the New form to add income or expenses, and the tables to "
                "search, review, edit or delete entries. Wages have their own "
                "tab, and Categories holds your income, expense and employee "
                "categories."
            ),
            "tab": "Income",
            "target": lambda w: [
                (getattr(w, "entry_panels", {}) or {}).get("income"),
                ((getattr(w, "tables", {}) or {}).get("income") or (None,))[0],
            ],
        },
        {
            "key": "bas",
            "title": "Period and BAS",
            "body": (
                "Pick the period at the top of the BAS tab to see calculated "
                "GST, PAYG and totals from your data and rules.json. Export "
                "the BAS to PDF or HTML from here."
            ),
            "tab": "BAS",
            "target": lambda w: [getattr(w, "bas_table", None)],
        },
        {
            "key": "calculator",
            "title": "Calculator",
            "body": (
                "Use the BAS Calculator for what-if figures: enter amounts by "
                "hand or load them from the current worksheet, then review "
                "the payment or refund."
            ),
            "tab": "Calculator",
            "target": lambda w: [getattr(w, "calc_tab", None)],
        },
        {
            "key": "reports",
            "title": "Reports",
            "body": (
                "Build Income, Expenses, Wages, Superannuation and Profit & "
                "Loss reports by period and GST mode."
            ),
            "tab": "Reports",
            "target": lambda w: [getattr(w, "report_table", None)],
        },
        {
            "key": "exports",
            "title": "Exports",
            "body": (
                "Use Export on the Reports tab, or the export buttons on the "
                "data and BAS tabs, to save PDF, CSV or HTML copies into your "
                "exports folder."
            ),
            "tab": "Reports",
            "target": lambda w: [getattr(w, "export_btn", None)],
        },
        {
            "key": "settings",
            "title": "Settings and theme",
            "body": (
                "Open Settings for themes, sound, Google Drive backup and this "
                "tutorial. The bottom-right toggle switches between light and "
                "dark mode."
            ),
            "tab": None,
            "target": lambda w: [
                getattr(w, "settings_btn", None),
                getattr(w, "theme_btn", None),
            ],
        },
        {
            "key": "finish",
            "title": "You're all set",
            "body": (
                "That's the tour. You can replay it any time from Settings -> "
                "Tutorial."
            ),
            "tab": None,
            "target": None,
        },
    ]


class TutorialOverlay(QWidget):
    """Dimmed overlay with a spotlight hole and a themed coach-mark card."""

    closed = Signal(str)

    def __init__(self, main_window, settings=None, steps=None, mark_seen=True,
                 parent=None):
        super().__init__(parent if parent is not None else main_window)
        self.main_window = main_window
        self.settings = settings if settings is not None else getattr(
            main_window, "settings", None)
        self.mark_seen = bool(mark_seen)
        self.steps = steps if steps is not None else build_steps(main_window)
        self.index = 0
        self.spot_rect = QRect()
        self._done = False
        self._original_tab = self._current_tab_index()

        self.setObjectName("tutorialOverlay")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setGeometry(main_window.rect())
        self._build_card()
        self._show_step(0)
        if main_window is not None:
            main_window.installEventFilter(self)

    # ---- construction ---------------------------------------------------
    def _build_card(self):
        self.card = QFrame(self)
        self.card.setObjectName("tutorialCard")
        layout = QVBoxLayout(self.card)
        layout.setContentsMargins(18, 14, 18, 14)
        layout.setSpacing(8)

        self.step_label = QLabel("")
        self.step_label.setObjectName("tutorialStep")
        layout.addWidget(self.step_label)

        self.title_label = QLabel("")
        self.title_label.setObjectName("tutorialTitle")
        self.title_label.setWordWrap(True)
        layout.addWidget(self.title_label)

        self.body_label = QLabel("")
        self.body_label.setObjectName("tutorialBody")
        self.body_label.setWordWrap(True)
        layout.addWidget(self.body_label)

        buttons = QHBoxLayout()
        buttons.setSpacing(6)
        self.back_btn = QPushButton("Back")
        self.back_btn.clicked.connect(self.back)
        buttons.addWidget(self.back_btn)
        self.skip_btn = QPushButton("Skip")
        self.skip_btn.clicked.connect(self.skip)
        buttons.addWidget(self.skip_btn)
        buttons.addStretch(1)
        self.next_btn = QPushButton("Next")
        self.next_btn.setObjectName("tutorialPrimary")
        self.next_btn.clicked.connect(self.next)
        buttons.addWidget(self.next_btn)
        layout.addLayout(buttons)
        self.apply_theme()

    def apply_theme(self):
        c = theme.colors()
        m = theme.metrics()
        border = max(1, int(m.get("border_width", 1)))
        radius = max(8, int(m.get("card_radius", 10)))
        title_px = max(16, int(round(18 * m.get("font_scale", 1.0))))
        body_px = max(12, int(round(13 * m.get("font_scale", 1.0))))
        self.card.setStyleSheet(
            f"QFrame#tutorialCard {{ background-color: {c['surface']};"
            f" border: {border + 1}px solid {c['accent']};"
            f" border-radius: {radius}px; }}"
            f"QLabel {{ background: transparent; color: {c['text']}; }}"
            f"QLabel#tutorialStep {{ color: {c['muted']}; font-weight: 600; }}"
            f"QLabel#tutorialTitle {{ color: {c['text']}; font-weight: 700;"
            f" font-size: {title_px}px; }}"
            f"QLabel#tutorialBody {{ color: {c['text']};"
            f" font-size: {body_px}px; }}"
            f"QPushButton {{ color: {c['text']}; padding: {m['button_padding']};"
            f" border-radius: {m['radius']}px; border: {border}px solid {c['border']};"
            f" background-color: {c['button_bg']}; }}"
            f"QPushButton:hover {{ background-color: {c['button_hover']};"
            f" border-color: {c['accent']}; }}"
            f"QPushButton:disabled {{ color: {c['muted']};"
            f" background-color: {c['disabled_bg']}; }}"
            f"QPushButton#tutorialPrimary {{ background-color: {c['accent_dark']};"
            f" color: #ffffff; border-color: {c['accent_dark']};"
            f" font-weight: 600; }}"
            f"QPushButton#tutorialPrimary:hover {{ background-color: {c['accent']};"
            f" border-color: {c['accent']}; }}"
        )
        self.update()

    # ---- state ----------------------------------------------------------
    def _current_tab_index(self):
        tabs = getattr(self.main_window, "tabs", None)
        try:
            return tabs.currentIndex() if tabs is not None else -1
        except Exception:
            return -1

    def _restore_tab(self):
        tabs = getattr(self.main_window, "tabs", None)
        if tabs is None or self._original_tab is None or self._original_tab < 0:
            return
        try:
            if self._original_tab < tabs.count():
                tabs.setCurrentIndex(self._original_tab)
        except Exception:
            pass

    @property
    def step(self):
        if 0 <= self.index < len(self.steps):
            return self.steps[self.index]
        return {}

    def _show_step(self, index):
        if not self.steps:
            self._finish("skip")
            return
        self.index = max(0, min(len(self.steps) - 1, int(index)))
        step = self.step
        tab = step.get("tab")
        tabs = getattr(self.main_window, "tabs", None)
        if tab and tabs is not None:
            tab_idx = _tab_index(self.main_window, tab)
            if tab_idx >= 0:
                tabs.setCurrentIndex(tab_idx)
        self.step_label.setText(
            f"Step {self.index + 1} of {len(self.steps)}")
        self.title_label.setText(step.get("title", ""))
        self.body_label.setText(step.get("body", ""))
        self.back_btn.setEnabled(self.index > 0)
        last = self.index >= len(self.steps) - 1
        self.next_btn.setText("Finish" if last else "Next")
        self._update_geometry()
        self.card.raise_()

    def next(self):
        if self.index >= len(self.steps) - 1:
            self._finish("finish")
        else:
            self._show_step(self.index + 1)

    def back(self):
        if self.index > 0:
            self._show_step(self.index - 1)

    def skip(self):
        self._finish("skip")

    def finish(self):
        self._finish("finish")

    def _finish(self, reason):
        if self._done:
            return
        self._done = True
        self._restore_tab()
        if self.mark_seen:
            mark_tutorial_seen(self.settings)
        try:
            self.closed.emit(reason)
        except Exception:
            pass
        self.hide()
        self.deleteLater()

    # ---- geometry/painting ----------------------------------------------
    def _target_rect(self):
        step = self.step
        target = step.get("target")
        if target is None:
            return QRect()
        try:
            widgets = target(self.main_window) if callable(target) else target
        except Exception:
            widgets = []
        if isinstance(widgets, QWidget):
            widgets = [widgets]
        widgets = widgets or []
        rect = QRect()
        parent = self.main_window if self.main_window is not None else self
        offset = self.pos()
        for widget in widgets:
            if widget is None:
                continue
            try:
                if not widget.isVisible():
                    continue
                if widget is parent:
                    top_left = QPoint(0, 0)
                else:
                    top_left = widget.mapTo(parent, QPoint(0, 0))
                candidate = QRect(top_left, widget.size()).translated(-offset)
            except (RuntimeError, TypeError, AttributeError):
                continue
            if candidate.width() <= 0 or candidate.height() <= 0:
                continue
            rect = candidate if rect.isNull() else rect.united(candidate)
        if rect.isNull():
            return QRect()
        return rect.intersected(self.rect())

    def _update_geometry(self):
        parent = self.main_window
        if parent is not None:
            self.setGeometry(parent.rect())
        raw = self._target_rect()
        if raw.isNull():
            self.spot_rect = QRect()
        else:
            margin = 5
            self.spot_rect = raw.adjusted(-margin, -margin, margin, margin).intersected(
                self.rect())
        self._position_card()
        self.update()

    def _position_card(self):
        width = max(1, self.width())
        height = max(1, self.height())
        card_w = min(440, max(260, width - 32))
        self.card.setFixedWidth(card_w)
        self.card.layout().activate()
        self.card.adjustSize()
        card_h = max(110, self.card.sizeHint().height())
        card_h = min(card_h, max(110, height - 24))
        margin = 16
        gap = 16
        spot = self.spot_rect
        if spot.isNull():
            x = (width - card_w) // 2
            y = (height - card_h) // 2
        else:
            below = spot.bottom() + gap
            above = spot.top() - gap - card_h
            if below + card_h <= height - margin:
                y = below
            elif above >= margin:
                y = above
            else:
                y = (height - card_h) // 2
            x = spot.center().x() - card_w // 2
        x = max(margin, min(x, max(margin, width - card_w - margin)))
        y = max(margin, min(y, max(margin, height - card_h - margin)))
        self.card.setGeometry(int(x), int(y), int(card_w), int(card_h))
        self.card.raise_()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        c = theme.colors()
        m = theme.metrics()
        alpha = 165 if theme.is_dark() else 130
        dim = QColor(0, 0, 0, alpha)
        radius = max(8, int(m.get("card_radius", 10)))
        if not self.spot_rect.isNull():
            hole = QPainterPath()
            hole.addRoundedRect(QRectF(self.spot_rect), radius, radius)
            shade = QPainterPath()
            shade.addRect(QRectF(self.rect()))
            shade = shade.subtracted(hole)
            painter.fillPath(shade, dim)
            glow = QColor(c["accent"])
            glow.setAlpha(80)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(glow, 7))
            painter.drawRoundedRect(QRectF(self.spot_rect), radius, radius)
            painter.setPen(QPen(QColor(c["accent"]), 2))
            painter.drawRoundedRect(QRectF(self.spot_rect), radius, radius)
        else:
            painter.fillRect(self.rect(), dim)
        painter.end()

    # ---- events ---------------------------------------------------------
    def show_overlay(self):
        self.setGeometry(self.main_window.rect())
        self.show()
        self.raise_()
        self.setFocus(Qt.FocusReason.OtherFocusReason)
        self._update_geometry()

    def eventFilter(self, obj, event):
        if obj is self.main_window and event.type() in (
                QEvent.Type.Resize, QEvent.Type.Show,
                QEvent.Type.WindowStateChange):
            if not self._done:
                self._update_geometry()
        return super().eventFilter(obj, event)

    def keyPressEvent(self, event):
        key = event.key()
        if key == Qt.Key.Key_Escape:
            self.skip()
        elif key in (Qt.Key.Key_Right, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.next()
        elif key == Qt.Key.Key_Left:
            self.back()
        else:
            super().keyPressEvent(event)

    def closeEvent(self, event):
        if not self._done:
            self._done = True
            self._restore_tab()
            if self.mark_seen:
                mark_tutorial_seen(self.settings)
            try:
                self.closed.emit("closed")
            except Exception:
                pass
        super().closeEvent(event)


def show_tutorial(main_window, settings=None, mark_seen=True):
    """Show the tour, closing any overlay already attached to the window."""
    if settings is None:
        settings = getattr(main_window, "settings", None)
    existing = getattr(main_window, "_tutorial_overlay", None)
    if existing is not None:
        try:
            existing.close()
        except Exception:
            pass
    overlay = TutorialOverlay(main_window, settings=settings,
                              mark_seen=mark_seen)
    try:
        main_window._tutorial_overlay = overlay
    except Exception:
        pass

    win_ref = weakref.ref(main_window)
    overlay_ref = weakref.ref(overlay)

    def _cleanup(_reason=None):
        try:
            win = win_ref()
            current = overlay_ref()
            if win is not None and current is not None:
                if getattr(win, "_tutorial_overlay", None) is current:
                    win._tutorial_overlay = None
        except Exception:
            pass

    overlay.closed.connect(_cleanup)
    if main_window is not None and not main_window.isVisible():
        try:
            main_window.show()
        except Exception:
            pass
    QApplication.processEvents()
    overlay.show_overlay()
    return overlay


def maybe_show_tutorial(main_window, settings=None):
    """Show the tour only if it has not been completed or skipped yet."""
    if settings is None:
        settings = getattr(main_window, "settings", None)
    if not should_show_tutorial(settings):
        return None
    return show_tutorial(main_window, settings=settings)
