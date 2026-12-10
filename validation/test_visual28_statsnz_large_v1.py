import unittest,copy
from decimal import Decimal
from validation.visual28_statsnz_large_v1 import one,step,SPECS
class TestLarge(unittest.TestCase):
    def fixtures(self,i):
        s=SPECS[i];f=s["f"];first="2019-Q1" if f=="Q" else "2019-01"
        dates=[step(first,f,j) for j in range(s["minimum"])]
        old=dict(source_series_id=s["source_id"],label=s["label"],unit=s["unit"],frequency=s["frequency"],dates=dates,values=[2500]*len(dates),observation_count=len(dates),last_date=dates[-1],last_value=2500)
        return old,{d:Decimal(2500) for d in dates},dict(url="x",archive_sha256="x",member="x",extraction_sha256="x",page_sha256="x",cutoff="2026-12-10")
    def test_exact(self):
        for i in SPECS:
            o,v,p=self.fixtures(i);self.assertEqual(one(i,o,v,p,set())[1]["status"],"VERIFIED_NO_NEW_PERIOD")
    def test_append(self):
        for i,s in SPECS.items():
            o,v,p=self.fixtures(i);v[step(o["last_date"],s["f"],1)]=Decimal(2501)
            before=copy.deepcopy(o);out,rep=one(i,o,v,p,set());self.assertEqual(o,before);self.assertEqual(out["values"][:-1],o["values"]);self.assertEqual(rep["added"],1)
    def test_revision(self):
        for i in SPECS:
            o,v,p=self.fixtures(i);v[o["dates"][0]]=Decimal(2501)
            with self.assertRaises(ValueError):one(i,o,v,p,set())
    def test_gap(self):
        for i,s in SPECS.items():
            o,v,p=self.fixtures(i);v[step(o["last_date"],s["f"],2)]=Decimal(2501)
            with self.assertRaises(ValueError):one(i,o,v,p,set())
    def test_link(self):
        for i in SPECS:
            o,v,p=self.fixtures(i)
            with self.assertRaises(ValueError):one(i,o,v,p,{("NZD",i)})
