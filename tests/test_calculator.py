import unittest

from open_ausbas.calculator import calculate


class TestCalculator(unittest.TestCase):
    def test_simple_gst(self):
        r = calculate(g1=1100, g10=550)
        self.assertEqual(r["1A"], 100.0)
        self.assertEqual(r["1B"], 50.0)
        self.assertEqual(r["9"], 50.0)

    def test_option3(self):
        r = calculate(gst_option=3, g21=400)
        self.assertEqual(r["1A"], 400.0)
        self.assertEqual(r["1B"], 0.0)

    def test_wages(self):
        r = calculate(w1=5000, w2=1000, w3=200, w4=100)
        self.assertEqual(r["W5"], 1300.0)

    def test_validation_does_not_hide_bad_g1(self):
        r = calculate(g1=100, g2=80, g3=50)
        self.assertIn("G1", r["error"])
        self.assertEqual(r["G1"], 100.0)


if __name__ == "__main__":
    unittest.main()
