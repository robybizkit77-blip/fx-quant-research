"""Regression tests for failed publisher receipts."""
import copy
import unittest
from unittest.mock import patch
from validation import visual28_eurostat_ea21_context_v1 as ea
from validation import visual28_ecb_credit_stocks_v1 as ecb

class SourceFailureTests(unittest.TestCase):
    def test_eurostat_failed_receipt(self):
        p=ea.SPECS[1]
        s={"label":p["label"],"unit":p["unit"],"frequency":"quarterly","source_series_id":p["id"],"dates":["2026-Q2"],"values":[75]}
        current={"macro":{"EUR":{p["i"]:s}}}
        candidate=copy.deepcopy(current)
        receipt={"eurostat_ea21_context_v1":{"cutoff":"2026-12-16","rows":{str(p["i"]):{"error":"HTTP 500"}}}}
        with patch.object(ea,"SPECS",[p]):
            rows,report=ea.promote(candidate,current,receipt,set())
        self.assertEqual(candidate,current)
        self.assertEqual(rows,[])
        self.assertEqual(report["verified"],0)
        self.assertIn("HTTP 500",report["rows"][0]["reason"])

    def test_ecb_failed_receipt(self):
        p=ecb.SPECS[1]
        s={"label":p["label"],"unit":p["unit"],"frequency":"monthly","source_name":"Monetary developments","dates":["2025-10"],"values":[2]}
        current={"macro":{"EUR":{p["i"]:s}}}
        candidate=copy.deepcopy(current)
        receipt={"ecb_credit_stocks_v1":{"cutoff":"2026-12-16","rows":{str(p["i"]):{"error":"HTTP 503"}}}}
        history={f"2025-{m:02d}":2 for m in range(10,13)}
        history.update({f"2026-{m:02d}":2 for m in range(1,11)})
        with patch.object(ecb,"SPECS",[p]),patch.object(ecb,"hist",return_value=history):
            rows,report=ecb.promote(candidate,current,receipt,set(),[])
        self.assertEqual(candidate,current)
        self.assertEqual(rows,[])
        self.assertEqual(report["verified"],0)
        self.assertIn("HTTP 503",report["rows"][0]["reason"])

if __name__=="__main__":
    unittest.main()
