import copy
import unittest
from datetime import date,timedelta
from validation.visual28_guarded_append_v1 import update_row,assemble,blob,CONTRACTS

class AppendGuard(unittest.TestCase):
    def setUp(self):
        self.key=("AUD","AU_FCMYGBAG5D_history_FCMYGBAG5D")
        source=CONTRACTS[self.key][0]
        dates=[(date(2026,1,1)+timedelta(days=i)).isoformat() for i in range(25)]
        self.site=dict(engine_series_id=self.key[1],frequency="daily",unit="% p.a.",source_series_id=source,source_url="https://www.rba.gov.au/statistics/tables/csv/f2-data.csv",dates=dates[:24],values=[4.0]*24,last_date=dates[23],last_value=4.0,observation_count=24)
        self.up=dict(id=self.key[1],dates=dates,values=[4.0]*24+[4.1],last_date=dates[-1],last_value=4.1,rba_f2_official_history_bridge=dict(series_id=source,csv_url=self.site["source_url"],xlsx_url="https://www.rba.gov.au/statistics/tables/xls/f02d.xlsx",observation_date=dates[-1],publication_date=dates[-1],no_interpolation=True,first_release_PIT_certified=False,current_market_quote=False,csv_sha256="a"*64,xlsx_sha256="b"*64))
        self.cutoff=date(2026,1,25)
    def run_update(self,site=None,up=None,cutoff=None):
        return update_row(site if site is not None else self.site,up if up is not None else self.up,self.key,cutoff or self.cutoff,"c"*40)
    def test_append_and_idempotency(self):
        before=copy.deepcopy(self.site)
        out,n,k=self.run_update()
        self.assertEqual((n,k),(24,1))
        self.assertEqual(out["values"][:-1],before["values"])
        self.assertEqual(self.site,before)
        self.assertEqual(self.run_update(site=out),(out,25,0))
    def test_revision(self):
        self.up["values"][0]=9
        with self.assertRaises(ValueError):self.run_update()
    def test_internal_gap(self):
        self.up["dates"].pop(5);self.up["values"].pop(5)
        with self.assertRaises(ValueError):self.run_update()
    def test_future(self):
        with self.assertRaises(ValueError):self.run_update(cutoff=date(2026,1,24))
    def test_source_change(self):
        self.up["rba_f2_official_history_bridge"]["series_id"]="other"
        with self.assertRaises(ValueError):self.run_update()
    def test_insufficient_overlap(self):
        self.up["dates"]=self.up["dates"][-5:];self.up["values"]=self.up["values"][-5:]
        with self.assertRaises(ValueError):self.run_update()
    def test_duplicate(self):
        self.up["dates"][1]=self.up["dates"][0]
        with self.assertRaises(ValueError):self.run_update()
    def test_hash_missing(self):
        self.up["rba_f2_official_history_bridge"]["csv_sha256"]="unknown"
        with self.assertRaises(ValueError):self.run_update()
    def test_new_source_receipt_required(self):
        self.site["staging_update_receipt"]={"source_csv_sha256":"a"*64}
        with self.assertRaises(ValueError):self.run_update()
    def test_unapproved_html(self):
        with self.assertRaises(ValueError):assemble(b"bad",b"{}",blob(b"{}"),self.cutoff)


class SharedRates(unittest.TestCase):
    def fixture(self):
        from validation.visual28_guarded_append_v1 import SHARED_RATES
        data={"macro":{},"rates":{}}
        for (c,k),ident in SHARED_RATES.items():
            src={"engine_series_id":ident,"unit":"Percent","source_url":"source","dates":["2026-01-01","2026-01-02"],"values":[1,2],"last_date":"2026-01-02","last_value":2}
            view={"unit":"Percent","source_url":"source","dates":["2026-01-01"],"values":[1],"last_date":"2026-01-01","last_value":1,"observation_count":1,"label":"keep"}
            data["macro"][c]=[src]
            data["rates"][c]={k:view,"untouched":{"value":3}}
        return data
    def test_exact_prefix_append_and_repeat(self):
        from validation.visual28_guarded_append_v1 import align_shared_rates
        data=self.fixture(); before=copy.deepcopy(data)
        rows=align_shared_rates(data)
        self.assertEqual(sum(r["added"] for r in rows),2)
        self.assertEqual(data["macro"],before["macro"])
        for c in data["rates"]:
            self.assertEqual(data["rates"][c]["untouched"],before["rates"][c]["untouched"])
        self.assertEqual(data["rates"]["USD"]["term_premium"]["label"],"keep")
        self.assertEqual(sum(r["added"] for r in align_shared_rates(data)),0)
    def test_history_revision_block(self):
        from validation.visual28_guarded_append_v1 import align_shared_rates
        data=self.fixture()
        data["rates"]["USD"]["term_premium"].update(values=[9],last_value=9)
        with self.assertRaises(ValueError):align_shared_rates(data)
    def test_unit_mismatch_block(self):
        from validation.visual28_guarded_append_v1 import align_shared_rates
        data=self.fixture()
        data["rates"]["USD"]["term_premium"]["unit"]="bp"
        with self.assertRaises(ValueError):align_shared_rates(data)
    def test_registry_missing(self):
        from validation.visual28_guarded_append_v1 import verify_shared_registry
        with self.assertRaises(ValueError):verify_shared_registry(b"",self.fixture())

if __name__=="__main__":unittest.main()
