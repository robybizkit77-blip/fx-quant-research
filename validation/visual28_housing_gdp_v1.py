"""Resolve StatCan housing vectors from official dimensions; restore precise GDP transformations."""
import copy,json,re
from datetime import date
from collections import Counter
from decimal import Decimal
from concurrent.futures import ThreadPoolExecutor
from validation.visual28_guarded_append_v1 import need,digest,PAT,snapshot,SHARED_REGISTRY,verify_shared_registry
from validation.visual28_statcan_direct_bulk_v1 import fetch,request,coord,index
from validation.visual28_eurostat_direct_bulk_v1 import history,period,ending,format_period
def reconcile(s,f,values,r,cutoff):
    a=history(s,f);b={d:v for d,v in values.items() if min(a)<=d<=max(a)};common=set(a)&set(b)
    r.update(overlap=len(common),different=sum(a[d]!=b[d] for d in common),missing_source=len(set(a)-set(b)),extra_source=len(set(b)-set(a)),max_abs_difference=str(max((abs(a[d]-b[d]) for d in common),default=Decimal(0))),prospective_new=sum(d>max(a) and ending(d,f)<=cutoff for d in values),status="READ_ONLY_EXACT_MATCH" if len(common)>=20 and a==b else "HISTORY_REVIEW")
def observed(aobj,mobj,v,pid,coordinate,f,sc,cutoff):
    fc={"M":6,"Q":9}[f]
    for x in (aobj,mobj):
        need(int(x["vectorId"])==v and int(x["productId"])==pid and coord(x["coordinate"])==coord(coordinate),"vector/table/coordinate")
    need(int(mobj["frequencyCode"])==fc and int(mobj["scalarFactorCode"])==sc and int(mobj["terminated"])==0 and int(mobj["memberUomCode"])==81,"live frequency/unit/scale")
    out={}
    for x in aobj["vectorDataPoint"]:
        if x.get("value") is None:continue
        d=period(x["refPer"],f);q=Decimal(str(x["value"]))
        need(int(x["frequencyCode"])==fc and int(x["scalarFactorCode"])==sc and int(x.get("securityLevelCode",0))==0 and q.is_finite() and d not in out,"observation identity")
        if ending(d,f)<=cutoff:out[d]=q
    return out
