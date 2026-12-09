"""ECB daily reference fixings: one official CSV, seven EUR crosses, 28 pairs.
Never rewrite existing observations or infer an intraday price. Pure replay
uses the retained response and exact overlap; partial days are not appended.
"""
import argparse,copy,csv,hashlib,io,json,math,urllib.request,urllib.parse
from datetime import date,datetime,timedelta
from decimal import Decimal,InvalidOperation
from pathlib import Path
from zoneinfo import ZoneInfo
C=("AUD","CAD","CHF","GBP","JPY","NZD","USD")
ALL=("EUR",)+C
HOST="data-api.ecb.europa.eu"
BASE="https://"+HOST+"/service/data/EXR/D.USD+GBP+JPY+CHF+CAD+AUD+NZD.EUR.SP00.A"
MAX_BYTES=1_000_000
def need(ok,msg):
    if not ok:raise ValueError(msg)
def day(x):return date.fromisoformat(x)
def url(last,asof):
    return BASE+"?"+urllib.parse.urlencode({"startPeriod":(day(last)-timedelta(days=28)).isoformat(),"endPeriod":asof,"format":"csvdata"})
def parse(raw,last,asof):
    rows={}
    reader=csv.DictReader(io.StringIO(raw))
    need({"FREQ","CURRENCY","CURRENCY_DENOM","EXR_TYPE","EXR_SUFFIX","TIME_PERIOD","OBS_VALUE"}<=set(reader.fieldnames or []),"ECB schema")
    for x in reader:
        c=x["CURRENCY"];d=x["TIME_PERIOD"]
        need(c in C and x["FREQ"]=="D" and x["CURRENCY_DENOM"]=="EUR" and x["EXR_TYPE"]=="SP00" and x["EXR_SUFFIX"]=="A","ECB series identity")
        dt=day(d);need(day(last)-timedelta(days=28)<=dt<=day(asof) and dt.weekday()<5,"ECB fixing period")
        need(x.get("OBS_STATUS","A") in ("","A"),"non-normal fixing status")
        try:v=Decimal(x["OBS_VALUE"])
        except InvalidOperation:raise ValueError("invalid ECB fixing")
        need(v.is_finite() and v>0,"invalid ECB rate")
        row=rows.setdefault(d,{"Date":d,"EUR":1})
        need(c not in row,"duplicate currency/date")
        row[c]=float(v)
    need(bool(rows),"empty ECB response")
    return rows
def audit_prices(prices):
    need(len(prices)>365 and all(set(x)=={"Date",*ALL} for x in prices),"price archive inventory")
    dates=[x["Date"] for x in prices]
    need(dates==sorted(set(dates)),"price archive chronological")
    need(all(x["EUR"]==1 and all(type(x[c]) in (int,float) and math.isfinite(x[c]) and x[c]>0 for c in ALL) for x in prices),"price archive values")
    end=day(dates[-1])
    for n in (7,30,91,182,365):
        target=end-timedelta(days=n)
        prev=[day(x) for x in dates if day(x)<=target]
        need(prev and (target-prev[-1]).days<=5,"price return anchor unavailable")
    return dates
