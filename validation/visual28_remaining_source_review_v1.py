"""Read-only remaining StatCan source review; exact IDs, no admissions."""
import copy,json
from datetime import date
from collections import Counter
from decimal import Decimal
from concurrent.futures import ThreadPoolExecutor
from validation.visual28_guarded_append_v1 import need,digest,PAT,snapshot,SHARED_REGISTRY,verify_shared_registry
from validation.visual28_statcan_direct_bulk_v1 import fetch,contract,check,units,request,coord
from validation.visual28_eurostat_direct_bulk_v1 import history,period,ending,format_period
from validation.visual28_statcan_derived_v1 import prior
LABOUR=[138,139,142,143,144,146,147,149,150]
MANUAL={0:("v65201210",36100434,"level",1),4:("v108785714",18100256,"level",1),5:("v108785715",18100256,"level",1),24:("v1675217265",34100292,"level",1),25:("v52300157",34100158,"level",1000),27:("v62305752",36100104,"level",1),28:("v62305752",36100104,"qoq",1),30:("v62305732",36100104,"qoq",1),40:("v800913",16100047,"level","0.001"),41:("v803189",16100047,"level","0.001"),42:("v41691222",18100004,"yoy",1),44:("v62305981",36100112,"level",1),45:("v62305984",36100112,"level",1)}
APPROVED={x[0]:x[1:] for x in [[0,"v65201210","PIL reale mensile","Canada;Seasonally adjusted at annual rates;Chained (2017) dollars;All industries",81,6,"1.1.1.1.0.0.0.0.0.0","level","1"],[4,"v108785714","CPI median","Canada;Measure of core inflation based on a weighted median approach, CPI-median (year-over-year percent change)",239,0,"1.2.0.0.0.0.0.0.0.0","level","1"],[5,"v108785715","CPI trim","Canada;Measure of core inflation based on a trimmed mean approach, CPI-trim (year-over-year percent change)",239,0,"1.3.0.0.0.0.0.0.0.0","level","1"],[24,"v1675217265","Permessi residenziali · abitazioni autorizzate","Canada;Total residential;Types of work, total;Number of dwelling-units created;Seasonally adjusted, current",223,0,"1.4.1.2.2.0.0.0.0.0","level","1"],[25,"v52300157","Cantieri residenziali · SAAR","Canada",300,3,"1.0.0.0.0.0.0.0.0.0","level","1000"],[40,"v800913","Nuovi ordinativi manifatturieri","Canada;New orders, estimated values of orders received during month;Seasonally adjusted;Manufacturing",81,3,"1.2.2.1.0.0.0.0.0.0","level","0.001"],[41,"v803189","Ordinativi manifatturieri inevasi","Canada;Unfilled orders, estimated values of orders at end of month;Seasonally adjusted;Manufacturing",81,3,"1.3.2.1.0.0.0.0.0.0","level","0.001"],[42,"v41691222","CPI beni YoY","Canada;Goods",17,0,"2.274.0.0.0.0.0.0.0.0","yoy","1"],[44,"v62305981","Reddito disponibile famiglie nominale","Canada;Seasonally adjusted at annual rates;Household disposable income",81,6,"1.1.30.0.0.0.0.0.0.0","level","1"],[45,"v62305984","Tasso di risparmio famiglie","Canada;Seasonally adjusted at annual rates;Household saving rate",239,0,"1.1.33.0.0.0.0.0.0.0","level","1"]]}
def vectors(data,cutoff,admit=None):
    entries=[(i,data["macro"]["CAD"][i]) for i in LABOUR+list(MANUAL) if admit is None or i in LABOUR or i in APPROVED];ids={}
    for i,s in entries:
        v=int((s["source_series_id"] if i in LABOUR else MANUAL[i][0])[1:])
        ids[v]=max(ids.get(v,0),len(s["dates"])+160)
    tasks=list(ids.items());groups=[tasks[i:i+7] for i in range(0,len(tasks),7)]
    fetched={}
    with ThreadPoolExecutor(max_workers=3) as pool:
        for g in pool.map(fetch,groups):fetched.update(g)
    unitnames,uh=units();reports=[]
    for i,s in entries:
        r={"currency":"CAD","site_index":i,"label":s["label"],"added":0}
        try:
            if i in LABOUR:
                spec=contract(s);aobj,mobj,h,mh,err=fetched[spec[0]]
                need(err is None,err or "WDS unavailable")
                a,b,tail,flags,detail=check(s,spec,aobj,mobj,unitnames,cutoff)
                r.update(detail,source_sha256=h,metadata_sha256=mh,vector=s["source_series_id"])
                r["status"]="READ_ONLY_EXACT_MATCH" if len(a)>=20 and a==b else "HISTORY_REVIEW"
                if admit is not None:admit(s,spec[2],dict(tail),flags,"level",r)
            else:
                vid,pid,trans,factor=MANUAL[i];v=int(vid[1:]);p=s["current_vintage_provenance"]
                need((p.get("vector")==vid or p.get("dimension_key")==vid) and digest(p.get("sha256") or p.get("archive_sha256") or p.get("file_sha256")),"manual vector archive")
                aobj,mobj,h,mh,err=fetched[v];need(err is None,err or "WDS unavailable")
                need(aobj and mobj,"WDS vector missing")
                for x in (aobj,mobj):need(int(x["vectorId"])==v and int(x["productId"])==pid,"WDS vector/table")
                need(coord(aobj["coordinate"])==coord(mobj["coordinate"]) and int(mobj["terminated"])==0,"WDS coordinate/active")
                title=mobj.get("SeriesTitleEn") or mobj.get("seriesTitleEn")
                f={"monthly":"M","quarterly":"Q"}[s["frequency"]];fc={"M":6,"Q":9}[f];sc=int(mobj["scalarFactorCode"])
                need(int(mobj["frequencyCode"])==fc and bool(title),"WDS frequency/title")
                raw={};flags={}
                for x in aobj["vectorDataPoint"]:
                    if x.get("value") is None:continue
                    d=period(x["refPer"],f);q=Decimal(str(x["value"]));need(int(x["frequencyCode"])==fc and int(x["scalarFactorCode"])==sc and int(x.get("securityLevelCode",0))==0 and q.is_finite() and d not in raw,"WDS observation identity")
                    if ending(d,f)<=cutoff:raw[d]=q;flags[d]={"status":x.get("statusCode"),"symbol":x.get("symbolCode"),"release":x.get("releaseTime")}
                values={}
                for d,q in raw.items():
                    if trans=="level":values[d]=q*Decimal(str(factor));continue
                    if trans=="yoy":prev=prior(d,12)
                    else:
                        n=int(d[:4])*4+int(d[-1])-2;prev=f"{n//4}-Q{n%4+1}"
                    if prev in raw and raw[prev]!=0:values[d]=Decimal(str(round(100*(float(q)/float(raw[prev])-1),1)))
                a=history(s,f);b={d:q for d,q in values.items() if min(a)<=d<=max(a)};common=set(a)&set(b)
                diff=[d for d in common if a[d]!=b[d]];tail=[d for d in sorted(values) if d>max(a)]
                r.update(vector=vid,product=pid,title=title,unit_code=int(mobj["memberUomCode"]),scale=sc,coordinate=mobj["coordinate"],source_sha256=h,metadata_sha256=mh,transformation=trans,factor=str(factor),overlap=len(common),different=len(diff),missing_source=len(set(a)-set(b)),extra_source=len(set(b)-set(a)),prospective_new=len(tail),max_abs_difference=str(max((abs(a[d]-b[d]) for d in common),default=Decimal(0))),new_values=[{"period":d,"value":str(values[d]),"flags":flags[d]} for d in tail],status="READ_ONLY_EXACT_MATCH_METADATA_REVIEW" if len(common)>=20 and a==b else "HISTORY_REVIEW")
                if admit is not None:
                    need(APPROVED[i]==[vid,s["label"],title,int(mobj["memberUomCode"]),sc,mobj["coordinate"],trans,str(factor)],"reviewed live metadata")
                    r["status"]="READ_ONLY_EXACT_MATCH" if r["status"]=="READ_ONLY_EXACT_MATCH_METADATA_REVIEW" else r["status"]
                    admit(s,f,{d:values[d] for d in tail},flags,trans,r)
        except Exception as e:r.update(status="BLOCKED_SOURCE_REVIEW",reason=str(e)[:250])
        reports.append(r)
    return reports
