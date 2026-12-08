"""StatCan WDS bulk connector, exact archive identities and immutable histories."""
import copy,json,re,urllib.request,urllib.parse,urllib.error,calendar,time,threading
from email.utils import parsedate_to_datetime
from datetime import date
from decimal import Decimal
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from validation.visual28_guarded_append_v1 import PAT,need,sha,snapshot,verify_shared_registry,SHARED_REGISTRY,digest
from validation.visual28_eurostat_direct_bulk_v1 import history,period,ending,format_period
BASE="https://www150.statcan.gc.ca/t1/wds/rest/"
FREQ={"monthly":("M",6),"quarterly":("Q",9)}
SCALE={"units":0,"thousands":3,"millions":6}
# Documented WDS code sets; additional units resolved from live code set.
FALLBACK={81:"Dollars",239:"Percent",270:"Ratio",223:"Number",152:"Hours",17:"2002=100"}
# One official WDS request at a time per process; honour publisher Retry-After.
# No rotation of endpoints, no fallback to previously certified values.
_WDS_LOCK=threading.Lock()
_WDS_NEXT=0.0
_WDS_COOLDOWN=0.0
def retry_delay(value,attempt,now=None):
    if value is None:return (5,15,30)[min(attempt,2)]
    try:
        try:seconds=float(value)
        except ValueError:seconds=parsedate_to_datetime(value).timestamp()-(time.time() if now is None else now)
        if not (0<=seconds<1e9):return 5 if seconds<0 else None
        return max(1,seconds) if seconds<=45 else None
    except (ValueError,TypeError,OverflowError):return None
def request(method,body=None):
    global _WDS_NEXT,_WDS_COOLDOWN
    url=BASE+method
    req=urllib.request.Request(url,data=json.dumps(body).encode() if body is not None else None,headers={"User-Agent":"FX Quant Research validation/1.0","Accept":"application/json","Content-Type":"application/json"})
    with _WDS_LOCK:
        for attempt in range(3):
            now=time.monotonic()
            if now<_WDS_COOLDOWN:raise RuntimeError("WDS publisher cooldown active")
            delay=max(0,_WDS_NEXT-now)
            if delay:time.sleep(delay)
            _WDS_NEXT=time.monotonic()+0.75
            try:
                with urllib.request.urlopen(req,timeout=40) as f:
                    raw=f.read(20_000_001)
                    need(f.status==200 and urllib.parse.urlparse(f.url).scheme=="https" and urllib.parse.urlparse(f.url).hostname=="www150.statcan.gc.ca" and len(raw)<=20_000_000,"WDS HTTP response")
                return json.loads(raw,parse_float=Decimal),sha(raw)
            except urllib.error.HTTPError as e:
                if e.code!=429:raise
                wait=retry_delay(e.headers.get("Retry-After"),attempt)
                # Longer or repeated limits block further calls in this process.
                if wait is None or attempt==2:
                    _WDS_COOLDOWN=time.monotonic()+max(900,wait or 0)
                    raise
                print("WDS_RATE_LIMIT_RETRY",attempt+1,"delay_seconds",wait,flush=True)
                time.sleep(wait)
    raise RuntimeError("WDS exhausted")
def units():
    names=dict(FALLBACK)
    try:
        data,h=request("getCodeSets")
        def walk(v):
            if isinstance(v,dict):
                if "memberUomCode" in v and "memberUomEn" in v:names[int(v["memberUomCode"])]=v["memberUomEn"]
                for x in v.values():walk(x)
            elif isinstance(v,list):
                for x in v:walk(x)
        walk(data);return names,h
    except Exception:return names,None
def index(items):
    result={}
    for x in items:
        if x.get("status")!="SUCCESS":continue
        o=x.get("object") or {};v=int(o["vectorId"])
        need(v not in result and int(o.get("responseStatusCode",0))==0,"WDS duplicate/status")
        result[v]=o
    return result
def fetch(group):
    ids=[v for v,n in group]
    try:
        data,h=request("getDataFromVectorsAndLatestNPeriods",[{"vectorId":v,"latestN":n} for v,n in group])
        meta,mh=request("getSeriesInfoFromVector",[{"vectorId":v} for v in ids])
        a,b=index(data),index(meta)
        need(set(a)<=set(ids) and set(b)<=set(ids),"unexpected WDS vector")
        return {v:(a.get(v),b.get(v),h,mh,None) for v in ids}
    except Exception as e:return {v:(None,None,None,None,str(e)[:200]) for v in ids}
def norm(s):return " ".join(re.sub(r"[^a-z0-9]+"," ",str(s).lower()).split())
def coord(x):
    a=str(x).split(".")
    while a and a[-1]=="0":a.pop()
    return tuple(a)
