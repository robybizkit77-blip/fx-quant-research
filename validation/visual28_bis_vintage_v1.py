"""Pinned current and prior BIS household-credit vintages via FRED/ALFRED."""
import copy,json,base64,csv,io,re
from datetime import date
from decimal import Decimal
from concurrent.futures import ThreadPoolExecutor
from validation.visual28_continuity_v1 import need,sha
from validation.visual28_fred_direct_bulk_v1 import fetch,site_history,period,ending
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_fred_residual_us_v1 import survey_date
SPECS=json.loads("[{\"c\":\"USD\",\"i\":45,\"code\":\"QUSHAM770A\",\"label\":\"Credito famiglie e NPISH · quota PIL\",\"unit\":\"% del PIL\",\"n\":85,\"metadata\":[\"Total Credit to Households and Non-Profit Institutions Serving Households, Adjusted for Breaks, for United States\",\"Bank for International Settlements\",\"Percentage of GDP\",\"Not Seasonally Adjusted\",\"Quarterly, End of Quarter\"],\"prior_sha\":\"fd6669450c2e79721c061efe6d756ca61e3fc5597111e2d02f8f36df66d7d38d\",\"current_sha\":\"6bb50a82d9f1eb63314eb060453582fe62fc7ebe13e4ae88df3323e90fb574e1\",\"revisions\":53,\"tail\":[[\"2026-04-01\",\"67.0\"]]},{\"c\":\"EUR\",\"i\":39,\"code\":\"QXMHAM770A\",\"label\":\"Credito famiglie e NPISH · quota PIL\",\"unit\":\"% del PIL\",\"n\":85,\"metadata\":[\"Total Credit to Households and NPISHs, Adjusted for Breaks, for Euro Area\",\"Bank for International Settlements\",\"Percentage of GDP\",\"Not Seasonally Adjusted\",\"Quarterly, End of Quarter\"],\"prior_sha\":\"63cd9a0b96f6dc1bd117651be89fe9855be5c23fe56b01ff2f556121c0bb4bb9\",\"current_sha\":\"b3b7afc137b6521ba422676f5d78120de7eea188f9502983625b50bf93ed336f\",\"revisions\":59,\"tail\":[[\"2026-04-01\",\"50.0\"]]},{\"c\":\"GBP\",\"i\":36,\"code\":\"QGBHAM770A\",\"label\":\"Credito famiglie e NPISH · quota PIL\",\"unit\":\"% del PIL\",\"n\":85,\"metadata\":[\"Total Credit to Households and NPISHs, Adjusted for Breaks, for United Kingdom\",\"Bank for International Settlements\",\"Percentage of GDP\",\"Not Seasonally Adjusted\",\"Quarterly, End of Quarter\"],\"prior_sha\":\"039325b237b1fb4f67236788fe4a2a2b1da0756a4ff26a80f70855727620f7a0\",\"current_sha\":\"2022aaa6a98c3cdbc09d9f143faa24509d48f1d4c1668f08fe6765355e5ac32a\",\"revisions\":76,\"tail\":[[\"2026-04-01\",\"72.2\"]]},{\"c\":\"CHF\",\"i\":32,\"code\":\"QCHHAM770A\",\"label\":\"Credito famiglie e NPISH · quota PIL\",\"unit\":\"% del PIL\",\"n\":85,\"metadata\":[\"Total Credit to Households and NPISHs, Adjusted for Breaks, for Switzerland\",\"Bank for International Settlements\",\"Percentage of GDP\",\"Not Seasonally Adjusted\",\"Quarterly, End of Quarter\"],\"prior_sha\":\"c7329e9fb40abb5c54920258b813993c1e1b2a723887b834dfb19798e309ce06\",\"current_sha\":\"74efa37b96683a551c2eaa7c94e4fab399c8bf6a7edb62c613ee9c675d7aa8a9\",\"revisions\":26,\"tail\":[[\"2026-04-01\",\"125.8\"]]},{\"c\":\"AUD\",\"i\":30,\"code\":\"QAUHAM770A\",\"label\":\"Credito famiglie e NPISH · quota PIL\",\"unit\":\"% del PIL\",\"n\":85,\"metadata\":[\"Total Credit to Households and NPISHs, Adjusted for Breaks, for Australia\",\"Bank for International Settlements\",\"Percentage of GDP\",\"Not Seasonally Adjusted\",\"Quarterly, End of Quarter\"],\"prior_sha\":\"5c4742e8a23238c376534900417436ff26c6e04a5283b263b95c9bcaf70aa9a4\",\"current_sha\":\"c7ccc0c0721d6402ab17a728251193a904262ba63ce6dfe3d32adb1eaeec921e\",\"revisions\":13,\"tail\":[[\"2026-04-01\",\"115.2\"]]},{\"c\":\"NZD\",\"i\":40,\"code\":\"QNZHAM770A\",\"label\":\"Credito famiglie e NPISH · quota PIL\",\"unit\":\"% del PIL\",\"n\":85,\"metadata\":[\"Total Credit to Households and NPISHs, Adjusted for Breaks, for New Zealand\",\"Bank for International Settlements\",\"Percentage of GDP\",\"Not Seasonally Adjusted\",\"Quarterly, End of Quarter\"],\"prior_sha\":\"0b3c6cffc8e2c61085c46c4e6add502bf5567ec2a36a131ac6b1f12c41864440\",\"current_sha\":\"cb2eef01cf99c3ce4db18396cb74ff0e70afe72add6fb5caf25e884bddc66556\",\"revisions\":33,\"tail\":[[\"2026-04-01\",\"90.8\"]]}]")
VINTAGE="2026-11-30"
def parse(raw,code,prior=False):
    rd=csv.reader(io.StringIO(raw.decode("utf-8-sig")));header=next(rd)
    need(len(header)==2 and header[0].lower() in ("date","observation_date") and (header[1]==code if not prior else header[1] in (code,code+"_"+VINTAGE.replace("-",""))),"CSV identity")
    vals={}
    for d,v in rd:
        day=period(d,"quarterly")
        if v in ("",".","NA","N/A"):continue
        n=Decimal(v);need(n.is_finite() and day not in vals,"CSV observation");vals[day]=n
    return vals
