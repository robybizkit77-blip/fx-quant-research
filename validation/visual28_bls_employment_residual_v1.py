"""Official BLS payroll and hourly earnings; complete historical overlap required."""
import copy,json,base64,urllib.request
from datetime import date
from decimal import Decimal
from validation.visual28_continuity_v1 import need,sha
from validation.visual28_eurostat_direct_bulk_v1 import history,ending,format_period
SPECS=json.loads("[{\"i\":15,\"label\":\"Payrolls\",\"id\":\"US_PAYEMS_history_value\",\"engine\":\"US_PAYEMS_history_value\",\"unit\":\"Thousands of persons\",\"frequency\":\"monthly\",\"provenance\":{\"status\":\"FRED_PUBLISHED_CURRENT_REVISED_HISTORY_NOT_PIT\",\"as_of\":\"2026-12-01\",\"source_file\":\"fredgraph (10).csv\",\"file_sha256\":\"215171e8bd82d67021f7bfeb635832b7a9850c22a76ee4ad44a91cb2e32e2c9b\",\"automatic_sync_approved\":false,\"commercial_reuse_verified\":false},\"route\":{\"checked_as_of\":\"2026-12-01\",\"status\":\"official_direct_acquisition_reviewed_manual\",\"automatic_sync_approved\":false,\"source_url\":\"https://fred.stlouisfed.org/series/PAYEMS\",\"source_series_id\":\"PAYEMS\",\"source_checked_as_of\":\"2026-12-05\",\"source_sha256\":\"4140785ee72e69e9a503b60a7c846163414624c458409e7c14f57835b8348460\"},\"linked\":false,\"count\":1055,\"first\":\"1939-01\",\"last\":\"2026-11\",\"code\":\"CES0000000001\"},{\"i\":17,\"label\":\"Salari orari medi (AHE)\",\"id\":\"US_AHE_TOTAL_PRIVATE_history_value\",\"engine\":\"US_AHE_TOTAL_PRIVATE_history_value\",\"unit\":\"U.S. dollars per hour, seasonally adjusted\",\"frequency\":\"monthly\",\"provenance\":{\"status\":\"FRED_PUBLISHED_CURRENT_REVISED_HISTORY_NOT_PIT\",\"as_of\":\"2026-12-01\",\"source_file\":\"fredgraph (10).csv\",\"file_sha256\":\"215171e8bd82d67021f7bfeb635832b7a9850c22a76ee4ad44a91cb2e32e2c9b\",\"automatic_sync_approved\":false,\"commercial_reuse_verified\":false},\"route\":{\"checked_as_of\":\"2026-12-01\",\"status\":\"official_direct_acquisition_reviewed_manual\",\"automatic_sync_approved\":false,\"source_url\":\"https://fred.stlouisfed.org/series/CES0500000003\",\"source_series_id\":\"CES0500000003\",\"source_checked_as_of\":\"2026-12-05\",\"source_sha256\":\"4140785ee72e69e9a503b60a7c846163414624c458409e7c14f57835b8348460\"},\"linked\":false,\"count\":249,\"first\":\"2006-03\",\"last\":\"2026-11\",\"code\":\"CES0500000003\"}]")
URL="https://api.bls.gov/publicAPI/v2/timeseries/data/"
def windows(data,cutoff):
    lo=min(int(min(history(data["macro"]["USD"][p["i"]],"M"))[:4]) for p in SPECS)
    return [(y,min(y+9,cutoff.year)) for y in range(lo,cutoff.year+1,10)]
def acquire(data,cutoff):
    try:
        batches=[]
        for start,end in windows(data,cutoff):
            payload=json.dumps({"seriesid":[p["code"] for p in SPECS],"startyear":str(start),"endyear":str(end)}).encode()
            req=urllib.request.Request(URL,data=payload,headers={"Content-Type":"application/json","User-Agent":"FX Quant Research validation/1.0"})
            with urllib.request.urlopen(req,timeout=35) as response:
                need(response.status==200 and response.url==URL,"BLS official endpoint")
                raw=response.read(12_000_001)
            need(0<len(raw)<=12_000_000,"BLS response bound")
            batches.append({"start":start,"end":end,"sha":sha(raw),"b64":base64.b64encode(raw).decode()})
        return {"status":"ACQUIRED","cutoff":cutoff.isoformat(),"batches":batches}
    except Exception as e:return {"status":"SOURCE_UNAVAILABLE","reason":str(e)[:250]}
