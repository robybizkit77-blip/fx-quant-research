import unittest
from validation.visual28_g8_rates_v1 import candidates,curve
class G8RatesTests(unittest.TestCase):
    def test_nominal_candidates_exclude_real_mortgage_spread(self):
        rows=[{"label":x,"unit":"%"} for x in ["Rendimento 10Y","Rendimento reale 10Y","Mutuo 2Y","Spread Treasury 2Y 10Y","Bund 2Y"]]
        r=candidates(rows)
        self.assertEqual([x["index"] for x in r["10Y"]],[0])
        self.assertEqual([x["index"] for x in r["2Y"]],[4])
    def test_curve_uses_common_dates(self):
        a={f"2026-12-0{i}":4+i/100 for i in range(1,8)}
        b={f"2026-12-0{i}":4+i/50 for i in range(1,7)}
        r=curve(a,b)
        self.assertEqual(r["to"],"2026-12-06")
        self.assertEqual(r["shape"],"steepening")
        self.assertEqual(r["direction"],"both_up")
