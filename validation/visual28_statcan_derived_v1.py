"""StatCan transformed CPI and long daily series: bounded independent source review."""
import copy,json,re
from collections import Counter
from decimal import Decimal
from datetime import date
from concurrent.futures import ThreadPoolExecutor
from validation.visual28_guarded_append_v1 import need,digest,PAT,snapshot,SHARED_REGISTRY,verify_shared_registry
from validation.visual28_statcan_direct_bulk_v1 import fetch,coord
from validation.visual28_eurostat_direct_bulk_v1 import history,ending,format_period
PINS=[*range(87,93),*range(98,114),*range(239,246)]
def prior(d,lag):
    n=int(d[:4])*12+int(d[5:7])-1-lag
    return f"{n//12:04d}-{n%12+1:02d}"
APPROVED={x[0]:x[1:] for x in [[98,"v41690974","CPI · Alimentari YoY","Canada;Food",17,6,"yoy","2.3.0.0.0.0.0.0.0.0"],[100,"v41691056","CPI · Interessi sui mutui YoY","Canada;Mortgage interest cost",17,6,"yoy","2.85.0.0.0.0.0.0.0.0"],[102,"v41691128","CPI · Trasporti YoY","Canada;Transportation",17,6,"yoy","2.176.0.0.0.0.0.0.0.0"],[103,"v41691136","CPI · Benzina YoY","Canada;Gasoline",17,6,"yoy","2.184.0.0.0.0.0.0.0.0"],[106,"v41691206","CPI · Alcol, tabacco e cannabis YoY","Canada;Alcoholic beverages, tobacco products and recreational cannabis",17,6,"yoy","2.256.0.0.0.0.0.0.0.0"],[107,"v41691233","CPI · Esclusi alimentari ed energia YoY","Canada;All-items excluding food and energy",17,6,"yoy","2.285.0.0.0.0.0.0.0.0"],[108,"v41691239","CPI · Energia YoY","Canada;Energy",17,6,"yoy","2.288.0.0.0.0.0.0.0.0"],[109,"v41691223","CPI · Beni durevoli YoY","Canada;Durable goods",17,6,"yoy","2.275.0.0.0.0.0.0.0.0"],[110,"v41691224","CPI · Beni semidurevoli YoY","Canada;Semi-durable goods",17,6,"yoy","2.276.0.0.0.0.0.0.0.0"],[112,"v41691063","CPI · Elettricità YoY","Canada;Electricity",17,6,"yoy","2.92.0.0.0.0.0.0.0.0"],[113,"v41691065","CPI · Gas naturale YoY","Canada;Natural gas",17,6,"yoy","2.94.0.0.0.0.0.0.0.0"],[239,"v112593702","CPIX · YoY","Canada;Consumer Price Index (CPI), all-items excluding eight of the most volatile components as defined by the Bank of Canada and excluding the effect of changes in indirect taxes",17,6,"yoy","1.4.0.0.0.0.0.0.0.0"],[240,"v1675033092","CPI-XFET · YoY","Canada;Consumer Price Index (CPI), all-items excluding food, energy and the effect of indirect taxes",17,6,"yoy","1.12.0.0.0.0.0.0.0.0"],[241,"v108785713","CPI-common · YoY","Canada;Measure of core inflation based on a factor model, CPI-common (year-over-year percent change)",239,6,"published_yoy","1.1.0.0.0.0.0.0.0.0"],[242,"v112593705","CPIX · 3M annualizzato","Canada;Consumer Price Index (CPI), all-items excluding eight of the most volatile components as defined by the Bank of Canada and excluding the effect of changes in indirect taxes, seasonally adjusted",17,6,"3m_annualized_sa","1.7.0.0.0.0.0.0.0.0"],[243,"v1675033093","CPI-XFET · 3M annualizzato","Canada;Consumer Price Index (CPI), all-items excluding food, energy and the effect of indirect taxes, seasonally adjusted",17,6,"3m_annualized_sa","1.13.0.0.0.0.0.0.0.0"],[244,"v1481215115","CPI-median · 3M annualizzato","Canada;Measure of core inflation based on a weighted median approach, CPI-median (index, 198901=100)",435,6,"3m_annualized_sa","1.10.0.0.0.0.0.0.0.0"],[245,"v1481215116","CPI-trim · 3M annualizzato","Canada;Measure of core inflation based on a trimmed mean approach, CPI-trim (index, 198901=100)",435,6,"3m_annualized_sa","1.11.0.0.0.0.0.0.0.0"]]}
def review(data,cutoff,admit=None):
    entries=[(i,data["macro"]["CAD"][i]) for i in PINS if admit is None or i in APPROVED]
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
            r["revision_evidence"]=[{"period":d,"old":str(a[d]),"current":str(window[d]),"source_index":str(b[d]),"prior_index":str(b.get(prior(d,12 if trans=="yoy" else 3)))} for d in sorted(common) if a[d]!=window[d]][:50]
            if admit is not None:
                need(APPROVED[i]==[vid,s["label"],title,uc,fc,trans,mobj["coordinate"]],"WDS reviewed metadata contract")
                admit(s,values,flags,trans,r)
        except Exception as e:r.update(status="BLOCKED_SOURCE_REVIEW",reason=str(e)[:250])
        reports.append(r)
    need(len(reports)==(18 if admit is not None else 29),"StatCan derived cohort")
    return {"publication":False,"new_admissions":0,"statuses":dict(Counter(r["status"] for r in reports)),"rows":reports}

