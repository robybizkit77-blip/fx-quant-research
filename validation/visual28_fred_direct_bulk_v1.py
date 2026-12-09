"""Bulk FRED table connector: one retrieval per ID, full history reconciliation.
Only prior explicitly verified identity routes or pinned reviewed metadata contracts
with matching live definitions and full history can append. All other rows are diagnostic; never replace the seed or publish.
"""
import copy,json,re,calendar,csv,io
from datetime import date,datetime
from decimal import Decimal
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from urllib.parse import urlparse
from collections import Counter
from validation.visual28_guarded_append_v1 import PAT,need,sha,snapshot,verify_shared_registry,SHARED_REGISTRY
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_source_catalog_v1 import exact_fred_id

class Tables(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True);self.rows=[];self.row=None;self.cell=None
    def handle_starttag(self,tag,attrs):
        if tag=="tr":self.row=[]
        elif tag in ("td","th") and self.row is not None:self.cell=[]
    def handle_data(self,d):
        if self.cell is not None:self.cell.append(d)
    def handle_endtag(self,tag):
        if tag in ("td","th") and self.cell is not None and self.row is not None:
            self.row.append(" ".join(" ".join(self.cell).split()));self.cell=None
        elif tag=="tr" and self.row is not None:self.rows.append(self.row);self.row=None;self.cell=None

META=("Title","Series ID","Source","Seasonal Adjustment","Frequency","Units","Last Updated")
def fetch(code):
    url="https://fred.stlouisfed.org/data/"+code
    raw,h=get(url);p=Tables();p.feed(raw.decode("utf-8-sig"))
    meta={};values={}
    for row in p.rows:
        if len(row)<2:continue
        k,v=row[:2];k=k.strip().rstrip(":")
        if k in META:
            need(k not in meta or meta[k]==v,"FRED conflicting metadata")
            meta[k]=v
        elif re.fullmatch(r"\d{4}-\d{2}-\d{2}",k):
            date.fromisoformat(k)
            if v in ("",".","NA","N/A"):continue
            val=Decimal(v.replace(",",""))
            need(val.is_finite() and k not in values,"FRED duplicate/nonfinite observation")
            values[k]=val
    need(set(META)<=set(meta) and meta["Series ID"]==code,"FRED table identity/metadata")
    # RRP has sparse early observations; a truncated table can contain fewer
    # than 20 nonmissing values. Require independent complete CSV and exact
    # reconciliation with every observed table value, then full site overlap.
    need(len(values)>=(1 if code=="RRPONTSYD" else 20),"FRED table observations")
    if code in {"T5YIE","T5YIFR","WDTGAL","RRPONTSYD"}:
        csvurl="https://fred.stlouisfed.org/graph/fredgraph.csv?id="+code+"&cosd=1900-01-01"
        raw_csv,csv_hash=get(csvurl)
        reader=csv.reader(io.StringIO(raw_csv.decode("utf-8-sig")))
        header=next(reader)
        need(len(header)==2 and header[0].lower() in ("date","observation_date") and header[1]==code,"FRED CSV identity")
        complete={}
        for row in reader:
            need(len(row)==2,"FRED CSV shape")
            d,v=row;date.fromisoformat(d)
            if v in ("",".","NA","N/A"):continue
            q=Decimal(v);need(q.is_finite() and d not in complete,"FRED CSV observation")
            complete[d]=q
        need((len(complete)>=len(values) and len(complete)>=3381 if code=="RRPONTSYD" else len(complete)>len(values)) and all(complete.get(d)==v for d,v in values.items()),"FRED CSV/table reconciliation")
        meta["Metadata Table SHA256"]=h
        meta["Metadata Table URL"]=url
        return meta,complete,csv_hash,csvurl
    return meta,values,h,url
def fetch_safe(code):
    try:return code,fetch(code),None
    except Exception as e:return code,None,str(e)[:250]
def normalized(s):
    return " ".join(str(s or "").strip().casefold().split())
def period(s,f):
    need(type(s)==str,"site date type")
    if len(s)==7 and f=="monthly":s+="-01"
    d=date.fromisoformat(s)
    if f=="monthly":need(d.day==1,"FRED month anchor")
    if f=="quarterly":need(d.day==1 and d.month in (1,4,7,10),"FRED quarter anchor")
    need(f in ("daily","weekly","monthly","quarterly"),"unsupported frequency")
    return d.isoformat()
