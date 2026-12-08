"""UK source-family review: strict ONS and IADB append gates, no DMP vintage substitution."""
import copy,csv,io,json,re,urllib.parse,calendar
from datetime import date,datetime
from decimal import Decimal
from validation.visual28_guarded_append_v1 import PAT,ENGINE_URL,need,sha,snapshot,uk_series,uk_end,day,digest,verify_shared_registry,SHARED_REGISTRY
from validation.visual28_liquidity_batch_v1 import get,compare,append

ONS_ROOT="https://api.beta.ons.gov.uk/v1/data"
ONS_SITE="https://www.ons.gov.uk"
ONS=[
 ("UK_RETAIL_VOL_history_value","Retail volume","Index","J5EK","DRSI","/businessindustryandtrade/retailindustry/timeseries/j5ek/drsi","RSI:Volume Seasonally Adjusted:All Retailers inc fuel:All Business Index","Index, base year = 100","id","/businessindustryandtrade/retailindustry/datasets/retailsales/current",0),
 ("UK_CPI_CORE_YOY_history_value","CPI core","Percent","DKO8","MM23","/economy/inflationandpriceindices/timeseries/dko8/mm23","CPI 12mth: Excluding Energy, food, alcoholic beverages & tobacco 2015=100","%","id","/economy/inflationandpriceindices/datasets/consumerpriceindices/current",0),
 ("UK_UNEMP_RATE_history_value","Disoccupazione","%","MGSX","LMS","/employmentandlabourmarket/peoplenotinwork/unemployment/timeseries/mgsx/lms","Unemployment rate (aged 16 and over, seasonally adjusted): %","%","MGSX","/employmentandlabourmarket/peopleinwork/employmentandemployeetypes/datasets/labourmarketstatistics/current",1),
 ("UK_EMPLOYMENT_RATE_history_value","Tasso di occupazione","Percent","LF24","LMS","/employmentandlabourmarket/peopleinwork/employmentandemployeetypes/timeseries/lf24/lms","Employment rate (aged 16 to 64, seasonally adjusted): %","%","LF24","/employmentandlabourmarket/peopleinwork/employmentandemployeetypes/datasets/labourmarketstatistics/current",1)]
IADB=[
 ("UK_MORTGAGE_APPROVALS_HOUSE_PURCHASE_SA_history_value","Approvazioni mutui acquisto casa","Number","LPMVTVX","id"),
 ("UK_M4_SA_history_value","M4","GBP millions","LPMAUYN",None)]
DMP_PREFIX="UK_BOE_DMP_LEAD_INDICATORS_history_"
def pair(data,up,ident):
    hits=[(i,r) for i,r in enumerate(data["macro"]["GBP"]) if r.get("engine_series_id")==ident]
    src=[r for r in up["GBP"] if r["id"]==ident]
    need(len(hits)==len(src)==1,"unique UK source identity")
    i,s=hits[0];return i,s,src[0]
def norm(s):return " ".join(str(s).split()).casefold()
def mons(y,m,shift):
    y=int(y);m=int(m);i=y*12+m-1+shift
    return f"{i//12:04d}-{i%12+1:02d}"
def direct_ons(url,definition,b,shift):
    raw,h=get(url);j=json.loads(raw)
    desc=j["description"]
    need(str(desc.get("cdid","")).upper()==definition["cdid"] and str(desc.get("datasetId","")).upper()==definition["dataset"],"ONS live identity")
    need(norm(desc.get("title",""))==norm(definition["title"]) and norm(desc.get("unit",""))==norm(definition["publisher_unit"]),"ONS live title/unit")
    values={}
    for x in j["months"]:
        if x.get("value") in (None,"","..",":"):continue
        y=int(x["year"])
        m=datetime.strptime(str(x["month"]).title()[:3],"%b").month
        d=mons(y,m,shift);v=Decimal(str(x["value"]))
        need(d not in values and v.is_finite(),"ONS unique finite observation")
        values[d]=v
    need(set(b)<=set(values) and all(Decimal(str(v))==values[d] for d,v in b.items()),"ONS direct values differ")
    return {"direct_source_checked":True,"official_overlap":len(b),"direct_json_sha256":h}
