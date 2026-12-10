import unittest,copy
from decimal import Decimal
from validation.visual28_rbnz_batch_v1 import S,B3_REVIEWED,append,shift
from validation.visual28_statsnz_lci_v1 import one,quarter_add
class TestNZCompletion(unittest.TestCase):
    def b3(self):
        ds=["2019-01"]
        for _ in range(89):ds.append(shift(ds[-1],"monthly"))
        s=S[25];v={d:B3_REVIEWED.get(d,(Decimal("10"),Decimal("10")))[0] for d in ds}
        old=dict(label=s[2],unit=s[3],frequency=s[4],dates=ds,values=[float(v[d]) for d in ds],observation_count=90,last_date=ds[-1],last_value=float(v[ds[-1]]))
        values={d:B3_REVIEWED.get(d,(v[d],v[d]))[1] for d in ds};values[shift(ds[-1],"monthly")]=Decimal("10.2")
        p=dict(url="u",source_sha256="h",extraction_sha256="h",published="2026-12-07",cutoff="2026-12-10")
        return old,values,p
    def test_b3_retains(self):
        a,b,p=self.b3();out,n,_=append(a,25,b,p)
        self.assertEqual(n,1);self.assertEqual(out["values"][:-1],a["values"]);self.assertEqual(len(out["staging_update_receipt"]["reviewed_revision_pairs"]),43)
    def test_b3_changed_revision_blocks(self):
        a,b,p=self.b3();b["2020-11"]=Decimal("8.26")
        with self.assertRaises(ValueError):append(a,25,b,p)
    def test_b3_unreviewed_revision_blocks(self):
        a,b,p=self.b3();b["2019-01"]=Decimal("9")
        with self.assertRaises(ValueError):append(a,25,b,p)
    def lci(self):
        q="2019-Q1";ds=[quarter_add(q,j) for j in range(31)]
        dates=[f"{d[:4]}-{int(d[-1])*3:02d}-01" for d in ds]
        old=dict(label="Labour Cost Index · salari effettivi YoY",source_series_id="LCIQ.SD53Z9",unit="% YoY",frequency="quarterly",dates=dates,values=[2]*31,observation_count=31,last_date=dates[-1],last_value=2)
        return old,{d:Decimal(2) for d in ds}
    def test_lci_exact(self):
        old,b=self.lci();self.assertEqual(one(old,b,{},set())[1]["overlap"],31)
    def test_lci_revision_blocks(self):
        old,b=self.lci();b["2019-Q1"]=Decimal("2.1")
        with self.assertRaises(ValueError):one(old,b,{},set())
