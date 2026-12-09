import unittest,hashlib
from datetime import date,timedelta
from validation.visual28_ecb_fx_v1 import C,ALL,url,apply_receipt
class TestFX(unittest.TestCase):
    def fixture(self):
        dates=[(date(2024,12,1)+timedelta(days=i)).isoformat() for i in range(738) if (date(2024,12,1)+timedelta(days=i)).weekday()<5]
        prices=[{"Date":d,"EUR":1,**{c:float(i+1) for i,c in enumerate(C)}} for d in dates]
        last=dates[-1]
        return {"prices":prices,"fx":{"price_asof":last,"price_source":"ECB euro foreign exchange reference rates","price_audit":{"as_of":last},"pairs":{a+b:{} for i,a in enumerate(ALL) for b in ALL[i+1:]}}}
    def receipt(self,d,conflict=False,partial=False):
        last=d["prices"][-1]["Date"];dt=date.fromisoformat(last)+timedelta(days=1)
        while dt.weekday()>4:dt+=timedelta(days=1)
        end=dt.isoformat()
        header="FREQ,CURRENCY,CURRENCY_DENOM,EXR_TYPE,EXR_SUFFIX,TIME_PERIOD,OBS_VALUE,OBS_STATUS\n"
        lines=[]
        for x in d["prices"][-12:]:
            for c in C:lines.append(f"D,{c},EUR,SP00,A,{x['Date']},{99 if conflict and c=='USD' else x[c]},A\n")
        for c in C[:-1] if partial else C:lines.append(f"D,{c},EUR,SP00,A,{end},1.25,A\n")
        raw=header+"".join(lines)
        return dict(status="RECEIVED",previous_date=last,as_of=end,url=url(last,end),sha256=hashlib.sha256(raw.encode()).hexdigest(),csv=raw)
    def test_append(self):
        d=self.fixture();old=d["prices"][:];r=apply_receipt(d,self.receipt(d))
        self.assertEqual((r["status"],r["added"],r["pair_count"]),("APPENDED",1,28))
        self.assertEqual(d["prices"][:-1],old)
        self.assertEqual(d["fx"]["price_asof"],d["prices"][-1]["Date"])
    def test_revision(self):
        d=self.fixture();old=d["prices"][:]
        self.assertEqual(apply_receipt(d,self.receipt(d,conflict=True))["status"],"FX_REVIEW_REQUIRED")
        self.assertEqual(d["prices"],old)
    def test_partial(self):
        d=self.fixture();self.assertEqual(apply_receipt(d,self.receipt(d,partial=True))["status"],"NO_COMPLETE_NEW_FIXING")
    def test_digest(self):
        d=self.fixture();r=self.receipt(d);r["sha256"]="0"*64
        self.assertEqual(apply_receipt(d,r)["status"],"FX_REVIEW_REQUIRED")