def housing_metadata(data,cutoff):
    rows=[]
    for pid,indices in ((34100292,range(211,219)),(34100293,range(219,228))):
        try:
            doc,h=request("getCubeMetadata",[{"productId":pid}])
            obj=doc[0]["object"];need(int(obj["productId"])==pid,"WDS cube identity")
            dims=[]
            for x in obj.get("dimension",obj.get("dimensions",[])):
                members=x.get("member",x.get("members",[]))
                dims.append({"position":x.get("dimensionPositionId"),"name":x.get("dimensionNameEn"),"members":[{"id":m.get("memberId"),"name":m.get("memberNameEn")} for m in members if m.get("memberNameEn") in {v for i in indices for v in data["macro"]["CAD"][i]["current_vintage_provenance"]["dimensions"].values()}]})
            print("VISUAL28_STATCAN_CUBE_METADATA",json.dumps({"product":pid,"sha256":h,"dimensions":dims},ensure_ascii=False),flush=True)
            selected={}
            for i in indices:
                s=data["macro"]["CAD"][i];p=s["current_vintage_provenance"];arch=p["dimensions"]
                codes=[]
                for x in obj.get("dimension",obj.get("dimensions",[])):
                    name=x.get("dimensionNameEn");members=x.get("member",x.get("members",[]))
                    target=arch.get(name)
                    if name=="Variables" and target is None:
                        hits=[m for m in members if m.get("memberNameEn") in ("Value of building permits","Value of permits","Value")]
                    else:hits=[m for m in members if m.get("memberNameEn")==target]
                    need(len(hits)==1,"cube dimension "+str(name)+" target "+str(target)+" available "+str([m.get("memberNameEn") for m in members][:12]))
                    codes.append(str(hits[0]["memberId"]))
                coordinate=".".join(codes+["0"]*(10-len(codes)))
                selected[i]={"productId":pid,"coordinate":coordinate}
            for i,q in selected.items():
                try:
                    d,dh=request("getSeriesInfoFromCubePidCoord",[q])
                    print("VISUAL28_HOUSING_COORDINATE",json.dumps({"site_index":i,"query":q,"response":d,"sha256":dh},ensure_ascii=False),flush=True)
                except Exception as e:print("VISUAL28_HOUSING_COORDINATE_ERROR",i,str(e)[:250],flush=True)
            err=None
        except Exception as e:err=str(e)[:250]
        for i in indices:
            s=data["macro"]["CAD"][i];rows.append({"currency":"CAD","site_index":i,"label":s["label"],"source_series_id":s["source_series_id"],"added":0,"status":"METADATA_REVIEW" if err is None else "BLOCKED_SOURCE_REVIEW","reason":err or "Official dimension-to-vector mapping pending"})
    return rows
