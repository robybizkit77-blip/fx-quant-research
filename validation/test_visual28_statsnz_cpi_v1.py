import unittest,copy
from decimal import Decimal
from validation.visual28_statsnz_cpi_v1 import one,quarter_add,SPECS
class TestNZCPI(unittest.TestCase):
    def setUp(self):
        ident,label,_,_=SPECS[49]
        dates=[quarter_add("2019-Q1",i) for i in range(31)]
        self.old=dict(source_series_id=ident,label=label,unit="% YoY",frequency="quarterly",dates=dates,values=[2.0]*31,observation_count=31,last_date=dates[-1],last_value=2.0)
        self.values={d:Decimal("2.0") for d in dates}
        self.p=dict(url="example",sha256="x",page_sha256="y",cutoff="2026-12-10")
    def test_no_change(self):
        self.assertEqual(one(self.old,49,self.values,self.p,set())[1]["status"],"VERIFIED_NO_NEW_PERIOD")
    def test_append(self):
        v=dict(self.values);v[quarter_add(self.old["last_date"],1)]=Decimal("2.1")
        before=copy.deepcopy(self.old);out,rep=one(self.old,49,v,self.p,set())
        self.assertEqual(before,self.old);self.assertEqual(out["values"][:-1],before["values"]);self.assertEqual(rep["added"],1)
    def test_revision(self):
        v=dict(self.values);v[self.old["dates"][0]]=Decimal("1.9")
        with self.assertRaises(ValueError):one(self.old,49,v,self.p,set())
    def test_gap(self):
        v=dict(self.values);v[quarter_add(self.old["last_date"],2)]=Decimal("2.1")
        with self.assertRaises(ValueError):one(self.old,49,v,self.p,set())
    def test_link(self):
        with self.assertRaises(ValueError):one(self.old,49,self.values,self.p,{("NZD",49)})
if __name__=="__main__":unittest.main()
