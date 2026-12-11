"""ECB AAA 2Y/10Y spot rates, with atomic macro and registered rates views."""
import copy,csv,io,json,base64
from datetime import date
from decimal import Decimal
from urllib.parse import urlencode
from validation.visual28_continuity_v1 import need,sha,same
from validation.visual28_daily_yields_residual_v1 import hist,append
from validation.visual28_liquidity_batch_v1 import get
SPECS=json.loads("[{\"i\":17,\"label\":\"Zc 10Y\",\"unit\":\"Percent\",\"frequency\":\"daily\",\"engine\":null,\"source_series_id\":null,\"provenance\":{},\"route\":null,\"linked\":true,\"registry\":[{\"section\":\"rates\",\"c\":\"EUR\",\"k\":\"history10\",\"label\":\"Zc 10Y\",\"macro_identity\":{\"label\":\"Zc 10Y\",\"unit\":\"Percent\",\"source_url\":\"https://data.ecb.europa.eu/data/datasets/YC\",\"source_series_id\":null,\"engine_series_id\":null,\"frequency\":\"daily\"},\"view_identity\":{\"label\":\"Zc 10Y\",\"unit\":\"Percent\",\"source_url\":\"https://data.ecb.europa.eu/data/datasets/YC\",\"source_series_id\":null,\"engine_series_id\":null,\"frequency\":null}}],\"n\":312,\"key\":\"YC.B.U2.EUR.4F.G_N_A.SV_C_YM.SR_10Y\",\"metadata\":{\"FREQ\":[\"B\"],\"UNIT\":[\"PCPA\"],\"UNIT_MULT\":[\"0\"],\"TITLE\":[\"AAA yield curve - 10-year spot rate\"],\"TITLE_COMPL\":[\"Euro area (changing composition) - Government bond, nominal, all issuers whose rating is triple A - Svensson model - continuous compounding - yield error minimisation - Yield curve spot rate, 10-year maturity\"],\"DECIMALS\":[\"6\"],\"COLLECTION\":[\"E\"],\"OBS_STATUS\":[\"A\"]}},{\"i\":18,\"label\":\"Zc 2Y\",\"unit\":\"Percent\",\"frequency\":\"daily\",\"engine\":null,\"source_series_id\":null,\"provenance\":{},\"route\":null,\"linked\":true,\"registry\":[{\"section\":\"rates\",\"c\":\"EUR\",\"k\":\"history2\",\"label\":\"Zc 2Y\",\"macro_identity\":{\"label\":\"Zc 2Y\",\"unit\":\"Percent\",\"source_url\":\"https://data.ecb.europa.eu/data/datasets/YC\",\"source_series_id\":null,\"engine_series_id\":null,\"frequency\":\"daily\"},\"view_identity\":{\"label\":\"Zc 2Y\",\"unit\":\"Percent\",\"source_url\":\"https://data.ecb.europa.eu/data/datasets/YC\",\"source_series_id\":null,\"engine_series_id\":null,\"frequency\":null}}],\"n\":312,\"key\":\"YC.B.U2.EUR.4F.G_N_A.SV_C_YM.SR_2Y\",\"metadata\":{\"FREQ\":[\"B\"],\"UNIT\":[\"PCPA\"],\"UNIT_MULT\":[\"0\"],\"TITLE\":[\"AAA yield curve - 2-year spot rate\"],\"TITLE_COMPL\":[\"Euro area (changing composition) - Government bond, nominal, all issuers whose rating is triple A - Svensson model - continuous compounding - yield error minimisation - Yield curve spot rate, 2-year maturity\"],\"DECIMALS\":[\"6\"],\"COLLECTION\":[\"E\"],\"OBS_STATUS\":[\"A\"]}}]")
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
    ev=receipt.get("ecb_curve_residual_v1") or {};rows=[];reports=[]
    if not ev:return rows,{"verified":0,"added":0,"rows":[]}
    cutoff=date.fromisoformat(ev["cutoff"])
    for p in SPECS:
        i=p["i"]
        try:
            s=current["macro"]["EUR"][i]
            need(data["macro"]["EUR"][i]==s and ("EUR",i) in linked,"atomic source row")
            refs=[x for x in regs if x["c"]=="EUR" and x["label"]==p["label"] and same(s,x["macro_identity"])]
            need(refs==p["registry"] and len(refs)==1,"pinned registry identity")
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
            tail=sorted((k,q) for k,q in b.items() if k>max(a));ref=refs[0];sec,k=ref["section"],ref["k"]
            old=current[sec]["EUR"][k];need(sec=="rates" and same(old,ref["view_identity"]) and data[sec]["EUR"][k]==old,"view identity")
            h=hist(old);need(max(h)==max(a) and h=={k:q for k,q in a.items() if min(h)<=k<=max(h)},"shared full overlap")
            if tail:
                out=append(s,tail);view=append(old,tail)
                out["staging_update_receipt"]={"status":"ECB_CURVE_RESIDUAL_VERIFIED","source_sha256":r["sha"],"source_url":r["url"],"source_series_id":p["key"],"as_of":cutoff.isoformat(),"added":len(tail),"first_release_PIT_certified":False}
                data["macro"]["EUR"][i]=out;data[sec]["EUR"][k]=view
                rows.append({"currency":"EUR","site_index":i,"label":p["label"],"state":"APPENDED","reason":"ECB_CURVE_RESIDUAL_VERIFIED","added":len(tail)})
            reports.append({"i":i,"status":"VERIFIED" if tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"overlap":len(a),"latest":max(b)})
        except Exception as e:reports.append({"i":i,"status":"BLOCKED_REVIEW","reason":str(e)[:250],"added":0})
    return rows,{"verified":sum(r["status"]!="BLOCKED_REVIEW" for r in reports),"added":sum(r["added"] for r in reports),"rows":reports}
