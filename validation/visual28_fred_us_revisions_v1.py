"""Six reviewed US FRED revisions, exact pinned pairs and retained historical vintages."""
import copy,json,base64,re
from datetime import date
from decimal import Decimal
from concurrent.futures import ThreadPoolExecutor
from validation.visual28_continuity_v1 import need,sha
from validation.visual28_fred_direct_bulk_v1 import site_history,period,ending
from validation.visual28_fred_residual_us_v1 import acquire_one,csv_values,survey_date
SPECS=json.loads("[{\"i\":1,\"code\":\"NEWORDER\",\"label\":\"Ordini beni capitali core\",\"unit\":\"Millions of Dollars\",\"f\":\"monthly\",\"engine\":\"US_NEWORDER_history_NEWORDER\",\"source_id\":null,\"source\":\"https://fred.stlouisfed.org/series/NEWORDER\",\"n\":417,\"metadata\":[\"Manufacturers' New Orders: Nondefense Capital Goods Excluding Aircraft\",\"U.S. Census Bureau\",\"Millions of Dollars\",\"Seasonally Adjusted\",\"Monthly\"],\"source_sha\":\"eaa6e873d7b2c7aa880e49b6b0019d31280d1e8326656dfca340b552aacb19d1\",\"revisions\":[[\"2026-09-01\",\"88343.0\",\"88397\"],[\"2026-10-01\",\"89383.0\",\"89477\"]],\"tail\":[]},{\"i\":11,\"code\":\"ULCNFB\",\"label\":\"Costo unitario del lavoro\",\"unit\":\"Index 2017=100, SA\",\"f\":\"quarterly\",\"engine\":\"US_ULCNFB_history_ULCNFB\",\"source_id\":null,\"source\":\"https://fred.stlouisfed.org/series/ULCNFB\",\"n\":319,\"metadata\":[\"Nonfarm Business Sector: Unit Labor Costs for All Workers\",\"U.S. Bureau of Labor Statistics\",\"Index 2017=100\",\"Seasonally Adjusted\",\"Quarterly\"],\"source_sha\":\"c5d57bb50d313aca289f8c6d12697b14a456be4f2875cda3f0242697763d4bf5\",\"revisions\":[[\"2026-04-01\",\"124.6\",\"124.289\"],[\"2026-07-01\",\"124.393\",\"123.648\"]],\"tail\":[]},{\"i\":16,\"code\":\"OPHNFB\",\"label\":\"Produttività\",\"unit\":\"Index 2017=100, SA\",\"f\":\"quarterly\",\"engine\":\"US_OPHNFB_history_OPHNFB\",\"source_id\":null,\"source\":\"https://fred.stlouisfed.org/series/OPHNFB\",\"n\":319,\"metadata\":[\"Nonfarm Business Sector: Labor Productivity (Output per Hour) for All Workers\",\"U.S. Bureau of Labor Statistics\",\"Index 2017=100\",\"Seasonally Adjusted\",\"Quarterly\"],\"source_sha\":\"37052d83d919a4e4b56f870f1dc68e2ef1b34f09d5e9953464eafbab2ff43644\",\"revisions\":[[\"2026-07-01\",\"121.922\",\"122.317\"]],\"tail\":[]},{\"i\":46,\"code\":\"AMTMNO\",\"label\":\"Nuovi ordinativi manifatturieri totali\",\"unit\":\"Milioni USD (millions of dollars)\",\"f\":\"monthly\",\"engine\":null,\"source_id\":\"AMTMNO\",\"source\":\"https://fred.stlouisfed.org/series/AMTMNO\",\"n\":416,\"metadata\":[\"Manufacturers' New Orders: Total Manufacturing\",\"U.S. Census Bureau\",\"Millions of Dollars\",\"Seasonally Adjusted\",\"Monthly\"],\"source_sha\":\"3fa1474458bd434a4355d87d8979c7dfcdd95a76fcac58f8ea46ad235e255029\",\"revisions\":[[\"2026-09-01\",\"677247.0\",\"678612\"]],\"tail\":[[\"2026-10-01\",\"685447\"]]},{\"i\":47,\"code\":\"AMDMUO\",\"label\":\"Ordinativi inevasi — beni durevoli\",\"unit\":\"Milioni USD (millions of dollars)\",\"f\":\"monthly\",\"engine\":null,\"source_id\":\"AMDMUO\",\"source\":\"https://fred.stlouisfed.org/data/AMDMUO\",\"n\":85,\"metadata\":[\"Manufacturers' Unfilled Orders: Durable Goods\",\"U.S. Census Bureau\",\"Millions of Dollars\",\"Seasonally Adjusted\",\"Monthly, End of Period\"],\"source_sha\":\"72fd648ff2d40cb24a5c36e2b7de642932c7a8a9d389d4a1d52efbfc7c733d93\",\"revisions\":[[\"2026-09-01\",\"1624144\",\"1624221\"],[\"2026-10-01\",\"1637192\",\"1637408\"]],\"tail\":[]},{\"i\":71,\"code\":\"ANXAVS\",\"label\":\"Consegne beni capitali non difesa esclusi aeromobili\",\"unit\":\"Millions of Dollars, SA\",\"f\":\"monthly\",\"engine\":null,\"source_id\":\"ANXAVS\",\"source\":\"https://fred.stlouisfed.org/series/ANXAVS\",\"n\":418,\"metadata\":[\"Manufacturers' Value of Shipments: Nondefense Capital Goods Excluding Aircraft\",\"U.S. Census Bureau\",\"Millions of Dollars\",\"Seasonally Adjusted\",\"Monthly\"],\"source_sha\":\"96559c1163e2d3a89be9209f175251b9048bf7d99fe99b0aae7d539553ee08ae\",\"revisions\":[[\"2026-09-01\",\"86172.0\",\"86196\"],[\"2026-10-01\",\"86670.0\",\"86727\"]],\"tail\":[]}]")
REVIEW_RUN=48641341134
def history_hash(row):
    return sha(json.dumps([row["dates"],row["values"]],separators=(",",":"),allow_nan=False).encode())
