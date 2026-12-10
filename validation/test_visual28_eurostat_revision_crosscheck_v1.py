import unittest
from datetime import date
from validation.visual28_eurostat_revision_crosscheck_v1 import extract,compare,review
class TestEurostatSecondFormat(unittest.TestCase):
    def fixture(self):
        ds=[f"2024-{i:02d}" for i in range(1,13)]+[f"2025-{i:02d}" for i in range(1,13)]
        j={"id":["time","geo","freq"],"size":[24,2,1],"dimension":{"time":{"category":{"index":ds}},"geo":{"category":{"index":{"EA21":0,"CH":1}}},"freq":{"category":{"index":["M"]}}},"value":{str(i*2):i for i in range(24)}}
        e={"current_source_dimensions":["freq","geo"],"dimension_key":"M,EA21","dataset":"sts_inppd_m","current_periods":ds[:-1],"current_values":[str(i) for i in range(23)],"new_values":[{"period":ds[-1],"value":"23"}]}
        return j,e
    def test_strides_and_full_match(self):
        j,e=self.fixture()
        self.assertEqual(len(extract(j,{"freq":"M","geo":"EA21"})),24)
        self.assertEqual(compare(e,j,date(2026,1,1))["status"],"CURRENT_FORMATS_MATCH")
    def test_difference_or_missing(self):
        j,e=self.fixture();j["value"]["0"]=999;j["value"].pop("46")
        r=compare(e,j,date(2026,1,1))
        self.assertEqual((r["different"],r["missing_json"],r["status"]),(1,1,"CURRENT_FORMATS_DIFFER"))
    def test_wrong_dimension(self):
        j,e=self.fixture();e["dimension_key"]="M,US"
        with self.assertRaises(ValueError):compare(e,j,date(2026,1,1))

    def test_unsupported_scope_isolated_without_admission(self):
        e={"review_class":"PARTIAL_REVISION_ORIGINAL_ARCHIVE_REQUIRED","dataset":"new_unreviewed_dataset","currency":"EUR","site_index":123,"dimension_key":"M,EA21","current_source_sha256":"a"*64}
        r=review([e],date(2026,1,1))
        self.assertEqual(r["statuses"],{"BLOCKED_UNREVIEWED_SCOPE":1})
        self.assertEqual(r["new_admissions"],0)
        self.assertFalse(r["publication"])
