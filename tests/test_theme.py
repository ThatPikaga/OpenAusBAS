import unittest

from open_ausbas import theme

REQUIRED_KEYS = (
    "name", "theme", "bg", "surface", "surface_alt", "text", "muted",
    "border", "border_soft", "accent", "accent_dark", "accent_hover",
    "accent_text", "on_accent", "button_bg", "button_hover", "button_pressed",
    "disabled_bg", "input_bg", "tab_bg", "tab_selected", "selected_tab_bg",
    "selected_tab_fg", "selection_bg", "selection_text", "scroll", "chevron",
    "chevron_muted", "ok", "bad", "warning_bg", "warning_fg", "highlight_bg",
    "highlight_fg", "danger_bg", "danger_fg", "action_open", "action_edit",
    "watermark_start", "watermark_mid", "watermark_end", "icon_glyph",
    "icon_ring", "icons", "palette",
)
CONTRAST_PAIRS = (
    ("text", "bg"), ("text", "surface"), ("text", "surface_alt"),
    ("text", "input_bg"), ("text", "button_bg"), ("text", "button_hover"),
    ("text", "tab_bg"), ("muted", "bg"), ("muted", "surface"),
    ("muted", "surface_alt"), ("muted", "input_bg"),
    ("selection_text", "selection_bg"),
    ("selected_tab_fg", "selected_tab_bg"),
    ("on_accent", "accent_dark"), ("on_accent", "accent_hover"),
    ("warning_fg", "warning_bg"), ("highlight_fg", "highlight_bg"),
    ("danger_fg", "danger_bg"), ("accent_text", "surface"),
    ("accent_text", "bg"), ("ok", "surface"), ("ok", "bg"),
    ("bad", "surface"), ("bad", "bg"),
    ("action_open", "surface"), ("action_edit", "surface"),
)
ICON_KINDS = (
    "worksheets", "categories", "income", "expenses", "wages", "bas",
    "health", "reports", "calculator", "help",
)


def _luminance(hex_color):
    value = hex_color.lstrip("#")
    r, g, b = (int(value[i:i + 2], 16) / 255 for i in (0, 2, 4))

    def linear(c):
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    return 0.2126 * linear(r) + 0.7152 * linear(g) + 0.0722 * linear(b)


def contrast_ratio(fg, bg):
    light, dark = sorted((_luminance(fg), _luminance(bg)), reverse=True)
    return (light + 0.05) / (dark + 0.05)