def direct_iadb(url,code,b):
    raw,h=get(url);reader=csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    need(reader.fieldnames and len(reader.fieldnames)==2 and reader.fieldnames[0].strip().lower()=="date" and reader.fieldnames[1].strip()==code,"BoE direct CSV identity")
    values={}
    for x in reader:
        v=x[reader.fieldnames[1]]
        if v in ("",None,".."):continue
        d=datetime.strptime(x[reader.fieldnames[0]].strip(),"%d %b %Y").strftime("%Y-%m")
        q=Decimal(v);need(d not in values and q.is_finite(),"BoE observation")
        values[d]=q
    need(set(b)<=set(values) and all(Decimal(str(v))==values[d] for d,v in b.items()),"BoE direct values differ")
    return {"direct_source_checked":True,"official_overlap":len(b),"direct_csv_sha256":h}
def one(data,up,raw,cutoff,blob,spec,kind):
    ident=spec[0];i,s,r=pair(data,up,ident);p=r["current_vintage_provenance"]
    need(p["source_series_first_release_PIT_certified"] is False and day(p["runner_first_seen_utc"][:10])<=cutoff,"receipt chronology")
    url=p["source_url"];u=urllib.parse.urlparse(url);q=urllib.parse.parse_qs(u.query)
    need(u.scheme=="https" and not u.username and not u.password and not u.port,"source URL")
    if kind=="ONS":
        ident,label,unit,code,dataset,uri,title,pubunit,sid,sitepath,shift=spec
        need(s["source_url"]==ONS_SITE+sitepath and s.get("source_series_id")== (ident if sid=="id" else sid),"ONS site source identity")
        definition={"cdid":code,"dataset":dataset,"official_uri":uri,"title":title,"publisher_unit":pubunit}
        if shift:definition.update(legacy_period_shift_months=shift,period_semantics="ROLLING_3_MONTH_END")
        need(p["status"]=="OFFICIAL_CURRENT_REVISED_HISTORY_NOT_PIT" and p["definition"]==definition and digest(p["source_json_sha256"]),"ONS source definition")
        need(u.hostname=="api.beta.ons.gov.uk" and u.path=="/v1/data" and q.get("uri")==[uri],"ONS route")
        receipt={"source_series_id":code,"source_json_sha256":p["source_json_sha256"],"period_shift_months":shift}
    else:
        ident,label,unit,code,sid=spec
        need(s["source_url"]==ENGINE_URL and s.get("source_series_id")== (ident if sid=="id" else sid),"BoE site source identity")
        need(p["status"]=="BOE_IADB_CURRENT_REVISED_HISTORY_NOT_PIT" and p["source_series_id"]==code and digest(p["source_csv_sha256"]),"BoE receipt")
        need(u.hostname=="www.bankofengland.co.uk" and u.path=="/boeapps/database/_iadb-fromshowcolumns.asp" and q.get("SeriesCodes")==[code] and q.get("csv.x")==["yes"],"BoE route")
        receipt={"source_series_id":code,"source_csv_sha256":p["source_csv_sha256"]}
    need(s["label"]==r["label"]==label and s["unit"]==r["unit"]==unit and s["frequency"]=="monthly" and r["frequency"]=="M","UK label/unit/frequency")
    a,b=uk_series(s,"M"),uk_series(r,"M")
    need(s["observation_count"]==len(a) and uk_end(max(a),"M")<=cutoff and uk_end(max(b),"M")<=cutoff,"UK date/count")
    overlap=compare(a,b);tail=sorted((d,v) for d,v in b.items() if d>max(a))
    receipt.update(status="UNPUBLISHED_SHADOW" if tail else "CONTRACT_MATCH_NO_NEW_DATA",currency="GBP",id=ident,overlap_exact=overlap,added=len(tail),last_date=s["last_date"],upstream_blob=blob,first_release_PIT_certified=False,direct_source_checked=False)
    if not tail:return receipt
    receipt.update(direct_ons(url,definition,b,shift) if kind=="ONS" else direct_iadb(url,code,b))
    out=append(s,tail,"M",receipt)
    registry=json.loads(SHARED_REGISTRY.search(raw).group(1))
    for link in registry:
        if link["c"]!="GBP" or link["macro_identity"].get("engine_series_id")!=ident:continue
        view=data[link["section"]]["GBP"][link["k"]]
        need(all(view.get(k)==v for k,v in link["view_identity"].items()),"linked identity")
        va=uk_series(view,"M")
        need({d:v for d,v in a.items() if min(va)<=d<=max(va)}==va and max(va)==max(a),"linked history")
        data[link["section"]]["GBP"][link["k"]]=append(view,tail,"M")
    data["macro"]["GBP"][i]=out;receipt["last_date"]=out["last_date"]
    return receipt
