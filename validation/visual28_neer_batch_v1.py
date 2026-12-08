"""NEER source review; exact CHF tail only, CAD base-year conflict remains blocked."""
import copy,csv,io,json,re,urllib.parse
from decimal import Decimal
from validation.visual28_guarded_append_v1 import PAT,ENGINE_URL,need,sha,snapshot,series,uk_series,verify_shared_registry
from validation.visual28_liquidity_batch_v1 import get,compare,compare_direct
CHF_ID="CH_NEER_NOMINAL_OVERALL_history_value"
CAD_ID="CA_CEER_BROAD_NOMINAL_history_value"
CHF_KEY="EPB@SNB.devwkieffid{N,G,I}"
def pair(data,up,c,ident):
    positions=[i for i,s in enumerate(data["macro"][c]) if s.get("engine_series_id")==ident]
    hits=[r for r in up[c] if r.get("id")==ident]
    need(len(positions)==len(hits)==1,"source identity")
    i=positions[0]
    return i,data["macro"][c][i],hits[0]
def chf(data,up,cutoff,blob):
    i,s,r=pair(data,up,"CHF",CHF_ID)
    need(s.get("source_url")==ENGINE_URL and s["label"]==r["label"]=="CHF nominal effective exchange rate" and s["unit"]==r["unit"]=="Index, Dec 2000=100" and s["frequency"]=="daily" and r["frequency"]=="D","CHF site contract")
    p=r["current_vintage_provenance"]
    need(p["status"]=="SNB_CURRENT_REVISED_HISTORY_NOT_PIT" and p["source_series_id"]==CHF_KEY and p["source_series_first_release_PIT_certified"] is False,"CHF provenance")
    u=urllib.parse.urlparse(p["source_url"])
    q=urllib.parse.parse_qs(u.query)
    need(u.scheme=="https" and u.hostname=="data.snb.ch" and u.path=="/api/cube/devwkieffid/data/json/en" and set(q)=={"fromDate","toDate"},"CHF upstream route")
    a,b=series(s),series(r)
    need(s["observation_count"]==len(a) and max(b)<=cutoff.isoformat() and max(a)<=cutoff.isoformat(),"CHF date/count")
    overlap=compare(a,b)
    # Fetch exact dimension identity; use same date range as pinned upstream.
    params=urllib.parse.urlencode({"dimSel":"D0(N),D1(G),D2(I)","fromDate":min(b),"toDate":cutoff.isoformat()})
    root="https://data.snb.ch/api/cube/devwkieffid/data/"
    js,jh=get(root+"json/en?"+params);ts=json.loads(js)["timeseries"]
    need(len(ts)==1,"CHF NEER series count")
    meta=ts[0]["metadata"];key=ts[0].get("key",meta.get("key"))
    print("VISUAL28_NEER_META",json.dumps({"currency":"CHF","key":key,"metadata":meta},ensure_ascii=False),flush=True)
    unit=str(meta.get("unit",""))
    need(key==CHF_KEY and meta.get("frequency")=="P1D_L" and re.search(r"2000\s*=\s*100",unit.replace("\u00a0"," "),re.I) and re.search(r"dec",unit,re.I) and meta.get("scale","")=="","CHF NEER official metadata")
    raw,h=get(root+"csv/en?"+params);table=list(csv.reader(io.StringIO(raw.decode("utf-8-sig")),delimiter=";"))
    heads=[j for j,row in enumerate(table) if set(("Date","D0","D1","D2","Value"))<=set(row)]
    need(len(heads)==1,"CHF NEER CSV header")
    j=heads[0];values={}
    for row in table[j+1:]:
        if not row or not any(row):continue
        z=dict(zip(table[j],row));need((z["D0"],z["D1"],z["D2"])==("N","G","I"),"CHF NEER dimensions")
        d=z["Date"];v=z["Value"]
        if not v or v in ("-","NA"):continue
        need(d not in values,"CHF NEER duplicate");values[d]=Decimal(v)
        need(values[d].is_finite(),"CHF NEER nonfinite")
    need(all(__import__("datetime").date.fromisoformat(d).weekday()<5 for d in b),"CHF daily working-date inventory")
    direct=compare_direct(b,values,"0.0001")
    tail=sorted((d,v) for d,v in b.items() if d>max(a))
    receipt={"status":"UNPUBLISHED_SHADOW","currency":"CHF","id":CHF_ID,"official_series":key,"official_overlap":direct,"overlap_exact":overlap,"source_csv_sha256":h,"source_metadata_sha256":jh,"source_unit":unit,"first_release_PIT_certified":False,"upstream_blob":blob,"added":len(tail)}
    out=copy.deepcopy(s)
    if tail:
        out["dates"] += [d for d,_ in tail];out["values"] += [v for _,v in tail]
        out.update(last_date=out["dates"][-1],last_value=out["values"][-1],observation_count=len(out["dates"]),staging_update_receipt=receipt)
    need(series(out)==a|dict(tail),"CHF NEER append scope")
    data["macro"]["CHF"][i]=out
    receipt.update(last_date=out["last_date"],last_value=out["last_value"])
    return receipt