def ending(s,f):
    d=date.fromisoformat(s)
    if f in ("monthly","quarterly"):
        m=d.month+(2 if f=="quarterly" else 0)
        return date(d.year,m,calendar.monthrange(d.year,m)[1])
    return d
# These four exact SLOOS series are surveys released within the named
# quarter, not full-quarter aggregate observations. Keep the existing
# metadata contracts, full overlap and latest-update cutoff checks.
SLOOS_PINS={("USD",74,"DRTSCIS"),("USD",75,"DRTSCLCC"),("USD",76,"DRSDCILM"),("USD",77,"DRSDCIS")}
def observed_by(s,c,i,code,meta,day,cutoff):
    if (c,i,code) not in SLOOS_PINS:
        return ending(day,s["frequency"])<=cutoff
    from validation.visual28_fred_metadata_contracts_v1 import reviewed
    if not reviewed(s,c,i,code,meta,s["observation_count"]):return False
    # FRED's live update date is evidence of current availability, not
    # a first-release timestamp or a historical point-in-time guarantee.
    match=re.fullmatch(r"([A-Z][a-z]{2} \d{1,2}, \d{4}) \d{1,2}:\d{2} [AP]M (?:CST|CDT)",meta.get("Last Updated",""))
    if match:
        released=datetime.strptime(match[1],"%b %d, %Y").date()
    else:
        match=re.fullmatch(r"(\d{4}-\d{2}-\d{2}) \d{1,2}:\d{2} [AP]M (?:CST|CDT)",meta.get("Last Updated",""))
        if not match:return False
        released=date.fromisoformat(match[1])
    return date.fromisoformat(day)<=released<=cutoff
def site_history(s):
    ds,vs=s["dates"],s["values"];f=s["frequency"]
    keys=[period(d,f) for d in ds]
    need(keys and keys==sorted(set(keys)) and len(keys)==len(vs)==s["observation_count"],"FRED site inventory")
    need(s["last_date"]==ds[-1] and s["last_value"]==vs[-1],"FRED site summary")
    need(all(type(v) in (int,float) and Decimal(str(v)).is_finite() for v in vs),"FRED site values")
    return dict(zip(keys,map(lambda v:Decimal(str(v)),vs)))
def route_matches(s,code,m):
    r=s.get("external_sync_route") or {}
    need(r.get("provider")=="FRED" and r.get("series_code")==code and r.get("metadata_url")=="https://fred.stlouisfed.org/series/"+code,"prior source identity incomplete")
    need(r.get("status") in ("fred_stored_history_verified","fred_stored_history_reconciled") and r.get("transform") in ("identity","identity candidate"),"prior identity verification incomplete or derived")
    need(r.get("verified_mismatches")==0 and r.get("verified_overlap_observations",0)>=20,"prior overlap evidence")
    expected_f=normalized(r.get("source_frequency"));live_f=normalized(m["Frequency"])
    need(expected_f==live_f and live_f.split(",")[0]==s["frequency"],"native frequency changed")
    u=normalized(m["Units"]);sa=normalized(m["Seasonal Adjustment"]);expected=normalized(r.get("source_unit"))
    prior_sa=normalized(r.get("source_seasonal_adjustment"))
    aliases={"seasonally adjusted":"sa","seasonally adjusted annual rate":"saar","not seasonally adjusted":"nsa"}
    if prior_sa:
        need(prior_sa==sa,"seasonal adjustment changed")
        need(expected in (u,u+", "+sa,u+", "+aliases.get(sa,"INVALID")),"source unit changed")
    else:
        need(expected in (u+", "+sa,u+", "+aliases.get(sa,"INVALID")),"prior adjustment metadata incomplete")
    if r.get("source_publisher"):need(normalized(r["source_publisher"])==normalized(m["Source"]),"publisher changed")
    return True
