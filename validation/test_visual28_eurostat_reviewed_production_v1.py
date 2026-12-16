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


    def test_active_acquisition_retries_transient_http_error(self):
        from datetime import date
        from decimal import Decimal
        from unittest.mock import patch
        from validation import visual28_eurostat_reviewed_production_v1 as m
        key=("M","EA21")
        s={"source_series_id":"example key","unit":"index","dates":["2026-10"],"values":[1]}
        s["staging_update_receipt"]={"status":"EUROSTAT_REVIEWED_CURRENT_VINTAGE","revised_history_sha256":m.history_sha(s)}
        current={"macro":{"EUR":{149:s}}}
        success=("example",({key:({"2026-10":Decimal(1)}, {})},"hash","url",["freq","geo"]),None)
        with patch.object(m,"INDICES",{149}),patch.object(m,"identity",return_value=(key,"M",Decimal(1))),patch.object(m,"history",return_value={"2026-10":Decimal(1)}),patch("validation.visual28_eurostat_direct_bulk_v1.fetch",side_effect=[("example",None,"HTTP Error 500"),success]) as fetch,patch("validation.visual28_eurostat_revision_crosscheck_v1.review",return_value={"rows":[]}),patch("time.sleep"):
            result=m.acquire_active(current,date(2026,12,16))
        self.assertEqual(fetch.call_count,2)
        self.assertEqual(len(result["evidence"]),1)
        self.assertEqual(result["errors"],{})
