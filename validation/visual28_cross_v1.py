"""Replay the seven existing cross-asset source series against the current lock.
No substitute instruments, historical rewrites, intraday claims or trade signals.
Reuse the existing source parser; receipts retained only for acquired series.
"""
import argparse,copy,hashlib,json,math,urllib.request,urllib.parse
from concurrent.futures import ThreadPoolExecutor
from datetime import date,datetime
from zoneinfo import ZoneInfo
from pathlib import Path
from tools.cross_asset_append import IDS,OTHER,VIX_PRIMARY,parse_source,require
SOURCES={**{k:"https://fred.stlouisfed.org/graph/fredgraph.csv?id="+v for k,v in IDS.items()},**OTHER,"VIX":VIX_PRIMARY}
VIX_FALLBACK='https://fred.stlouisfed.org/graph/fredgraph.csv?id=VIXCLS'
MAX_BYTES=600000
# Explicit one-time correction: identical closing values in Cboe and FRED
# acquisition receipts from runs 48401577898 and 48398895880.
VIX_RECONCILIATION={
    "2026-11-27":(23.81,23.76),
    "2026-11-30":(21.96,21.85),
    "2026-12-01":(19.26,19.08),
    "2026-12-02":(18.38,18.21),
}
def apply(d,r):
    result={"status":"NOT_REQUESTED","added":0,"series":[]}
    if not r:return result
    require(r.get("schema")=="FXQ_CROSS_REPLAY_V1" and set(r["sources"])==set(SOURCES),"cross receipt inventory")
    asof=date.fromisoformat(r["as_of"])
    require(set(d["cross"])==set(SOURCES),"cross archive inventory")
    out=copy.deepcopy(d["cross"])
    for k,u in SOURCES.items():
        rec=r["sources"][k];old=out[k];audit={"key":k,"status":"BLOCKED","added":0,"last_date":old["date"]}
        if k=="VIX" and rec.get("primary_source_failure"):
            audit["primary_source_failure"]=rec["primary_source_failure"]
        try:
            require(rec.get("status")=="RECEIVED",rec.get("reason","source unavailable"))
            require(rec["url"]==u or (k=="VIX" and rec["url"] in (VIX_FALLBACK,OTHER["VIX"])),"source identity")
            raw=rec["text"].encode("utf-8")
            require(len(raw)<=MAX_BYTES and hashlib.sha256(raw).hexdigest()==rec["sha256"],"source digest")
            if k=="VIX" and rec["url"]==VIX_FALLBACK:
                import csv,io
                reader=csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
                require(reader.fieldnames in (["observation_date","VIXCLS"],["DATE","VIXCLS"]),"FRED VIXCLS columns")
                rows={}
                for row in reader:
                    if row["VIXCLS"] in ("","."):continue
                    day=date.fromisoformat(row[reader.fieldnames[0]])
                    value=float(row["VIXCLS"])
                    require(day<=asof and day.isoformat() not in rows and math.isfinite(value) and value>0,"invalid VIXCLS observation")
                    rows[day.isoformat()]=value
                require(bool(rows),"empty VIXCLS")
            else:rows=parse_source(k,rec['url'],raw,asof)
            hist=old["history"];prior=dict(hist)
            require(len(prior)==len(hist) and list(prior)==sorted(prior) and len(hist)>=30,"archive dates")
            require(old["date"]==hist[-1][0] and old["value"]==hist[-1][1],"archive summary")
            overlap=set(prior)&set(rows);missing=set(prior)-overlap
            require(len(overlap)>=30 and old["date"] in overlap,"overlap incomplete")
            require(not missing or (k=="SX5E" and all(t<min(rows) for t in missing)),"history missing from source")
            # Keep the existing strict guard. Quantify any conflicts before deciding
            # whether the provider has a rounded value or an actual revision.
            conflicts=[{"date":t,"archive":prior[t],"source":rows[t],"difference":round(rows[t]-prior[t],10)} for t in sorted(overlap) if abs(prior[t]-rows[t])>1e-8]
            if conflicts:
                audit.update(conflict_count=len(conflicts),conflict_examples=conflicts[:20],max_absolute_difference=max(abs(x["difference"]) for x in conflicts),source_url=rec["url"])
            revised=[]
            if conflicts:
                require(k=="VIX" and rec["url"]==VIX_PRIMARY and
                        {x["date"]:(x["archive"],x["source"]) for x in conflicts}==VIX_RECONCILIATION and
                        not old.get("reviewed_closing_reconciliation"),"historical revision")
                revised=conflicts
            require(not revised or len(overlap)>=30+len(revised),"insufficient unchanged VIX anchors")
            require(0<=(asof-date.fromisoformat(max(rows))).days<=old["max_source_age_days"],"source stale")
            new=[[t,rows[t]] for t in sorted(rows) if t>old["date"]]
            require(all(0<(date.fromisoformat(y[0])-date.fromisoformat(x[0])).days<=5 for x,y in zip([hist[-1]]+new,new)),"gap requires review")
            audit.update(status="NO_CHANGE",overlap=len(overlap),source_latest=max(rows))
            if new or revised:
                hist=[[t,rows[t] if t in VIX_RECONCILIATION and revised else v] for t,v in hist]+new
                prev,now=hist[-2:]
                updated={**old,"history":hist,"date":now[0],"previous_date":prev[0],"value":now[1],"previous":prev[1],"change_1d_pct":round(100*(now[1]/prev[1]-1),4),"source_age_calendar_days":(asof-date.fromisoformat(now[0])).days,"source_receipt":{"sha256":rec["sha256"],"acquired_at":r["acquired_at"],"overlap":len(overlap),"source":rec["url"]}}
                expected=[[t,VIX_RECONCILIATION[t][1] if revised and t in VIX_RECONCILIATION else v] for t,v in old["history"]]
                require(hist[:len(expected)]==expected,"unreviewed history changed")
                if revised:
                    updated["reviewed_closing_reconciliation"]={"schema":"VIX_CLOSE_RECONCILIATION_V1","previous_values":revised,"observed_as_of":r["as_of"],"source_sha256":rec["sha256"],"source":VIX_PRIMARY,"corroborating_run_ids":[48398895880,48401577898]}
                    audit["revised"]=len(revised)
                out[k]=updated;audit.update(status="APPENDED" if new else "RECONCILED",added=len(new),last_date=now[0])
        except (ValueError,TypeError,KeyError,ArithmeticError) as e:audit["reason"]=str(e)[:200]
        result["series"].append(audit)
    result["added"]=sum(x["added"] for x in result["series"])
    revised=sum(x.get("revised",0) for x in result["series"])
    if revised:result["revised"]=revised
    result["status"]="APPENDED" if result["added"] else "RECONCILED" if revised else "NO_ADMITTED_OBSERVATIONS"
    result["blocked"]=sum(x["status"]=="BLOCKED" for x in result["series"])
    if result["added"] or revised:d["cross"]=out
    return result
