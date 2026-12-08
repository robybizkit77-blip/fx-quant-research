"""Swiss SNB monthly source contracts; preserve every existing observation."""
import copy,csv,io,json,re,urllib.parse
from decimal import Decimal
from validation.visual28_guarded_append_v1 import PAT,ENGINE_URL,need,sha,snapshot,uk_series,uk_end,day,digest,verify_shared_registry,SHARED_REGISTRY
from validation.visual28_liquidity_batch_v1 import get,compare,compare_direct,append
SPECS=[
 ("CH_MORTGAGE_CREDIT_DOMESTIC_history_value","Credito ipotecario domestico","CHF millions","BSTA@SNB.MONA_B.BIL.AKT.HYP{B,I,T,T,A40}","warehouse/cube/BSTA.SNB.MONA_B.BIL.AKT.HYP",{"KONSOLIDIERUNGSSTUFE":"B","INLANDAUSLAND":"I","WAEHRUNG":"T","FAELLIGKEIT":"T","BANKENGRUPPE":"A40"},"3","CHF","0.001"),
 ("CH_BANK_CREDIT_CUSTOMERS_history_value","Credito bancario","CHF millions","BSTA@SNB.MONA_B.BIL.AKT.FKU{B,T,T,T,T,T,A40}","warehouse/cube/BSTA.SNB.MONA_B.BIL.AKT.FKU",{"KONSOLIDIERUNGSSTUFE":"B","INLANDAUSLAND":"T","WAEHRUNG":"T","FAELLIGKEIT":"T","DECKUNG":"T","SEKTORDECKUNG":"T","BANKENGRUPPE":"A40"},"3","CHF","0.001"),
 ("CH_MORTGAGE_RATE_FIXED_3_5Y_history_value","Tasso mutuo fisso 3–5Y","Percent per annum","EPB@SNB.zikredlauf{FH,L35J,MP0}","cube/zikredlauf",{"D0":"FH","D1":"L35J","D2":"MP0"},"",None,"1"),
 ("CH_M2_history_value","M2","CHF millions","EPB@SNB.snbmonagg{B,GM2}","cube/snbmonagg",{"D0":"B","D1":"GM2"},"","In CHF millions / In percent","1"),
 ("CH_M3_history_value","M3","CHF millions","EPB@SNB.snbmonagg{B,GM3}","cube/snbmonagg",{"D0":"B","D1":"GM3"},"","In CHF millions / In percent","1")]
def pair(data,up,ident):
    hits=[(i,r) for i,r in enumerate(data["macro"]["CHF"]) if r.get("engine_series_id")==ident]
    src=[r for r in up["CHF"] if r["id"]==ident]
    need(len(hits)==len(src)==1,"Swiss unique identity")
    i,s=hits[0];return i,s,src[0]
def direct(path,dims,key,scale,unit,factor,b,cutoff):
    query=urllib.parse.urlencode({"dimSel":",".join(k+"("+v+")" for k,v in dims.items()),"fromDate":min(b),"toDate":cutoff.strftime("%Y-%m")})
    root="https://data.snb.ch/api/"+path+"/data/"
    url=root+"json/en?"+query
    js,jh=get(url);ts=json.loads(js)["timeseries"]
    need(len(ts)==1,"SNB unique series")
    m=ts[0]["metadata"];live=ts[0].get("key",m.get("key"))
    print("VISUAL28_CHF_META",json.dumps({"key":live,"metadata":m},ensure_ascii=False),flush=True)
    need(live==key and m.get("frequency")=="P1M" and m.get("scale")==scale,"SNB live frequency/scale/key")
    actual=m.get("unit")
    if unit is not None:need(actual==unit,"SNB live unit")
    else:need(str(actual or "").casefold() in ("","percent","percent per annum","in percent","%","in percent per annum"),"SNB mortgage rate unit")
    csvurl=root+"csv/en?"+query
    rb,h=get(csvurl);table=list(csv.reader(io.StringIO(rb.decode("utf-8-sig")),delimiter=";"))
    heads=[i for i,row in enumerate(table) if set(("Date","Value"))|set(dims)<=set(row)]
    need(len(heads)==1,"SNB CSV header")
    i=heads[0];out={}
    for row in table[i+1:]:
        if not row or not any(row):continue
        z=dict(zip(table[i],row))
        need(all(z.get(k)==v for k,v in dims.items()),"SNB dimensions")
        d=z["Date"][:7];v=z["Value"]
        if not v or v in ("-","NA"):continue
        need(re.fullmatch(r"\d{4}-\d{2}",d)!=None and d not in out,"SNB unique period")
        out[d]=Decimal(v)*Decimal(factor);need(out[d].is_finite(),"SNB finite")
    n=compare_direct(b,out,"0.000001")
    return {"direct_source_checked":True,"official_overlap":n,"source_csv_sha256":h,"source_metadata_sha256":jh,"official_unit":actual,"source_scale":scale,"conversion":factor,"source_url":csvurl}
