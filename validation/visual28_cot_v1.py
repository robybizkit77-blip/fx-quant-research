"""CFTC Legacy Futures Only G8 acquisition and deterministic replay.
The existing cotArchive constant is data, not a second frontend. Keep its exact
prefix and previous anchor; use the existing gate for long/short/OI and 104W.
Commodities Money Managers are intentionally outside this contract.
"""
import argparse,hashlib,json,math,urllib.request,urllib.parse,zipfile,tempfile
from datetime import datetime,date
from zoneinfo import ZoneInfo
from pathlib import Path
from tools.cot_g8_append import run,read_const
CODES={"USD":"098662","EUR":"099741","GBP":"096742","JPY":"097741","CHF":"092741","CAD":"090741","AUD":"232741","NZD":"112741"}
FIELDS="cftc_contract_market_code,report_date_as_yyyy_mm_dd,open_interest_all,noncomm_positions_long_all,noncomm_positions_short_all"
HOST="publicreporting.cftc.gov"
QUERY={"$select":FIELDS,"$where":"cftc_contract_market_code in ("+",".join("'"+v+"'" for v in CODES.values())+") AND report_date_as_yyyy_mm_dd >= '2024-11-01T00:00:00'","$order":"report_date_as_yyyy_mm_dd,cftc_contract_market_code","$limit":"5000"}
URL="https://"+HOST+"/resource/6dca-aqww.json?"+urllib.parse.urlencode(QUERY)
LIMIT=1000000
def need(ok,msg):
    if not ok:raise ValueError(msg)
def strip_archive(raw):
    s=raw.decode("utf-8")
    a,i,j=read_const(s,"cotArchive")
    need(set(a)==set(CODES),"COT archive inventory")
    return (s[:i]+s[j:]).encode("utf-8")
def apply(raw,r):
    no={"status":"NOT_REQUESTED","added":0}
    if not r:return raw,no
    if r.get("status")!="RECEIVED":return raw,{**no,"status":"SOURCE_UNAVAILABLE","reason":r.get("reason")}
    try:
        from validation.visual28_continuity_v1 import PAT,read
        need(r["source"]==URL,"CFTC endpoint identity")
        body=r["text"].encode("utf-8")
        need(0<len(body)<=LIMIT and hashlib.sha256(body).hexdigest()==r["sha256"],"CFTC receipt digest")
        rows=json.loads(body)
        need(isinstance(rows,list) and 0<len(rows)<5000 and len(rows)==r["rows"],"CFTC response inventory")
        before=read(raw);a,_,_=read_const(raw.decode(),"cotArchive")
        need(set(a)==set(CODES) and {c:q["market_code"] for c,q in before["cot"]["currencies"].items()}==CODES,"CFTC contract identity")
        dates={q["dates"][-1] for q in a.values()}
        need(len(dates)==1,"COT archive dates")
        asof=date.fromisoformat(r["as_of"])
        manifest={"schema":"FXQ_COT_LEGACY_V1","source":URL,"sha256":r["sha256"],"rows":len(rows),"publication":False,"acquired_at":r["acquired_at"]}
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);src=p/"previous.html";src.write_bytes(raw);dst=p/"new.html";z=p/"receipt.zip"
            with zipfile.ZipFile(z,"w") as archive:
                archive.writestr("CFTC-legacy.json",body)
                archive.writestr("manifest.json",json.dumps(manifest))
            result=run(src,z,dst,asof);new=dst.read_bytes()
        after=read(new)
        need(all(before[k]==after[k] for k in before if k!="cot"),"unrelated data changed")
        need(strip_archive(PAT.sub(b"",raw))==strip_archive(PAT.sub(b"",new)),"unrelated frontend changed")
        updated,_,_=read_const(new.decode(),"cotArchive")
        need(all(updated[c][k][:len(v)]==v for c,q in a.items() for k,v in q.items()),"COT history modified")
        added=result["added"]
        need(added==sum(len(updated[c]["dates"])-len(a[c]["dates"]) for c in CODES),"COT conservation")
        return (new if added else raw),{"status":"APPENDED" if added else "NO_NEW_PERIOD","added":added,"as_of":result["as_of"],"historical_rows":result["historical_rows"],"prior_anchors":result["prior_anchors"],"countries":8,"report_type":"LEGACY_FUTURES_ONLY","commodities_included":False}
    except (ValueError,TypeError,KeyError,IndexError,AssertionError,ArithmeticError) as e:
        return raw,{**no,"status":"COT_REVIEW_REQUIRED","reason":str(e)[:200] or "existing COT gate rejected source"}
def acquire():
    now=datetime.now(ZoneInfo("Europe/Rome"))
    try:
        req=urllib.request.Request(URL,headers={"Accept":"application/json","User-Agent":"FX Quant Research CFTC Legacy"})
        with urllib.request.urlopen(req,timeout=40) as f:
            need(f.status==200 and urllib.parse.urlsplit(f.url).scheme=="https" and urllib.parse.urlsplit(f.url).hostname==HOST,"CFTC response identity")
            raw=f.read(LIMIT+1)
        need(0<len(raw)<=LIMIT,"CFTC response size")
        rows=json.loads(raw);need(isinstance(rows,list) and 0<len(rows)<5000,"CFTC response rows")
        return {"status":"RECEIVED","source":URL,"sha256":hashlib.sha256(raw).hexdigest(),"text":raw.decode(),"rows":len(rows),"as_of":now.date().isoformat(),"acquired_at":now.isoformat()}
    except (OSError,ValueError,UnicodeError) as e:return {"status":"UNAVAILABLE","reason":str(e)[:200]}
def main():
    p=argparse.ArgumentParser();p.add_argument("--current",type=Path,required=True);p.add_argument("--receipt",type=Path,required=True);a=p.parse_args()
    r=acquire();_,report=apply(a.current.read_bytes(),r)
    assembly=json.loads(a.receipt.read_text());assembly["cot_fixings_v1"]=r
    payload=json.dumps(assembly,ensure_ascii=False,indent=2)
    if len(payload.encode("utf-8"))>7500000:
        assembly["cot_fixings_v1"]={"status":"UNAVAILABLE","reason":"receipt capacity guard"}
        payload=json.dumps(assembly,ensure_ascii=False,indent=2)
        report={"status":"SOURCE_UNAVAILABLE","added":0,"reason":"receipt capacity guard"}
    print("CFTC_G8_ACQUISITION "+json.dumps(report,ensure_ascii=False))
    a.receipt.write_text(payload)
if __name__=="__main__":main()