def acquire():
    now=datetime.now(ZoneInfo("Europe/Rome"))
    def get(item):
        k,u=item
        try:
            req=urllib.request.Request(u,headers={"Accept":"text/csv,text/plain,*/*","User-Agent":"Mozilla/5.0 FX Quant Research"})
            with urllib.request.urlopen(req,timeout=25) as f:
                require(f.status==200 and urllib.parse.urlsplit(f.url).scheme=="https" and urllib.parse.urlsplit(f.url).hostname==urllib.parse.urlsplit(u).hostname,"unexpected source response")
                raw=f.read(MAX_BYTES+1)
            require(0<len(raw)<=MAX_BYTES and not raw.lstrip().startswith(b"<"),"source content/size")
            return k,{"status":"RECEIVED","url":u,"text":raw.decode("utf-8"),"sha256":hashlib.sha256(raw).hexdigest()}
        except (OSError,ValueError,UnicodeError) as e:return k,{"status":"UNAVAILABLE","url":u,"reason":str(e)[:200]}
    with ThreadPoolExecutor(max_workers=4) as ex:records=dict(ex.map(get,SOURCES.items()))
    if records["VIX"]["status"]!="RECEIVED":
        _,fallback=get(("VIX",VIX_FALLBACK))
        if fallback["status"]=="RECEIVED":
            fallback["primary_source_failure"]=records["VIX"].get("reason","")
            records["VIX"]=fallback
    return {"schema":"FXQ_CROSS_REPLAY_V1","as_of":now.date().isoformat(),"acquired_at":now.isoformat(),"sources":records}
def main():
    from validation.visual28_continuity_v1 import read
    p=argparse.ArgumentParser();p.add_argument("--current",type=Path,required=True);p.add_argument("--receipt",type=Path,required=True);a=p.parse_args()
    d=read(a.current.read_bytes());r=acquire()
    print("CROSS_ASSET_ACQUISITION "+json.dumps(apply(d,r),ensure_ascii=False))
    assembly=json.loads(a.receipt.read_text());assembly["cross_fixings_v1"]=r
    payload=json.dumps(assembly,ensure_ascii=False,indent=2)
    if len(payload.encode("utf-8"))>7500000:
        assembly["cross_fixings_v1"]={**r,"sources":{k:{"status":"UNAVAILABLE","reason":"receipt capacity guard"} for k in SOURCES}}
        payload=json.dumps(assembly,ensure_ascii=False,indent=2)
    a.receipt.write_text(payload)
if __name__=="__main__":main()
