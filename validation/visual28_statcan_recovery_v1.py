"""Recover Canadian daily full histories and exact decimal CPI ties. Read-only."""
import copy,json,csv,io,zipfile,urllib.request,urllib.parse,hashlib
from collections import Counter
from decimal import Decimal,ROUND_HALF_UP,localcontext
from datetime import date
from concurrent.futures import ThreadPoolExecutor
from validation.visual28_guarded_append_v1 import need,digest,PAT,snapshot,SHARED_REGISTRY,verify_shared_registry
from validation.visual28_statcan_direct_bulk_v1 import fetch,coord
from validation.visual28_statcan_derived_v1 import prior
from validation.visual28_eurostat_direct_bulk_v1 import history,ending,format_period
URL="https://www150.statcan.gc.ca/n1/tbl/csv/10100139-eng.zip"
DAILY=range(87,93)
CPI=[99,101,104,105,111]
def daily(data,cutoff,admit=None):
    entries=[(i,data["macro"]["CAD"][i]) for i in DAILY]
    ids={s["source_series_id"] for _,s in entries}
    values={v:{} for v in ids};flags={v:{} for v in ids}
    try:
        req=urllib.request.Request(URL,headers={"User-Agent":"FX Quant Research validation/1.0"})
        with urllib.request.urlopen(req,timeout=60) as f:
            u=urllib.parse.urlparse(f.url);need(f.status==200 and u.scheme=="https" and u.hostname=="www150.statcan.gc.ca","StatCan archive host")
            raw=f.read(80_000_001)
        need(len(raw)<=80_000_000,"StatCan archive size")
        h=hashlib.sha256(raw).hexdigest()
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            files=[x for x in z.infolist() if x.filename.split("/")[-1]=="10100139.csv"]
            need(len(files)==1 and files[0].file_size<=500_000_000,"StatCan archive member")
            with z.open(files[0]) as f:
                reader=csv.DictReader(io.TextIOWrapper(f,encoding="utf-8-sig"))
                need(set(["REF_DATE","GEO","Financial market statistics","UOM","SCALAR_FACTOR","VECTOR","VALUE","STATUS","SYMBOL"])<=set(reader.fieldnames),"StatCan archive headers")
                definitions={s["source_series_id"]:s["current_vintage_provenance"]["dimensions"] for _,s in entries}
                for x in reader:
                    vid=x["VECTOR"]
                    if vid not in ids or not x["VALUE"]:continue
                    need(all(x.get(k)==v for k,v in definitions[vid].items()),"StatCan source dimensions")
                    d=x["REF_DATE"];q=Decimal(x["VALUE"]);need(date.fromisoformat(d)<=cutoff and q.is_finite() and d not in values[vid],"StatCan observation identity")
                    values[vid][d]=q;flags[vid][d]={"status":x["STATUS"],"symbol":x["SYMBOL"]}
        err=None
    except Exception as e:err=str(e)[:250]
    reports=[]
    for i,s in entries:
        vid=s["source_series_id"];r={"currency":"CAD","site_index":i,"vector":vid,"label":s["label"],"added":0}
        try:
            need(err is None,err or "StatCan archive unavailable")
            p=s["current_vintage_provenance"];need(p["source_file"]=="10100139-eng(1).zip" and p["dimension_key"]==vid and digest(p["file_sha256"]) and s["unit"]=="%","StatCan archived identity")
            a=dict(zip(s["dates"],map(lambda v:Decimal(str(v)),s["values"])));b=values[vid]
            need(len(a)==s["observation_count"] and bool(b),"StatCan inventory")
            window={d:v for d,v in b.items() if min(a)<=d<=max(a)};common=set(a)&set(window);tail=sorted(d for d in b if d>max(a))
            r.update(source_sha256=h,source_url=URL,overlap=len(common),different=sum(a[d]!=window[d] for d in common),missing_source=len(set(a)-set(window)),extra_source=len(set(window)-set(a)),prospective_new=len(tail),new_values=[{"period":d,"value":str(b[d]),"flags":flags[vid][d]} for d in tail],status="READ_ONLY_EXACT_MATCH" if len(common)>=20 and a==window else "HISTORY_REVIEW")
            if admit is not None:admit(s,b,flags[vid],"D",r)
        except Exception as e:r.update(status="BLOCKED_SOURCE_REVIEW",reason=str(e)[:250])
        reports.append(r)
    return reports
