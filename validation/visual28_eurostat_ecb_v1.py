"""Eurozone explicit source-family contracts, fail closed on vintage changes."""
import copy,csv,io,json,re,urllib.parse,calendar,math
from datetime import date
from decimal import Decimal
from validation.visual28_guarded_append_v1 import PAT,ENGINE_URL,need,sha,snapshot,digest,day,verify_shared_registry,SHARED_REGISTRY
from validation.visual28_liquidity_batch_v1 import get,compare

EUROSTAT=[
 ("EA_IP_history_value","Produzione industriale","Index 2021=100","M",None,"engine","sts_inpr_m",{"freq":"M","unit":"I21","geo":"EA21","s_adj":"SCA","indic_bt":"PRD","nace_r2":"B-D"},"EUROSTAT_CURRENT_REVISED_HISTORY_NOT_PIT",None),
 ("EA_RETAIL_VOL_history_value","Vendite al dettaglio reali","Index 2021=100","M","id","engine","sts_trtu_m",{"freq":"M","unit":"I21","geo":"EA21","s_adj":"SCA","indic_bt":"VOL_SLS","nace_r2":"G47"},"EUROSTAT_CURRENT_REVISED_HISTORY_NOT_PIT",None),
 ("EA_UNEMP_history_value","Disoccupazione","%","M","une_rt_m EA21 SA TOTAL T PC_ACT","direct","une_rt_m",{"freq":"M","s_adj":"SA","age":"TOTAL","unit":"PC_ACT","sex":"T","geo":"EA21"},"OFFICIAL_CURRENT_REVISED_HISTORY_NOT_PIT",None),
 ("EA_EMPLOYMENT_history_value","Occupazione","Thousands of persons","Q","id","engine","namq_10_pe",{"freq":"Q","unit":"THS_PER","na_item":"EMP_DC","s_adj":"SCA","geo":"EA21"},"OFFICIAL_CURRENT_REVISED_HISTORY_NOT_PIT",None)]
for suffix,label,indic,unit in [
 ("Consumer","Consumatori — fiducia","BS-CSMCI-BAL","balance percentage points"),
 ("Construction","Costruzioni — fiducia","BS-CCI-BAL","balance percentage points"),
 ("ESI","Economic Sentiment Indicator","BS-ESI-I","index long-run mean 100"),
 ("EEI","Employment Expectations Indicator","BS-EEI-I","index long-run mean 100"),
 ("Industry","Industria — fiducia","BS-ICI-BAL","balance percentage points"),
 ("Retail","Retail — fiducia","BS-RCI-BAL","balance percentage points"),
 ("Services","Servizi — fiducia","BS-SCI-BAL","balance percentage points")]:
    filters={"freq":"M","indic":indic,"s_adj":"SA","geo":"EA21"}
    if suffix=="EEI":filters["unit"]="INX"
    EUROSTAT.append(("EA_ECFIN_BCS_LEAD_INDICATORS_history_"+suffix,label,"","M","id","engine","ei_bsee_m_r2" if suffix=="EEI" else "ei_bssi_m_r2",filters,"DG_ECFIN_EUROSTAT_CURRENT_REVISED_HISTORY_NOT_PIT",unit))
ECB=[
 ("EA_CISS_history_value","CISS — stress finanziario","CISS.D.U2.Z0Z.4F.EC.SS_CIN.IDX"),
 ("EA_EER40_NOMINAL_history_value","EUR effective exchange rate","EXR.D.E03.EUR.EN00.A")]
def period(d,f):
    need(type(d)==str,"date type")
    if f=="M":
        need(re.fullmatch(r"\d{4}-\d{2}(?:-\d{2})?",d)!=None,"month format")
        y,m=map(int,d[:7].split("-"));last=calendar.monthrange(y,m)[1]
        if len(d)==10:need(date.fromisoformat(d).day in (1,last),"month anchor")
        return d[:7]
    if f=="Q":
        need(re.fullmatch(r"\d{4}-Q[1-4]",d)!=None,"quarter format")
        return d
    need(re.fullmatch(r"\d{4}-\d{2}-\d{2}(?: 00:00:00\+00:00|T00:00:00Z)?",d)!=None,"daily format")
    return date.fromisoformat(d[:10]).isoformat()
def ending(d,f):
    if f=="Q":
        y,q=int(d[:4]),int(d[-1]);m=q*3
        return date(y,m,calendar.monthrange(y,m)[1])
    if f=="M":
        y,m=map(int,d.split("-"));return date(y,m,calendar.monthrange(y,m)[1])
    return date.fromisoformat(d)
