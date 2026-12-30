import unittest

from open_ausbas import theme


class TestTheme(unittest.TestCase):
    def tearDown(self):
        theme.set_theme("light")
        theme.set_layout("classic")
        theme.set_ui_style("rounded")

    def test_switching(self):
        theme.set_theme("light")
        self.assertFalse(theme.is_dark())
        self.assertEqual(theme.toggle_name(), "dark")
        theme.set_theme("dark")
        self.assertTrue(theme.is_dark())
        self.assertEqual(theme.toggle_name(), "light")
        self.assertIn("#", theme.colors()["surface"])
        self.assertIn("QTableWidget", theme.table_style("income"))

    def test_unknown_falls_back_to_light(self):
        theme.set_theme("purple")
        self.assertEqual(theme.CURRENT, "light")

    def test_default_layout_is_classic(self):
        self.assertEqual(theme.layout_name(), "classic")
        m = theme.metrics()
        for key in ("radius", "page_margin", "font_scale", "button_padding"):
            self.assertIn(key, m)
        self.assertEqual(m["font_scale"], 1.0)

    def test_emerald_layout_colours(self):
        theme.set_theme("light")
        theme.set_layout("emerald")
        self.assertEqual(theme.layout_name(), "emerald")
        c = theme.colors()
        self.assertEqual(c["bg"], "#F4F6F2")
        self.assertEqual(c["surface"], "#FFFFFF")
        self.assertEqual(c["text"], "#15251F")
        self.assertEqual(c["accent"], "#0A6B4F")
        self.assertEqual(c["accent_dark"], "#084C39")
        self.assertEqual(c["gold"], "#C8962E")
        self.assertGreater(theme.metrics()["radius"], theme.metrics("classic")["radius"])

    def test_emerald_dark_variant(self):
        theme.set_theme("dark")
        theme.set_layout("emerald")
        self.assertTrue(theme.is_dark())
        c = theme.colors()
        self.assertEqual(c["layout"], "emerald")
        self.assertEqual(c["name"], "dark")
        self.assertIn("#", c["surface"])

    def test_compact_layout_is_denser(self):
        theme.set_theme("light")
        theme.set_layout("compact")
        self.assertEqual(theme.layout_name(), "compact")
        compact = theme.metrics()
        classic = theme.metrics("classic")
        self.assertLess(compact["radius"], classic["radius"])
        self.assertLess(compact["page_margin"], classic["page_margin"])
        self.assertLess(compact["font_scale"], classic["font_scale"])
        # Same green base as Emerald.
        self.assertEqual(theme.colors()["accent"], "#0A6B4F")

    def test_invalid_layout_falls_back_to_classic(self):
        theme.set_layout("compact")
        theme.set_layout("does-not-exist")
        self.assertEqual(theme.layout_name(), "classic")

    def test_explicit_theme_name_uses_classic_for_file_dialogs(self):
        theme.set_theme("dark")
        theme.set_layout("emerald")
        classic_light = theme.colors("light")
        self.assertEqual(classic_light["surface"], "#ffffff")
        self.assertEqual(classic_light["layout"], "classic")

    def test_new_layouts_present_with_light_and_dark(self):
        for key in ("ocean", "sunset", "violet", "contrast"):
            self.assertIn(key, theme.LAYOUT_THEMES)
            self.assertIn(key, theme.LAYOUT_METRICS)
            for mode in ("light", "dark"):
                c = theme.LAYOUT_THEMES[key][mode]
                self.assertEqual(c["layout"], key)
                self.assertEqual(c["name"], mode)
                self.assertIn("palette", c)
                for pkey in ("categories", "income", "expenses", "wages",
                             "bas", "reports"):
                    self.assertIn(pkey, c["palette"])
            m = theme.metrics(key)
            for metric in ("radius", "page_margin", "font_scale",
                           "button_padding", "border_width"):
                self.assertIn(metric, m)

    def test_new_layout_colours(self):
        theme.set_theme("light")
        theme.set_layout("classic")
        classic_accent = theme.colors()["accent"]
        theme.set_layout("ocean")
        self.assertEqual(theme.colors()["layout"], "ocean")
        self.assertNotEqual(theme.colors()["accent"], classic_accent)
        theme.set_layout("sunset")
        self.assertEqual(theme.colors()["layout"], "sunset")
        theme.set_layout("violet")
        self.assertEqual(theme.colors()["layout"], "violet")
        self.assertIn("gold", theme.colors())
        theme.set_theme("dark")
        theme.set_layout("contrast")
        self.assertEqual(theme.colors()["layout"], "contrast")
        self.assertEqual(theme.colors()["bg"], "#000000")
        self.assertEqual(theme.metrics()["border_width"], 2)

    def test_high_contrast_metrics_are_sharp(self):
        theme.set_layout("contrast")
        m = theme.metrics()
        self.assertLessEqual(m["radius"], 2)
        self.assertEqual(m["base_font_px"], 13)
        self.assertGreaterEqual(m["border_width"], 2)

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
            for layout in theme.LAYOUT_THEMES:
                theme.set_layout(layout)
                for style in theme.UI_STYLES:
                    theme.set_ui_style(style)
                    css = theme.table_style("income")
                    self.assertEqual(
                        css.count("{"), css.count("}"),
                        f"{mode}/{layout}/{style} produced unbalanced QSS",
                    )
        theme.set_theme("light")
        theme.set_layout("classic")
        theme.set_ui_style("rounded")


if __name__ == "__main__":
    unittest.main()


class TestTabIcons(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import os
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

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
        # The white glyph pixels should be present on the coloured tile.
        white = sum(1 for x in range(64) for y in range(64)
                    if a.pixelColor(x, y).red() > 240
                    and a.pixelColor(x, y).green() > 240
                    and a.pixelColor(x, y).blue() > 240)
        self.assertGreater(white, 50)
