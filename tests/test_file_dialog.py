import unittest

from open_ausbas import file_dialog


class TestFileDialogStyle(unittest.TestCase):
    def test_light_stylesheet_builds(self):
        qss = file_dialog._stylesheet()
        self.assertIn("QFileDialog", qss)
        self.assertIn("#ffffff", qss)


if __name__ == "__main__":
    unittest.main()
