"""Pinned FRED USA contracts. Verify actual official CSV before any append; never publish."""
import copy,csv,io,json,re,urllib.parse
from decimal import Decimal
from validation.visual28_guarded_append_v1 import PAT,ENGINE_URL,need,sha,snapshot,series,uk_series,uk_end,day,digest,verify_shared_registry,SHARED_REGISTRY
from validation.visual28_liquidity_batch_v1 import get,compare,compare_direct,append
# id suffix, FRED code, label, site unit, engine unit, frequency, FRED unit + adjustment, route, site source id
SPECS=[
 ("INDPRO_history_value","INDPRO","Produzione industriale","Index 2022=100","Index 2022=100","M","index 2022=100 , seasonally adjusted","engine","id"),
 ("PI_history_PI","PI","Reddito personale","Billions of Dollars","Billions of Dollars","M","billions of dollars , seasonally adjusted annual rate","engine","id"),
 ("RRSFS_history_value","RRSFS","Retail sales reali","Millions of 1982-84 CPI Adjusted Dollars","Millions of 1982-84 CPI Adjusted Dollars","M","millions of 1982-84 cpi adjusted dollars , seasonally adjusted","fred","id"),
 ("PSAVERT_history_PSAVERT","PSAVERT","Tasso di risparmio","Percent","Percent","M","percent , seasonally adjusted annual rate","fred","id"),
 ("CPILFESL_history_value","CPILFESL","CPI core","Index 1982-1984=100","Index 1982-1984=100","M","index 1982-1984=100 , seasonally adjusted","fred","code"),
 ("CPIAUCSL_history_value","CPIAUCSL","CPI headline","Index 1982-1984=100","Index 1982-1984=100","M","index 1982-1984=100 , seasonally adjusted","fred","code"),
 ("PCEPILFE_history_value","PCEPILFE","Core PCE","Index 2017=100 SA","Index 2017=100","M","index 2017=100 , seasonally adjusted","fred","id"),
 ("PCEPI_history_value","PCEPI","PCE headline","Index 2017=100 SA","Index 2017=100 SA","M","index 2017=100 , seasonally adjusted","fred","id"),
 ("JTSHIR_history_JTSHIR","JTSHIR","JOLTS — hires","Rate, seasonally adjusted","Rate, seasonally adjusted","M","rate , seasonally adjusted","fred",None),
 ("JTSJOL_history_value","JTSJOL","JOLTS — job openings","Thousands of job openings, seasonally adjusted","Thousands of job openings, seasonally adjusted","M","level in thousands , seasonally adjusted","fred",None),
 ("JTSQUR_history_JTSQUR","JTSQUR","JOLTS — quits","Rate, seasonally adjusted","Rate, seasonally adjusted","M","rate , seasonally adjusted","fred",None),
 ("CCSA_history_CCSA","CCSA","Sussidi disoccupazione continuativi","Number","Number","W","number , seasonally adjusted","fred",None),
 ("HOUST_history_HOUST","HOUST","Housing starts","Thousands of Units","Thousands of Units","M","thousands of units , seasonally adjusted annual rate","fred","id"),
 ("PERMIT_history_PERMIT","PERMIT","Permessi edilizi","Thousands of Units","Thousands of Units","M","thousands of units , seasonally adjusted annual rate","fred","id"),
 ("HSN1F_history_HSN1F","HSN1F","Vendite nuove case","Thousands, seasonally adjusted annual rate","Thousands, seasonally adjusted annual rate","M","thousands , seasonally adjusted annual rate","fred",None),
 ("TOTBKCR_history_value","TOTBKCR","Credito bancario totale","Billions of U.S. Dollars","Billions of U.S. Dollars","W","billions of u.s. dollars , seasonally adjusted","fred","code"),
 ("WALCL_history_value","WALCL","Fed — totale attivi","Millions of U.S. Dollars","Millions of U.S. Dollars","W","millions of u.s. dollars , not seasonally adjusted","fred",None),
 ("M2SL_history_value","M2SL","M2","Billions of U.S. dollars, seasonally adjusted","Billions of U.S. dollars, seasonally adjusted","M","billions of dollars , seasonally adjusted","engine",None),
 ("WRESBAL_history_value","WRESBAL","Riserve bancarie","Millions of U.S. Dollars","Millions of U.S. Dollars","W","millions of u.s. dollars , not seasonally adjusted","fred",None),
 ("NFCI_history_value","NFCI","Chicago NFCI","Index","Index","W","index , not seasonally adjusted","fred","code"),
 ("DGS2_history_DGS2","DGS2","Treasury 2Y","Percent","Percent","D","percent , not seasonally adjusted","fred",None),
 ("DGS5_history_DGS5","DGS5","Treasury 5Y","Percent","Percent","D","percent , not seasonally adjusted","fred",None),
 ("DGS10_history_DGS10","DGS10","Treasury 10Y","Percent","Percent","D","percent , not seasonally adjusted","fred",None),
 ("DGS30_history_DGS30","DGS30","Treasury 30Y","Percent","Percent","D","percent , not seasonally adjusted","fred",None)]
def history(r,f):
    return series(r) if f=="D" else uk_series(r,f)
def end(d,f):
    return day(d) if f=="D" else uk_end(d,f)