def datestr(d,f,old):
    if f=="Q":return d
    if f=="M":
        if len(old)==7:return d
        if old.endswith("-01"):return d+"-01"
        y,m=map(int,d.split("-"));return d+f"-{calendar.monthrange(y,m)[1]:02d}"
    return d+old[10:]
def history(r,f):
    ds,vs=r["dates"],r["values"];keys=[period(d,f) for d in ds]
    need(keys and len(keys)==len(vs) and keys==sorted(set(keys)),"history order/duplicates")
    need(all(type(v) in (float,int) and math.isfinite(v) for v in vs),"history values")
    need(r["last_date"]==ds[-1] and r["last_value"]==vs[-1],"history summary")
    return dict(zip(keys,vs))
def pair(data,up,ident):
    hits=[(i,r) for i,r in enumerate(data["macro"]["EUR"]) if r.get("engine_series_id")==ident]
    src=[r for r in up["EUR"] if r["id"]==ident]
    need(len(hits)==len(src)==1,"unique EUR engine identity")
    return *hits[0],src[0]
def route(url,host,path,required):
    u=urllib.parse.urlparse(url);q=urllib.parse.parse_qs(u.query)
    need(u.scheme=="https" and u.hostname==host and u.path==path and not u.username and not u.password and not u.port,"source route")
    need(all(q.get(k)==[v] for k,v in required.items()),"source filters")
    return u,q
def direct_euro(url,filters,b):
    raw,h=get(url);j=json.loads(raw)
    ids=j["id"];sizes=j["size"]
    need(set(ids)==set(filters)|{"time"} and all(sizes[i]==1 for i,k in enumerate(ids) if k!="time"),"Eurostat dimensions")
    for k,v in filters.items():need(set(j["dimension"][k]["category"]["index"])=={v},"Eurostat dimension "+k)
    time=j["dimension"]["time"]["category"]["index"]
    if isinstance(time,list):time={d:i for i,d in enumerate(time)}
    vv=j["value"]
    out={}
    for d,i in time.items():
        val=vv.get(str(i)) if isinstance(vv,dict) else vv[i]
        if val is not None:out[d]=Decimal(str(val))
    need(set(b)<=set(out) and all(Decimal(str(v))==out[d] for d,v in b.items()),"official Eurostat values differ")
    return {"direct_source_checked":True,"official_overlap":len(b),"direct_json_sha256":h}
def direct_ecb(url,key,b):
    raw,h=get(url);out={}
    for r in csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))):
        need(r["KEY"]==key,"ECB direct key")
        if not r["OBS_VALUE"]:continue
        d=period(r["TIME_PERIOD"],"D");v=Decimal(r["OBS_VALUE"])
        need(d not in out and v.is_finite(),"ECB CSV observation")
        out[d]=v
    need(set(b)<=set(out) and all(Decimal(str(v))==out[d] for d,v in b.items()),"official ECB values differ")
    return {"direct_source_checked":True,"official_overlap":len(b),"direct_csv_sha256":h}
def append(r,tail,f,receipt=None):
    out=copy.deepcopy(r);a=history(r,f)
    out["dates"] += [datestr(d,f,r["last_date"]) for d,_ in tail]
    out["values"] += [v for _,v in tail]
    out.update(last_date=out["dates"][-1],last_value=out["values"][-1])
    if "observation_count" in out:out["observation_count"]=len(out["dates"])
    if receipt is not None:out["staging_update_receipt"]=receipt
    need(history(out,f)==a|dict(tail),"append scope")
    return out