def contract(s):
    p=s["current_vintage_provenance"];r=s["external_sync_route"];vid=s["source_series_id"]
    need(p["status"]=="OFFICIAL_ARCHIVE_IMPORTED" and digest(p["file_sha256"]) and p["dimension_key"]==vid==r["source_series_id"],"archived vector identity")
    pid=int(re.fullmatch(r"(\d{8})-eng(?:\(1\))?\.zip",p["source_file"])[1])
    u=urllib.parse.urlparse(s["source_url"])
    need(u.scheme=="https" and u.hostname=="www150.statcan.gc.ca" and not u.username and not u.password and r["source_url"]==s["source_url"],"WDS archive route")
    need(u.path=="/t1/tbl1/en/tv.action" and urllib.parse.parse_qs(u.query).get("pid")==[str(pid)+"01"],"WDS archived table")
    f,fc=FREQ[s["frequency"]]
    trans=p.get("transformation")
    need(trans in (None,"level","millions","quarter"),"derived or separate formula")
    dim=p.get("dimensions") or {}
    need(dim and dim.get("VECTOR",vid)==vid,"archive dimensional evidence")
    rawunit=dim.get("UOM")
    scalar=dim.get("SCALAR_FACTOR")
    if rawunit is None and pid in (36100434,36100104):
        need(s["unit"]=="Milioni CAD concatenati 2017, SAAR" and dim.get("Prices")=="Chained (2017) dollars" and dim.get("Seasonal adjustment")=="Seasonally adjusted at annual rates","GDP definition")
        rawunit="Dollars";scalar="millions"
    need(rawunit and scalar in SCALE,"archive source unit and scale")
    sc=SCALE[scalar];factor=Decimal(1)
    if trans=="millions":
        need(sc==3 and rawunit=="Dollars" and s["unit"]=="Milioni CAD, SA","manufacturing conversion");factor=Decimal("0.001")
    if pid==34100158:
        need(sc==3 and rawunit=="Units" and s["unit"]=="Unità, SAAR" and "migliaia × 1000" in s["history_note"],"housing conversion");factor=Decimal(1000)
    return int(vid[1:]),pid,f,fc,sc,rawunit,factor,dim
def check(s,spec,data,meta,unitnames,cutoff):
    v,pid,f,fc,sc,u,factor,dim=spec
    need(data and meta,"WDS vector missing")
    for x in (data,meta):
        need(int(x["vectorId"])==v and int(x["productId"])==pid,"WDS live vector/table identity")
    need(coord(data["coordinate"])==coord(meta["coordinate"]) and (not dim.get("COORDINATE") or coord(dim["COORDINATE"])==coord(meta["coordinate"])),"WDS coordinate")
    need(int(meta["frequencyCode"])==fc and int(meta["scalarFactorCode"])==sc and int(meta.get("terminated",0))==0,"WDS live frequency/scale/termination")
    uc=int(meta["memberUomCode"])
    need(int(dim["UOM_ID"])==uc if dim.get("UOM_ID") else norm(unitnames.get(uc))==norm(u) and bool(unitnames.get(uc)),"WDS live unit "+str(uc))
    title=meta.get("SeriesTitleEn") or meta.get("seriesTitleEn")
    need(isinstance(title,str) and title.strip(),"WDS title")
    # Archived vector is the immutable dimension identity. Where a coordinate is
    # archived, require it too. Preserve title and dimension definitions in receipt.
    a=history(s,f);b={};flags={}
    for p in data["vectorDataPoint"]:
        if p.get("value") is None:continue
        d=period(p["refPer"],f)
        if ending(d,f)>cutoff:continue
        need(int(p["frequencyCode"])==fc and int(p["scalarFactorCode"])==sc,"WDS observation frequency/scale")
        value=Decimal(str(p["value"]))*factor
        need(value.is_finite() and d not in b and int(p.get("securityLevelCode",0))==0,"WDS unique public observation")
        b[d]=value;flags[d]={"status":p.get("statusCode"),"symbol":p.get("symbolCode"),"release":p.get("releaseTime")}
    lo,hi=min(a),max(a);window={d:x for d,x in b.items() if lo<=d<=hi};common=set(a)&set(window);diff=[d for d in common if a[d]!=window[d]]
    tail=sorted((d,x) for d,x in b.items() if d>hi)
    return a,window,tail,flags,{"title":title,"unit_code":uc,"unit":u,"scalar":sc,"coordinate":meta["coordinate"],"archive_dimensions":dim,"conversion":str(factor),"overlap":len(common),"different":len(diff),"missing_site":len(window.keys()-a.keys()),"missing_official":len(a.keys()-window.keys()),"prospective_new":len(tail),"first_release_PIT_certified":False}
