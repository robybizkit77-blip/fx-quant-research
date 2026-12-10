import unittest
from validation.visual28_eurostat_reviewed_production_v1 import INDICES,COHORT_SHA,hash_obj,exact_index,promote
class TestEurostatReviewedVintage(unittest.TestCase):
    def test_inventory(self):
        self.assertEqual(len(INDICES),48)
        self.assertEqual(len(COHORT_SHA),64)
        self.assertEqual(len(exact_index([{"site_index":i} for i in INDICES])),48)
    def test_missing_duplicate_indices(self):
        rows=[{"site_index":i} for i in INDICES]
        with self.assertRaises(ValueError):exact_index(rows[:-1])
        with self.assertRaises(ValueError):exact_index(rows[:-1]+[rows[0]])
    def test_missing_evidence_fail_closed(self):
        d={"macro":{"EUR":[]}}
        self.assertEqual(promote(d,d,{},set())[1]["status"],"NO_EVIDENCE")
        self.assertEqual(promote(d,d,{"eurostat_reviewed_vintage_v1":{"evidence":[],"second_format":[]}},set())[1]["status"],"BLOCKED_REVIEW")

    def test_recurring_current_edition_append(self):
        from decimal import Decimal
        from validation.visual28_eurostat_reviewed_production_v1 import next_values
        a={f"2024-{i:02d}":Decimal(i) for i in range(1,13)}
        a.update({f"2025-{i:02d}":Decimal(i) for i in range(1,10)})
        self.assertEqual(next_values(a,a),[])
        b=a|{"2025-10":Decimal("4.1")}
        self.assertEqual(next_values(a,b),[("2025-10",Decimal("4.1"))])
        b["2024-01"]=Decimal(99)
        with self.assertRaises(ValueError):next_values(a,b)
        b=dict(a);del b["2024-01"]
        with self.assertRaises(ValueError):next_values(a,b)
