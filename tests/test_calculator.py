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

    def test_g1_exclusive_of_gst(self):
        inclusive = calculate(g1=1100)
        exclusive = calculate(g1=1100, g1_includes_gst=False)
        self.assertEqual(inclusive["1A"], 100.0)
        self.assertEqual(exclusive["1A"], 110.0)

    def test_extra_labels_flow_into_totals(self):
        r = calculate(g1=1100, g10=550, w2=100, w4=50, payg_5a=40,
                      wet_1c=10, luxury_1e=5, fbt_6a=2, deferred_7=3,
                      fuel_over_7c=1, wet_refund_1d=4, luxury_refund_1f=2,
                      payg_credit_5b=6, fbt_credit_6b=1, fuel_credit_7d=8)
        self.assertEqual(r["8A"], 311.0)
        self.assertEqual(r["8B"], 71.0)
        self.assertEqual(r["9"], 240.0)

    def test_validation_does_not_hide_bad_g1(self):
        r = calculate(g1=100, g2=80, g3=50)
        self.assertIn("G1", r["error"])
        self.assertEqual(r["G1"], 100.0)


if __name__ == "__main__":
    unittest.main()