def cad(data,up,cutoff):
    _,s,r=pair(data,up,"CAD",CAD_ID)
    need(s["unit"]==r["unit"]=="Index" and s["frequency"]=="monthly" and r["frequency"]=="M","CAD site contract")
    a,b=uk_series(s,"M"),uk_series(r,"M")
    overlap=compare(a,b)
    url="https://www.bankofcanada.ca/valet/observations/CEER_BROADNM/json?start_date="+min(a)+"-01"
    raw,h=get(url);j=json.loads(raw)
    meta=j["seriesDetail"]["CEER_BROADNM"]
    values={}
    for z in j["observations"]:
        if "CEER_BROADNM" not in z:continue
        v=z["CEER_BROADNM"].get("v")
        if v is None or v=="":continue
        d=z["d"][:7];need(d not in values,"CAD duplicate month");values[d]=Decimal(v)
        need(values[d].is_finite(),"CAD finite")
    direct=compare_direct(b,values,"0.01")
    local=compare_direct(a,values,"0.01")
    # Keep explicit block until inconsistent base-year metadata is independently resolved.
    return {"currency":"CAD","id":CAD_ID,"status":"BLOCKED_BASE_YEAR_REVIEW","source":url,"source_json_sha256":h,"metadata":meta,"overlap_exact":overlap,"official_engine_overlap":direct,"official_local_overlap":local,"prospective_new":sum(d>max(a) for d in b),"latest_engine":r["last_date"],"latest_value":r["last_value"],"added":0}
def extend(raw,candidate,up,cutoff,blob):
    data=snapshot(candidate);original=copy.deepcopy(data);reports=[]
    try:
        stage=copy.deepcopy(data);r=chf(stage,up,cutoff,blob)
        need(verify_shared_registry(raw,stage)==46,"NEER shared registry")
        data=stage;reports.append(r)
    except Exception as e:reports.append({"currency":"CHF","status":"BLOCKED_SOURCE_REVIEW","reason":str(e)[:300],"added":0})
    try:reports.append(cad(data,up,cutoff))
    except Exception as e:reports.append({"currency":"CAD","status":"BLOCKED_SOURCE_REVIEW","reason":str(e)[:300],"added":0})
    count=lambda d:sum(len(s["dates"]) for v in d["macro"].values() for s in v)
    need(count(data)-count(original)==sum(r["added"] for r in reports),"NEER observation conservation")
    if data==original:return candidate,reports
    m=PAT.search(candidate)
    payload=json.dumps(data,ensure_ascii=False,separators=(",",":"),allow_nan=False).replace("<","\\u003c").encode()
    out=candidate[:m.start(1)]+payload+candidate[m.end(1):]
    need(PAT.sub(b"",out)==PAT.sub(b"",raw) and snapshot(out)==data,"NEER HTML integrity")
    return out,reports