def one(data,up,raw,cutoff,blob,spec):
    ident,label,unit,key,path,dims,scale,metaunit,factor=spec
    i,s,r=pair(data,up,ident);p=r["current_vintage_provenance"]
    print("VISUAL28_CHF_SITE_META",json.dumps({"id":ident,"source_url":s.get("source_url"),"source_series_id":s.get("source_series_id"),"label":s.get("label"),"unit":s.get("unit"),"frequency":s.get("frequency")},ensure_ascii=False),flush=True)
    need(s["label"]==r["label"]==label and s["unit"]==r["unit"]==unit and s["frequency"]=="monthly" and r["frequency"]=="M","SNB label/unit/frequency")
    need(s["source_url"] in (ENGINE_URL,p["source_url"]) and s.get("source_series_id") in (ident,None,key),"SNB site route/identity")
    need(p["status"]=="SNB_CURRENT_REVISED_HISTORY_NOT_PIT" and p["source_series_id"]==key and p["source_series_first_release_PIT_certified"] is False and digest(p["source_json_sha256"]) and day(p["runner_first_seen_utc"][:10])<=cutoff,"SNB provenance")
    meta=p["source_metadata"]
    need(meta["key"]==key and meta["frequency"]=="P1M" and meta["scale"]==scale and meta.get("unit")==metaunit,"SNB upstream metadata")
    if factor!="1":need(Decimal(str(p["source_to_CHF_millions_factor"]))==Decimal(factor),"SNB conversion")
    u=urllib.parse.urlparse(p["source_url"]);q=urllib.parse.parse_qs(u.query)
    need(u.scheme=="https" and u.hostname=="data.snb.ch" and not u.username and not u.password and not u.port and u.path=="/api/"+path+"/data/json/en" and q.get("dimSel")==[",".join(k+"("+v+")" for k,v in dims.items())],"SNB upstream source route")
    a,b=uk_series(s,"M"),uk_series(r,"M")
    need(s["observation_count"]==len(a) and uk_end(max(a),"M")<=cutoff and uk_end(max(b),"M")<=cutoff,"SNB date/count")
    overlap=compare(a,b);tail=sorted((d,v) for d,v in b.items() if d>max(a))
    receipt=direct(path,dims,key,scale,metaunit,factor,b,cutoff)
    receipt.update(status="UNPUBLISHED_SHADOW" if tail else "DIRECT_SOURCE_MATCH_NO_NEW_DATA",currency="CHF",id=ident,source_series_id=key,overlap_exact=overlap,added=len(tail),last_date=s["last_date"],upstream_blob=blob,first_release_PIT_certified=False)
    if not tail:return receipt
    out=append(s,tail,"M",receipt)
    registry=json.loads(SHARED_REGISTRY.search(raw).group(1))
    for link in registry:
        if link["c"]!="CHF" or link["macro_identity"].get("engine_series_id")!=ident:continue
        view=data[link["section"]]["CHF"][link["k"]]
        need(all(view.get(k)==v for k,v in link["view_identity"].items()),"linked identity")
        va=uk_series(view,"M")
        need({d:v for d,v in a.items() if min(va)<=d<=max(va)}==va and max(va)==max(a),"linked history")
        data[link["section"]]["CHF"][link["k"]]=append(view,tail,"M")
    data["macro"]["CHF"][i]=out;receipt["last_date"]=out["last_date"]
    return receipt
def diagnostics(data,up):
    rows=[]
    for ident,reason in [("CH_PRODUCTION_history_value","FSO_WORKBOOK_COLUMN_CONTRACT_PENDING"),("CH_RETAIL_REAL_history_value","FSO_REVISED_WORKBOOK"),("CH_CPI_CORE1_YOY_history_value","FSO_CPI_SOURCE_PARSER_PENDING"),("CH_CPI_HEADLINE_YOY_history_value","FSO_CPI_SOURCE_PARSER_PENDING"),("CH_UNEMP_RATE_history_value","SOURCE_RECEIPT_MISSING"),("CH_EMPLOYMENT_history_value","SOURCE_RECEIPT_MISSING"),("CH_SECO_CONSUMER_SENTIMENT_LEAD_history_SECO_Consumer_Sentiment","SECO_QUARTERLY_PROVISIONAL_AND_REVISIONS")]:
        _,s,r=pair(data,up,ident);z={"id":ident,"status":"REVIEW_ONLY","reason":reason,"site_last":s["last_date"],"engine_last":r["last_date"],"added":0}
        try:z["overlap_exact"]=compare(uk_series(s,"M"),uk_series(r,"M"))
        except Exception as e:z["overlap_review"]=str(e)[:160]
        rows.append(z)
    return rows
def extend(raw,candidate,up,cutoff,blob):
    data=snapshot(candidate);original=copy.deepcopy(data);reports=[]
    for spec in SPECS:
        stage=copy.deepcopy(data)
        try:
            r=one(stage,up,raw,cutoff,blob,spec)
            need(verify_shared_registry(raw,stage)==46,"CHF shared registry")
            data=stage;reports.append(r)
        except Exception as e:reports.append({"currency":"CHF","id":spec[0],"status":"BLOCKED_SOURCE_REVIEW","reason":str(e)[:250],"added":0})
    review=diagnostics(data,up)
    count=lambda d:sum(len(s["dates"]) for v in d["macro"].values() for s in v)
    need(count(data)-count(original)==sum(r["added"] for r in reports),"CHF conservation")
    if data==original:return candidate,reports,review
    m=PAT.search(candidate)
    payload=json.dumps(data,ensure_ascii=False,separators=(",",":"),allow_nan=False).replace("<","\\u003c").encode()
    out=candidate[:m.start(1)]+payload+candidate[m.end(1):]
    need(PAT.sub(b"",out)==PAT.sub(b"",raw) and snapshot(out)==data,"CHF HTML integrity")
    return out,reports,review
