"""Read-only remaining StatCan source review; exact IDs, no admissions."""
import json
from collections import Counter
from decimal import Decimal
from concurrent.futures import ThreadPoolExecutor
from validation.visual28_guarded_append_v1 import need,digest
from validation.visual28_statcan_direct_bulk_v1 import fetch,contract,check,units,request,coord
from validation.visual28_eurostat_direct_bulk_v1 import history,period,ending
from validation.visual28_statcan_derived_v1 import prior
LABOUR=[138,139,142,143,144,146,147,149,150]
MANUAL={0:("v65201210",36100434,"level",1),4:("v108785714",18100256,"level",1),5:("v108785715",18100256,"level",1),24:("v1675217265",34100292,"level",1),25:("v52300157",34100158,"level",1000),27:("v62305752",36100104,"level",1),28:("v62305752",36100104,"qoq",1),30:("v62305732",36100104,"qoq",1),40:("v800913",16100047,"level","0.001"),41:("v803189",16100047,"level","0.001"),42:("v41691222",18100004,"yoy",1),44:("v62305981",36100112,"level",1),45:("v62305984",36100112,"level",1)}
def vectors(data,cutoff):
    entries=[(i,data["macro"]["CAD"][i]) for i in LABOUR+list(MANUAL)];ids={}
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
            err=None
        except Exception as e:err=str(e)[:250]
        for i in indices:
            s=data["macro"]["CAD"][i];rows.append({"currency":"CAD","site_index":i,"label":s["label"],"source_series_id":s["source_series_id"],"added":0,"status":"METADATA_REVIEW" if err is None else "BLOCKED_SOURCE_REVIEW","reason":err or "Official dimension-to-vector mapping pending"})
    return rows
def review(data,cutoff):
    with ThreadPoolExecutor(max_workers=2) as pool:groups=list(pool.map(lambda f:f(data,cutoff),(vectors,housing_metadata)))
    rows=[r for g in groups for r in g];need(len(rows)==39,"remaining StatCan cohort")
    return {"publication":False,"new_admissions":0,"statuses":dict(Counter(r["status"] for r in rows)),"rows":rows}
