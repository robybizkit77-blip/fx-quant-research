"""ECB all-ratings 5Y and 30Y spot rates, independent of AAA 2Y/10Y curve."""
import copy,csv,io,json,base64
from datetime import date
from decimal import Decimal
from urllib.parse import urlencode
from validation.visual28_continuity_v1 import need,sha,same
from validation.visual28_daily_yields_residual_v1 import hist,append
from validation.visual28_liquidity_batch_v1 import get
SPECS=json.loads("[{\"i\":19,\"label\":\"Zc 30Y\",\"unit\":\"\",\"frequency\":\"daily\",\"engine\":\"EA_ZC_30Y_history_EA_ZC_30Y\",\"source_series_id\":null,\"provenance\":{},\"route\":null,\"linked\":false,\"registry\":[],\"n\":38,\"key\":\"YC.B.U2.EUR.4F.G_N_C.SV_C_YM.SR_30Y\",\"metadata\":{\"FREQ\":[\"B\"],\"UNIT\":[\"PCPA\"],\"UNIT_MULT\":[\"0\"],\"TITLE\":[\"All euro area yield curve - 30-year spot rate\"],\"TITLE_COMPL\":[\"Euro area (changing composition) - Government bond, nominal, all issuers all ratings included - Svensson model - continuous compounding - yield error minimisation - Yield curve spot rate, 30-year maturity\"],\"DECIMALS\":[\"6\"],\"COLLECTION\":[\"E\"],\"OBS_STATUS\":[\"A\"]}},{\"i\":20,\"label\":\"Zc 5Y\",\"unit\":\"\",\"frequency\":\"daily\",\"engine\":\"EA_ZC_5Y_history_EA_ZC_5Y\",\"source_series_id\":null,\"provenance\":{},\"route\":null,\"linked\":false,\"registry\":[],\"n\":38,\"key\":\"YC.B.U2.EUR.4F.G_N_C.SV_C_YM.SR_5Y\",\"metadata\":{\"FREQ\":[\"B\"],\"UNIT\":[\"PCPA\"],\"UNIT_MULT\":[\"0\"],\"TITLE\":[\"All euro area yield curve - 5-year spot rate\"],\"TITLE_COMPL\":[\"Euro area (changing composition) - Government bond, nominal, all issuers all ratings included - Svensson model - continuous compounding - yield error minimisation - Yield curve spot rate, 5-year maturity\"],\"DECIMALS\":[\"6\"],\"COLLECTION\":[\"E\"],\"OBS_STATUS\":[\"A\"]}}]")
def url(s,p,cutoff):
    return "https://data-api.ecb.europa.eu/service/data/"+p["key"].replace(".","/",1)+"?"+urlencode({"startPeriod":min(hist(s)),"endPeriod":cutoff.isoformat(),"format":"csvdata"})
def acquire(data,cutoff):
    rows={}
    for p in SPECS:
        try:
            u=url(data["macro"]["EUR"][p["i"]],p,cutoff);raw,h=get(u)
            need(0<len(raw)<=4_000_000 and sha(raw)==h,"source bytes")
            rows[str(p["i"])]={"status":"ACQUIRED","url":u,"sha":h,"b64":base64.b64encode(raw).decode()}
        except Exception as e:rows[str(p["i"])]={"status":"SOURCE_UNAVAILABLE","reason":str(e)[:250]}
    return {"cutoff":cutoff.isoformat(),"rows":rows}
def promote(data,current,receipt,linked,regs):
    ev=receipt.get("ecb_all_ratings_residual_v1") or {};rows=[];reports=[]
    if not ev:return rows,{"verified":0,"added":0,"rows":[]}
    cutoff=date.fromisoformat(ev["cutoff"])
    for p in SPECS:
        i=p["i"]
        try:
            s=current["macro"]["EUR"][i]
            need(data["macro"]["EUR"][i]==s and ("EUR",i) not in linked,"independent source row")
            need((s["label"],s["unit"],s["frequency"],s.get("source_series_id"),s.get("engine_series_id"))==(p["label"],p["unit"],p["frequency"],p["source_series_id"],p["engine"]),"canonical identity")
            need(s.get("source_url")=="https://github.com/robybizkit77-blip/global-macro-fx-quant/blob/main/live_data/sections/MACRO_SERIES.json","original route")
            refs=[x for x in regs if x["c"]=="EUR" and x["label"]==p["label"] and same(s,x["macro_identity"])]
            need(not refs and not p["registry"],"independent registry scope")
            r=ev["rows"][str(i)];need(r["status"]=="ACQUIRED" and r["url"]==url(s,p,cutoff),"source route")
            raw=base64.b64decode(r["b64"],validate=True)
            need(0<len(raw)<=4_000_000 and sha(raw)==r["sha"],"source digest")
            a=hist(s);b={};m={}
            for z in csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))):
                need(z["KEY"]==p["key"],"exact key")
                if not z["OBS_VALUE"]:continue
                k=date.fromisoformat(z["TIME_PERIOD"]).isoformat();q=Decimal(z["OBS_VALUE"])
                need(k not in b and q.is_finite() and date.fromisoformat(k)<=cutoff,"exact eligible observation");b[k]=q
                for field in p["metadata"]:
                    if z.get(field):m.setdefault(field,set()).add(z[field])
            need({k:sorted(v) for k,v in m.items()}==p["metadata"],"publisher definition")
            need(len(a)>=p["n"] and a=={k:q for k,q in b.items() if min(a)<=k<=max(a)},"full exact overlap")
            tail=sorted((k,q) for k,q in b.items() if k>max(a))
            if tail:
                out=append(s,tail)
                out["staging_update_receipt"]={"status":"ECB_ALL_RATINGS_RESIDUAL_VERIFIED","source_sha256":r["sha"],"source_url":r["url"],"source_series_id":p["key"],"as_of":cutoff.isoformat(),"added":len(tail),"first_release_PIT_certified":False}
                data["macro"]["EUR"][i]=out
                rows.append({"currency":"EUR","site_index":i,"label":p["label"],"state":"APPENDED","reason":"ECB_ALL_RATINGS_RESIDUAL_VERIFIED","added":len(tail)})
            reports.append({"i":i,"status":"VERIFIED" if tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"overlap":len(a),"latest":max(b)})
        except Exception as e:reports.append({"i":i,"status":"BLOCKED_REVIEW","reason":str(e)[:250],"added":0})
    return rows,{"verified":sum(r["status"]!="BLOCKED_REVIEW" for r in reports),"added":sum(r["added"] for r in reports),"rows":reports}