def parse(data,ev,cutoff):
    need(ev["status"]=="ACQUIRED","source unavailable")
    need([(r["start"],r["end"]) for r in ev["batches"]]==windows(data,cutoff),"full windows")
    source={p["code"]:{} for p in SPECS}
    for r in ev["batches"]:
        b=base64.b64decode(r["b64"],validate=True)
        need(0<len(b)<=12_000_000 and sha(b)==r["sha"],"source digest")
        j=json.loads(b);need(j["status"]=="REQUEST_SUCCEEDED","BLS status")
        series=j["Results"]["series"];need(len(series)==len(source) and set(x["seriesID"] for x in series)==set(source),"BLS exact IDs")
        for x in series:
            v=source[x["seriesID"]]
            for z in x["data"]:
                if z["period"]=="M13":continue
                need(z["period"] in {f"M{m:02d}" for m in range(1,13)} and r["start"]<=int(z["year"])<=r["end"],"period")
                k=z["year"]+"-"+z["period"][1:];q=Decimal(z["value"])
                need(q.is_finite() and k not in v and ending(k,"M")<=cutoff,"eligible unique observation");v[k]=q
    return source
def promote(data,current,receipt,linked):
    ev=receipt.get("bls_employment_residual_v1") or {};rows=[];reports=[]
    if not ev:return rows,{"verified":0,"added":0,"rows":[]}
    try:
        cutoff=date.fromisoformat(ev["cutoff"]);source=parse(current,ev,cutoff)
    except Exception as e:return [],{"verified":0,"added":0,"rows":[{"i":p["i"],"status":"BLOCKED_REVIEW","added":0,"reason":str(e)[:250]} for p in SPECS]}
    for p in SPECS:
        i=p["i"]
        try:
            s=current["macro"]["USD"][i];need(data["macro"]["USD"][i]==s and ("USD",i) not in linked,"independent series")
            need((s["label"],s["unit"],s["frequency"],s.get("source_series_id"),s.get("engine_series_id"))==(p["label"],p["unit"],p["frequency"],p["id"],p["engine"]),"site definition")
            need(s["current_vintage_provenance"]==p["provenance"] and s["external_sync_route"]==p["route"] and s["source_url"]==URL,"pinned source identity")
            a=history(s,"M");v=source[p["code"]]
            need(len(a)>=p["count"] and a=={k:q for k,q in v.items() if min(a)<=k<=max(a)},"full exact overlap")
            tail=sorted((k,q) for k,q in v.items() if k>max(a))
            if tail:
                out=copy.deepcopy(s);out["dates"] += [format_period(k,"M",s["last_date"]) for k,q in tail];out["values"] += [float(q) for k,q in tail]
                out.update(observation_count=len(out["dates"]),last_date=out["dates"][-1],last_value=out["values"][-1])
                need(history(out,"M")==a|dict(tail),"append precision")
                out["staging_update_receipt"]={"status":"BLS_EMPLOYMENT_RESIDUAL_VERIFIED","source_url":URL,"source_series_id":p["code"],"source_batches":[{k:r[k] for k in ("start","end","sha")} for r in ev["batches"]],"as_of":cutoff.isoformat(),"first_release_PIT_certified":False,"added":len(tail)}
                data["macro"]["USD"][i]=out;rows.append({"currency":"USD","site_index":i,"label":p["label"],"state":"APPENDED","reason":"BLS_EMPLOYMENT_RESIDUAL_VERIFIED","added":len(tail)})
            reports.append({"i":i,"status":"VERIFIED" if tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"overlap":len(a),"latest":max(v)})
        except Exception as e:reports.append({"i":i,"status":"BLOCKED_REVIEW","added":0,"reason":str(e)[:250]})
    return rows,{"verified":sum(r["status"]!="BLOCKED_REVIEW" for r in reports),"added":sum(r["added"] for r in reports),"rows":reports}
