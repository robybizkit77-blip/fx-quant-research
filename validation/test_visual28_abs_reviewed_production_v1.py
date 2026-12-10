import copy,unittest
from datetime import date,timedelta
from validation.visual28_abs_reviewed_production_v1 import PINS,history_sha,promote
class TestReviewedABS(unittest.TestCase):
    def fixture(self):
        (i,code),(oh,nh,changed,last)=next(iter(PINS.items()))
        ds=[(date(2020,1,1)+timedelta(days=n)).isoformat() for n in range(40)]
        old={"source_series_id":code,"context_only":True,"dates":ds,"values":[1.0]*40,"last_date":ds[-1]}
        new=copy.deepcopy(old);new["dates"].append(last);new["last_date"]=last
        new["values"][:changed]=[2.0]*changed;new["values"].append(3.0)
        r={"currency":"AUD","site_index":i,"status":"REVISION_VINTAGE_TESTED","source_series_id":code,"original_source_sha256":oh,"current_source_sha256":nh,"revised":changed,"last_date":last,"added":1,"first_release_PIT_certified":False,"original_history_sha256":history_sha(old),"revised_history_sha256":history_sha(new),"current_source_url":"https://www.abs.gov.au/official.xlsx"}
        new["staging_update_receipt"]=r
        return i,old,new,{"revision_batch":[copy.deepcopy(r)]}
    def test_promote_and_retain(self):
        i,o,n,r=self.fixture();out=promote("AUD",i,o,n,r,set())
        self.assertEqual(out["values"],n["values"])
        self.assertEqual(out["staging_update_receipt"]["retained_previous_vintage"]["values"],o["values"])
        self.assertIsNone(promote("AUD",i,out,n,r,set()))
    def test_reject_tamper_dependency_and_wrong_source(self):
        i,o,n,r=self.fixture()
        self.assertIsNone(promote("AUD",i,o,n,r,{("AUD",i)}))
        self.assertIsNone(promote("USD",i,o,n,r,set()))
        n["values"][0]=9
        self.assertIsNone(promote("AUD",i,o,n,r,set()))
        i,o,n,r=self.fixture();r["revision_batch"][0]["current_source_sha256"]="0"*64
        self.assertIsNone(promote("AUD",i,o,n,r,set()))
    def test_inventory(self):self.assertEqual(len(PINS),34)
