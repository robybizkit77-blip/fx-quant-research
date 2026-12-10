import unittest,copy
from decimal import Decimal
from validation.visual28_statsnz_retail_v1 import one,quarter_add
class TestRetail(unittest.TestCase):
    def setUp(self):
        dates=[quarter_add("2016-Q1",i) for i in range(43)]
        self.old=dict(engine_series_id="NZ_RETAIL_VOLUME_Q_history_value",source_series_id="NZ_RETAIL_VOLUME_Q_history_value",label="Retail volume",unit="NZD million, deflated Sep 2010 quarter prices, SA",frequency="quarterly",dates=dates,values=[25000.0]*43,observation_count=43,last_date=dates[-1],last_value=25000.0)
        self.values={d:Decimal("25000.0") for d in dates};self.p=dict(url="example",sha256="x",page_sha256="y",cutoff="2026-12-10")
    def test_exact(self):self.assertEqual(one(self.old,self.values,self.p,set())[1]["status"],"VERIFIED_NO_NEW_PERIOD")
    def test_append(self):
        v=dict(self.values);v[quarter_add(self.old["last_date"],1)]=Decimal("25001.1")
        before=copy.deepcopy(self.old);out,rep=one(self.old,v,self.p,set())
        self.assertEqual(self.old,before);self.assertEqual(out["values"][:-1],before["values"]);self.assertEqual(rep["added"],1)
    def test_revision(self):
        v=dict(self.values);v[self.old["dates"][0]]=Decimal("24999")
        with self.assertRaises(ValueError):one(self.old,v,self.p,set())
    def test_gap(self):
        v=dict(self.values);v[quarter_add(self.old["last_date"],2)]=Decimal("25001")
        with self.assertRaises(ValueError):one(self.old,v,self.p,set())
    def test_link(self):
        with self.assertRaises(ValueError):one(self.old,self.values,self.p,{("NZD",1)})