def extend(raw,candidate,cutoff):
    data=snapshot(candidate);original=copy.deepcopy(data);reports=[];eligible=[]
    for i,s in enumerate(data["macro"]["CAD"]):
        r=s.get("external_sync_route") or {};vid=s.get("source_series_id")
        if s.get("engine_series_id") or not re.fullmatch(r"v\d+",str(vid)) or r.get("status")!="official_archive_imported_manual" or "statcan.gc.ca" not in s.get("source_url",""):continue
        rec={"currency":"CAD","site_index":i,"vector":vid,"label":s["label"],"added":0}
        if s["frequency"]=="daily":
            reports.append(dict(rec,status="REVIEW_ONLY_LONG_DAILY_ARCHIVE"));continue
        if s["current_vintage_provenance"].get("transformation") in ("yoy","3m_annualized_sa","published_yoy"):
            reports.append(dict(rec,status="REVIEW_ONLY_TRANSFORMATION"));continue
        try:
            spec=contract(s);eligible.append((i,s,spec,rec))
        except Exception as e:reports.append(dict(rec,status="BLOCKED_IDENTITY",reason=str(e)[:200]))
    need(len(eligible)+len(reports)==169,"WDS reviewed cohort")
    ids=[(spec[0],max(500,len(s["dates"])+120)) for i,s,spec,rec in eligible]
    need(len(set(v for v,n in ids))==len(ids),"WDS unique vectors")
    groups=[ids[i:i+10] for i in range(0,len(ids),10)]
    unitnames,uh=units()
    with ThreadPoolExecutor(max_workers=3) as pool:
        fetched={}
        for g in pool.map(fetch,groups):fetched.update(g)
    registry=json.loads(SHARED_REGISTRY.search(raw).group(1))
    for i,s,spec,rec in eligible:
        aobj,mobj,h,mh,error=fetched[spec[0]]
        try:
            need(error is None,error or "WDS unavailable")
            a,b,tail,flags,details=check(s,spec,aobj,mobj,unitnames,cutoff)
            rec.update(details,source_url=BASE+"getDataFromVectorsAndLatestNPeriods",source_sha256=h,metadata_sha256=mh,code_sets_sha256=uh,last_date=s["last_date"])
            if len(set(a)&set(b))<20 or a!=b:
                reports.append(dict(rec,status="HISTORY_REVIEW",reason="full exact overlap not confirmed"));continue
            if not tail:reports.append(dict(rec,status="DIRECT_CONTRACT_MATCH_NO_TAIL"));continue
            links=[x for x in registry if x["c"]=="CAD" and x["label"]==s["label"] and all(s.get(k)==v for k,v in x["macro_identity"].items())]
            need(not links,"linked row requires explicit dependency contract")
            for d,x in tail:
                q=flags[d];need(q["status"]==0 and q["symbol"] in (0,3,4,5,6) and isinstance(q["release"],str) and date.fromisoformat(q["release"][:10])<=cutoff,"WDS tail flag or release review")
            out=copy.deepcopy(s);f=spec[2]
            out["dates"] += [format_period(d,f,s["last_date"]) for d,x in tail]
            out["values"] += [float(x) for d,x in tail]
            out.update(last_date=out["dates"][-1],last_value=out["values"][-1],observation_count=len(out["dates"]))
            need(history(out,f)==a|dict(tail),"WDS numeric roundtrip")
            rec.update(status="DIRECT_APPEND_TESTED",added=len(tail),last_date=out["last_date"],new_observation_flags={d:flags[d] for d,x in tail})
            out["staging_update_receipt"]=copy.deepcopy(rec);data["macro"]["CAD"][i]=out;reports.append(rec)
        except Exception as e:reports.append(dict(rec,status="BLOCKED_SOURCE_REVIEW",reason=str(e)[:250],added=0))
    count=lambda d:sum(len(s["dates"]) for v in d["macro"].values() for s in v)
    need(len(reports)==169 and count(data)-count(original)==sum(r["added"] for r in reports),"WDS conservation")
    need(verify_shared_registry(raw,data)==46,"WDS registry")
    if data==original:return candidate,reports
    m=PAT.search(candidate)
    payload=json.dumps(data,ensure_ascii=False,separators=(",",":"),allow_nan=False).replace("<","\\u003c").encode()
    out=candidate[:m.start(1)]+payload+candidate[m.end(1):]
    need(PAT.sub(b"",out)==PAT.sub(b"",raw) and snapshot(out)==data,"WDS HTML integrity")
    return out,reports
