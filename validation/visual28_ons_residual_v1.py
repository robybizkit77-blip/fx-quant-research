"""Residual ONS contracts using original publisher archives and reviewed precision."""
import copy,json,re
from datetime import date
from decimal import Decimal
from validation.visual28_continuity_v1 import need
from validation.visual28_ons_direct_bulk_v1 import fetch,FILES
from validation.visual28_eurostat_direct_bulk_v1 import history,ending,format_period
SPECS=json.loads("[{\"i\":0,\"label\":\"Produzione\",\"id\":\"ECY4\",\"engine\":\"UK_PRODUCTION_history_value\",\"unit\":\"Index\",\"f\":\"monthly\",\"n\":357,\"source\":\"https://www.ons.gov.uk/economy/grossdomesticproductgdp/datasets/gdpmonthlyestimateuktimeseriesdataset/current\",\"archive\":\"mgdp.csv\",\"code\":\"ECY4\",\"title\":\"Production Industries - Total (Index 1dp) :CVM SA\",\"mode\":\"identity\"},{\"i\":3,\"label\":\"CPI headline\",\"id\":\"D7G7\",\"engine\":\"UK_CPI_HEADLINE_YOY_history_value\",\"unit\":\"% YoY\",\"f\":\"monthly\",\"n\":454,\"source\":\"https://www.ons.gov.uk/economy/inflationandpriceindices/datasets/consumerpriceindices/current\",\"archive\":\"mm23.csv\",\"code\":\"D7G7\",\"title\":\"CPI ANNUAL RATE 00: ALL ITEMS 2015=100\",\"mode\":\"identity\"},{\"i\":30,\"label\":\"PIL reale · crescita trimestrale\",\"id\":\"IHYQ\",\"engine\":null,\"unit\":\"% QoQ SA\",\"f\":\"quarterly\",\"n\":286,\"source\":\"https://www.ons.gov.uk/economy/grossdomesticproductgdp/datasets/quarterlynationalaccounts/current\",\"archive\":\"qna.csv\",\"code\":\"IHYQ\",\"title\":\"Gross Domestic Product: Quarter on Quarter growth: CVM SA %\",\"mode\":\"identity\"},{\"i\":31,\"label\":\"PIL reale · livello\",\"id\":\"ABMI\",\"engine\":null,\"unit\":\"Millions of GBP, chained volumes SA\",\"f\":\"quarterly\",\"n\":287,\"source\":\"https://www.ons.gov.uk/economy/grossdomesticproductgdp/datasets/quarterlynationalaccounts/current\",\"archive\":\"qna.csv\",\"code\":\"ABMI\",\"title\":\"Gross Domestic Product: chained volume measures: Seasonally adjusted £m\",\"mode\":\"identity\"},{\"i\":140,\"label\":\"PPI input core YoY (calcolato)\",\"id\":\"GHIO_YOY_DERIVED\",\"engine\":null,\"unit\":\"% YoY\",\"f\":\"monthly\",\"n\":358,\"source\":\"https://www.ons.gov.uk/economy/inflationandpriceindices/datasets/producerpriceindexstatisticalbulletindataset/current\",\"archive\":\"ppi.csv\",\"code\":\"GHIO\",\"title\":\"PPI INDEX INPUT - C_X_FBTP Inputs into production of Core manufactured products, excluding Climate Change Levy 2015=100\",\"mode\":\"yoy\"}]")
def acquire(cutoff):
    groups={}
    for s in SPECS:groups.setdefault(s["archive"],set()).add((s["code"],"M" if s["f"]=="monthly" else "Q"))
    out={}
    for name,codes in groups.items():
        name,result,error=fetch((name,FILES[name],sorted(codes)))
        if result is None:out[name]={"status":"SOURCE_UNAVAILABLE","reason":error};continue
        src,h,ph,rd,official=result
        out[name]={"status":"ACQUIRED","url":src,"sha":h,"release":rd.isoformat(),"series":{code:{"title":title,"values":{d:str(v) for d,v in vs.items()}} for (code,f),(title,vs) in official.items()}}
    return {"cutoff":cutoff.isoformat(),"rows":out}
def transform(b,mode):
    if mode=="identity":return b
    out={}
    for d,v in b.items():
        y,m=map(int,d.split("-"));prev=f"{y-1:04d}-{m:02d}"
        if prev in b and b[prev]!=0:out[d]=(v/b[prev]-1)*100
    return out
