"""Australia and New Zealand source-family contracts. Preserve source vintages."""
import copy,csv,io,json,re,calendar
from datetime import datetime
from decimal import Decimal
from validation.visual28_guarded_append_v1 import PAT,ENGINE_URL,need,sha,snapshot,uk_end,day,digest,verify_shared_registry,SHARED_REGISTRY
from validation.visual28_liquidity_batch_v1 import get,compare

SPECS=[
 ("AU_CREDIT_INVESTOR_HOUSING_SA_history_value","Credito housing investitori","AUD billions","d2","DLCACIHS","$ billion","credit investor housing seasonally adjusted",True),
 ("AU_CREDIT_OWNER_OCC_HOUSING_SA_history_value","Credito housing owner-occupier","AUD billions","d2","DLCACOHS","$ billion","credit owner occupier housing seasonally adjusted",True),
 ("AU_CREDIT_BUSINESS_CURRENT_SA_history_value","Credito imprese","AUD billions","d2","DLCACSFBS","$ billion","credit business including select financial businesses seasonally adjusted",True),
 ("AU_CREDIT_OTHER_PERSONAL_SA_history_value","Credito personale","AUD billions","d2","DLCACOPS","$ billion","credit other personal seasonally adjusted",True),
 ("AU_BROAD_MONEY_SA_history_value","Broad money","AUD billions","d3","DMABMS","$ billion","broad money seasonally adjusted",True),
 ("AU_MORTGAGE_RATE_OWNER_OCC_OUTSTANDING_history_value","Tasso mutui owner-occupier","Percent per annum","f6","FLRHOOTA","Per cent per annum","lending rates housing credit outstanding owner occupied all loans all institutions",False),
 ("AU_BUSINESS_LENDING_RATE_MEDIUM_OUTSTANDING_history_value","Tasso prestiti imprese","Percent per annum","f7","FLRBFOMBT","Per cent per annum","lending rates business finance outstanding medium business total",False),
 ("AU_AUD_TWI_history_value","AUD trade-weighted index","Index","f11","FXRTWI","Index","trade weighted index may 1970 100",None)]
def norm(s):return " ".join(re.sub(r"[^a-z0-9]+"," ",str(s).lower()).split())
def period(s):
    if re.fullmatch(r"\d{4}-\d{2}",s):
        datetime.strptime(s,"%Y-%m");return s
    for fmt in ("%Y-%m-%d","%d/%m/%Y","%d-%b-%Y","%d %b %Y"):
        try:d=datetime.strptime(s,fmt)
        except ValueError:continue
        need(d.day in (1,calendar.monthrange(d.year,d.month)[1]),"monthly anchor")
        return d.strftime("%Y-%m")
    raise ValueError("monthly date format "+str(s))
def hist(r):
    ds,vs=r["dates"],r["values"];keys=[period(d) for d in ds]
    need(keys and len(keys)==len(vs) and keys==sorted(set(keys)),"history order")
    need(r["last_date"]==ds[-1] and r["last_value"]==vs[-1],"history summary")
    need(all(type(v) in (int,float) and Decimal(str(v)).is_finite() for v in vs),"finite value")
    return dict(zip(keys,vs))
def pair(data,up,c,ident):
    hits=[(i,r) for i,r in enumerate(data["macro"][c]) if r.get("engine_series_id")==ident]
    src=[r for r in up[c] if r["id"]==ident]
    need(len(hits)==len(src)==1,"unique engine identity")
    i,s=hits[0];return i,s,src[0]
def source(table,cache):
    if table not in cache:
        url="https://www.rba.gov.au/statistics/tables/csv/"+table+"-data.csv"
        raw,h=get(url);rows=list(csv.reader(io.StringIO(raw.decode("utf-8-sig"))))
        heads=[i for i,r in enumerate(rows) if r and r[0].strip().lower()=="series id"]
        need(len(heads)==1,"RBA header")
        i=heads[0];header=[x.strip() for x in rows[i]];meta={r[0].strip().lower():r for r in rows[:i] if r}
        cache[table]=(url,h,rows[i+1:],header,meta)
    return cache[table]
def add(r,tail,receipt=None):
    out=copy.deepcopy(r);a=hist(r);old=r["last_date"]
    ds=[]
    for d,v in tail:
        y,m=map(int,d.split("-"));x=datetime(y,m,calendar.monthrange(y,m)[1])
        if len(old)==7:s=d
        elif old.endswith("-01") and len(old)==10:s=d+"-01"
        elif "/" in old:s=x.strftime("%d/%m/%Y")
        elif re.fullmatch(r"\d{2}-[A-Za-z]{3}-\d{4}",old):s=x.strftime("%d-%b-%Y")
        elif re.fullmatch(r"\d{4}-\d{2}-\d{2}",old):s=x.strftime("%Y-%m-%d")
        else:raise ValueError("unknown site month format")
        ds.append(s)
    out["dates"]+=ds;out["values"] += [v for _,v in tail]
    out.update(last_date=out["dates"][-1],last_value=out["values"][-1])
    if "observation_count" in out:out["observation_count"]=len(out["dates"])
    if receipt is not None:out["staging_update_receipt"]=receipt
    need(hist(out)==a|dict(tail),"append scope")
    return out