def housing(data,cutoff,pid,indices,admit=None):
    entries=[(i,data["macro"]["CAD"][i]) for i in indices];specs={};error=None
    try:
        docs,ch=request("getCubeMetadata",[{"productId":pid}]);obj=docs[0]["object"];need(int(obj["productId"])==pid,"cube identity")
        dimensions=obj.get("dimension",obj.get("dimensions",[]));need(len(dimensions)==(5 if pid==34100292 else 4),"cube dimension inventory")
        for i,s in entries:
            p=s["current_vintage_provenance"];a=p["dimensions"];need(p["status"]=="OFFICIAL_ARCHIVE_IMPORTED" and p["dimension_key"]==s["source_series_id"] and digest(p["file_sha256"]) and a["GEO"]=="Canada" and a["UOM"]=="Dollars" and s["frequency"]=="monthly","archived housing identity")
            codes=[];names=[]
            for x in sorted(dimensions,key=lambda x:int(x["dimensionPositionId"])):
                name=x["dimensionNameEn"];members=x.get("member",x.get("members",[]))
                target={"Geography":a["GEO"],"Type of building":a["Type of structure"],"Type of structure":a["Type of structure"],"Type of work":a["Type of work"],"Seasonal adjustment, value type":a["Adjustment"],"Investment Value":a["Adjustment"]}.get(name)
                if name=="Variables":
                    hits=[m for m in members if m.get("memberNameEn") in ("Value of building permits","Value of permits","Value","Value of building permits issued")]
                else:hits=[m for m in members if m.get("memberNameEn")==target]
                need(len(hits)==1,"cube dimension "+name+" "+str(target)+" available "+str([m.get("memberNameEn") for m in members][:12]))
                codes.append(str(hits[0]["memberId"]));names.append(hits[0]["memberNameEn"])
            coordinate=".".join(codes+["0"]*(10-len(codes)));specs[i]=(coordinate,names)
        query=[{"productId":pid,"coordinate":x[0]} for x in specs.values()]
        meta,mh=request("getSeriesInfoFromCubePidCoord",query);bycoord={coord(x["coordinate"]):x for x in index(meta).values()}
        tasks=[]
        for i,s in entries:
            co,names=specs[i];x=bycoord[coord(co)];tasks.append((int(x["vectorId"]),len(s["dates"])+90))
        fetched={}
        for start in range(0,len(tasks),5):fetched.update(fetch(tasks[start:start+5]))
    except Exception as e:error=str(e)[:350]
    reports=[]
    for i,s in entries:
        r={"currency":"CAD","site_index":i,"label":s["label"],"source_series_id":s["source_series_id"],"added":0}
        try:
            need(error is None,error or "housing unavailable");co,names=specs[i];v=int(bycoord[coord(co)]["vectorId"])
            aobj,mobj,h,mh,err=fetched[v];need(err is None,err or "WDS unavailable")
            sc=3 if pid==34100292 else 0
            need(s["unit"]==("Milioni CAD correnti, SA" if sc==3 else "Milioni CAD correnti, NSA"),"housing site unit")
            title=mobj.get("SeriesTitleEn") or mobj.get("seriesTitleEn")
            need(title==";".join(names),"housing exact title "+str(title))
            raw=observed(aobj,mobj,v,pid,co,"M",sc,cutoff)
            factor=Decimal("0.001" if sc==3 else "0.000001");values={d:x*factor for d,x in raw.items()}
            r.update(vector="v"+str(v),coordinate=co,title=title,source_sha256=h,metadata_sha256=mh,cube_metadata_sha256=ch,conversion=str(factor),first_release_PIT_certified=False)
            reconcile(s,"M",values,r,cutoff)
            if admit is not None:admit(s,"M",values,aobj,r)
        except Exception as e:r.update(status="BLOCKED_SOURCE_REVIEW",reason=str(e)[:350])
        reports.append(r)
    return reports
def gdp(data,cutoff,admit=None):
    entries=[(i,data["macro"]["CAD"][i]) for i in (27,28,30)]
    fetched=fetch([(62305752,max(len(s["dates"]) for _,s in entries)+90),(62305732,180)])
    reports=[]
    for i,s in entries:
        r={"currency":"CAD","site_index":i,"label":s["label"],"added":0}
        try:
            p=s["current_vintage_provenance"];v=62305732 if i==30 else 62305752
            need(p["vector"]=="v"+str(v) and digest(p["sha256"]) and p["archive"]=="36100104-eng.zip","GDP archive identity")
            aobj,mobj,h,mh,e=fetched[v];need(e is None,e or "WDS unavailable")
            title=mobj.get("SeriesTitleEn") or mobj.get("seriesTitleEn")
            need(title=="Canada;Chained (2017) dollars;Seasonally adjusted at annual rates;"+("Gross fixed capital formation" if i==30 else "Gross domestic product at market prices"),"GDP title")
            raw=observed(aobj,mobj,v,36100104,mobj["coordinate"],"Q",6,cutoff);values={}
            for d,x in raw.items():
                if i==27:values[d]=x/4;continue
                n=int(d[:4])*4+int(d[-1])-2;prev=f"{n//4}-Q{n%4+1}"
                if prev in raw and raw[prev]!=0:values[d]=Decimal(str(round(100*(float(x)/float(raw[prev])-1),9)))
            r.update(vector=p["vector"],title=title,coordinate=mobj["coordinate"],source_sha256=h,metadata_sha256=mh,transformation="quarter_level_SAAR_divide_4" if i==27 else "qoq_9_decimals",first_release_PIT_certified=False)
            reconcile(s,"Q",values,r,cutoff)
            if admit is not None:admit(s,"Q",values,aobj,r)
        except Exception as e:r.update(status="BLOCKED_SOURCE_REVIEW",reason=str(e)[:350])
        reports.append(r)
    return reports