def cpi(data,cutoff,admit=None,rounding=ROUND_HALF_UP,indices=None):
    need(indices is None or admit is None,"diagnostic selection only")
    need(rounding==ROUND_HALF_UP or admit is None,"alternative rounding diagnostic only")
    entries=[(i,data["macro"]["CAD"][i]) for i in (CPI if indices is None else indices) if admit is None or i in (99,111)]
    fetched=fetch([(int(s["source_series_id"][1:]),len(s["dates"])+60) for _,s in entries])
    reports=[]
    for i,s in entries:
        vid=s["source_series_id"];v=int(vid[1:]);p=s["current_vintage_provenance"];dim=p["dimensions"]
        r={"currency":"CAD","site_index":i,"vector":vid,"label":s["label"],"added":0}
        try:
            aobj,mobj,h,mh,error=fetched[v];need(error is None,error or "WDS unavailable")
            need(p["transformation"]=="yoy" and p["dimension_key"]==vid and digest(p["file_sha256"]) and s["unit"]=="% YoY","CPI pinned identity")
            for x in (aobj,mobj):need(int(x["vectorId"])==v and int(x["productId"])==18100004 and coord(x["coordinate"])==coord(dim["COORDINATE"]),"CPI source identity")
            need(int(mobj["frequencyCode"])==6 and int(mobj["memberUomCode"])==17 and int(mobj["scalarFactorCode"])==0 and int(mobj["terminated"])==0,"CPI metadata")
            title=mobj.get("SeriesTitleEn") or mobj.get("seriesTitleEn")
            need(title=="Canada;"+dim["Products and product groups"],"CPI exact title")
            b={};flags={}
            for x in aobj["vectorDataPoint"]:
                if x.get("value") is None:continue
                d=x["refPer"][:7];q=Decimal(str(x["value"]));need(q.is_finite() and d not in b and int(x["frequencyCode"])==6 and int(x["scalarFactorCode"])==0 and int(x.get("securityLevelCode",0))==0,"CPI observation")
                if ending(d,"M")<=cutoff:
                    b[d]=q;flags[d]={"status":x.get("statusCode"),"symbol":x.get("symbolCode"),"release":x.get("releaseTime")}
            a=history(s,"M");values={}
            for d,x in b.items():
                prev=b.get(prior(d,12))
                if prev is None or prev==0:continue
                with localcontext() as ctx:
                    ctx.prec=40
                    # Compute rate from exact decimal difference before division.
                    values[d]=((x-prev)*100/prev).quantize(Decimal("0.1"),rounding=rounding)
            window={d:v for d,v in values.items() if min(a)<=d<=max(a)};common=set(a)&set(window);tail=sorted(d for d in values if d>max(a))
            r.update(source_sha256=h,metadata_sha256=mh,title=title,coordinate=mobj["coordinate"],rounding="decimal "+str(rounding),overlap=len(common),different=sum(a[d]!=window[d] for d in common),missing_source=len(set(a)-set(window)),extra_source=len(set(window)-set(a)),prospective_new=len(tail),revision_evidence=[{"period":d,"old":str(a[d]),"current":str(window[d])} for d in sorted(common) if a[d]!=window[d]][:50],status="READ_ONLY_EXACT_MATCH" if len(common)>=20 and a==window else "HISTORY_REVIEW")
            if admit is not None:admit(s,values,flags,"M",r)
        except Exception as e:r.update(status="BLOCKED_SOURCE_REVIEW",reason=str(e)[:250])
        reports.append(r)
    return reports
def review(data,cutoff):
    with ThreadPoolExecutor(max_workers=2) as pool:
        groups=list(pool.map(lambda f:f(data,cutoff),(daily,cpi)))
    rows=[r for group in groups for r in group];need(len(rows)==11,"StatCan recovery inventory")
    return {"publication":False,"new_admissions":0,"statuses":dict(Counter(r["status"] for r in rows)),"rows":rows}

def extend(raw,candidate,cutoff):
    data=snapshot(candidate);original=copy.deepcopy(data);registry=json.loads(SHARED_REGISTRY.search(raw).group(1))
    def admit(s,values,flags,f,r):
        if r["status"]!="READ_ONLY_EXACT_MATCH":return
        i=r["site_index"]
        need(not s.get("latest_only") and not s.get("engine_series_id"),"recovery context")
        def hist(row):
            if f=="D":
                ds=row["dates"];vs=row["values"]
                need(len(ds)==len(vs)==row["observation_count"] and ds==sorted(set(ds)),"daily dates")
                return dict(zip(ds,map(lambda v:Decimal(str(v)),vs)))
            return history(row,"M")
        a=hist(s);hi=max(a)
        end=lambda d:date.fromisoformat(d) if f=="D" else ending(d,"M")
        need(end(hi)<=cutoff,"future stored period")
        tail=sorted((d,v) for d,v in values.items() if d>hi and end(d)<=cutoff)
        if not tail:r["status"]="DIRECT_CONTRACT_MATCH_NO_TAIL";return
        need(not any(link["c"]=="CAD" and link["label"]==s["label"] and all(s.get(k)==v for k,v in link["macro_identity"].items()) for link in registry),"linked series requires dependency contract")
        for d,v in tail:
            if f=="D":
                need(flags[d]["status"]=="" and flags[d]["symbol"]=="","daily official flag")
            else:
                for k in (d,prior(d,12)):
                    q=flags[k];need(q["status"]==0 and q["symbol"] in (0,3,4,5,6) and isinstance(q["release"],str) and date.fromisoformat(q["release"][:10])<=cutoff,"monthly release/flag")
        out=copy.deepcopy(s)
        out["dates"] += [d if f=="D" else format_period(d,"M",s["last_date"]) for d,v in tail]
        out["values"] += [float(v) for d,v in tail]
        out.update(last_date=out["dates"][-1],last_value=out["values"][-1],observation_count=len(out["dates"]))
        need(hist(out)==a|dict(tail),"recovery roundtrip")
        r.update(status="DIRECT_APPEND_TESTED",added=len(tail),last_date=out["last_date"],observed_as_of=cutoff.isoformat(),first_release_PIT_certified=False)
        out["staging_update_receipt"]=copy.deepcopy(r);data["macro"]["CAD"][i]=out
    # Mutations remain sequential; source diagnostics use parallel read-only retrieval.
    rows=daily(data,cutoff,admit)+cpi(data,cutoff,admit)
    count=lambda d:sum(len(s["dates"]) for v in d["macro"].values() for s in v)
    need(len(rows)==8 and count(data)-count(original)==sum(r["added"] for r in rows),"recovery conservation")
    need(verify_shared_registry(raw,data)==46,"recovery registry")
    if data!=original:
        m=PAT.search(candidate)
        payload=json.dumps(data,ensure_ascii=False,separators=(",",":"),allow_nan=False).replace("<","\\u003c").encode()
        candidate=candidate[:m.start(1)]+payload+candidate[m.end(1):]
        need(PAT.sub(b"",candidate)==PAT.sub(b"",raw) and snapshot(candidate)==data,"recovery HTML")
    return candidate,rows