def one(data,up,raw,cutoff,blob,spec,cache):
    ident,label,unit,table,code,sourceunit,title,stock=spec
    i,s,r=pair(data,up,"AUD",ident);p=r["current_vintage_provenance"]
    url="https://www.rba.gov.au/statistics/tables/csv/"+table+"-data.csv"
    need(s["label"]==r["label"]==label and s["unit"]==r["unit"]==unit and s["frequency"]=="monthly" and r["frequency"]=="M","RBA label/unit/frequency")
    need(s["source_url"] in (ENGINE_URL,url) and s.get("source_series_id") in (ident,None,code),"RBA site route")
    need(p["status"]=="RBA_CURRENT_REVISED_HISTORY_NOT_PIT" and p["source_url"]==url and p["source_series_id"]==code and p["source_series_first_release_PIT_certified"] is False and digest(p["source_csv_sha256"]) and day(p["runner_first_seen_utc"][:10])<=cutoff,"RBA provenance")
    if stock is None:
        need(p["source_metadata"]=={"title":"Trade-weighted Index May 1970 = 100","description":"Australian Dollar Trade-weighted Index","frequency":"Monthly","units":"Index","series id":"FXRTWI"},"TWI definition")
    else:
        need(p["source_unit"]==sourceunit and norm(p["source_title"])==title and p["stock_level_not_break_adjusted_growth"] is stock,"RBA source definition")
    a,b=hist(s),hist(r)
    need(s["observation_count"]==len(a) and uk_end(max(a),"M")<=cutoff and uk_end(max(b),"M")<=cutoff,"date/count")
    overlap=compare(a,b);tail=sorted((d,v) for d,v in b.items() if d>max(a))
    _,h,rows,header,meta=source(table,cache)
    need(header.count(code)==1,"RBA live series id")
    j=header.index(code)
    need(meta["frequency"][j].strip().lower()=="monthly" and meta["units"][j].strip()==sourceunit,"RBA live frequency/unit")
    need(norm(meta["title"][j])==title,"RBA live title "+str(meta["title"][j]))
    values={}
    for row in rows:
        if not row or len(row)<=j or not row[0].strip() or not row[j].strip():continue
        v=row[j].strip()
        if v in ("-","NA","N/A","."):continue
        d=period(row[0].strip());x=Decimal(v);need(d not in values and x.is_finite(),"RBA value identity")
        values[d]=x
    need(set(b)<=set(values) and all(Decimal(str(v))==values[d] for d,v in b.items()),"RBA direct value discrepancy")
    receipt={"status":"UNPUBLISHED_SHADOW" if tail else "DIRECT_SOURCE_MATCH_NO_NEW_DATA","currency":"AUD","id":ident,"source_series_id":code,"source_url":url,"source_csv_sha256":h,"overlap_exact":overlap,"official_overlap":len(b),"added":len(tail),"last_date":s["last_date"],"upstream_blob":blob,"first_release_PIT_certified":False}
    if not tail:return receipt
    out=add(s,tail,receipt)
    registry=json.loads(SHARED_REGISTRY.search(raw).group(1))
    for link in registry:
        if link["c"]!="AUD" or link["macro_identity"].get("engine_series_id")!=ident:continue
        view=data[link["section"]]["AUD"][link["k"]]
        need(all(view.get(k)==v for k,v in link["view_identity"].items()),"linked identity")
        va=hist(view)
        need({d:v for d,v in a.items() if min(va)<=d<=max(va)}==va and max(va)==max(a),"linked history")
        data[link["section"]]["AUD"][link["k"]]=add(view,tail)
    data["macro"]["AUD"][i]=out;receipt["last_date"]=out["last_date"]
    return receipt
def diagnostics(data,up):
    rows=[]
    for c in ("AUD","NZD"):
        for r in up[c]:
            ident=r["id"]
            if ident in {x[0] for x in SPECS}:continue
            p=r.get("current_vintage_provenance",{})
            status=str(p.get("status",""))
            if c=="AUD" and not status.startswith(("ABS_","OECD_")):continue
            if c=="NZD" and not status.startswith(("RBNZ_","STATSNZ_")):continue
            try:
                _,s,_=pair(data,up,c,ident)
                z={"currency":c,"id":ident,"status":"REVIEW_ONLY_WORKBOOK_OR_RELEASE_PARSER_PENDING","source_series_id":p.get("source_series_id"),"source_status":status,"site_last":s["last_date"],"engine_last":r["last_date"],"added":0}
                if r.get("frequency")=="M":
                    try:z["overlap_exact"]=compare(hist(s),hist(r))
                    except Exception as e:z["overlap_review"]=str(e)[:160]
                if "M15_" in status:
                    z["reason"]="SURVEY_QUARTER_AVAILABILITY_AND_SHORT_HISTORY"
                rows.append(z)
            except Exception as e:rows.append({"currency":c,"id":ident,"status":"BLOCKED_SOURCE_REVIEW","reason":str(e)[:160],"added":0})
    return rows
def extend(raw,candidate,up,cutoff,blob):
    data=snapshot(candidate);original=copy.deepcopy(data);reports=[];cache={}
    for spec in SPECS:
        stage=copy.deepcopy(data)
        try:
            r=one(stage,up,raw,cutoff,blob,spec,cache)
            need(verify_shared_registry(raw,stage)==46,"AUD shared registry")
            data=stage;reports.append(r)
        except Exception as e:reports.append({"currency":"AUD","id":spec[0],"status":"BLOCKED_SOURCE_REVIEW","reason":str(e)[:250],"added":0})
    review=diagnostics(data,up)
    count=lambda d:sum(len(s["dates"]) for v in d["macro"].values() for s in v)
    need(count(data)-count(original)==sum(r["added"] for r in reports),"AU/NZ conservation")
    if data==original:return candidate,reports,review
    m=PAT.search(candidate)
    payload=json.dumps(data,ensure_ascii=False,separators=(",",":"),allow_nan=False).replace("<","\\u003c").encode()
    out=candidate[:m.start(1)]+payload+candidate[m.end(1):]
    need(PAT.sub(b"",out)==PAT.sub(b"",raw) and snapshot(out)==data,"AU/NZ HTML integrity")
    return out,reports,review