def acquire_once(s):
    c,i,code=s["c"],s["i"],s["code"]
    try:
        m,t,h,u=fetch(code)
        url="https://fred.stlouisfed.org/graph/fredgraph.csv?id="+code+"&cosd=1900-01-01"
        raw,digest=get(url);b=parse(raw,code)
        need(all(b.get(k)==v for k,v in t.items()),"CSV/table mismatch")
        url0="https://alfred.stlouisfed.org/graph/alfredgraph.csv?id="+code+"&cosd=1900-01-01&vintage_date="+VINTAGE
        old,hash0=get(url0)
        need(sha(old)==hash0==s["prior_sha"],"original edition hash")
        return {"c":c,"i":i,"code":code,"status":"ACQUIRED","meta":m,"table_sha256":h,"source_sha256":digest,"csv_b64":base64.b64encode(raw).decode(),"prior_sha256":hash0,"prior_b64":base64.b64encode(old).decode()}
    except Exception as e:return {"c":c,"i":i,"code":code,"status":"SOURCE_UNAVAILABLE","reason":str(e)[:250]}
def acquire_one(s):
    import time
    for attempt in range(3):
        r=acquire_once(s)
        if r['status']=='ACQUIRED':return r
        if attempt<2:time.sleep(2**attempt)
    return r
def acquire(cutoff):
    with ThreadPoolExecutor(max_workers=4) as pool:r=list(pool.map(acquire_one,SPECS))
    return {"status":"ACQUIRED","cutoff":cutoff.isoformat(),"rows":{x["c"]:x for x in r}}
def history_hash(row):
    return sha(json.dumps([row["dates"],row["values"]],separators=(",",":"),allow_nan=False).encode())
