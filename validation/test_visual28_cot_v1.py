import unittest,json,hashlib
from datetime import date,timedelta
from validation.visual28_cot_v1 import CODES,URL,apply,strip_archive
class TestCOT(unittest.TestCase):
    def fixture(self):
        ds=[(date(2024,11,5)+timedelta(days=7*i)).isoformat() for i in range(108)]
        a={};p={};c={};rows=[]
        for cur,code in CODES.items():
            h={"dates":[],"long":[],"short":[],"net":[],"netoi":[],"percentile":[]}
            for i,t in enumerate(ds):
                l=100+i;sh=50;oi=1000
                rows.append(dict(cftc_contract_market_code=code,report_date_as_yyyy_mm_dd=t+"T00:00:00",open_interest_all=str(oi),noncomm_positions_long_all=str(l),noncomm_positions_short_all=str(sh)))
                if i==0:p[cur]=l-sh
                elif i<len(ds)-1:
                    for k,v in {"dates":t,"long":l,"short":sh,"net":l-sh,"netoi":round(100*(l-sh)/oi,3),"percentile":0}.items():h[k].append(v)
                    c[cur]={"market_code":code,"date":t,"long":l,"short":sh,"net":l-sh,"open_interest":oi}
            a[cur]=h
        d={"cot":{"report_type":"LEGACY_FUTURES_ONLY","currencies":c,"as_of":ds[-2]},"unrelated":{"x":1}}
        raw=('<script id="snapshot" type="application/json">'+json.dumps(d)+'</script><script>const cotArchive='+json.dumps(a)+';const cotPrior='+json.dumps(p)+';</script>').encode()
        txt=json.dumps(rows)
        r=dict(status="RECEIVED",source=URL,text=txt,sha256=hashlib.sha256(txt.encode()).hexdigest(),rows=len(rows),as_of=ds[-1],acquired_at=ds[-1])
        return raw,r
    def test_append(self):
        raw,r=self.fixture();out,q=apply(raw,r)
        self.assertEqual(q["added"],8);self.assertEqual(q["status"],"APPENDED")
        self.assertNotEqual(raw,out)
    def test_digest(self):
        raw,r=self.fixture();r["sha256"]="0"*64
        out,q=apply(raw,r);self.assertEqual(out,raw);self.assertEqual(q["status"],"COT_REVIEW_REQUIRED")
    def test_overlap_conflict(self):
        raw,r=self.fixture();rows=json.loads(r["text"]);rows[1]["noncomm_positions_long_all"]="999";r["text"]=json.dumps(rows);r["sha256"]=hashlib.sha256(r["text"].encode()).hexdigest()
        self.assertEqual(apply(raw,r)[0],raw)
    def test_source_unavailable(self):
        raw,_=self.fixture();self.assertEqual(apply(raw,{"status":"UNAVAILABLE"})[0],raw)
