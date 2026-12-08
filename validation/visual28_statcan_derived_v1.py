"""StatCan transformed CPI and long daily series: bounded independent source review."""
import re
from collections import Counter
from decimal import Decimal
from datetime import date
from concurrent.futures import ThreadPoolExecutor
from validation.visual28_guarded_append_v1 import need,digest
from validation.visual28_statcan_direct_bulk_v1 import fetch,coord
from validation.visual28_eurostat_direct_bulk_v1 import history,ending
PINS=[*range(87,93),*range(98,114),*range(239,246)]
def prior(d,lag):
    n=int(d[:4])*12+int(d[5:7])-1-lag
    return f"{n//12:04d}-{n%12+1:02d}"
def review(data,cutoff):
    entries=[(i,data["macro"]["CAD"][i]) for i in PINS]
    monthly=[];daily=[]
    for i,s in entries:
        vid=s["source_series_id"];p=s["current_vintage_provenance"];r=s["external_sync_route"]
        need(re.fullmatch(r"v\d+",vid) and p["status"]=="OFFICIAL_ARCHIVE_IMPORTED" and digest(p["file_sha256"]) and p["dimension_key"]==vid==r["source_series_id"] and r["status"]=="official_archive_imported_manual","StatCan pinned archive")
        v=int(vid[1:])
        if i<98:daily.append([(v,len(s["dates"])+40)])
        else:monthly.append((v,len(s["dates"])+60))
    groups=[monthly[i:i+5] for i in range(0,len(monthly),5)]+daily
    with ThreadPoolExecutor(max_workers=3) as pool:
        results={}
        for g in pool.map(fetch,groups):results.update(g)
    reports=[]
    for i,s in entries:
        vid=s["source_series_id"];v=int(vid[1:]);p=s["current_vintage_provenance"];dim=p.get("dimensions") or {}
        r={"currency":"CAD","site_index":i,"vector":vid,"label":s["label"],"added":0}
        try:
            aobj,mobj,h,mh,error=results[v];need(error is None,error or "WDS unavailable")
            need(aobj and mobj,"WDS vector missing")
            pid=int(re.fullmatch(r"(\d{8})-eng(?:\(1\))?\.zip",p["source_file"])[1])
            for x in (aobj,mobj):need(int(x["vectorId"])==v and int(x["productId"])==pid,"WDS exact vector and table")
            need(coord(aobj["coordinate"])==coord(mobj["coordinate"]) and (not dim.get("COORDINATE") or coord(dim["COORDINATE"])==coord(mobj["coordinate"])),"WDS coordinate")
            need(int(mobj["terminated"])==0 and int(mobj["scalarFactorCode"])==0,"WDS unit scale")
            title=mobj.get("SeriesTitleEn") or mobj.get("seriesTitleEn")
            need(isinstance(title,str) and bool(title.strip()),"WDS title")
            uc=int(mobj["memberUomCode"]);fc=int(mobj["frequencyCode"])
            r.update(source_sha256=h,metadata_sha256=mh,title=title,unit_code=uc,frequency_code=fc,coordinate=mobj["coordinate"],archive_dimensions=dim,transformation=p.get("transformation"),first_release_PIT_certified=False)
            if i<98:
                need(uc==239 and s["unit"]=="%" and dim["Financial market statistics"].lower() in title.lower(),"WDS daily definition")
                a={d:Decimal(str(x)) for d,x in zip(s["dates"],s["values"])}
            else:
                need(fc==6,"WDS monthly frequency")
                if i<114:need(uc==17 and dim["Products and product groups"].lower() in title.lower() and "seasonally adjusted" not in title.lower(),"WDS CPI definition")
                a=history(s,"M")
            b={};flags={}
            for x in aobj["vectorDataPoint"]:
                if x.get("value") is None:continue
                d=x["refPer"];k=d if i<98 else d[:7]
                need(int(x["frequencyCode"])==fc and int(x["scalarFactorCode"])==0 and int(x.get("securityLevelCode",0))==0,"WDS observation definition")
                z=Decimal(str(x["value"]));need(z.is_finite() and k not in b,"WDS unique finite")
                if (date.fromisoformat(k) if i<98 else ending(k,"M"))>cutoff:continue
                b[k]=z;flags[k]={"status":x.get("statusCode"),"symbol":x.get("symbolCode"),"release":x.get("releaseTime")}
            trans=p.get("transformation");values={}
            for d,x in b.items():
                if trans in ("yoy","3m_annualized_sa"):
                    q=prior(d,12 if trans=="yoy" else 3)
                    if q not in b or b[q]==0:continue
                    # Canonical CPI archive uses one-decimal rates. Compare both rounding paths;
                    # record exact historical agreement, never fit a formula to the observed series.
                    factor=float(x)/float(b[q])
                    values[d]=Decimal(str(round(100*((factor**4 if trans=="3m_annualized_sa" else factor)-1),1)))
                else:values[d]=x
            window={d:x for d,x in values.items() if min(a)<=d<=max(a)};common=set(a)&set(window);tail=sorted(d for d in values if d>max(a))
            r.update(overlap=len(common),different=sum(a[d]!=window[d] for d in common),missing_source=len(set(a)-set(window)),extra_source=len(set(window)-set(a)),prospective_new=len(tail),new_values=[{"period":d,"value":str(values[d]),"flags":flags[d]} for d in tail],status="READ_ONLY_EXACT_MATCH" if len(common)>=20 and a==window else "HISTORY_REVIEW")
        except Exception as e:r.update(status="BLOCKED_SOURCE_REVIEW",reason=str(e)[:250])
        reports.append(r)
    need(len(reports)==29,"StatCan derived cohort")
    return {"publication":False,"new_admissions":0,"statuses":dict(Counter(r["status"] for r in reports)),"rows":reports}
