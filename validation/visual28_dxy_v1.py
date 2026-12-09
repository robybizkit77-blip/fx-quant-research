"""Append an explicitly non-official DXY proxy from official ECB fixings.
No synthetic SEK estimate: require same-date SEK and all other six inputs.
"""
import csv,hashlib,io,math,urllib.request,urllib.parse
from datetime import date,timedelta
from decimal import Decimal
from validation.visual28_ecb_fx_v1 import need
HOST="data-api.ecb.europa.eu"
BASE="https://"+HOST+"/service/data/EXR/D.SEK.EUR.SP00.A"
WEIGHTS={"EUR":-0.576,"JPY":0.136,"GBP":-0.119,"CAD":0.091,"SEK":0.042,"CHF":0.036}
CONSTANT=50.14348112
def url(last,end):
    return BASE+"?"+urllib.parse.urlencode({"startPeriod":(date.fromisoformat(last)-timedelta(days=28)).isoformat(),"endPeriod":end,"format":"csvdata"})
def value(p,sek):
    u=p["USD"]
    rates={"EUR":u,"JPY":p["JPY"]/u,"GBP":u/p["GBP"],"CAD":p["CAD"]/u,"SEK":sek/u,"CHF":p["CHF"]/u}
    need(all(math.isfinite(x) and x>0 for x in rates.values()),"invalid FX inputs")
    return round(CONSTANT*math.prod(rates[k]**v for k,v in WEIGHTS.items()),4)
def apply(d,r):
    no={"status":"NOT_REQUESTED","added":0}
    if not r:return no
    if r.get("status")!="RECEIVED":return {**no,"status":"SOURCE_UNAVAILABLE","reason":r.get("reason")}
    try:
        x=d["dxy"];h=x["history"];last=h[-1]["date"];end=d["prices"][-1]["Date"]
        need(x["schema"]=="GMFQ_DXY_SYNTHETIC_ECB_V1" and x["not_official_ice"] is True and x["usable_as_official_ice_or_trade_signal"] is False and x["constant"]==CONSTANT and x["weights"]==WEIGHTS,"proxy identity")
        need(x["as_of"]==last and x["value"]==h[-1]["value"] and x["previous_value"]==h[-2]["value"],"proxy archive metadata")
        need(r["last"]==last and r["end"]==end and r["url"]==url(last,end),"receipt predecessor")
        raw=r["csv"];need(len(raw.encode())<=200000 and hashlib.sha256(raw.encode()).hexdigest()==r["sha256"],"SEK receipt digest")
        sek={}
        for q in csv.DictReader(io.StringIO(raw)):
            dt=date.fromisoformat(q["TIME_PERIOD"]);t=dt.isoformat()
            need(q["FREQ"]=="D" and q["CURRENCY"]=="SEK" and q["CURRENCY_DENOM"]=="EUR" and q["EXR_TYPE"]=="SP00" and q["EXR_SUFFIX"]=="A" and q.get("OBS_STATUS","A") in ("","A"),"SEK source identity")
            need(date.fromisoformat(last)-timedelta(days=28)<=dt<=date.fromisoformat(end) and t not in sek and dt.weekday()<5,"SEK period")
            v=float(Decimal(q["OBS_VALUE"]));need(math.isfinite(v) and v>0,"SEK value");sek[t]=v
        px={q["Date"]:q for q in d["prices"]};old={q["date"]:q["value"] for q in h}
        common=sorted(set(sek)&set(px)&set(old))
        need(len(common)>=10 and last in common,"insufficient DXY overlap")
        need(all(value(px[t],sek[t])==old[t] for t in common),"DXY historical formula mismatch")
        tail=[t for t in sorted(px) if t>last]
        need(all(t in sek for t in tail),"missing same-date SEK")
        if not tail:return {"status":"NO_NEW_PERIOD","added":0,"matched":len(common),"last_date":last}
        new=h+[{"date":t,"value":value(px[t],sek[t])} for t in tail]
        d["dxy"]={**x,"history":new,"as_of":tail[-1],"value":new[-1]["value"],"previous_value":new[-2]["value"],"source_receipt":{"source_url":r["url"],"sha256":r["sha256"],"matched_history":len(common),"new_observations":len(tail),"derived_not_official_ice":True}}
        return {"status":"APPENDED","added":len(tail),"matched":len(common),"last_date":tail[-1],"official_ice":False}
    except (ValueError,TypeError,KeyError,ArithmeticError) as e:
        return {**no,"status":"DXY_REVIEW_REQUIRED","reason":str(e)[:200]}
def acquire(d):
    last=d["dxy"]["history"][-1]["date"];end=d["prices"][-1]["Date"];u=url(last,end)
    try:
        req=urllib.request.Request(u,headers={"Accept":"text/csv","User-Agent":"FX Quant Research ECB SEK"})
        with urllib.request.urlopen(req,timeout=30) as f:
            need(f.status==200 and urllib.parse.urlparse(f.url).scheme=="https" and urllib.parse.urlparse(f.url).hostname==HOST,"SEK response identity")
            raw=f.read(200001);need(len(raw)<=200000,"SEK response size")
        return {"status":"RECEIVED","last":last,"end":end,"url":u,"csv":raw.decode(),"sha256":hashlib.sha256(raw).hexdigest()}
    except (OSError,ValueError,UnicodeError) as e:return {"status":"SOURCE_UNAVAILABLE","reason":str(e)[:200]}
