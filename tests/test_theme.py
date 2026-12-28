import unittest

from open_ausbas import theme


class TestTheme(unittest.TestCase):
    def tearDown(self):
        theme.set_theme("light")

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


if __name__ == "__main__":
    unittest.main()