def _acquire_original(cutoff):
    with ThreadPoolExecutor(max_workers=4) as pool:
        out=list(pool.map(acquire_one,[(s["i"],s["code"]) for s in SPECS]))
    return {"status":"ACQUIRED","cutoff":cutoff.isoformat(),"rows":{str(x["i"]):x for x in out}}
def _promote_original(data,current,receipt,linked):
    p=receipt.get("fred_us_revisions_v1") or {}
    if p.get("status")!="ACQUIRED":return [],{"verified":0,"added":0,"revised":0,"rows":[]}
    cutoff=date.fromisoformat(p["cutoff"]);updates=[];reports=[]
    for s in SPECS:
        i,code,f=s["i"],s["code"],s["f"]
        try:
            old=current["macro"]["USD"][i];need(data["macro"]["USD"][i]==old and ("USD",i) not in linked,"independent source identity")
            need((old["label"],old["unit"],old["frequency"],old.get("engine_series_id"),old.get("source_series_id"),old["source_url"])==(s["label"],s["unit"],f,s["engine"],s["source_id"],s["source"]),"site definition")
            ev=p["rows"][str(i)];need(ev["status"]=="ACQUIRED" and ev["code"]==code,"source unavailable")
            m=ev["meta"];need([m[k] for k in ("Series ID","Title","Source","Units","Seasonal Adjustment","Frequency")]==[code]+s["metadata"],"publisher definition")
            survey_date(m,cutoff)
            raw=base64.b64decode(ev["csv_b64"],validate=True)
            need(sha(raw)==ev["source_sha256"] and re.fullmatch(r"[a-f0-9]{64}",ev["table_sha256"]),"receipt digest")
            a=site_history(old);b={period(d,f):v for d,v in csv_values(raw,code).items()}
            lo,hi=min(a),max(a);need(len(a)>=s["n"] and set(a)=={d for d in b if lo<=d<=hi},"full period coverage")
            need(ending(hi,f)<=cutoff,"future observation")
            changes=[(d,a[d],b[d]) for d in a if a[d]!=b[d]]
            tail=sorted((d,v) for d,v in b.items() if d>hi and ending(d,f)<=cutoff)
            prior=old.get("staging_update_receipt") or {}
            initial=prior.get("status")!="FRED_US_REVIEWED_VINTAGE"
            out=copy.deepcopy(old)
            if initial:
                need(len(a)==s["n"] and ev["source_sha256"]==s["source_sha"],"reviewed edition digest or inventory changed")
                need(changes==[(d,Decimal(v),Decimal(w)) for d,v,w in s["revisions"]] and tail==[(d,Decimal(v)) for d,v in s["tail"]],"only reviewed historical differences")
                out["values"]=[float(b[d]) for d in a]
                rec={"status":"FRED_US_REVIEWED_VINTAGE","fred_id":code,"source_sha256":ev["source_sha256"],"table_sha256":ev["table_sha256"],"reviewed_run":REVIEW_RUN,"first_release_PIT_certified":False,"previous_site_history":{"dates":list(old["dates"]),"values":list(old["values"]),"history_sha256":history_hash(old),"prior_staging_update_receipt":old.get("staging_update_receipt")},"reviewed_revisions":s["revisions"]}
            else:
                need(history_hash(old)==prior["active_history_sha256"] and history_hash(prior["previous_site_history"])==prior["previous_site_history"]["history_sha256"],"retained history digest")
                need(not changes,"new revisions require review")
                rec=copy.deepcopy(prior)
            out["dates"] += [d[:7] if len(old["last_date"])==7 else d for d,v in tail]
            out["values"] += [float(v) for d,v in tail]
            out.update(last_date=out["dates"][-1],last_value=out["values"][-1],observation_count=len(out["dates"]))
            need(site_history(out)=={d:b[d] for d in a}|dict(tail),"roundtrip")
            if initial or tail:
                rec["active_history_sha256"]=history_hash(out)
                if not initial:rec.setdefault("later_appends",[]).append({"source_sha256":ev["source_sha256"],"added":len(tail),"cutoff":p["cutoff"]})
                out["staging_update_receipt"]=rec
                updates.append((i,out,{"currency":"USD","site_index":i,"label":s["label"],"state":"APPENDED" if tail else "REVISED","reason":"FRED_US_REVIEWED_VINTAGE","added":len(tail)}))
            reports.append({"i":i,"code":code,"status":"REVIEWED_VINTAGE" if initial else ("APPEND_VERIFIED" if tail else "VERIFIED_NO_NEW_PERIOD"),"overlap":len(a),"revised":len(changes),"added":len(tail)})
        except Exception as e:reports.append({"i":i,"code":code,"status":"BLOCKED_REVIEW","reason":str(e)[:250],"added":0,"revised":0})
    rows=[]
    for i,out,r in updates:data["macro"]["USD"][i]=out;rows.append(r)
    return rows,{"verified":sum(r["status"]!="BLOCKED_REVIEW" for r in reports),"added":sum(r["added"] for r in reports),"revised":sum(r["revised"] for r in reports),"rows":reports}
def acquire(cutoff):
    from validation.visual28_bls_cpi_components_reviewed_v1 import acquire as extra
    r=_acquire_original(cutoff);r["bls_cpi_components"]=extra(cutoff);return r
def promote(data,current,receipt,linked):
    from validation.visual28_bls_cpi_components_reviewed_v1 import promote as extra
    rows,rep=_promote_original(data,current,receipt,linked)
    a,b=extra(data,current,(receipt.get("fred_us_revisions_v1") or {}).get("bls_cpi_components"),linked)
    for k in ("verified","added","revised"):rep[k]+=b[k]
    rep["rows"]+=b["rows"]
    return rows+a,rep
def main():
    import argparse
    from pathlib import Path
    p=argparse.ArgumentParser();p.add_argument("--receipt",type=Path,required=True);a=p.parse_args()
    r=json.loads(a.receipt.read_text());r["fred_us_revisions_v1"]=acquire(date.today());a.receipt.write_text(json.dumps(r,sort_keys=True,indent=2))
if __name__=="__main__":main()