def diagnostics(data,up):
    rows=[]
    for ident,reason in [("UK_PRODUCTION_history_value","DISTINCT_ONS_CODES_ECY4_K222"),("UK_PAYE_PAYROLLED_EMPLOYEES_SA_history_value","PAYE_PROVISIONAL_AND_REVISED_EDITION"),("UK_CCS_CORPORATE_CREDIT_AVAILABILITY_history_value","SURVEY_OBSERVED_QUARTER_AND_PARTIAL_OVERLAP")]:
        _,s,r=pair(data,up,ident)
        rows.append({"id":ident,"status":"REVIEW_ONLY","reason":reason,"site_source_id":s.get("source_series_id"),"upstream_source_id":r.get("current_vintage_provenance",{}).get("source_series_id") or r.get("current_vintage_provenance",{}).get("definition",{}).get("cdid"),"site_last":s["last_date"],"upstream_last":r["last_date"],"added":0})
    for r in up["GBP"]:
        ident=r["id"]
        if not ident.startswith(DMP_PREFIX):continue
        _,s,_=pair(data,up,ident)
        p=r["current_vintage_provenance"]
        need(p["status"]=="BOE_DMP_CURRENT_REVISED_HISTORY_NOT_PIT" and p["source_series_id"]=="BOE_DMP_MONTHLY:"+ident[len(DMP_PREFIX):] and digest(p["source_workbook_sha256"]),"DMP receipt")
        need(s["source_url"]==p["source_url"] and s["source_series_id"]==ident,"DMP source bridge")
        def hist(z):
            ds=[datetime.strptime(d,"%b-%y").strftime("%Y-%m") for d in z["dates"]]
            need(ds==sorted(set(ds)) and len(ds)==len(z["values"]),"DMP dates")
            return dict(zip(ds,z["values"]))
        a,b=hist(s),hist(r);common=a.keys()&b.keys()
        rows.append({"id":ident,"status":"REVIEW_ONLY","reason":"DMP_WORKBOOK_VINTAGE_AND_COLUMN_CONTRACT_PENDING","overlap":len(common),"exact":sum(a[d]==b[d] for d in common),"official_revisions_reported":len(p.get("historical_revisions",[])),"site_last":s["last_date"],"upstream_last":r["last_date"],"added":0})
    return rows
def extend(raw,candidate,up,cutoff,blob):
    data=snapshot(candidate);original=copy.deepcopy(data);reports=[]
    for kind,specs in (("ONS",ONS),("IADB",IADB)):
        for spec in specs:
            stage=copy.deepcopy(data)
            try:
                r=one(stage,up,raw,cutoff,blob,spec,kind)
                need(verify_shared_registry(raw,stage)==46,"UK shared registry")
                data=stage;reports.append(r)
            except Exception as e:reports.append({"currency":"GBP","id":spec[0],"status":"BLOCKED_SOURCE_REVIEW","reason":str(e)[:250],"added":0})
    try:review=diagnostics(data,up)
    except Exception as e:review=[{"status":"BLOCKED_DIAGNOSTIC","reason":str(e)[:250],"added":0}]
    count=lambda d:sum(len(s["dates"]) for v in d["macro"].values() for s in v)
    need(count(data)-count(original)==sum(r["added"] for r in reports),"UK conservation")
    if data==original:return candidate,reports,review
    m=PAT.search(candidate)
    payload=json.dumps(data,ensure_ascii=False,separators=(",",":"),allow_nan=False).replace("<","\\u003c").encode()
    out=candidate[:m.start(1)]+payload+candidate[m.end(1):]
    need(PAT.sub(b"",out)==PAT.sub(b"",raw) and snapshot(out)==data,"UK HTML integrity")
    return out,reports,review