def extend(raw,candidate,cutoff):
    data=snapshot(candidate);original=copy.deepcopy(data);registry=json.loads(SHARED_REGISTRY.search(raw).group(1))
    def admit(s,values,flags,trans,r):
        if r["status"]!="READ_ONLY_EXACT_MATCH":return
        i=r["site_index"];a=history(s,"M");hi=max(a)
        need(not s.get("latest_only") and not s.get("engine_series_id"),"WDS derived context")
        need(ending(hi,"M")<=cutoff,"WDS future stored period")
        tail=sorted((d,v) for d,v in values.items() if d>hi and ending(d,"M")<=cutoff)
        if not tail:r["status"]="DIRECT_CONTRACT_MATCH_NO_TAIL";return
        need(not any(link["c"]=="CAD" and link["label"]==s["label"] and all(s.get(k)==v for k,v in link["macro_identity"].items()) for link in registry),"WDS derived linked row")
        for d,v in tail:
            needed=[d]+([prior(d,12 if trans=="yoy" else 3)] if trans in ("yoy","3m_annualized_sa") else [])
            for k in needed:
                q=flags[k];need(q["status"]==0 and q["symbol"] in (0,3,4,5,6) and isinstance(q["release"],str) and date.fromisoformat(q["release"][:10])<=cutoff,"WDS derived release/flag")
        out=copy.deepcopy(s)
        out["dates"] += [format_period(d,"M",s["last_date"]) for d,v in tail]
        out["values"] += [float(v) for d,v in tail]
        out.update(last_date=out["dates"][-1],last_value=out["values"][-1],observation_count=len(out["dates"]))
        need(history(out,"M")==a|dict(tail),"WDS derived roundtrip")
        r.update(status="DIRECT_APPEND_TESTED",added=len(tail),last_date=out["last_date"],observed_as_of=cutoff.isoformat())
        out["staging_update_receipt"]=copy.deepcopy(r);data["macro"]["CAD"][i]=out
    rows=review(data,cutoff,admit)["rows"]
    count=lambda d:sum(len(s["dates"]) for v in d["macro"].values() for s in v)
    need(count(data)-count(original)==sum(r["added"] for r in rows),"WDS derived conservation")
    need(verify_shared_registry(raw,data)==46,"WDS derived registry")
    if data!=original:
        m=PAT.search(candidate)
        payload=json.dumps(data,ensure_ascii=False,separators=(",",":"),allow_nan=False).replace("<","\\u003c").encode()
        candidate=candidate[:m.start(1)]+payload+candidate[m.end(1):]
        need(PAT.sub(b"",candidate)==PAT.sub(b"",raw) and snapshot(candidate)==data,"WDS derived HTML")
    return candidate,rows