class TestTheme(unittest.TestCase):
    def tearDown(self):
        theme.set_theme("light")
        theme.set_color_theme("classic")
        theme.set_layout("classic")
        theme.set_ui_style("rounded")

    def test_switching_mode(self):
        theme.set_theme("light")
        self.assertFalse(theme.is_dark())
        self.assertEqual(theme.toggle_name(), "dark")
        theme.set_theme("dark")
        self.assertTrue(theme.is_dark())
        self.assertEqual(theme.toggle_name(), "light")
        self.assertIn("#", theme.colors()["surface"])
        self.assertIn("QTableWidget", theme.table_style("income"))

    def test_unknown_mode_falls_back_to_light(self):
        theme.set_theme("purple")
        self.assertEqual(theme.CURRENT, "light")

    def test_defaults(self):
        self.assertEqual(theme.color_theme_name(), "classic")
        self.assertEqual(theme.layout_name(), "classic")
        self.assertEqual(theme.ui_style_name(), "rounded")
        self.assertEqual(theme.color_theme_names(),
                         ["classic", "emerald", "ocean", "sunset",
                          "violet", "rose", "forest", "nord",
                          "amber", "contrast"])
        self.assertEqual(theme.layout_names(),
                         ["classic", "compact", "spacious"])
        m = theme.metrics()
        for key in ("radius", "page_margin", "font_scale", "button_padding"):
            self.assertIn(key, m)
        self.assertEqual(m["font_scale"], 1.0)

    def test_emerald_colour_theme(self):
        theme.set_theme("light")
        theme.set_color_theme("emerald")
        self.assertEqual(theme.color_theme_name(), "emerald")
        self.assertEqual(theme.layout_name(), "classic")
        c = theme.colors()
        self.assertEqual(c["theme"], "emerald")
        self.assertEqual(c["bg"], "#F4F6F2")
        self.assertEqual(c["surface"], "#FFFFFF")
        self.assertEqual(c["text"], "#15251F")
        self.assertEqual(c["accent"], "#0A6B4F")
        self.assertEqual(c["accent_dark"], "#084C39")
        self.assertEqual(c["gold"], "#C8962E")
        # Choosing a theme does not alter layout metrics.
        self.assertEqual(theme.metrics()["radius"],
                         theme.metrics("classic")["radius"])

    def test_emerald_dark_variant(self):
        theme.set_theme("dark")
        theme.set_color_theme("emerald")
        self.assertTrue(theme.is_dark())
        c = theme.colors()
        self.assertEqual(c["theme"], "emerald")
        self.assertEqual(c["name"], "dark")
        self.assertEqual(c["bg"], "#0F1A16")
        self.assertIn("#", c["surface"])

    def test_compact_layout_is_denser_than_classic(self):
        theme.set_theme("light")
        theme.set_color_theme("classic")
        theme.set_layout("compact")
        self.assertEqual(theme.layout_name(), "compact")
        compact = theme.metrics()
        classic = theme.metrics("classic")
        self.assertLess(compact["radius"], classic["radius"])
        self.assertLess(compact["page_margin"], classic["page_margin"])
        self.assertLess(compact["font_scale"], classic["font_scale"])
        # Layout changes metrics only; the colour theme stays Classic.
        self.assertEqual(theme.color_theme_name(), "classic")
        self.assertEqual(theme.colors()["accent"], "#1f9d78")

    def test_spacious_layout_is_roomier_than_classic(self):
        theme.set_layout("spacious")
        spacious = theme.metrics()
        classic = theme.metrics("classic")
        self.assertEqual(spacious["layout"], "spacious")
        self.assertGreater(spacious["radius"], classic["radius"])
        self.assertGreater(spacious["page_margin"], classic["page_margin"])
        self.assertGreater(spacious["font_scale"], classic["font_scale"])

    def test_invalid_layout_and_theme_fall_back(self):
        theme.set_color_theme("ocean")
        theme.set_color_theme("does-not-exist")
        self.assertEqual(theme.color_theme_name(), "classic")
        theme.set_layout("compact")
        theme.set_layout("does-not-exist")
        self.assertEqual(theme.layout_name(), "classic")

    def test_explicit_mode_name_uses_classic_for_file_dialogs(self):
        theme.set_theme("dark")
        theme.set_color_theme("emerald")
        classic_light = theme.colors("light")
        self.assertEqual(classic_light["surface"], "#ffffff")
        self.assertEqual(classic_light["theme"], "classic")
        self.assertEqual(classic_light["name"], "light")

    def test_every_colour_theme_has_light_and_dark_variants(self):
        for key in theme.COLOR_THEMES:
            for mode in ("light", "dark"):
                c = theme.COLOR_THEMES[key][mode]
                self.assertEqual(c["theme"], key)
                self.assertEqual(c["name"], mode)
                for required in REQUIRED_KEYS:
                    self.assertIn(required, c, f"{key}/{mode} missing {required}")
                self.assertEqual(set(c["icons"]), set(ICON_KINDS))
                for pkey in ("categories", "categories_head", "income",
                             "income_head", "expenses", "expenses_head",
                             "wages", "wages_head", "bas", "bas_head",
                             "reports", "reports_head"):
                    self.assertIn(pkey, c["palette"])

    def test_theme_layout_style_combinations_are_independent(self):
        for color in theme.color_theme_names():
            for layout in theme.layout_names():
                for style in theme.ui_style_names():
                    for mode in ("light", "dark"):
                        theme.set_theme(mode)
                        theme.set_color_theme(color)
                        theme.set_layout(layout)
                        theme.set_ui_style(style)
                        c = theme.colors()
                        m = theme.metrics()
                        self.assertEqual(c["theme"], color)
                        self.assertEqual(c["name"], mode)
                        self.assertEqual(m["layout"], layout)
                        self.assertEqual(theme.ui_style_name(), style)
        theme.set_theme("light")
        theme.set_color_theme("classic")
        theme.set_layout("classic")
        theme.set_ui_style("rounded")

    def test_classic_selected_tab_is_not_green(self):
        theme.set_theme("light")
        theme.set_color_theme("classic")
        c = theme.colors()
        self.assertEqual(c["selected_tab_bg"], "#24324a")
        self.assertEqual(c["selected_tab_fg"], "#ffffff")
        self.assertNotEqual(c["selected_tab_bg"], c["accent_dark"])
        theme.set_theme("dark")
        c = theme.colors()
        self.assertNotEqual(c["selected_tab_bg"], c["accent_dark"])
        self.assertNotEqual(c["selected_tab_bg"], c["accent"])
        self.assertGreaterEqual(
            contrast_ratio(c["selected_tab_fg"], c["selected_tab_bg"]), 4.5)

    def test_high_contrast_on_accent_is_black_on_yellow_in_dark_mode(self):
        theme.set_theme("dark")
        theme.set_color_theme("contrast")
        c = theme.colors()
        self.assertEqual(c["accent_dark"], "#ffff00")
        self.assertEqual(c["on_accent"], "#000000")
        self.assertEqual(c["selected_tab_bg"], "#ffff00")
        self.assertEqual(c["selected_tab_fg"], "#000000")
        self.assertGreaterEqual(
            contrast_ratio(c["on_accent"], c["accent_dark"]), 4.5)

    def test_contrast_for_all_theme_text_and_control_pairs(self):
        for key, variants in theme.COLOR_THEMES.items():
            for mode, c in variants.items():
                for fg_key, bg_key in CONTRAST_PAIRS:
                    ratio = contrast_ratio(c[fg_key], c[bg_key])
                    self.assertGreaterEqual(
                        ratio, 4.5,
                        f"{key}/{mode}: {fg_key} on {bg_key} is {ratio:.2f}")

    def test_watermark_colours_visible_on_all_themes(self):
        for key, variants in theme.COLOR_THEMES.items():
            for mode, c in variants.items():
                for stop in ("watermark_start", "watermark_mid",
                             "watermark_end"):
                    ratio = contrast_ratio(c[stop], c["bg"])
                    self.assertGreaterEqual(
                        ratio, 3.0,
                        f"{key}/{mode}: {stop} on bg is {ratio:.2f}")

    def test_new_colour_themes_have_labels_and_full_palettes(self):
        for key in ("rose", "forest", "nord", "amber"):
            self.assertIn(key, theme.COLOR_THEMES)
            self.assertIn(key, theme.THEME_LABELS)
            self.assertTrue(theme.THEME_LABELS[key].strip())
            light = theme.COLOR_THEMES[key]["light"]
            dark = theme.COLOR_THEMES[key]["dark"]
            self.assertNotEqual(light["bg"], dark["bg"])
            self.assertNotEqual(light["selected_tab_bg"],
                                dark["selected_tab_bg"])
            self.assertNotEqual(light["icons"], dark["icons"])
            for palette_key in ("categories", "categories_head", "income",
                                "income_head", "expenses", "expenses_head",
                                "wages", "wages_head", "bas", "bas_head",
                                "reports", "reports_head"):
                self.assertIn(palette_key, light["palette"])
                self.assertIn(palette_key, dark["palette"])

    def test_icon_palettes_and_glyphs_are_complete_and_readable(self):
        for key, variants in theme.COLOR_THEMES.items():
            for mode, c in variants.items():
                self.assertEqual(set(c["icons"]), set(ICON_KINDS))
                self.assertTrue(c["icon_glyph"])
                self.assertTrue(c["icon_ring"])
                for kind, color in c["icons"].items():
                    ratio = contrast_ratio(c["icon_glyph"], color)
                    self.assertGreaterEqual(
                        ratio, 3.0,
                        f"{key}/{mode}/{kind}: glyph on tile is {ratio:.2f}")
                    if color.lower() == "#ffff00":
                        self.assertNotEqual(
                            c["icon_glyph"].lower(), "#ffffff",
                            f"{key}/{mode}/{kind}: white glyph on yellow")

    def test_icon_tiles_contrast_with_page_and_selected_backgrounds(self):
        for key, variants in theme.COLOR_THEMES.items():
            for mode, c in variants.items():
                bg = c["bg"]
                selected = c["selected_tab_bg"]
                ring = c["icon_ring"]
                for kind, tile in c["icons"].items():
                    if key == "contrast":
                        # High Contrast yellow tiles are outlined in black so
                        # they stay visible on white and yellow surfaces.
                        self.assertEqual(tile.lower(), "#ffff00")
                        self.assertEqual(ring.lower(), "#000000")
                        on_bg = max(contrast_ratio(tile, bg),
                                    contrast_ratio(ring, bg))
                        on_selected = max(contrast_ratio(tile, selected),
                                          contrast_ratio(ring, selected))
                        self.assertGreaterEqual(
                            on_bg, 2.0,
                            f"{key}/{mode}/{kind}: icon on bg {on_bg:.2f}")
                        self.assertGreaterEqual(
                            on_selected, 2.0,
                            f"{key}/{mode}/{kind}: icon on selected bg "
                            f"{on_selected:.2f}")
                    else:
                        on_bg = contrast_ratio(tile, bg)
                        on_selected = contrast_ratio(tile, selected)
                        self.assertGreaterEqual(
                            on_bg, 1.5,
                            f"{key}/{mode}/{kind}: tile on bg {on_bg:.2f}")
                        self.assertGreaterEqual(
                            on_selected, 1.5,
                            f"{key}/{mode}/{kind}: tile on selected bg "
                            f"{on_selected:.2f}")

    def test_classic_bas_and_every_icon_stand_out_on_nav_and_tabs(self):
        for mode in ("light", "dark"):
            theme.set_theme(mode)
            theme.set_color_theme("classic")
            c = theme.colors()
            self.assertGreaterEqual(
                contrast_ratio(c["icons"]["bas"], c["selected_tab_bg"]), 1.5)
            for kind, tile in c["icons"].items():
                self.assertGreaterEqual(contrast_ratio(tile, c["bg"]), 1.5)
                self.assertGreaterEqual(
                    contrast_ratio(tile, c["selected_tab_bg"]), 1.5)

    def test_high_contrast_uses_black_glyphs_on_yellow_everywhere(self):
        for mode in ("light", "dark"):
            theme.set_theme(mode)
            theme.set_color_theme("contrast")
            c = theme.colors()
            self.assertEqual(c["icon_glyph"], "#000000")
            self.assertEqual(c["icon_ring"], "#000000")
            for kind, tile in c["icons"].items():
                self.assertEqual(tile.lower(), "#ffff00")
            selected_actions = theme.action_colors(on_selection=True)
            self.assertEqual(selected_actions,
                             {"open": "#000000", "done": "#000000",
                              "edit": "#000000", "delete": "#000000"})

    def test_legacy_combined_layout_migration(self):
        for old in ("emerald", "ocean", "sunset", "violet", "contrast"):
            color, layout = theme.migrate_legacy_layout(old)
            self.assertEqual(color, old)
            self.assertIn(layout, theme.LAYOUT_METRICS)
        self.assertEqual(theme.migrate_legacy_layout("compact"),
                         ("classic", "compact"))
        self.assertEqual(theme.migrate_legacy_layout("classic"),
                         ("classic", "classic"))
        self.assertEqual(theme.migrate_legacy_layout("ocean", "violet"),
                         ("ocean", "classic"))

    def test_ui_styles_validation_and_names(self):
        self.assertEqual(theme.ui_style_name(), "rounded")
        for key in ("rounded", "flat", "sharp", "outlined"):
            self.assertIn(key, theme.ui_style_names())
            self.assertIn(key, theme.UI_STYLES)
        self.assertEqual(theme.set_ui_style("outlined"), "outlined")
        self.assertEqual(theme.set_ui_style("nonsense"), "rounded")
        self.assertEqual(theme.ui_style_name(), "rounded")

    def test_ui_style_metric_overlays(self):
        theme.set_layout("classic")
        base = theme.metrics()
        self.assertEqual(base["border_width"], 1)

        theme.set_ui_style("rounded")
        self.assertEqual(theme.metrics()["radius"], base["radius"])

        theme.set_ui_style("flat")
        flat = theme.metrics()
        self.assertLess(flat["radius"], base["radius"])
        self.assertLess(flat["card_radius"], base["card_radius"])
        self.assertEqual(flat["border_width"], 1)

        theme.set_ui_style("sharp")
        sharp = theme.metrics()
        self.assertLess(sharp["radius"], flat["radius"])
        self.assertLess(sharp["pad"], base["pad"])
        self.assertEqual(sharp["border_width"], 1)

        theme.set_ui_style("outlined")
        outlined = theme.metrics()
        self.assertGreaterEqual(outlined["radius"], 10)
        self.assertGreaterEqual(outlined["card_radius"], 10)
        self.assertEqual(outlined["border_width"], 2)

    def test_table_style_balanced_for_all_themes_and_styles(self):
        for mode in ("light", "dark"):
            theme.set_theme(mode)
            for color in theme.COLOR_THEMES:
                theme.set_color_theme(color)
                for layout in theme.LAYOUT_METRICS:
                    theme.set_layout(layout)
                    for style in theme.UI_STYLES:
                        theme.set_ui_style(style)
                        css = theme.table_style("income")
                        self.assertEqual(
                            css.count("{"), css.count("}"),
                            f"{mode}/{color}/{layout}/{style} produced "
                            "unbalanced QSS",
                        )
        theme.set_theme("light")
        theme.set_color_theme("classic")
        theme.set_layout("classic")
        theme.set_ui_style("rounded")

    def test_stylesheets_have_no_hardcoded_white_on_accent(self):
        import os
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication

        from open_ausbas import gui_qt, ui_records, ui_tutorial, ui_worksheets

        app = QApplication.instance() or QApplication([])
        self.assertIsNotNone(app)
        # No module should hard-code white text on an accent/checked control.
        from pathlib import Path
        for module in (gui_qt, ui_records, ui_tutorial, ui_worksheets):
            source = Path(module.__file__).read_text(encoding="utf-8")
            self.assertNotIn("color: #ffffff", source, module.__file__)
            self.assertNotIn("color: #fff;", source, module.__file__)
        for mode in ("light", "dark"):
            theme.set_theme(mode)
            for color in theme.COLOR_THEMES:
                theme.set_color_theme(color)
                css = gui_qt.app_stylesheet()
                self.assertIn(theme.colors()["selected_tab_fg"], css)
                manager_css = ui_worksheets._manager_style()
                self.assertIn(theme.colors()["on_accent"], manager_css)
                self.assertIn(theme.colors()["selected_tab_fg"], manager_css)
        # High Contrast dark must use black text on yellow checked/primary
        # controls rather than white.
        theme.set_theme("dark")
        theme.set_color_theme("contrast")
        css = gui_qt.app_stylesheet()
        checked = css[css.index("QPushButton:checked"):]
        checked = checked[:checked.index("}") + 1]
        self.assertIn("color: #000000", checked)
        self.assertNotIn("#ffffff", checked)
        nav = css[css.index("QPushButton#navButton:checked"):]
        nav = nav[:nav.index("}") + 1]
        self.assertIn("color: #000000", nav)
        self.assertNotIn("#ffffff", nav)
        manager_css = ui_worksheets._manager_style()
        for marker in ('[segment="true"]:checked', "#primaryButton {"):
            block = manager_css[manager_css.index(marker):]
            block = block[:block.index("}") + 1]
            self.assertIn("color: #000000", block)
            self.assertNotIn("#ffffff", block)
        theme.set_theme("light")
        theme.set_color_theme("classic")


