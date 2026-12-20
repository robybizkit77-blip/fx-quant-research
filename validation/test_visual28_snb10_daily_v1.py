"""Isolated test fixtures for the official SNB rolling workbook reader; no fixture reaches production."""
import base64,io,unittest
from datetime import date,datetime,timedelta
from decimal import Decimal
from openpyxl import Workbook
from validation import visual28_daily_yields_residual_v1 as m
class TestSNBDaily(unittest.TestCase):
    def setUp(self):
        self.cut=date(2026,12,20)
        start=date(2025,12,22)
        ds=[start+timedelta(days=i) for i in range(365) if (start+timedelta(days=i)).weekday()<5 and start+timedelta(days=i)<=date(2026,12,18)]
        self.book={d.isoformat():Decimal("0.5") for d in ds}
        self.book["2025-12-24"]=Decimal("0.348")
        self.cube={d:q for d,q in self.book.items() if d<="2026-11-30" and d!="2025-12-24"}
    def receipt(self,values,code="R10"):
        w=Workbook();s=w.active;s.title="Interest_Rates"
        s.cell(1,9,datetime.fromisoformat(max(values)))
        s.cell(9,1,code);s.cell(9,2,"Yield on bonds of the Swiss Confederation")
        s.cell(10,9,code)
        for i,(d,q) in enumerate(sorted(values.items(),reverse=True),11):
            s.cell(i,1,datetime.fromisoformat(d));s.cell(i,9,float(q))
        stream=io.BytesIO();w.save(stream);raw=stream.getvalue()
        return {"status":"ACQUIRED","source":{"url":m.SNB10_DAILY,"sha":m.sha(raw),"b64":base64.b64encode(raw).decode()}}
    def test_append_and_replay(self):
        merged,n,gaps=m.snb10_union(self.cube,self.cube,self.receipt(self.book),self.cut)
        self.assertEqual(max(merged),"2026-12-18")
        self.assertEqual(len(merged)-len(self.cube),14)
        self.assertEqual(gaps,["2025-12-24"])
        self.assertEqual(m.snb10_union(merged,self.cube,self.receipt(self.book),self.cut)[0],merged)
        self.assertNotIn("2025-12-24",merged)
    def test_reject_revision_and_identity_and_hash(self):
        changed=dict(self.book);changed["2026-11-30"]=Decimal("0.6")
        with self.assertRaises(ValueError):m.snb10_union(self.cube,self.cube,self.receipt(changed),self.cut)
        with self.assertRaises(ValueError):m.snb10_parse(self.receipt(self.book,"R2"),self.cut)
        r=self.receipt(self.book);r["source"]["sha"]="0"*64
        with self.assertRaises(ValueError):m.snb10_parse(r,self.cut)
    def test_reject_missing_covered_date(self):
        changed=dict(self.book);del changed["2026-11-30"]
        with self.assertRaises(ValueError):m.snb10_union(self.cube,self.cube,self.receipt(changed),self.cut)
if __name__=="__main__":unittest.main()
