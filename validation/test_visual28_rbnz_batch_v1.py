import unittest,copy
from decimal import Decimal
from validation.visual28_rbnz_batch_v1 import append,norm,shift,S
class TestRBNZ(unittest.TestCase):
    def setUp(self):
        self.i=18;s=S[self.i];ds=["2019-01"]
        for _ in range(93):ds.append(shift(ds[-1],"monthly"))
        self.old=dict(label=s[2],unit=s[3],frequency=s[4],source_series_id=s[1],dates=ds,values=[1.0]*94,observation_count=94,last_date=ds[-1],last_value=1.0)
        self.values={d:Decimal("1") for d in ds};self.p=dict(url="u",source_sha256="h",extraction_sha256="h",published="2026-12-10",cutoff="2026-12-10")
    def test_exact(self):self.assertEqual(append(self.old,self.i,self.values,self.p)[1],0)
    def test_append(self):
        before=copy.deepcopy(self.old);v=dict(self.values);v[shift(self.old["last_date"],"monthly")]=Decimal("2")
        out,n,_=append(self.old,self.i,v,self.p);self.assertEqual(n,1);self.assertEqual(out["values"][:-1],before["values"]);self.assertEqual(self.old,before)
    def test_revision(self):
        v=dict(self.values);v[self.old["dates"][0]]=Decimal("2")
        with self.assertRaises(ValueError):append(self.old,self.i,v,self.p)
    def test_gap(self):
        v=dict(self.values);v[shift(shift(self.old["last_date"],"monthly"),"monthly")]=Decimal("2")
        with self.assertRaises(ValueError):append(self.old,self.i,v,self.p)
    def test_identity(self):
        self.old["source_series_id"]="wrong"
        with self.assertRaises(ValueError):append(self.old,self.i,self.values,self.p)
    def test_periods(self):
        self.assertEqual(norm("2026-12-01","quarterly"),"2026-Q4");self.assertEqual(shift("2026-09","semiannual"),"2027-03")