def promote(data,current,receipt,linked):
    p=receipt.get("ons_residual_v1") or {}
    if not p:return [],{"verified":0,"added":0,"rows":[]}
    cutoff=date.fromisoformat(p["cutoff"]);updates=[];reports=[]
    for s in SPECS:
        i=s["i"];f="M" if s["f"]=="monthly" else "Q"
        try:
            old=current["macro"]["GBP"][i];need(data["macro"]["GBP"][i]==old and ("GBP",i) not in linked,"independent source")
            need((old["label"],old["source_series_id"],old.get("engine_series_id"),old["unit"],old["frequency"],old["source_url"])==(s["label"],s["id"],s["engine"],s["unit"],s["f"],s["source"]),"site definition")
            prov=old["current_vintage_provenance"]
            need(prov["archive"]==s["archive"] and prov["cdid"]==s["code"] and prov["source_title"]==s["title"],"original provenance")
            ev=p["rows"][s["archive"]];need(ev["status"]=="ACQUIRED",ev.get("reason","source unavailable"))
            need(date.fromisoformat(ev["release"])<=cutoff and re.fullmatch(r"[a-f0-9]{64}",ev["sha"]),"release chronology")
            series=ev["series"][s["code"]];need(" ".join(series["title"].split())==" ".join(s["title"].split()),"publisher title")
            a=history(old,f);b=transform({d:Decimal(v) for d,v in series["values"].items()},s["mode"])
            need(len(a)>=s["n"] and set(a)=={d for d in b if min(a)<=d<=max(a)},"full period coverage")
            tol=Decimal("0.00005") if s["mode"]=="yoy" else Decimal(0)
            maxdiff=max(abs(a[d]-b[d]) for d in a);need(maxdiff<=tol,"historical revision requires review")
            tail=sorted((d,v) for d,v in b.items() if d>max(a) and ending(d,f)<=cutoff);out=copy.deepcopy(old)
            if tail:
                out["dates"] += [format_period(d,f,old["last_date"]) for d,v in tail]
                out["values"] += [float(round(v,4) if s["mode"]=="yoy" else v) for d,v in tail]
                out.update(last_date=out["dates"][-1],last_value=out["values"][-1],observation_count=len(out["dates"]))
                h=history(out,f);need(list(h.items())[:len(a)]==list(a.items()) and all(abs(h[d]-v)<=tol for d,v in tail),"append precision")
                out["staging_update_receipt"]={"status":"ONS_RESIDUAL_VERIFIED","source_sha256":ev["sha"],"source_url":ev["url"],"release_date":ev["release"],"first_release_PIT_certified":False,"added":len(tail)}
                updates.append((i,out,{"currency":"GBP","site_index":i,"label":s["label"],"state":"APPENDED","reason":"ONS_RESIDUAL_VERIFIED","added":len(tail)}))
            reports.append({"i":i,"status":"APPEND_VERIFIED" if tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"overlap":len(a),"max_abs_difference":str(maxdiff)})
        except Exception as e:reports.append({"i":i,"status":"BLOCKED_REVIEW","reason":str(e)[:250],"added":0})
    pair=[r for r in reports if r["i"] in (30,31)]
    if any(r["status"]=="BLOCKED_REVIEW" for r in pair) or len({r["added"] for r in pair})!=1:
        updates=[x for x in updates if x[0] not in (30,31)]
        for r in pair:r.update(status="BLOCKED_REVIEW",added=0,reason="paired GDP level/growth atomic guard: "+r.get("reason","counterpart"))
    rows=[]
    for i,out,r in updates:data["macro"]["GBP"][i]=out;rows.append(r)
    return rows,{"verified":sum(r["status"]!="BLOCKED_REVIEW" for r in reports),"added":sum(r["added"] for r in reports),"rows":reports}
def main():
    import argparse
    from pathlib import Path
    p=argparse.ArgumentParser();p.add_argument("--receipt",type=Path,required=True);a=p.parse_args()
    r=json.loads(a.receipt.read_text());r["ons_residual_v1"]=acquire(date.today());a.receipt.write_text(json.dumps(r,sort_keys=True,indent=2))
if __name__=="__main__":main()
