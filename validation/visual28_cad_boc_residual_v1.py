"""Bank of Canada Valet: independently matched survey and FX histories."""
import copy,json,base64,concurrent.futures
from datetime import date
from decimal import Decimal
from validation.visual28_continuity_v1 import need,sha
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_eurostat_direct_bulk_v1 import history,period,ending,format_period
SPECS={
2:("BOS_PRICE_INDICATOR","Q","Price indicator","CA_BOC_BOS_LEAD_INDICATORS_history_BOS_Price_Indicator",""),
22:("PC1","Q","BOS Indicator","CA_BOC_BOS_LEAD_INDICATORS_history_BOS_Indicator",""),
23:("BOS_ACTIVITY_INDICATOR","Q","Activity indicator","CA_BOC_BOS_LEAD_INDICATORS_history_BOS_Activity_Indicator",""),
16:("CEER_BROADNM","M","Monthly nominal Canadian effective exchange rates","CA_CEER_BROAD_NOMINAL_history_value","Index")}
ARCHIVE_CODE="CES_C1_SHORT_TERM"
def url(code):
    if code==ARCHIVE_CODE:return "https://www.bankofcanada.ca/valet/observations/group/CES_C1_DEMOGRAPHICS/json?start_date=2014-10-01&end_date=2020-09-30"
    return "https://www.bankofcanada.ca/valet/observations/"+code+"/json"
def fetch(code):
    try:
        b,h=get(url(code));need(0<len(b)<=8000000 and sha(b)==h,"source digest")
        return {"url":url(code),"sha":h,"b64":base64.b64encode(b).decode()}
    except Exception as e:return {"error":str(e)[:250]}
def acquire(cutoff):
    codes=[s[0] for s in SPECS.values()]+[ARCHIVE_CODE]
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:r=dict(zip(codes,pool.map(fetch,codes)))
    return {"cutoff":cutoff.isoformat(),"rows":r}
def promote(d,current,receipt,linked):
    ev=receipt.get("cad_boc_residual_v1") or {};rows=[];reports=[]
    if not ev:return rows,{"verified":0,"added":0,"rows":[]}
    cutoff=date.fromisoformat(ev["cutoff"])
    for i,(code,f,title,engine,unit) in SPECS.items():
        try:
            s=current["macro"]["CAD"][i];need(d["macro"]["CAD"][i]==s and ("CAD",i) not in linked,"independent scope")
            need(s["engine_series_id"]==engine and s["frequency"]=={"M":"monthly","Q":"quarterly"}[f] and s["unit"]==unit,"site identity")
            r=ev["rows"][code];b=base64.b64decode(r["b64"],validate=True)
            need(r["url"]==url(code) and sha(b)==r["sha"] and 0<len(b)<=8000000,"Valet evidence")
            j=json.loads(b);m=j["seriesDetail"][code]
            need(m["label"]==title and m["dateFormat"]=={"M":"monthly","Q":"quarterly"}[f],"publisher definition")
            if i==16:need("nominal Canadian effective exchange rate" in m["description"],"nominal broad FX index")
            if i==22:need("re-estimated every quarter" in m["description"],"BOS revision semantics")
            a=history(s,f);z={}
            for row in j["observations"]:
                v=row.get(code,{}).get("v")
                if v is None or v=="":continue
                k=period(row["d"],f);q=Decimal(v)
                need(k not in z and q.is_finite(),"unique source period")
                if k>=min(a) and ending(k,f)<=cutoff:z[k]=q
            need({k:v for k,v in z.items() if k<=max(a)}==a,"complete exact history; revised edition requires review")
            tail=sorted(k for k in z if k>max(a));ordinal=lambda k:int(k[:4])*(4 if f=="Q" else 12)+int(k[-1:] if f=="Q" else k[-2:])
            need(all(ordinal(v)==ordinal(u)+1 for u,v in zip([max(a)]+tail,tail)),"period continuity")
            if tail:
                out=copy.deepcopy(s);out["dates"] += [format_period(k,f,s["last_date"]) for k in tail];out["values"] += [float(z[k]) for k in tail]
                out.update(observation_count=len(out["dates"]),last_date=out["dates"][-1],last_value=out["values"][-1]);need(history(out,f)==z,"numeric roundtrip")
                out["staging_update_receipt"]={"status":"CAD_BOC_RESIDUAL_VERIFIED","source_url":r["url"],"source_sha256":r["sha"],"as_of":ev["cutoff"],"first_release_PIT_certified":False,"added":len(tail),"prior_receipt":s.get("staging_update_receipt")}
                d["macro"]["CAD"][i]=out;rows.append({"currency":"CAD","site_index":i,"label":s["label"],"state":"APPENDED","reason":"CAD_BOC_RESIDUAL_VERIFIED","added":len(tail)})
            reports.append({"i":i,"status":"VERIFIED" if tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"overlap":len(a),"latest":max(z)})
        except Exception as e:reports.append({"i":i,"status":"BLOCKED_REVIEW","reason":str(e)[:250],"added":0})
    try:
        s=current["macro"]["CAD"][50];need(d["macro"]["CAD"][50]==s and ("CAD",50) not in linked,"archive independent")
        need(s["source_series_id"]=="CA_BOC_CSCE_INFL_1Y_ARCHIVE_2014_2020" and s["context_only"] is True and s["frequency"]=="quarterly" and s["unit"]=="% a/a","closed archive identity")
        a=history(s,"Q");need(len(a)==24 and min(a)=="2014-Q4" and max(a)=="2020-Q3","closed archive inventory")
        r=ev["rows"][ARCHIVE_CODE];b=base64.b64decode(r["b64"],validate=True)
        need(r["url"]==url(ARCHIVE_CODE) and sha(b)==r["sha"] and 0<len(b)<=8000000,"Valet evidence")
        j=json.loads(b);m=j["seriesDetail"][ARCHIVE_CODE]
        need(m["label"]=="1-year-ahead inflation expectations" and m["dateFormat"]=="quarterly","publisher definition")
        z={}
        for row in j["observations"]:
            v=row.get(ARCHIVE_CODE,{}).get("v")
            if v is None or v=="":continue
            k=period(row["d"],"Q");q=Decimal(v);need(k not in z and q.is_finite(),"unique archive quarter")
            z[k]=q
        need(z==a,"exact closed archive")
        reports.append({"i":50,"status":"VERIFIED_CLOSED_ARCHIVE","added":0,"overlap":len(a),"latest":max(a),"live_update":False})
    except Exception as e:reports.append({"i":50,"status":"BLOCKED_REVIEW","reason":str(e)[:250],"added":0})
    return rows,{"verified":sum(r["status"].startswith("VERIFIED") for r in reports),"added":sum(r["added"] for r in reports),"rows":reports}
