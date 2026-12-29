import unittest

from open_ausbas import theme


class TestTheme(unittest.TestCase):
    def tearDown(self):
        theme.set_theme("light")
        theme.set_layout("classic")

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


if __name__ == "__main__":
    unittest.main()
