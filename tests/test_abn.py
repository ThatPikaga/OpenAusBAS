import unittest

from open_ausbas.abn import format_abn, valid_abn


class TestABN(unittest.TestCase):
    def test_valid(self):
        self.assertTrue(valid_abn("51824753556"))
        self.assertTrue(valid_abn("51 824 753 556"))

    def test_invalid(self):
        self.assertFalse(valid_abn("12345678901"))
        self.assertFalse(valid_abn("01234567890"))
        self.assertFalse(valid_abn("12345"))
        self.assertFalse(valid_abn(""))

    def test_format(self):
        self.assertEqual(format_abn("51824753556"), "51 824 753 556")
        self.assertEqual(format_abn("not-an-abn"), "not-an-abn")


if __name__ == "__main__":
    unittest.main()
