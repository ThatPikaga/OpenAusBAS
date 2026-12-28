import json
import os
import tempfile
import unittest

from open_ausbas import rules as rules_mod


class TestRules(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.path = os.path.join(self.tmp, "rules.json")

    def _write(self, data):
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(data, f)

    def test_load_and_days_since(self):
        self._write({"checked_on": "2020-01-01", "gst_rate": 0.10,
                     "financial_years": {}})
        data = rules_mod.load(self.path)
        self.assertEqual(data["checked_on"], "2020-01-01")
        self.assertGreater(rules_mod.days_since_checked(data), 365)

    def test_malformed_is_rejected(self):
        self._write({"gst_rate": 0.10})
        with self.assertRaises(RuntimeError):
            rules_mod.load(self.path)

    def test_gst_rate(self):
        self._write({"checked_on": "2026-01-01", "gst_rate": 0.10,
                     "financial_years": {"2024-25": {"super_rate": 0.115}}})
        data = rules_mod.load(self.path)
        self.assertAlmostEqual(rules_mod.gst_rate(data), 0.10)
        self.assertAlmostEqual(rules_mod.super_rate(2025, data), 0.115)


if __name__ == "__main__":
    unittest.main()