def review(data,cutoff):
    jobs=[lambda:housing(data,cutoff,34100292,range(211,219)),lambda:housing(data,cutoff,34100293,range(219,228)),lambda:gdp(data,cutoff)]
    with ThreadPoolExecutor(max_workers=3) as pool:groups=list(pool.map(lambda f:f(),jobs))
    rows=[r for g in groups for r in g];need(len(rows)==20,"housing GDP inventory")
    return {"publication":False,"new_admissions":0,"statuses":dict(Counter(r["status"] for r in rows)),"rows":rows}

def extend(raw,candidate,cutoff):
    data=snapshot(candidate);original=copy.deepcopy(data);registry=json.loads(SHARED_REGISTRY.search(raw).group(1))
    def admit(s,f,values,aobj,r):
        if r["status"]!="READ_ONLY_EXACT_MATCH":return
        i=r["site_index"];a=history(s,f);hi=max(a)
        need(not s.get("latest_only") and ending(hi,f)<=cutoff,"WDS period/row")
        tail={d:v for d,v in values.items() if d>hi and ending(d,f)<=cutoff}
        if not tail:r["status"]="DIRECT_CONTRACT_MATCH_NO_TAIL";return
        need(not s.get("engine_series_id") and not any(link["c"]=="CAD" and link["label"]==s["label"] and all(s.get(k)==v for k,v in link["macro_identity"].items()) for link in registry),"linked series requires dependency contract")
        flags={period(x["refPer"],f):x for x in aobj["vectorDataPoint"] if x.get("value") is not None}
        for d in tail:
            required=[d]
            if i in (28,30):
                n=int(d[:4])*4+int(d[-1])-2;required.append(f"{n//4}-Q{n%4+1}")
            for k in required:
                q=flags[k];need(q["statusCode"]==0 and q["symbolCode"] in (0,3,4,5,6) and isinstance(q.get("releaseTime"),str) and date.fromisoformat(q["releaseTime"][:10])<=cutoff,"release/flag")
        out=copy.deepcopy(s);keys=sorted(tail)
        out["dates"] += [format_period(d,f,s["last_date"]) for d in keys]
        out["values"] += [float(tail[d]) for d in keys]
        out.update(last_date=out["dates"][-1],last_value=out["values"][-1],observation_count=len(out["dates"]))
        need(history(out,f)==a|tail,"WDS roundtrip")
        r.update(status="DIRECT_APPEND_TESTED",added=len(keys),last_date=out["last_date"],observed_as_of=cutoff.isoformat(),first_release_PIT_certified=False)
        out["staging_update_receipt"]=copy.deepcopy(r);data["macro"]["CAD"][i]=out
    rows=housing(data,cutoff,34100292,range(211,219),admit)+housing(data,cutoff,34100293,range(219,228),admit)+gdp(data,cutoff,admit)
    count=lambda d:sum(len(s["dates"]) for v in d["macro"].values() for s in v)
    need(len(rows)==20 and count(data)-count(original)==sum(r["added"] for r in rows),"WDS housing/GDP conservation")
    need(verify_shared_registry(raw,data)==46,"WDS registry")
    if data!=original:
        m=PAT.search(candidate)
        payload=json.dumps(data,ensure_ascii=False,separators=(",",":"),allow_nan=False).replace("<","\\u003c").encode()
        candidate=candidate[:m.start(1)]+payload+candidate[m.end(1):]
        need(PAT.sub(b"",candidate)==PAT.sub(b"",raw) and snapshot(candidate)==data,"WDS HTML integrity")
    return candidate,rows