class TestTabIcons(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import os
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def tearDown(self):
        theme.set_theme("light")
        theme.set_color_theme("classic")
        theme.set_layout("classic")
        theme.set_ui_style("rounded")

    def test_health_icon_distinct_and_non_null(self):
        from PySide6.QtGui import QImage

        from open_ausbas import icons

        health = icons.tab_icon("health")
        categories = icons.tab_icon("categories")
        self.assertFalse(health.isNull())
        self.assertNotEqual(icons.TAB_COLORS["health"],
                            icons.TAB_COLORS["categories"])
        a = health.pixmap(64, 64).toImage().convertToFormat(
            QImage.Format.Format_ARGB32)
        b = categories.pixmap(64, 64).toImage().convertToFormat(
            QImage.Format.Format_ARGB32)
        self.assertNotEqual(a, b)
        # The glyph pixels should be present on the coloured tile.
        white = sum(1 for x in range(64) for y in range(64)
                    if a.pixelColor(x, y).red() > 240
                    and a.pixelColor(x, y).green() > 240
                    and a.pixelColor(x, y).blue() > 240)
        self.assertGreater(white, 50)

    def test_classic_icon_palette_keeps_original_colours(self):
        from open_ausbas import icons

        theme.set_theme("light")
        theme.set_color_theme("classic")
        self.assertEqual(theme.colors()["icons"], icons.TAB_COLORS)
        self.assertEqual(theme.colors()["icon_glyph"], "#ffffff")

    def test_each_theme_has_cohesive_icon_palette_and_refreshes_icon(self):
        from PySide6.QtGui import QImage

        from open_ausbas import icons

        seen = {}
        palettes = set()
        for mode in ("light", "dark"):
            for color in theme.COLOR_THEMES:
                theme.set_theme(mode)
                theme.set_color_theme(color)
                c = theme.colors()
                self.assertEqual(set(c["icons"]), set(ICON_KINDS))
                palettes.add((tuple(sorted(c["icons"].items())),
                              c["icon_glyph"]))
                key = (mode, color)
                seen[key] = icons.tab_icon("worksheets").pixmap(48, 48).toImage()
                if color != "classic":
                    self.assertNotEqual(
                        c["icons"], theme.CLASSIC_ICONS,
                        f"{color}/{mode} should not reuse classic icons")
        # Every unique icon palette renders a distinct workbook icon and the
        # icon changes with the active theme (classic light/dark share their
        # long-standing palette).
        self.assertGreaterEqual(len(palettes), 10)
        self.assertNotEqual(
            seen[("light", "classic")].convertToFormat(
                QImage.Format.Format_ARGB32),
            seen[("light", "contrast")].convertToFormat(
                QImage.Format.Format_ARGB32))
        self.assertNotEqual(
            seen[("light", "classic")].convertToFormat(
                QImage.Format.Format_ARGB32),
            seen[("dark", "contrast")].convertToFormat(
                QImage.Format.Format_ARGB32))

    def test_high_contrast_icons_use_bright_tile_and_dark_glyph(self):
        from open_ausbas import icons

        for mode in ("light", "dark"):
            theme.set_theme(mode)
            theme.set_color_theme("contrast")
            c = theme.colors()
            self.assertEqual(c["icons"]["worksheets"], "#ffff00")
            self.assertEqual(c["icon_glyph"], "#000000")
            for kind in ICON_KINDS:
                img = icons.tab_icon(kind).pixmap(64, 64).toImage()
                dark_pixels = sum(1 for x in range(64) for y in range(64)
                                  if img.pixelColor(x, y).alpha() > 200
                                  and img.pixelColor(x, y).lightness() < 30)
                yellow_pixels = sum(1 for x in range(64) for y in range(64)
                                    if img.pixelColor(x, y).red() > 240
                                    and img.pixelColor(x, y).green() > 240
                                    and img.pixelColor(x, y).blue() < 40)
                white_pixels = sum(1 for x in range(64) for y in range(64)
                                   if img.pixelColor(x, y).alpha() > 200
                                   and img.pixelColor(x, y).red() > 240
                                   and img.pixelColor(x, y).green() > 240
                                   and img.pixelColor(x, y).blue() > 240)
                self.assertGreater(dark_pixels, 50, f"{mode}/{kind}")
                self.assertGreater(yellow_pixels, 500, f"{mode}/{kind}")
                self.assertEqual(white_pixels, 0, f"{mode}/{kind}: white "
                                 "pixels rendered on yellow icon tile")
            # Selected and disabled states keep the same black-on-yellow tile.
            icon = icons.tab_icon("worksheets")
            from PySide6.QtGui import QIcon
            for state_mode in (QIcon.Mode.Selected, QIcon.Mode.Disabled):
                img = icon.pixmap(64, 64, state_mode).toImage()
                dark_pixels = sum(
                    1 for x in range(64) for y in range(64)
                    if img.pixelColor(x, y).alpha() > 200
                    and img.pixelColor(x, y).lightness() < 30)
                yellow_pixels = sum(
                    1 for x in range(64) for y in range(64)
                    if img.pixelColor(x, y).red() > 240
                    and img.pixelColor(x, y).green() > 240
                    and img.pixelColor(x, y).blue() < 40)
                white_pixels = sum(
                    1 for x in range(64) for y in range(64)
                    if img.pixelColor(x, y).alpha() > 200
                    and img.pixelColor(x, y).red() > 240
                    and img.pixelColor(x, y).green() > 240
                    and img.pixelColor(x, y).blue() > 240)
                self.assertGreater(dark_pixels, 50, f"{mode}/{state_mode}")
                self.assertGreater(yellow_pixels, 500,
                                   f"{mode}/{state_mode}")
                self.assertEqual(white_pixels, 0, f"{mode}/{state_mode}")


if __name__ == "__main__":
    unittest.main()
