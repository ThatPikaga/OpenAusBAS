import os
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent, QSettings, Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QProgressBar,
    QPushButton,
    QScrollArea,
)

from open_ausbas import gui_qt, theme, ui_tutorial
from open_ausbas.db import DataFile
from open_ausbas.ui_settings import SettingsDialog


class TestTutorial(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        theme.set_theme("light")
        theme.set_layout("classic")
        theme.set_ui_style("rounded")
        self.tmp = tempfile.mkdtemp()
        qbs = os.path.join(self.tmp, "data", "OpenAusBAS.qbs")
        with DataFile(qbs, read_only=False) as db:
            db.create_worksheet("Test Co", abn="51824753556", tax_year=2025)
        self.settings = QSettings(
            os.path.join(self.tmp, "settings.ini"), QSettings.Format.IniFormat)
        patches = [
            patch.object(gui_qt, "_make_settings", lambda: self.settings),
            patch.object(gui_qt.App, "_start_rules_check", lambda self: None),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        self.win = gui_qt.App(qbs)
        self.win.cloud_status_info = lambda: {
            "available": False, "configured": False, "connected": False,
            "email": None, "detail": "unavailable in test",
        }
        self.win.show()
        self.app.processEvents()
        self.addCleanup(self._close_window)

    def _close_window(self):
        try:
            overlay = getattr(self.win, "_tutorial_overlay", None)
            if overlay is not None:
                overlay.skip()
        except Exception:
            pass
        self.app.processEvents()
        try:
            self.win.db.close()
        except Exception:
            pass
        self.win.close()
        self.settings.sync()
        self.app.processEvents()
        self.win.deleteLater()
        self.app.processEvents()
        self.win = None

    # ---- helpers --------------------------------------------------------
    def _step_index(self, overlay, key):
        return [s["key"] for s in overlay.steps].index(key)

    def _goto(self, overlay, key):
        index = self._step_index(overlay, key)
        overlay._show_step(index)
        self.app.processEvents()
        return index

    def _pump(self, n=2):
        for _ in range(n):
            self.app.processEvents()

    def _advance_one(self, overlay):
        """Advance one step, satisfying hands-on steps safely."""
        if overlay._requires_click:
            overlay._on_required_target_activated()
            self._pump(2)
        else:
            overlay.next_btn.click()
            self.app.processEvents()

    def _required_target(self, overlay):
        targets = overlay._required_targets
        self.assertTrue(targets, f"step {overlay.step['key']} has no target")
        for target in targets:
            try:
                if target is not None and target.isVisible():
                    return target
            except RuntimeError:
                continue
        return targets[0]

    # ---- lifecycle ------------------------------------------------------
    def test_first_launch_shows_once(self):
        self.assertFalse(ui_tutorial.tutorial_seen(self.settings))
        overlay = ui_tutorial.maybe_show_tutorial(self.win, self.settings)
        self.assertIsNotNone(overlay)
        self.assertTrue(overlay.isVisible())
        self.assertEqual(overlay.index, 0)
        overlay.skip()
        self.app.processEvents()
        self.assertTrue(ui_tutorial.tutorial_seen(self.settings))
        self.assertIsNone(
            ui_tutorial.maybe_show_tutorial(self.win, self.settings))

    def test_skip_button_closes_and_persists(self):
        overlay = ui_tutorial.show_tutorial(self.win, self.settings)
        reasons = []
        overlay.closed.connect(reasons.append)
        self.assertTrue(overlay.isVisible())
        overlay.skip_btn.click()
        self.app.processEvents()
        self.assertFalse(overlay.isVisible())
        self.assertEqual(reasons, ["skip"])
        self.assertTrue(ui_tutorial.tutorial_seen(self.settings))
        self.assertIsNone(getattr(self.win, "_tutorial_overlay", None))

    def test_dismiss_via_close_marks_seen(self):
        overlay = ui_tutorial.show_tutorial(self.win, self.settings)
        self.assertTrue(overlay.isVisible())
        overlay.close()
        self.app.processEvents()
        self.assertFalse(overlay.isVisible())
        self.assertTrue(ui_tutorial.tutorial_seen(self.settings))

    def test_escape_key_closes_and_marks_seen(self):
        overlay = ui_tutorial.show_tutorial(self.win, self.settings)
        event = QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Escape,
                          Qt.KeyboardModifier.NoModifier)
        overlay.keyPressEvent(event)
        self.app.processEvents()
        self.assertFalse(overlay.isVisible())
        self.assertTrue(ui_tutorial.tutorial_seen(self.settings))

    def test_next_back_and_done_step(self):
        overlay = ui_tutorial.show_tutorial(self.win, self.settings)
        total = len(overlay.steps)
        self.assertGreaterEqual(total, 30)
        self.assertLessEqual(total, 42)
        self.assertFalse(overlay.back_btn.isEnabled())
        self._advance_one(overlay)
        self.assertEqual(overlay.index, 1)
        self.assertTrue(overlay.back_btn.isEnabled())
        overlay.back_btn.click()
        self.app.processEvents()
        self.assertEqual(overlay.index, 0)
        for _ in range(total - 1):
            self._advance_one(overlay)
            self.assertLessEqual(overlay.index, total - 1)
        self.assertEqual(overlay.index, total - 1)
        self.assertEqual(overlay.step["key"], "finish")
        self.assertEqual(overlay.next_btn.text(), "Done")
        self.assertTrue(overlay.next_btn.isEnabled())
        overlay.next_btn.click()
        self.app.processEvents()
        self.assertFalse(overlay.isVisible())
        self.assertTrue(ui_tutorial.tutorial_seen(self.settings))

    def test_tutorial_covers_expected_areas(self):
        overlay = ui_tutorial.show_tutorial(self.win, self.settings)
        keys = [step["key"] for step in overlay.steps]
        for key in ("welcome", "worksheet_bar", "worksheet_dialog",
                    "worksheet_manager", "worksheet_table",
                    "categories_nav", "categories_overview",
                    "category_fields", "categories_save",
                    "records_nav", "income", "expenses", "wages",
                    "records_tools", "records_search",
                    "records_export_demo", "repeats",
                    "bas_nav", "bas_overview", "bas_form_gst",
                    "bas_extras", "data_health", "bas_actions",
                    "reports_nav", "reports", "reports_mode",
                    "report_transactions", "exports", "files",
                    "cloud_sync", "settings", "settings_tabs", "updates",
                    "finish"):
            self.assertIn(key, keys)
        combined = "\n".join(str(step.get("body", ""))
                             for step in overlay.steps)
        for term in (
                "data folder", "New worksheet", "ABN", "tax year", "GST rate",
                "Categories", "Income with GST", "GST-Free Income",
                "Export Income", "Capital Expense", "Business Use",
                "PAYG Tax Withheld", "Withheld No ABN", "Withheld Other",
                "Superannuation", "Repeats",
                "duplicate", "Show All Options", "G1", "G2", "G3", "G10",
                "G11", "G21", "G22", "G24", "1A", "1B",
                "W1", "W2", "W3", "W4", "W5", "5A", "6A", "6B", "7C", "7D",
                "1C", "1D", "1E", "1F", "8A", "8B", "does not lodge",
                "Data Health", "Profit and Loss", "PDF", "CSV",
                "Monthly", "July to June", "GST Summary", "PAYG Withholding",
                "Copy summary", "Edit", "T7", "T8", "T9", "T4",
                "Up to Date", "Export BAS PDF", "OpenAusBAS footer",
                "HTML", "backups/", "exports/", "openausbas-sync.qbs",
                "Sync now", "Disconnect", "conflict", "no OpenAusBAS server",
                "Classic", "Theme", "Layout", "Spacious", "Compact",
                "Rounded", "High Contrast", "Sound effects", "About",
                "MIT", "GitHub", "ATO", "not tax advice", "does not lodge",
                "stays on this device", "offline", "system default",
                "Update now", "Later",
                "Tutorial", "single top navigation row",
                "far top-left", "Categories", "Income", "Expenses", "Wages",
                "BAS", "Data Health", "Reports",
                "OpenAusBAS watermark", "status bar", "WORKSHEET MANAGER",
                "Worksheet Manager", "Show All", "Hide Completed",
                "Import .qbs", "Copy Income and Expense Categories",
                "Mark Completed", "Reopen", "blue folder icon",
                "green check icon", "orange pencil icon", "red bin icon",
                "switches to the **BAS**", "Created", "Business Name",
                "Tax Year", "ABN", "GST", "double-click", "Update",
                "Delete This Entry", "Income Transactions",
                "Expenses Transactions", "Wages Transactions", "Totals",
                "unused", "search", "Filter", "TOTAL", "FILTERED",
                "Export TSV", "Page N of M", "Shift", "Use this device",
                "Use Google Drive", "Not now",
                "non-blocking", "hands-on", "blank practice worksheet",
                "fake pointer", "click ripple", "watch",
                "Delete Category", "Q1"):
            self.assertIn(term, combined, f"tutorial missing {term!r}")
        for stale in ("Manage worksheets", "Worksheet** selector",
                      "New worksheet** card", "stacked", "Calculator",
                      "Full export", "scratchpad", "no Edit button",
                      "Qt widget style", "seven themes/layouts",
                      "Qt widget style applies on OK"):
            self.assertNotIn(stale, combined, f"tutorial still mentions {stale!r}")
        chapters = {step.get("chapter") for step in overlay.steps}
        self.assertGreaterEqual(len(chapters), 8)
        overlay.skip()

    # ---- non-blocking interactive overlay ------------------------------
    def test_overlay_is_mouse_transparent_and_card_is_separate(self):
        overlay = ui_tutorial.show_tutorial(self.win, self.settings)
        self.app.processEvents()
        # Scrim is mouse-transparent; card is a normal interactive sibling.
        self.assertTrue(overlay.testAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents))
        self.assertFalse(overlay.card.testAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents))
        self.assertIsInstance(overlay.card, QFrame)
        self.assertIs(overlay.card.parentWidget(), self.win)
        self.assertIsNot(overlay.card.parentWidget(), overlay)
        self.assertEqual(overlay.windowModality(),
                         Qt.WindowModality.NonModal)
        self.assertIsNone(QApplication.activeModalWidget())
        # The card is not a full-screen blocker: it sits inside the window.
        self.assertTrue(overlay.card.geometry().width() < self.win.width())
        self.assertTrue(overlay.card.geometry().height() < self.win.height())
        self.assertTrue(overlay.rect().contains(overlay.card.geometry()))
        # Card buttons still work.
        overlay.back_btn.click()
        self.app.processEvents()
        self.assertEqual(overlay.index, 0)
        overlay.next_btn.click()
        self.app.processEvents()
        self.assertGreaterEqual(overlay.index, 1)
        overlay.skip()
        self.app.processEvents()

    def test_card_never_covers_spotlight_target_and_stays_inside(self):
        overlay = ui_tutorial.show_tutorial(self.win, self.settings)
        for i, step in enumerate(overlay.steps):
            overlay._show_step(i)
            self.app.processEvents()
            card = overlay.card.geometry()
            self.assertTrue(overlay.rect().contains(card),
                            f"card outside window on {step['key']}: {card}")
            self.assertGreater(card.width(), 0)
            self.assertGreater(card.height(), 0)
            if step["key"] == "finish":
                self.assertTrue(overlay.spot_rect.isNull())
            else:
                self.assertFalse(
                    overlay.spot_rect.isNull(),
                    f"step {step['key']} has no spotlight target")
                self.assertFalse(
                    card.intersects(overlay.spot_rect),
                    f"card overlaps spotlight on {step['key']}: "
                    f"{card} vs {overlay.spot_rect}")
        overlay.skip()

    def test_clicking_non_target_reaches_app_and_only_hints(self):
        overlay = ui_tutorial.show_tutorial(self.win, self.settings)
        self._goto(overlay, "bas_overview")
        before = overlay.index
        q2 = self.win.bas_sheet.period_buttons[2]
        self.assertTrue(q2.isVisible())
        QTest.mouseClick(q2, Qt.MouseButton.LeftButton)
        self.app.processEvents()
        # Underlying app received and handled the click.
        self.assertTrue(q2.isChecked())
        self.assertEqual(self.win.bas_sheet.quarter(), 2)
        # Tutorial did not advance and showed a gentle hint pulse.
        self.assertEqual(overlay.index, before)
        self.assertGreater(overlay._hint_pulse, 0.0)
        self.assertIn("Not quite", overlay.hint_label.text())
        self.assertTrue(overlay.isVisible())
        overlay.skip()

    def test_required_click_wrong_then_target_advances_and_reaches_app(self):
        overlay = ui_tutorial.show_tutorial(self.win, self.settings)
        idx = self._goto(overlay, "bas_overview")
        self.assertTrue(overlay._requires_click)
        self.assertFalse(overlay.next_btn.isEnabled())
        # Calling next() directly on a hands-on step must not advance.
        overlay.next()
        self.assertEqual(overlay.index, idx)
        self.assertGreater(overlay._hint_pulse, 0.0)
        # Clicking the real target both operates the control and advances.
        target = self._required_target(overlay)
        self.assertIs(target, self.win.bas_sheet.period_buttons[1])
        QTest.mouseClick(target, Qt.MouseButton.LeftButton)
        self.assertTrue(target.isChecked())
        self.assertEqual(self.win.bas_sheet.quarter(), 1)
        if overlay.index == idx:
            self.assertTrue(overlay.next_btn.isEnabled())
            self._pump(2)
        self.assertEqual(overlay.index, idx + 1)
        self.assertEqual(overlay.step["key"], "bas_form_gst")
        self.assertFalse(overlay._requires_click)
        self.assertTrue(overlay.next_btn.isEnabled())
        overlay.skip()

    def test_keyboard_activation_completes_required_step(self):
        overlay = ui_tutorial.show_tutorial(self.win, self.settings)
        idx = self._goto(overlay, "worksheet_bar")
        target = self._required_target(overlay)
        self.assertIsInstance(target, QPushButton)
        target.setFocus()
        self.app.processEvents()
        QTest.keyClick(target, Qt.Key.Key_Space)
        self._pump(3)
        self.assertEqual(overlay.index, idx + 1)
        overlay.skip()

    def test_normal_widget_keys_are_not_swallowed(self):
        overlay = ui_tutorial.show_tutorial(self.win, self.settings)
        idx = self._goto(overlay, "worksheet_dialog")
        field = self.win.worksheets_tab.new_business
        self.assertIs(field, self._required_target(overlay))
        # Focusing and typing in the real line edit works normally.
        field.setFocus()
        self.app.processEvents()
        QTest.keyClicks(field, "Practice Co")
        self.assertEqual(field.text(), "Practice Co")
        self.assertEqual(overlay.index, idx)
        # Right arrow moves the text cursor, not the tutorial.
        QTest.keyClick(field, Qt.Key.Key_Right)
        self.app.processEvents()
        self.assertEqual(overlay.index, idx)
        # Esc in a non-empty field is left for the widget first.
        QTest.keyClick(field, Qt.Key.Key_Escape)
        self.app.processEvents()
        self.assertTrue(overlay.isVisible())
        field.clear()
        self.app.processEvents()
        # Esc with no text edits closes the tour through the event filter.
        QTest.keyClick(field, Qt.Key.Key_Escape)
        self.app.processEvents()
        self.assertFalse(overlay.isVisible())
        self.assertTrue(ui_tutorial.tutorial_seen(self.settings))

    def test_arrow_keys_navigate_tutorial_from_window(self):
        overlay = ui_tutorial.show_tutorial(self.win, self.settings)
        self.assertEqual(overlay.index, 0)
        self.win.setFocus()
        self.app.processEvents()
        QTest.keyClick(self.win, Qt.Key.Key_Right)
        self.app.processEvents()
        self.assertEqual(overlay.index, 1)
        QTest.keyClick(self.win, Qt.Key.Key_Left)
        self.app.processEvents()
        self.assertEqual(overlay.index, 0)
        overlay.skip()

    def test_fake_pointer_and_click_ripple_animation_runs(self):
        overlay = ui_tutorial.show_tutorial(self.win, self.settings)
        self._goto(overlay, "repeats")
        state = overlay.animation_state()
        self.assertTrue(state["active"])
        self.assertTrue(overlay.is_animating)
        self.assertEqual(state["phase"], "move")
        self.assertGreaterEqual(state["pointer_progress"], 0.0)
        self.assertLess(state["pointer_progress"], 0.1)
        # Advance through move -> click/ripple -> hold deterministically.
        overlay._advance_animation(300)
        state = overlay.animation_state()
        self.assertEqual(state["phase"], "move")
        self.assertGreater(state["pointer_progress"], 0.0)
        overlay._advance_animation(400)
        state = overlay.animation_state()
        self.assertEqual(state["phase"], "click")
        self.assertGreater(state["ripple_progress"], 0.0)
        self.assertGreaterEqual(state["pointer_progress"], 1.0)
        pos = state["pointer_pos"]
        tgt = state["pointer_target"]
        self.assertAlmostEqual(pos[0], tgt[0], delta=0.1)
        self.assertAlmostEqual(pos[1], tgt[1], delta=0.1)
        overlay._advance_animation(700)
        self.assertEqual(overlay.animation_state()["phase"], "hold")
        # The QTimer itself also ticks under the offscreen plugin.
        before = overlay._anim_elapsed
        QTest.qWait(80)
        self.app.processEvents()
        self.assertNotEqual(overlay._anim_elapsed, before)
        self.assertLessEqual(overlay.animation_state()["ripple_progress"], 1.0)
        # Hints also run while the pointer is idle (finish has no spotlight).
        self._goto(overlay, "settings_tabs")
        self.assertTrue(overlay.is_animating)
        overlay._trigger_hint("Click the highlighted Settings gear")
        self.assertGreater(overlay.animation_state()["hint_pulse"], 0.0)
        overlay.skip()
        self.app.processEvents()

    def test_watch_step_does_not_require_click_and_settings_click_passes(self):
        calls = []
        self.win._open_settings = lambda: calls.append(1)
        overlay = ui_tutorial.show_tutorial(self.win, self.settings)
        idx = self._goto(overlay, "settings_tabs")
        self.assertFalse(overlay._requires_click)
        self.assertTrue(overlay.next_btn.isEnabled())
        # Underlying Settings gear is clickable while the tutorial stays open.
        QTest.mouseClick(self.win.settings_btn, Qt.MouseButton.LeftButton)
        self.app.processEvents()
        self.assertEqual(calls, [1])
        self.assertEqual(overlay.index, idx)
        self.assertTrue(overlay.isVisible())
        overlay.skip()

    def test_theme_toggle_required_step_and_dark_theme_card(self):
        overlay = ui_tutorial.show_tutorial(self.win, self.settings)
        idx = self._goto(overlay, "settings")
        self.assertTrue(overlay._requires_click)
        self.assertIs(self._required_target(overlay), self.win.theme_btn)
        before_mode = theme.is_dark()
        QTest.mouseClick(self.win.theme_btn, Qt.MouseButton.LeftButton)
        self._pump(3)
        self.assertNotEqual(theme.is_dark(), before_mode)
        self.assertEqual(overlay.index, idx + 1)
        self.assertIn(theme.colors()["surface"], overlay.card.styleSheet())
        # Restore the test theme and close.
        theme.set_theme("light")
        self.win._apply_theme()
        self.app.processEvents()
        self.assertIn(theme.colors()["surface"], overlay.card.styleSheet())
        overlay.skip()

    # ---- geometry/content/accessibility --------------------------------
    def test_rich_body_text_is_scrollable_and_bounded(self):
        overlay = ui_tutorial.show_tutorial(self.win, self.settings)
        self.app.processEvents()
        self.assertIsInstance(overlay.body_scroll, QScrollArea)
        self.assertTrue(overlay.body_scroll.widgetResizable())
        self.assertLessEqual(overlay.body_scroll.maximumHeight(), 300)
        self.assertGreater(overlay.body_scroll.maximumHeight(), 0)
        self.assertGreater(overlay.card.maximumHeight(), 0)
        self.assertEqual(overlay.body_label.textFormat(),
                         Qt.TextFormat.RichText)
        keys = [step["key"] for step in overlay.steps]
        overlay._show_step(keys.index("bas_extras"))
        self.app.processEvents()
        body = overlay.body_label.text()
        self.assertIn("<p", body)
        self.assertIn("<b>", body)
        self.assertIn("<ul", body)
        self.assertIn("<li", body)
        self.assertIn("does not lodge", body)
        self.assertGreaterEqual(overlay.body_scroll.verticalScrollBar().minimum(), 0)
        overlay.skip()

    def test_progress_chapter_and_accessibility(self):
        overlay = ui_tutorial.show_tutorial(self.win, self.settings)
        self.app.processEvents()
        total = len(overlay.steps)
        self.assertTrue(overlay.chapter_label.text())
        self.assertEqual(overlay.step_label.text(), f"Step 1 of {total}")
        self.assertIsInstance(overlay.progress_bar, QProgressBar)
        self.assertEqual(overlay.progress_bar.maximum(), total)
        self.assertEqual(overlay.progress_bar.value(), 1)
        self.assertTrue(overlay.accessibleName())
        self.assertTrue(overlay.body_label.accessibleDescription())
        self.assertIn("previous", overlay.back_btn.toolTip().lower())
        self.assertIn("esc", overlay.skip_btn.toolTip().lower())
        overlay.next_btn.click()
        self.app.processEvents()
        self.assertEqual(overlay.step_label.text(), f"Step 2 of {total}")
        self.assertEqual(overlay.progress_bar.value(), 2)
        self.assertTrue(overlay.chapter_label.text())
        overlay.skip()

    def test_steps_target_real_widgets(self):
        overlay = ui_tutorial.show_tutorial(self.win, self.settings)
        keys = [step["key"] for step in overlay.steps]
        for i, step in enumerate(overlay.steps):
            overlay._show_step(i)
            self.app.processEvents()
            if step["key"] == "finish":
                self.assertTrue(overlay.spot_rect.isNull())
            else:
                self.assertFalse(
                    overlay.spot_rect.isNull(),
                    f"step {step['key']} has no spotlight target")
        manager = self.win.worksheets_tab
        nav_targets = overlay.steps[keys.index("worksheet_bar")]["target"](
            self.win)
        self.assertEqual(
            [w.text() for w in nav_targets],
            self.win.nav_order)
        new_targets = overlay.steps[keys.index("worksheet_dialog")]["target"](
            self.win)
        for widget in (manager.new_business, manager.new_year,
                       manager.new_abn, manager.new_gst,
                       manager.new_save_btn):
            self.assertIn(widget, new_targets)
        manager_targets = overlay.steps[keys.index("worksheet_manager")][
            "target"](self.win)
        for widget in (manager.table, manager.sidebar,
                       manager.show_all_btn, manager.hide_completed_btn,
                       manager.import_btn):
            self.assertIn(widget, manager_targets)
        overlay.skip()

    def test_hands_on_steps_cover_real_controls_without_destructive_targets(self):
        overlay = ui_tutorial.show_tutorial(self.win, self.settings)
        interactive = [s for s in overlay.steps if s.get("required_click")]
        self.assertGreaterEqual(len(interactive), 10)
        required_widgets = set()
        for step in interactive:
            widgets = overlay._resolve_widgets(step.get("required_click"))
            self.assertTrue(widgets, f"{step['key']} has no required widget")
            required_widgets.update(widgets)
            # Never force a modal/destructive dialog as the required click.
            for w in widgets:
                self.assertIsNot(w, self.win.settings_btn)
                self.assertIsNot(w, manager_btn(self.win, "Delete"))
        # Includes nav tabs, fields, table, BAS period, Reports, Health, theme.
        self.assertIn(self.win.nav_buttons["Worksheets"], required_widgets)
        self.assertIn(self.win.nav_buttons["Categories"], required_widgets)
        self.assertIn(self.win.nav_buttons["Income"], required_widgets)
        self.assertIn(self.win.nav_buttons["BAS"], required_widgets)
        self.assertIn(self.win.nav_buttons["Reports"], required_widgets)
        self.assertIn(self.win.worksheets_tab.table, required_widgets)
        self.assertIn(self.win.cat_name, required_widgets)
        self.assertIn(self.win.entries["income"]["total"], required_widgets)
        self.assertIn(self.win.bas_sheet.period_buttons[1], required_widgets)
        self.assertIn(self.win.health_tab.refresh_btn, required_widgets)
        self.assertIn(self.win.bas_sheet.copy_btn, required_widgets)
        self.assertIn(self.win.report_period_buttons["monthly"],
                      required_widgets)
        self.assertIn(self.win.report_mode_buttons["ex"], required_widgets)
        self.assertIn(self.win.theme_btn, required_widgets)
        # Object names/accessors exist for reliable lookup in tests.
        self.assertEqual(self.win.cat_tables["INCOME"].objectName(),
                         "categoryTable_INCOME")
        self.assertEqual(self.win.cat_name.objectName(), "categoryName")
        self.assertEqual(self.win.entries["income"]["total"].objectName(),
                         "entryField_income_total")
        self.assertEqual(self.win.bas_sheet.form_picker.objectName(),
                         "basFormPicker")
        self.assertEqual(self.win.bas_sheet.gst_option.objectName(),
                         "basGstOption")
        self.assertEqual(self.win.report_mode_buttons["ex"].objectName(),
                         "reportMode_ex")
        self.assertEqual(self.win.theme_btn.objectName(), "themeSwitch")
        overlay.skip()

    def test_no_stray_data_or_destructive_changes_during_full_step_show(self):
        overlay = ui_tutorial.show_tutorial(self.win, self.settings)
        for i in range(len(overlay.steps)):
            overlay._show_step(i)
            self.app.processEvents()
        ws = self.win.ws
        self.assertIsNotNone(ws)
        self.assertEqual(self.win.db.transactions(ws, "income"), [])
        self.assertEqual(self.win.db.transactions(ws, "expenses"), [])
        self.assertEqual(self.win.db.transactions(ws, "wages"), [])
        self.assertEqual(self.win.db.transactions(ws, "extras"), [])
        self.assertEqual(len(self.win.db.worksheets()), 1)
        self.assertIsNone(QApplication.activeModalWidget())
        overlay.skip()

    def test_replay_from_settings_even_when_seen(self):
        ui_tutorial.mark_tutorial_seen(self.settings)
        self.assertIsNone(
            ui_tutorial.maybe_show_tutorial(self.win, self.settings))
        dialog = SettingsDialog(self.win)
        dialog.show()
        self.app.processEvents()
        self.assertEqual(dialog.tutorial_btn.text(), "Tutorial")
        dialog.tutorial_btn.click()
        self.app.processEvents()
        self.app.processEvents()
        overlay = getattr(self.win, "_tutorial_overlay", None)
        self.assertIsNotNone(overlay)
        self.assertTrue(overlay.isVisible())
        self.assertEqual(dialog.result(), dialog.DialogCode.Rejected)
        overlay.skip()
        self.app.processEvents()

    def test_overlay_styles_follow_dark_theme(self):
        theme.set_theme("dark")
        overlay = ui_tutorial.show_tutorial(self.win, self.settings)
        self.assertIn(theme.colors()["surface"], overlay.card.styleSheet())
        self.assertFalse(overlay.spot_rect.isNull())
        theme.set_theme("light")
        overlay.apply_theme()
        self.assertIn(theme.colors()["surface"], overlay.card.styleSheet())
        overlay.skip()


def manager_btn(win, action):
    """Return a worksheet row action button if any; otherwise None."""
    tab = getattr(win, "worksheets_tab", None)
    if tab is None:
        return None
    try:
        return tab.row_button(0, action)
    except Exception:
        return None


if __name__ == "__main__":
    unittest.main()