def one(data,up,raw,cutoff,blob,spec,kind):
    ident=spec[0];i,s,r=pair(data,up,ident)
    p=r["current_vintage_provenance"]
    need(p["source_series_first_release_PIT_certified"] is False and day(p["runner_first_seen_utc"][:10])<=cutoff,"receipt chronology")
    url=p["source_url"]
    if kind=="EUROSTAT":
        ident,label,unit,f,sid,site_route,dataset,filters,status,bridge=spec
        need(s["label"]==r["label"]==label and s["unit"]==r["unit"]==unit and s["frequency"]=={"M":"monthly","Q":"quarterly"}[f],"Eurostat site metadata")
        need(s.get("source_series_id")== (ident if sid=="id" else sid) and s["source_url"]==(ENGINE_URL if site_route=="engine" else url),"Eurostat site identity")
        if bridge:
            need(r["frequency"]=="" and p["source_frequency"]==f and p["source_units"]==bridge and p["month_end_is_reference_label_not_release_date"] is True,"ECFIN source metadata bridge")
        else:need(r["frequency"]==f,"Eurostat source frequency")
        definition=p.get("definition",p)
        need(p["status"]==status and definition["dataset"]==dataset and definition["filters"]==filters and definition["geography"]=="EA21 fixed composition" and digest(p["source_json_sha256"]),"Eurostat receipt definition")
        route(url,"ec.europa.eu","/eurostat/api/dissemination/statistics/1.0/data/"+dataset,filters)
        receipt={"source_dataset":dataset,"source_filters":filters,"source_json_sha256":p["source_json_sha256"],"source_units":bridge or unit}
    else:
        ident,label,key=spec;f="D"
        need(s["label"]==r["label"]==label and s["unit"]==r["unit"]=="Index" and s["frequency"]=="daily" and r["frequency"]=="D" and s.get("source_series_id") is None and s["source_url"]==ENGINE_URL,"ECB site metadata")
        need(p["status"]=="ECB_CURRENT_REVISED_HISTORY_NOT_PIT" and p["source_series_id"]==key and p["no_synthetic_dates"] is True and digest(p["source_csv_sha256"]),"ECB receipt")
        route(url,"data-api.ecb.europa.eu","/service/data/"+key.replace(".","/",1),{"format":"csvdata"})
        receipt={"source_series_id":key,"source_csv_sha256":p["source_csv_sha256"]}
    a,b=history(s,f),history(r,f)
    need(s["observation_count"]==len(a) and ending(max(a),f)<=cutoff and ending(max(b),f)<=cutoff,"date/count")
    overlap=compare(a,b);tail=sorted((d,v) for d,v in b.items() if d>max(a))
    receipt.update(status="UNPUBLISHED_SHADOW" if tail else "CONTRACT_MATCH_NO_NEW_DATA",currency="EUR",id=ident,overlap_exact=overlap,added=len(tail),last_date=s["last_date"],upstream_blob=blob,first_release_PIT_certified=False,direct_source_checked=False)
    if not tail:return receipt
    # Upstream source window and the entire overlapping local history must reconcile.
    receipt.update(direct_euro(url,filters,b) if kind=="EUROSTAT" else direct_ecb(url,key,b))
    out=append(s,tail,f,receipt)
    registry=json.loads(SHARED_REGISTRY.search(raw).group(1))
    for link in registry:
        if link["c"]!="EUR" or link["macro_identity"].get("engine_series_id")!=ident:continue
        view=data[link["section"]]["EUR"][link["k"]]
        need(all(view.get(k)==v for k,v in link["view_identity"].items()),"linked identity")
        va=history(view,f)
        need({d:v for d,v in a.items() if min(va)<=d<=max(va)}==va and max(va)==max(a),"linked history")
        data[link["section"]]["EUR"][link["k"]]=append(view,tail,f)
    data["macro"]["EUR"][i]=out;receipt["last_date"]=out["last_date"]
    return receipt
def extend(raw,candidate,up,cutoff,blob):
    data=snapshot(candidate);original=copy.deepcopy(data);reports=[]
    for kind,specs in (("EUROSTAT",EUROSTAT),("ECB",ECB)):
        for spec in specs:
            stage=copy.deepcopy(data)
            try:
                r=one(stage,up,raw,cutoff,blob,spec,kind)
                need(verify_shared_registry(raw,stage)==46,"EUR shared registry")
                data=stage;reports.append(r)
            except Exception as e:reports.append({"currency":"EUR","id":spec[0],"status":"BLOCKED_SOURCE_REVIEW","reason":str(e)[:250],"added":0})
    count=lambda d:sum(len(s["dates"]) for v in d["macro"].values() for s in v)
    need(count(data)-count(original)==sum(r["added"] for r in reports),"EUR conservation")
    if data==original:return candidate,reports
    m=PAT.search(candidate)
    payload=json.dumps(data,ensure_ascii=False,separators=(",",":"),allow_nan=False).replace("<","\\u003c").encode()
    out=candidate[:m.start(1)]+payload+candidate[m.end(1):]
    need(PAT.sub(b"",out)==PAT.sub(b"",raw) and snapshot(out)==data,"EUR HTML integrity")
    return out,reports