def promote(data,current,receipt,linked):
    p=receipt.get("bis_vintage_v1") or {}
    if p.get("status")!="ACQUIRED":return [],{"verified":0,"added":0,"revised":0,"rows":[]}
    cutoff=date.fromisoformat(p["cutoff"]);updates=[];reports=[]
    for s in SPECS:
        c,i,code=s["c"],s["i"],s["code"]
        try:
            old=current["macro"][c][i];need(data["macro"][c][i]==old and (c,i) not in linked,"independent source identity")
            need((old["label"],old["unit"],old["frequency"],old.get("source_series_id"),old.get("engine_series_id"),old["source_url"])==(s["label"],s["unit"],"quarterly",code,None,"https://fred.stlouisfed.org/data/"+code),"site definition")
            ev=p["rows"][c];need(ev["status"]=="ACQUIRED" and ev["code"]==code,"source unavailable")
            m=ev["meta"];need([m[k] for k in ("Series ID","Title","Source","Units","Seasonal Adjustment","Frequency")]==[code]+s["metadata"],"publisher definition")
            survey_date(m,cutoff)
            raw=base64.b64decode(ev["csv_b64"],validate=True);raw0=base64.b64decode(ev["prior_b64"],validate=True)
            need(sha(raw)==ev["source_sha256"] and sha(raw0)==ev["prior_sha256"]==s["prior_sha"] and re.fullmatch(r"[a-f0-9]{64}",ev["table_sha256"]),"receipt digest")
            a=site_history(old);b=parse(raw,code);prev=parse(raw0,code,True)
            lo,hi=min(a),max(a);need(len(a)>=s["n"] and set(a)=={d for d in b if lo<=d<=hi},"full period coverage")
            need(ending(hi,"quarterly")<=cutoff,"future observation")
            changes=[(d,a[d],b[d]) for d in a if a[d]!=b[d]]
            tail=sorted((d,v) for d,v in b.items() if d>hi and ending(d,"quarterly")<=cutoff)
            prior=old.get("staging_update_receipt") or {}
            initial=prior.get("status")!="BIS_REVIEWED_VINTAGE"
            out=copy.deepcopy(old)
            if initial:
                need(len(a)==s["n"] and ev["source_sha256"]==s["current_sha"],"reviewed edition digest or inventory changed")
                need(a=={d:v for d,v in prev.items() if lo<=d<=hi},"original official edition exact replay")
                need(len(changes)==s["revisions"] and tail==[(d,Decimal(v)) for d,v in s["tail"]],"only reviewed historical differences")
                out["values"]=[float(b[d]) for d in a]
                rec={"status":"BIS_REVIEWED_VINTAGE","fred_id":code,"source_sha256":ev["source_sha256"],"table_sha256":ev["table_sha256"],"prior_source_sha256":s["prior_sha"],"prior_source_vintage":VINTAGE,"reviewed_run":48643316980,"first_release_PIT_certified":False,"previous_site_history":{"dates":list(old["dates"]),"values":list(old["values"]),"history_sha256":history_hash(old),"prior_staging_update_receipt":old.get("staging_update_receipt")}}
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
                updates.append((c,i,out,{"currency":c,"site_index":i,"label":s["label"],"state":"APPENDED" if tail else "REVISED","reason":"BIS_REVIEWED_VINTAGE","added":len(tail)}))
            reports.append({"c":c,"i":i,"code":code,"status":"REVIEWED_VINTAGE" if initial else ("APPEND_VERIFIED" if tail else "VERIFIED_NO_NEW_PERIOD"),"overlap":len(a),"revised":len(changes),"added":len(tail)})
        except Exception as e:reports.append({"c":c,"i":i,"code":code,"status":"BLOCKED_REVIEW","reason":str(e)[:250],"added":0,"revised":0})
    rows=[]
    for c,i,out,r in updates:data["macro"][c][i]=out;rows.append(r)
    return rows,{"verified":sum(r["status"]!="BLOCKED_REVIEW" for r in reports),"added":sum(r["added"] for r in reports),"revised":sum(r["revised"] for r in reports),"rows":reports}
def main():
    import argparse
    from pathlib import Path
    p=argparse.ArgumentParser();p.add_argument("--receipt",type=Path,required=True);a=p.parse_args()
    r=json.loads(a.receipt.read_text());r["bis_vintage_v1"]=acquire(date.today());a.receipt.write_text(json.dumps(r,sort_keys=True,indent=2))
if __name__=="__main__":main()