def review(data,cutoff):
    with ThreadPoolExecutor(max_workers=2) as pool:groups=list(pool.map(lambda f:f(data,cutoff),(vectors,housing_metadata)))
    rows=[r for g in groups for r in g];need(len(rows)==39,"remaining StatCan cohort")
    return {"publication":False,"new_admissions":0,"statuses":dict(Counter(r["status"] for r in rows)),"rows":rows}

def extend(raw,candidate,cutoff):
    data=snapshot(candidate);original=copy.deepcopy(data);registry=json.loads(SHARED_REGISTRY.search(raw).group(1))
    def admit(s,f,tail,flags,trans,r):
        if r["status"]!="READ_ONLY_EXACT_MATCH":return
        i=r["site_index"];a=history(s,f);hi=max(a)
        need(not s.get("latest_only") and ending(hi,f)<=cutoff,"WDS period/row")
        if not tail:r["status"]="DIRECT_CONTRACT_MATCH_NO_TAIL";return
        need(not s.get("engine_series_id") and not any(link["c"]=="CAD" and link["label"]==s["label"] and all(s.get(k)==v for k,v in link["macro_identity"].items()) for link in registry),"linked series requires dependency contract")
        for d in tail:
            need(d>hi and ending(d,f)<=cutoff,"tail date")
            for k in [d]+([prior(d,12)] if trans=="yoy" else []):
                q=flags[k];need(q["status"]==0 and q["symbol"] in (0,3,4,5,6) and isinstance(q["release"],str) and date.fromisoformat(q["release"][:10])<=cutoff,"release/flag")
        out=copy.deepcopy(s);keys=sorted(tail)
        out["dates"] += [format_period(d,f,s["last_date"]) for d in keys]
        out["values"] += [float(tail[d]) for d in keys]
        out.update(last_date=out["dates"][-1],last_value=out["values"][-1],observation_count=len(out["dates"]))
        need(history(out,f)==a|tail,"WDS roundtrip")
        r.update(status="DIRECT_APPEND_TESTED",added=len(keys),last_date=out["last_date"],first_release_PIT_certified=False)
        out["staging_update_receipt"]=copy.deepcopy(r);data["macro"]["CAD"][i]=out
    rows=vectors(data,cutoff,admit)
    count=lambda d:sum(len(s["dates"]) for v in d["macro"].values() for s in v)
    need(len(rows)==19 and count(data)-count(original)==sum(r["added"] for r in rows),"WDS remaining conservation")
    need(verify_shared_registry(raw,data)==46,"WDS registry")
    if data!=original:
        m=PAT.search(candidate)
        payload=json.dumps(data,ensure_ascii=False,separators=(",",":"),allow_nan=False).replace("<","\\u003c").encode()
        candidate=candidate[:m.start(1)]+payload+candidate[m.end(1):]
        need(PAT.sub(b"",candidate)==PAT.sub(b"",raw) and snapshot(candidate)==data,"WDS HTML integrity")
    return candidate,rows