def apply_receipt(data,receipt):
    report={"status":"NOT_REQUESTED","added":0,"pair_count":0}
    if not receipt:return report
    if receipt.get("status")!="RECEIVED":
        return {**report,"status":"SOURCE_UNAVAILABLE","reason":str(receipt.get("reason","unknown"))[:200]}
    try:
        prices=data["prices"];dates=audit_prices(prices);last=dates[-1]
        fx=data["fx"];need(fx["price_asof"]==last and fx["price_audit"]["as_of"]==last and fx["price_source"]=="ECB euro foreign exchange reference rates","FX price metadata")
        need(len(fx["pairs"])==28 and {frozenset((p[:3],p[3:])) for p in fx["pairs"]}=={frozenset((a,b)) for i,a in enumerate(ALL) for b in ALL[i+1:]},"28 FX pair inventory")
        asof=receipt["as_of"];need(receipt["previous_date"]==last and last<=asof,"predecessor date")
        raw=receipt["csv"];need(isinstance(raw,str) and len(raw.encode("utf-8"))<=MAX_BYTES,"ECB response size")
        digest=hashlib.sha256(raw.encode("utf-8")).hexdigest()
        need(digest==receipt["sha256"] and receipt["url"]==url(last,asof),"ECB evidence digest/URL")
        rows=parse(raw,last,asof);old={x["Date"]:x for x in prices}
        overlap=sorted(set(rows)&set(old))
        need(len(overlap)>=10 and last in overlap,"insufficient ECB overlap")
        for d in overlap:need(rows[d]==old[d],"ECB history mismatch "+d)
        need(all(d in old for d in rows if d<=last),"unexpected historical gap")
        tail=[];partial=[]
        for d in sorted(rows):
            if d<=last:continue
            if set(rows[d])!={"Date",*ALL}:partial.append(d);continue
            # A complete date after a partial date cannot silently skip a fixing.
            need(not partial,"incomplete intermediate ECB fixing")
            tail.append(rows[d])
        if not tail:return {"status":"NO_COMPLETE_NEW_FIXING","added":0,"pair_count":28,"last_date":last,"matched_dates":len(overlap),"partial_dates":partial}
        new=prices+tail;audit_prices(new)
        f=copy.deepcopy(fx);end=new[-1]["Date"]
        f["price_asof"]=end
        f["price_audit"].update(as_of=end,overlay_asof=end,history_asof=end,history_rows=len(new),first_asof=new[0]["Date"],pair_count=28,complete_pair_count=28,complete_return_values=140,returns_complete=True,current_row_source="ECB EXR API official CSV, exact historical overlap")
        f["price_update_receipt_v20"]={"source":receipt["url"],"sha256":digest,"matched_dates":len(overlap),"matched_fixings":7*len(overlap),"new_dates":len(tail),"new_fixings":7*len(tail),"as_of":end,"decision_frames_recalculated":False,"DXY_unchanged_reason":"SEK is outside the acquired G8 dataset"}
        data["prices"]=new;data["fx"]=f
        return {"status":"APPENDED","added":len(tail),"new_currency_fixings":7*len(tail),"pair_count":28,"last_date":end,"matched_dates":len(overlap),"partial_dates":partial,"decision_frames_recalculated":False,"dxy_unchanged":True}
    except (ValueError,KeyError,TypeError,OverflowError) as e:
        return {**report,"status":"FX_REVIEW_REQUIRED","reason":str(e)[:200]}
def main():
    from validation.visual28_continuity_v1 import read
    p=argparse.ArgumentParser();p.add_argument("--current",type=Path,required=True);p.add_argument("--receipt",type=Path,required=True);a=p.parse_args()
    d=read(a.current.read_bytes());last=d["prices"][-1]["Date"];asof=datetime.now(ZoneInfo("Europe/Rome")).date().isoformat()
    source=url(last,asof);r={"status":"SOURCE_UNAVAILABLE"}
    try:
        req=urllib.request.Request(source,headers={"Accept":"text/csv","User-Agent":"FX Quant Research ECB reference rates"})
        with urllib.request.urlopen(req,timeout=30) as f:
            need(f.status==200 and urllib.parse.urlparse(f.url).scheme=="https" and urllib.parse.urlparse(f.url).hostname==HOST,"ECB response identity")
            raw=f.read(MAX_BYTES+1);need(len(raw)<=MAX_BYTES,"ECB response size")
        # Canonical UTF-8 bytes retained exactly (including newline convention).
        rawtext=raw.decode("utf-8")
        r={"status":"RECEIVED","previous_date":last,"as_of":asof,"url":source,"sha256":hashlib.sha256(raw).hexdigest(),"csv":rawtext}
    except (OSError,ValueError,UnicodeError) as e:r["reason"]=str(e)[:200]
    print("ECB_FX_ACQUISITION "+json.dumps(apply_receipt(d,r),ensure_ascii=False))
    from validation.visual28_dxy_v1 import acquire,apply
    proxy=acquire(d)
    print("ECB_DXY_ACQUISITION "+json.dumps(apply(d,proxy),ensure_ascii=False))
    assembly=json.loads(a.receipt.read_text());assembly["fx_fixings_v1"]=r;assembly["dxy_fixings_v1"]=proxy
    a.receipt.write_text(json.dumps(assembly,ensure_ascii=False,indent=2))
if __name__=="__main__":main()
