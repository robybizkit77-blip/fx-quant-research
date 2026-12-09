import unittest
from validation.visual28_pricing_desk_v1 import analyze,secondary_ok
class TestPricing(unittest.TestCase):
    def fixture(self):
        return {"kind":"OIS","official_ois":True,"weekly_reference_date":"2026-11-26","horizons":{h:{"rate":r,"as_of":"2026-12-03","change_1w_bp":v} for h,r,v in [("3m",3.1,2),("6m",3.2,3),("12m",3.3,4)]}}
    def test_ois_week(self):
        x=analyze("GBP",self.fixture())
        self.assertTrue(x["weekly_comparison_verified"])
        self.assertAlmostEqual(x["cross_maturity_gap_bp"],20)
        self.assertIsNone(x["meeting_probability"])
    def test_mixed_dates(self):
        b=self.fixture();b["horizons"]["6m"]["as_of"]="2026-12-02"
        self.assertFalse(analyze("GBP",b)["weekly_comparison_verified"])
    def test_secondary_roll(self):
        base={"rate":3.1,"as_of":"2026-12-03","contract":"A"}
        q=dict(base,contract="B",same_contract=False)
        self.assertFalse(secondary_ok(q,base))
    def test_missing_reference(self):
        b=self.fixture();del b["weekly_reference_date"]
        self.assertFalse(analyze("GBP",b)["weekly_comparison_verified"])
    def test_unverified_ois(self):
        b=self.fixture();b["official_ois"]=False
        self.assertEqual(analyze("GBP",b)["status"],"INSTRUMENT_REVIEW_REQUIRED")
