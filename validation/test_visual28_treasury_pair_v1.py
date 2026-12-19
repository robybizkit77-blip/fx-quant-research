"""Unit tests for Treasury pair replay. Synthetic observations are test-only."""
import base64,copy,csv,io,unittest
from datetime import date,timedelta
from validation.visual28_daily_yields_residual_v1 import promote_treasury, treasury_url, hist
from validation.visual28_continuity_v1 import sha

class TreasuryPair(unittest.TestCase):
    def setUp(self):
        dates=[date(2026,1,1)+timedelta(days=i) for i in range(84)]
        self.days=[d.isoformat() for d in dates if d.weekday()<5]
        self.days.extend(["2026-03-26","2026-03-27"])
        self.cutoff=date(2026,3,27)
        self.base={"macro":{"USD":[]},"rates":{"USD":{}}}
        self.reg=[]; self.linked=set()
        f=io.StringIO(); w=csv.writer(f);w.writerow(["Date","2 Yr","10 Yr"])
        for d in self.days:w.writerow([date.fromisoformat(d).strftime("%m/%d/%Y"),"4.21","4.51"])
        u=treasury_url(2026); raw=f.getvalue().encode()
        self.ev={"status":"ACQUIRED","urls":[u],"sources":{u:{"url":u,"sha":sha(raw),"b64":base64.b64encode(raw).decode()}}}
        for i,(t,value) in enumerate(((2,4.21),(10,4.51))):
            ds=self.days[:-2]
            s={"label":f"Treasury {t}Y","unit":"Percent","frequency":"daily","source_url":f"https://fred.stlouisfed.org/series/DGS{t}","fred_series_id":f"DGS{t}","engine_series_id":f"US_DGS{t}_history_DGS{t}","dates":ds,"values":[value]*len(ds),"last_date":ds[-1],"last_value":value,"observation_count":len(ds)}
            vds=ds[:10]+ds[11:]
            v={"label":s["label"],"unit":"Percent","dates":vds,"values":[value]*len(vds),"last_date":vds[-1],"last_value":value}
            self.base["macro"]["USD"].append(s);k=f"history{t}";self.base["rates"]["USD"][k]=v
            self.reg.append({"c":"USD","section":"rates","k":k,"macro_identity":{"engine_series_id":s["engine_series_id"]},"view_identity":{"label":v["label"],"unit":"Percent"}}); self.linked.add(("USD",i))
    def run_pair(self,base=None,ev=None):
        base=self.base if base is None else base
        dest=copy.deepcopy(base)
        rows,reports=promote_treasury(dest,base,self.ev if ev is None else ev,self.cutoff,self.linked,self.reg)
        return dest,rows,reports
    def test_append_and_view_gap_idempotent(self):
        dest,rows,reports=self.run_pair()
        self.assertEqual(len(rows),2);self.assertEqual(sum(r["added"] for r in rows),4)
        self.assertEqual([x["view_gaps"] for x in reports],[1,1])
        for i,t in enumerate((2,10)):
            a=self.base["macro"]["USD"][i];b=dest["macro"]["USD"][i]
            self.assertEqual(b["dates"][:len(a["dates"])],a["dates"])
            self.assertEqual(b["values"][:len(a["values"])],a["values"])
            self.assertEqual(hist(b),hist(dest["rates"]["USD"][f"history{t}"]))
        replay,rows,reports=self.run_pair(dest)
        self.assertEqual(replay,dest);self.assertEqual(rows,[])
        self.assertTrue(all(x["status"]=="VERIFIED_NO_NEW_PERIOD" for x in reports))
    def test_digest_rejects_pair(self):
        bad=copy.deepcopy(self.ev);bad["sources"][bad["urls"][0]]["sha"]="0"*64
        dest,rows,reports=self.run_pair(ev=bad)
        self.assertEqual(dest,self.base);self.assertEqual(rows,[]);self.assertEqual(reports[0]["status"],"BLOCKED_REVIEW")
    def test_second_leg_conflict_atomic(self):
        bad=copy.deepcopy(self.base);bad["rates"]["USD"]["history10"]["values"][15]=4.6
        dest,rows,reports=self.run_pair(base=bad)
        self.assertEqual(dest,bad);self.assertEqual(rows,[]);self.assertEqual(reports[0]["status"],"BLOCKED_REVIEW")
    def test_official_history_conflict_rejects(self):
        bad=copy.deepcopy(self.base);bad["macro"]["USD"][0]["values"][1]=4.25
        dest,rows,reports=self.run_pair(base=bad)
        self.assertEqual(dest,bad);self.assertEqual(rows,[]);self.assertEqual(reports[0]["status"],"BLOCKED_REVIEW")

if __name__=="__main__":unittest.main()
