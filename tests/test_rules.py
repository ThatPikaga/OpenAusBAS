import json
import os
import tempfile
import unittest
from unittest.mock import patch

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


    def _remote(self, checked_on="2030-01-01"):
        return {
            "checked_on": checked_on,
            "gst_rate": 0.10,
            "financial_years": {"2024-25": {"super_rate": 0.115}},
        }

    def test_progress_callback_and_chunked_update(self):
        local = {"checked_on": "2020-01-01", "gst_rate": 0.10,
                 "financial_years": {}}
        self._write(local)
        remote = self._remote()
        payload = json.dumps(remote).encode("utf-8")
        # Split into chunks smaller than the read size to exercise streaming.
        chunks = [payload[i:i + 13] for i in range(0, len(payload), 13)]

        class FakeResponse:
            def __init__(self):
                self.headers = {"Content-Length": str(len(payload))}
                self._chunks = list(chunks)
                self._read_sizes = []

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def read(self, size=-1):
                self._read_sizes.append(size)
                if not self._chunks:
                    return b""
                return self._chunks.pop(0)

        resp = FakeResponse()
        calls = []
        with patch.object(rules_mod, "user_rules_path", lambda: self.path), \
             patch.object(rules_mod, "ssl_context", lambda: None), \
             patch.object(rules_mod.urllib.request, "urlopen",
                          lambda *a, **k: resp):
            path = rules_mod.check_for_update(
                progress=lambda done, total: calls.append((done, total)))

        self.assertEqual(path, self.path)
        with open(self.path, encoding="utf-8") as f:
            self.assertEqual(json.load(f), remote)
        self.assertGreater(len(calls), 1)
        self.assertTrue(all(total == len(payload) for _done, total in calls))
        done = [d for d, _total in calls]
        self.assertEqual(done, sorted(done))
        self.assertEqual(done[-1], len(payload))
        self.assertTrue(all(size == 8192 for size in resp._read_sizes))

    def test_progress_without_content_length_reports_zero_total(self):
        self._write({"checked_on": "2020-01-01", "gst_rate": 0.10,
                     "financial_years": {}})
        payload = json.dumps(self._remote()).encode("utf-8")
        chunks = [payload[:10], payload[10:]]

        class FakeResponse:
            def __init__(self):
                self.headers = {}
                self._chunks = list(chunks)

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def read(self, size=-1):
                return self._chunks.pop(0) if self._chunks else b""

        calls = []
        with patch.object(rules_mod, "user_rules_path", lambda: self.path), \
             patch.object(rules_mod, "ssl_context", lambda: None), \
             patch.object(rules_mod.urllib.request, "urlopen",
                          lambda *a, **k: FakeResponse()):
            path = rules_mod.check_for_update(
                progress=lambda done, total: calls.append((done, total)))
        self.assertEqual(path, self.path)
        self.assertEqual(calls[-1], (len(payload), 0))
        self.assertTrue(all(total == 0 for _done, total in calls))

    def test_already_up_to_date_returns_none_and_keeps_file(self):
        local = self._remote("2030-01-01")
        self._write(local)
        with open(self.path, encoding="utf-8") as f:
            before = f.read()
        payload = json.dumps(self._remote("2030-01-01")).encode("utf-8")
        calls = []

        class FakeResponse:
            headers = {"Content-Length": str(len(payload))}

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def read(self, size=-1):
                data, self._data = getattr(self, "_data", payload), b""
                return data

        with patch.object(rules_mod, "user_rules_path", lambda: self.path), \
             patch.object(rules_mod, "ssl_context", lambda: None), \
             patch.object(rules_mod.urllib.request, "urlopen",
                          lambda *a, **k: FakeResponse()):
            path = rules_mod.check_for_update(
                progress=lambda done, total: calls.append((done, total)))
        self.assertIsNone(path)
        self.assertEqual(calls, [(len(payload), len(payload))])
        with open(self.path, encoding="utf-8") as f:
            self.assertEqual(f.read(), before)

    def test_gst_rate(self):
        self._write({"checked_on": "2026-01-01", "gst_rate": 0.10,
                     "financial_years": {"2024-25": {"super_rate": 0.115}}})
        data = rules_mod.load(self.path)
        self.assertAlmostEqual(rules_mod.gst_rate(data), 0.10)
        self.assertAlmostEqual(rules_mod.super_rate(2025, data), 0.115)


if __name__ == "__main__":
    unittest.main()