def assess(s,c,i,code,result,cutoff):
    meta,official,h,url=result
    a=site_history(s);f=s["frequency"]
    official={period(d,f):v for d,v in official.items()}
    lo,hi=min(a),max(a)
    b={d:v for d,v in official.items() if lo<=d<=hi}
    common=a.keys()&b.keys();diff=sorted(d for d in common if a[d]!=b[d])
    tail=sorted((d,v) for d,v in official.items() if d>hi and observed_by(s,c,i,code,meta,d,cutoff))
    receipt={"currency":c,"site_index":i,"fred_id":code,"label":s["label"],"site_unit":s["unit"],"site_frequency":f,"official_metadata":meta,"source_url":url,"source_sha256":h,"overlap":len(common),"different":len(diff),"missing_site":len(b.keys()-a.keys()),"missing_official":len(a.keys()-b.keys()),"prospective_new":len(tail),"added":0,"last_date":s["last_date"],"latest_official":max(official),"first_release_PIT_certified":False}
    if diff:receipt["max_abs_difference"]=str(max(abs(a[d]-b[d]) for d in diff))
    if len(common)<20 or a!=b:
        receipt.update(status="HISTORY_REVIEW",reason="full exact overlap not confirmed");return receipt,[]
    try:
        try:route_matches(s,code,meta);receipt["metadata_contract"]="PRIOR_ROUTE"
        except Exception as prior_error:
            from validation.visual28_fred_metadata_contracts_v1 import reviewed
            need(reviewed(s,c,i,code,meta,len(common)),str(prior_error))
            receipt["metadata_contract"]="EXPLICIT_REVIEW_48079107758"
    except Exception as e:
        receipt.update(status="DIRECT_REVIEW_ONLY",reason=str(e));return receipt,[]
    if not observed_by(s,c,i,code,meta,hi,cutoff):
        receipt.update(status="BLOCKED_SOURCE_REVIEW",reason="future local period or unrecognized survey release date",release_metadata=meta.get("Last Updated"),cutoff=str(cutoff),last_period=hi)
        return receipt,[]
    receipt.update(status="DIRECT_CONTRACT_MATCH_NO_TAIL" if not tail else "DIRECT_CONTRACT_PENDING_APPEND")
    return receipt,tail
def extend(raw,candidate,cutoff):
    data=snapshot(candidate);original=copy.deepcopy(data);groups={}
    for c,rows in data["macro"].items():
        for i,s in enumerate(rows):
            if s.get("engine_series_id"):continue
            u=urlparse(s["source_url"]);code=exact_fred_id(s,u)
            if code and s.get("fred_series_id") in (None,"",code):groups.setdefault(code,[]).append((c,i))
    need(sum(map(len,groups.values()))==71 and len(groups)==69,"reviewed FRED candidate inventory")
    with ThreadPoolExecutor(max_workers=4) as pool:
        fetched={code:(result,error) for code,result,error in pool.map(fetch_safe,sorted(groups))}
    reports=[]
    registry=json.loads(SHARED_REGISTRY.search(raw).group(1))
    for code,positions in groups.items():
        result,error=fetched[code]
        for c,i in positions:
            s=data["macro"][c][i]
            try:
                need(result is not None,error or "FRED retrieval failed")
                receipt,tail=assess(s,c,i,code,result,cutoff)
                if tail:
                    # Shared or derived rows require a dedicated dependency contract.
                    links=[x for x in registry if x["c"]==c and x["label"]==s["label"] and all(s.get(k)==v for k,v in x["macro_identity"].items())]
                    if links:
                        receipt.update(status="DIRECT_REVIEW_ONLY",reason="shared dependency requires explicit append contract")
                    else:
                        old=site_history(s);out=copy.deepcopy(s)
                        out["dates"] += [d[:7] if len(s["last_date"])==7 else d for d,_ in tail]
                        out["values"] += [float(v) for _,v in tail]
                        out.update(last_date=out["dates"][-1],last_value=out["values"][-1],observation_count=len(out["dates"]))
                        need(site_history(out)==old|dict(tail),"FRED numeric roundtrip")
                        receipt.update(status="DIRECT_APPEND_TESTED",added=len(tail),last_date=out["last_date"])
                        out["staging_update_receipt"]=copy.deepcopy(receipt);data["macro"][c][i]=out
                reports.append(receipt)
            except Exception as e:reports.append({"currency":c,"site_index":i,"fred_id":code,"label":s["label"],"status":"BLOCKED_SOURCE_REVIEW","reason":str(e)[:250],"added":0})
    count=lambda d:sum(len(s["dates"]) for v in d["macro"].values() for s in v)
    need(count(data)-count(original)==sum(r["added"] for r in reports) and len(reports)==71,"FRED conservation")
    need(verify_shared_registry(raw,data)==46,"FRED shared registry")
    if data==original:return candidate,reports
    m=PAT.search(candidate)
    payload=json.dumps(data,ensure_ascii=False,separators=(",",":"),allow_nan=False).replace("<","\\u003c").encode()
    out=candidate[:m.start(1)]+payload+candidate[m.end(1):]
    need(PAT.sub(b"",out)==PAT.sub(b"",raw) and snapshot(out)==data,"FRED HTML integrity")
    return out,reports