def direct(code,start,b,f):
    url="https://fred.stlouisfed.org/graph/fredgraph.csv?"+urllib.parse.urlencode({"id":code,"cosd":start+"-01" if f=="M" else start})
    raw,h=get(url);reader=csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    need(reader.fieldnames in (["observation_date",code],["DATE",code]),"FRED CSV identity")
    datekey=reader.fieldnames[0];values={}
    for r in reader:
        v=r[code]
        if v in ("",".","NA",None):continue
        d=day(r[datekey]).isoformat()
        if f=="M":
            need(d.endswith("-01"),"FRED monthly anchor");d=d[:7]
        need(d not in values,"duplicate FRED period")
        values[d]=Decimal(v);need(values[d].is_finite(),"FRED value")
    need(set(b)<=set(values),"FRED missing source history")
    need(all(Decimal(str(v))==values[d] for d,v in b.items()),"FRED direct value discrepancy")
    return {"source_csv_sha256":h,"source_csv_url":url,"official_overlap":len(b)}
def run_one(data,up,raw,spec,cutoff,blob):
    suffix,code,label,siteunit,engineunit,f,units,route,sourceid=spec
    ident="US_"+suffix
    hits=[(i,r) for i,r in enumerate(data["macro"]["USD"]) if r.get("engine_series_id")==ident]
    src=[r for r in up["USD"] if r["id"]==ident]
    need(len(hits)==len(src)==1,"FRED unique identity")
    i,s=hits[0];r=src[0]
    need(s["label"]==r["label"]==label and s["unit"]==siteunit and r["unit"]==engineunit and r["frequency"]==f and s["frequency"]=={"M":"monthly","W":"weekly","D":"daily"}[f],"FRED unit/frequency/label")
    need(s.get("source_series_id")==({"id":ident,"code":code,None:None}[sourceid]),"site source id")
    url="https://fred.stlouisfed.org/series/"+code
    need(s["source_url"]==(url if route=="fred" else ENGINE_URL),"site source route")
    need(s.get("fred_series_id") in (None,code),"site FRED id")
    p=r["current_vintage_provenance"]
    need(p["status"]=="FRED_PUBLISHED_CURRENT_REVISED_HISTORY_NOT_PIT" and p["source_series_id"]==code and p["source_url"]==url and p["source_units_verified"]==units and p["source_series_first_release_PIT_certified"] is False,"FRED provenance")
    need(digest(p["source_csv_sha256"]) and digest(p["source_metadata_sha256"]) and day(p["runner_first_seen_utc"][:10])<=cutoff,"FRED receipt")
    a,b=history(s,f),history(r,f)
    need(s["observation_count"]==len(a) and end(max(a),f)<=cutoff and end(max(b),f)<=cutoff,"FRED count/date")
    overlap=compare(a,b)
    tail=sorted((d,v) for d,v in b.items() if d>max(a))
    receipt={"status":"CONTRACT_MATCH_NO_NEW_DATA" if not tail else "UNPUBLISHED_SHADOW","currency":"USD","id":ident,"fred_id":code,"overlap_exact":overlap,"added":len(tail),"last_date":s["last_date"],"engine_receipt_sha256":p["source_csv_sha256"],"engine_metadata_sha256":p["source_metadata_sha256"],"upstream_blob":blob,"first_release_PIT_certified":False,"direct_source_checked":False}
    if not tail:return receipt
    # A new observation must also be reconciled to the actual official CSV.
    receipt.update(direct(code,min(b),b,f),direct_source_checked=True)
    if f=="D":
        out=copy.deepcopy(s);out["dates"] += [d for d,_ in tail];out["values"] += [v for _,v in tail]
        out.update(last_date=out["dates"][-1],last_value=out["values"][-1],observation_count=len(out["dates"]),staging_update_receipt=receipt)
    else:out=append(s,tail,f,receipt)
    need(history(out,f)==a|dict(tail),"FRED append scope")
    registry=json.loads(SHARED_REGISTRY.search(raw).group(1))
    for link in registry:
        if link["c"]!="USD" or link["macro_identity"].get("engine_series_id")!=ident:continue
        view=data[link["section"]]["USD"][link["k"]]
        need(all(view.get(k)==v for k,v in link["view_identity"].items()),"FRED shared view identity")
        va=history(view,f)
        need({d:v for d,v in a.items() if min(va)<=d<=max(va)}==va and max(va)==max(a),"FRED shared view overlap")
        if f=="D":
            vo=copy.deepcopy(view);vo["dates"] += [d for d,_ in tail];vo["values"] += [v for _,v in tail]
            vo.update(last_date=vo["dates"][-1],last_value=vo["values"][-1])
            if "observation_count" in vo:vo["observation_count"]=len(vo["dates"])
        else:vo=append(view,tail,f)
        need(history(vo,f)==va|dict(tail),"FRED shared view append")
        data[link["section"]]["USD"][link["k"]]=vo
    data["macro"]["USD"][i]=out;receipt["last_date"]=out["last_date"]
    return receipt
def extend(raw,candidate,up,cutoff,blob):
    data=snapshot(candidate);original=copy.deepcopy(data);reports=[]
    for spec in SPECS:
        stage=copy.deepcopy(data)
        try:
            r=run_one(stage,up,raw,spec,cutoff,blob)
            need(verify_shared_registry(raw,stage)==46,"FRED shared registry")
            data=stage;reports.append(r)
        except Exception as e:
            reports.append({"currency":"USD","id":"US_"+spec[0],"status":"BLOCKED_SOURCE_REVIEW","reason":str(e)[:250],"added":0})
    count=lambda d:sum(len(s["dates"]) for v in d["macro"].values() for s in v)
    need(count(data)-count(original)==sum(r["added"] for r in reports),"FRED conservation")
    if data==original:return candidate,reports
    m=PAT.search(candidate)
    payload=json.dumps(data,ensure_ascii=False,separators=(",",":"),allow_nan=False).replace("<","\\u003c").encode()
    out=candidate[:m.start(1)]+payload+candidate[m.end(1):]
    need(PAT.sub(b"",out)==PAT.sub(b"",raw) and snapshot(out)==data,"FRED HTML integrity")
    return out,reports
