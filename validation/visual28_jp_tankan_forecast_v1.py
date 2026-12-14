"""BoJ Tankan forward business conditions by target quarter; exact overlap."""
import base64,copy,json,re
from datetime import date,datetime
from decimal import Decimal
from urllib.parse import urlencode
from validation.visual28_continuity_v1 import need,sha
from validation.visual28_boc_boj_exact_residual_v1 import hist
from validation.visual28_liquidity_batch_v1 import get
SPECS={20:("TK99F1000601GCQ11000","Manufacturing","JP_BOJ_TANKAN_LEAD_INDICATORS_history_Large_Manufacturing_Forecast"),22:("TK99F2000601GCQ11000","Nonmanufacturing","JP_BOJ_TANKAN_LEAD_INDICATORS_history_Large_Nonmanufacturing_Forecast")}
def history(s):
    return hist(dict(s,dates=[x.replace("/","-") for x in s["dates"]],last_date=s["last_date"].replace("/","-")),"Q")
def url(s,i,cutoff):
    a=history(s)
    return "https://www.stat-search.boj.or.jp/api/v1/getDataCode?"+urlencode({"format":"json","lang":"en","db":"CO","startDate":min(a)[:4]+f"{int(min(a)[-1]):02d}","endDate":f"{cutoff.year}{(cutoff.month-1)//3+1:02d}","code":SPECS[i][0]})
def acquire(d,cutoff):
    rows={}
    for i in SPECS:
        try:
            u=url(d["macro"]["JPY"][i],i,cutoff);b,h=get(u);need(sha(b)==h and 0<len(b)<=4000000,"digest")
            rows[str(i)]={"url":u,"sha":h,"b64":base64.b64encode(b).decode()}
        except Exception as e:rows[str(i)]={"error":str(e)[:250]}
    return {"cutoff":cutoff.isoformat(),"rows":rows}
def promote(d,current,receipt,linked):
    ev=receipt.get("jp_tankan_forecast_v1") or {};rows=[];reports=[]
    if not ev:return rows,{"verified":0,"added":0,"rows":[]}
    cutoff=date.fromisoformat(ev["cutoff"])
    for i,(code,sector,engine) in SPECS.items():
        try:
            s=current["macro"]["JPY"][i];need(s==d["macro"]["JPY"][i] and ("JPY",i) not in linked and s["engine_series_id"]==engine and s["frequency"]=="quarterly","site identity")
            r=ev["rows"][str(i)];b=base64.b64decode(r["b64"],validate=True)
            need(r["url"]==url(s,i,cutoff) and sha(b)==r["sha"] and 0<len(b)<=4000000,"receipt identity")
            j=json.loads(b);need(str(j["STATUS"])=="200" and j.get("NEXTPOSITION") in (None,"") and len(j["RESULTSET"])==1,"BoJ response")
            x=j["RESULTSET"][0];need(x["SERIES_CODE"]==code and x["NAME_OF_TIME_SERIES"]==f"D.I./Business Conditions/Large Enterprises/{sector}/Forecast" and x["UNIT"]=="% points" and x["FREQUENCY"]=="QUARTERLY","publisher identity")
            rd=datetime.strptime(str(x["LAST_UPDATE"]),"%Y%m%d").date();need(rd<=cutoff,"publication chronology")
            a=history(s);z={};ds,vs=x["VALUES"]["SURVEY_DATES"],x["VALUES"]["VALUES"];need(len(ds)==len(vs),"array lengths")
            upper=f"{cutoff.year}-Q{(cutoff.month-1)//3+1}"
            for k,v in zip(ds,vs):
                if v in (None,"","NA","--"):continue
                k=str(k);need(re.fullmatch(r"\d{4}0[1-4]",k),"quarter format")
                k=k[:4]+"-Q"+str(int(k[-2:]));q=Decimal(str(v));need(q.is_finite() and abs(q)<=100 and k not in z,"balance")
                if min(a)<=k<=upper:z[k]=q
            need({k:v for k,v in z.items() if k<=max(a)}==a,"complete exact overlap")
            tail=sorted(k for k in z if k>max(a));ordinal=lambda k:int(k[:4])*4+int(k[-1]);need(all(ordinal(v)==ordinal(u)+1 for u,v in zip([max(a)]+tail,tail)),"quarter continuity")
            if tail:
                out=copy.deepcopy(s);need(re.fullmatch(r"\d{4}/(03|06|09|12)",s["last_date"]),"site date format")
                out["dates"] += [f"{k[:4]}/{3*int(k[-1]):02d}" for k in tail];out["values"] += [float(z[k]) for k in tail]
                out.update(observation_count=len(out["dates"]),last_date=out["dates"][-1],last_value=out["values"][-1]);need(history(out)==z,"roundtrip")
                out["staging_update_receipt"]={"status":"BOJ_TANKAN_FORECAST_VERIFIED","source_url":r["url"],"source_sha256":r["sha"],"publication_date":rd.isoformat(),"observation_semantics":"forecast target quarter, not realized business conditions","first_release_PIT_certified":False,"added":len(tail),"prior_staging_update_receipt":s.get("staging_update_receipt")}
                d["macro"]["JPY"][i]=out;rows.append({"currency":"JPY","site_index":i,"label":s["label"],"state":"APPENDED","reason":"BOJ_TANKAN_FORECAST_VERIFIED","added":len(tail)})
            reports.append({"i":i,"status":"VERIFIED" if tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"overlap":len(a),"latest":max(z)})
        except Exception as e:reports.append({"i":i,"status":"BLOCKED_REVIEW","reason":str(e)[:250],"added":0})
    return rows,{"verified":sum(r["status"]!="BLOCKED_REVIEW" for r in reports),"added":sum(r["added"] for r in reports),"rows":reports}
