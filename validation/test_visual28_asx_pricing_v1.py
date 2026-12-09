import json,unittest,hashlib
from datetime import date
from validation.visual28_asx_pricing_v1 import MAP,H,parse,apply,source_url,dates_between
class TestASX(unittest.TestCase):
    def report(self,c,t,price):
        product,_,mapping=MAP[c]
        return t.strftime("%d/%m/%y")+"<table><tr><td>"+product+" - test</td></tr>"+"".join("<tr>"+"".join("<td>"+str(x)+"</td>" for x in [k,0,0,0,0,price,0,1,0,1])+"</tr>" for k in mapping.values())+"</table>"
    def fixture(self):
        ds=dates_between(date(2026,11,27),date(2026,12,7))
        hist={c:{} for c in ["USD","EUR","GBP","JPY","CHF","CAD","AUD","NZD"]}
        o={"ui_only":True,"eligible_for_fx_engine":False,"currencies":{}}
        r={"schema":"ASX_NAMED_V1","as_of":str(ds[-1]),"currencies":{}}
        for c,(_,_,mapping) in MAP.items():
            hist[c]={h:[[str(t),4.0,mapping[h]] for t in ds[:-1]] for h in H}
            o["currencies"][c]={"kind":"FUTURES" if c=="AUD" else "PROXY FUTURES","official_ois":False,"eligible_for_fx_engine":False,"contract_mapping":mapping,"as_of":str(ds[-2]),"source_receipt":{},"horizons":{h:{"rate":4.0,"contract":mapping[h],"as_of":str(ds[-2])} for h in H}}
            r["currencies"][c]=[]
            for t in ds:
                txt=self.report(c,t,"95.9" if t==ds[-1] else "96")
                r["currencies"][c].append(dict(date=str(t),status="RECEIVED",url=source_url(c,t),text=txt,sha256=hashlib.sha256(txt.encode()).hexdigest()))
        raw=('<script id="snapshot" type="application/json">'+json.dumps({"ois":o,"other":1})+'</script><script>const pricingHistory='+json.dumps(hist)+';</script>').encode()
        return raw,r
    def test_append(self):
        raw,r=self.fixture();out,q=apply(raw,r)
        self.assertEqual(q["added"],6)
        self.assertNotEqual(out,raw)
    def test_revision(self):
        raw,r=self.fixture()
        for c in MAP:
            x=r["currencies"][c][0];x["text"]=x["text"].replace("<td>96</td>","<td>95</td>");x["sha256"]=hashlib.sha256(x["text"].encode()).hexdigest()
        self.assertEqual(apply(raw,r)[0],raw)
    def test_missing_anchor_reports_source_failure(self):
        raw,r=self.fixture()
        for c in MAP:
            anchor=r["currencies"][c][-2]
            anchor.update(status="UNAVAILABLE",reason="HTTP 403")
        out,report=apply(raw,r)
        self.assertEqual(out,raw)
        for c in MAP:
            audit=report["currencies"][c]
            self.assertEqual(audit["reason"],"no current settlement overlap")
            self.assertEqual(audit["unavailable"][0]["reason"],"HTTP 403")
            self.assertEqual(audit["anchor_date"],"2026-12-04")
    def test_wrong_date(self):
        with self.assertRaises(ValueError):parse("AUD",date(2026,12,8),self.report("AUD",date(2026,12,7),"96"))
    def test_expired(self):
        raw,r=self.fixture();r["as_of"]="2027-01-01"
        self.assertEqual(apply(raw,r)[0],raw)
