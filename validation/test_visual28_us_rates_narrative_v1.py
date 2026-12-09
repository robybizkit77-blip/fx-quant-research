import unittest
from validation.visual28_us_rates_narrative_v1 import aligned,curve_comment
class TestRates(unittest.TestCase):
    def test_alignment_and_spread(self):
        a={f"2026-12-0{i}":4+i/100 for i in range(1,8)}
        b={f"2026-12-0{i}":4+i/50 for i in range(1,7)}
        r=aligned(a,b)
        self.assertEqual(r["to"],"2026-12-06")
        self.assertAlmostEqual(r["spread_change_bp"],5)
        self.assertIn("irripidita",curve_comment("2Y","10Y",r))
    def test_no_overlap(self):
        self.assertEqual(aligned({"2026-12-01":4},{"2026-12-02":5})["status"],"INSUFFICIENT_COMMON_OBSERVATIONS")
