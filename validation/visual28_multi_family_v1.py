"""Grouped SECO, BoE IADB and RBNZ diagnostics; no automatic admission before review."""
import copy,csv,io,json,re,math
from collections import defaultdict,Counter
from datetime import datetime,date
from decimal import Decimal
from html.parser import HTMLParser
from urllib.parse import urlparse,urljoin,urlencode
from concurrent.futures import ThreadPoolExecutor
from openpyxl import load_workbook
from validation.visual28_guarded_append_v1 import need,digest,PAT,snapshot,SHARED_REGISTRY,verify_shared_registry
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_eurostat_direct_bulk_v1 import history,ending,period,format_period
SECO_URL="https://scheduler.swissdatas.ch/scheduled/ch-seco-gdp.csv"
SECO_HASH="aa623b6a0cef330c56634f488376f5fb1027b6e1125995d351544e9b312945ea"
def cmp(s,values,f,cutoff,r,tolerance=0):
    a=history(s,f);lo,hi=min(a),max(a);b={d:v for d,v in values.items() if lo<=d<=hi};common=set(a)&set(b)
    diffs=[d for d in common if abs(a[d]-b[d])>Decimal(str(tolerance))]
    r.update(overlap=len(common),different=len(diffs),missing_source=len(set(a)-set(b)),extra_source=len(set(b)-set(a)),max_abs_difference=str(max((abs(a[d]-b[d]) for d in common),default=Decimal(0))),prospective_new=sum(d>hi and ending(d,f)<=cutoff for d in values),tolerance=str(tolerance))
    r["status"]=("READ_ONLY_EXACT_MATCH" if a==b else "READ_ONLY_ROUNDING_MATCH") if len(common)>=20 and set(a)==set(b) and not diffs else "HISTORY_REVIEW"
def seco(data,cutoff,admit=None):
    entries=[(i,data["macro"]["CHF"][i]) for i in [22,24,25,27,28,*range(50,79)]]
    try:
        raw,h=get(SECO_URL);txt=raw.decode("utf-8-sig");dialect=csv.Sniffer().sniff(txt[:4096],delimiters=",;\t")
        reader=csv.DictReader(io.StringIO(txt),dialect=dialect);fields=reader.fieldnames
        need(fields and len(fields)==len(set(fields)),"SECO header uniqueness")
        print("VISUAL28_SECO_SCHEMA",json.dumps({"fields":fields,"sha256":h},ensure_ascii=False),flush=True)
        # Resolve explicit dimension columns, never infer by numerical correlation.
        normalized={re.sub(r"[^a-z0-9]","",x.lower()):x for x in fields}
        def pick(names):
            hits=[normalized[k] for k in names if k in normalized]
            need(len(hits)==1,"SECO dimension unavailable "+str(names));return hits[0]
        dc=pick(("date","period","time","timeperiod","quarter"))
        vc=pick(("value","values","obsvalue"))
        ec=pick(("structure",))
        uc=pick(("type",))
        ac=pick(("seasadj",))
        vals=defaultdict(dict)
        for x in reader:
            if x[vc] in ("",None,"NA",":"):continue
            key=(x[ec],x[uc],x[ac]);d=period(x[dc],"Q");q=Decimal(x[vc])
            need(q.is_finite() and d not in vals[key],"SECO observation uniqueness")
            vals[key][d]=q
        err=None
    except Exception as e:err=str(e)[:250]
    reports=[]
    for i,s in entries:
        r={"currency":"CHF","site_index":i,"label":s["label"],"source_series_id":s.get("source_series_id"),"added":0}
        try:
            need(err is None,err or "SECO unavailable")
            p=s["current_vintage_provenance"];route=s["external_sync_route"]
            sid=s["source_series_id"];need(p["source_series_id"]==route["source_series_id"]==sid and p["sha256"]==route["sha256"]==SECO_HASH and p["source_file"]=="ch-seco-gdp.csv" and p["status"]=="OFFICIAL_CURRENT_ARCHIVE_NOT_POINT_IN_TIME","SECO pinned archive")
            key=tuple(sid.split(":")[0].split("/"));need(key in vals,"SECO exact series")
            a=vals[key];keys=sorted(a);v={}
            if s["unit"]=="Index 2005 Q1=100":
                need(p["transformation"]=="index" and "2005-Q1" in a,"SECO index base");v={k:Decimal(str(100*float(q)/float(a["2005-Q1"]))) for k,q in a.items()}
            else:
                lag=4 if "YoY" in s["unit"] else 1
                need((lag==4 and "YoY" in p["transformation"]) or (lag==1 and "qoq" in p["transformation"].lower()),"SECO transformation")
                for k in keys:
                    n=int(k[:4])*4+int(k[-1])-1-lag;prev=f"{n//4}-Q{n%4+1}"
                    if prev in a and a[prev]!=0:v[k]=Decimal(str(100*(float(a[k])/float(a[prev])-1)))
            r.update(source_sha256=h,source_url=SECO_URL,original_archive_bytes_verified=h==SECO_HASH)
            cmp(s,v,"Q",cutoff,r,1e-10)
            if admit is not None:admit(s,v,r)
        except Exception as e:r.update(status="BLOCKED_SOURCE_REVIEW",reason=str(e)[:250])
        reports.append(r)
    return reports
def boe(data,cutoff):
    entries=[(i,data["macro"]["GBP"][i]) for i in range(222,227)]
    codes=[s["source_series_id"] for i,s in entries];start=min(min(history(s,"M")) for i,s in entries)
    params={"CSVF":"TT","DAT":"RNG","FD":"1","FM":"Jan","FNY":"Y","FY":start[:4],"Filter":"N","FromSeries":"1","SeriesCodes":",".join(codes),"TD":str(cutoff.day),"TM":cutoff.strftime("%b"),"TY":str(cutoff.year),"ToSeries":"50","UsingCodes":"Y","VPD":"Y","VFD":"N","csv.x":"yes"}
    url="https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?"+urlencode(params)
    try:
        raw,h=get(url);reader=csv.DictReader(io.StringIO(raw.decode("utf-8-sig")));fields=reader.fieldnames;print("VISUAL28_BOE_HEADER",json.dumps(fields,ensure_ascii=False),flush=True);need(fields and fields[0].strip().lower()=="date" and set(x.strip() for x in fields[1:])==set(codes),"BoE grouped exact column IDs");col={x.strip():x for x in fields[1:]}
        values=defaultdict(dict)
        for x in reader:
            d=datetime.strptime(x[fields[0]].strip(),"%d %b %Y").strftime("%Y-%m")
            for c in codes:
                v=x[col[c]]
                if v in ("",None,".."):continue
                q=Decimal(v);need(d not in values[c] and q.is_finite(),"BoE observation uniqueness");values[c][d]=q
        err=None
    except Exception as e:err=str(e)[:250]
    reports=[]
    for i,s in entries:
        c=s["source_series_id"];r={"currency":"GBP","site_index":i,"label":s["label"],"source_series_id":c,"added":0}
        try:
            need(err is None,err or "BoE unavailable")
            p=s["current_vintage_provenance"];need(p["archive_locator"]==c and p["status"]=="OFFICIAL_ARCHIVE_OVERLAP_VERIFIED_NOT_PIT" and s["unit"]=="Percent","BoE archive identity")
            r.update(source_url=url,source_sha256=h,live_unit_review=True);cmp(s,values[c],"M",cutoff,r)
        except Exception as e:r.update(status="BLOCKED_SOURCE_REVIEW",reason=str(e)[:250])
        reports.append(r)
    return reports
class Links(HTMLParser):
    def __init__(self):super().__init__(convert_charrefs=True);self.links=[]
    def handle_starttag(self,tag,attrs):
        if tag=="a":self.links.append(dict(attrs).get("href",""))
def nz(data,cutoff):
    entries=[(i,data["macro"]["NZD"][i],name) for i,name in [(18,"hc5.xlsx"),(19,"hc30.xlsx"),(20,"hc50.xlsx"),(21,"hc50.xlsx"),(22,"hc5.xlsx"),(23,"hc5.xlsx")]]
    groups=defaultdict(list)
    for i,s,name in entries:groups[name].append((i,s))
    reports=[]
    for name,rows in groups.items():
        wb=None
        try:
            page=rows[0][1]["source_url"];raw,ph=get(page);parser=Links();parser.feed(raw.decode("utf-8-sig"))
            links=set()
            for href in parser.links:
                u=urlparse(urljoin(page,href))
                if u.scheme=="https" and u.hostname in ("www.rbnz.govt.nz","rbnz.govt.nz") and not u.username and not u.password and u.path.lower().endswith("/"+name):links.add(u.geturl())
            need(len(links)==1,"RBNZ workbook link count "+str(len(links)))
            url=next(iter(links));raw,h=get(url);wb=load_workbook(io.BytesIO(raw),read_only=True,data_only=True);ws=wb["Data"]
            table=list(ws.values);err=None
        except Exception as e:err=str(e)[:250]
        finally:
            if wb is not None:wb.close()
        for i,s in rows:
            c=s["source_series_id"];r={"currency":"NZD","site_index":i,"label":s["label"],"source_series_id":c,"added":0}
            try:
                need(err is None,err or "RBNZ unavailable")
                route=s["external_sync_route"];need(route["source_series_id"]==c and name in s["history_note"],"RBNZ pinned workbook identity")
                hits=[(n,j) for n,row in enumerate(table[:40]) for j,v in enumerate(row) if v==c];need(len(hits)==1,"RBNZ exact code cell")
                n,j=hits[0];meta=[str(row[j]) for row in table[:n+1] if len(row)>j and row[j] is not None]
                r.update(source_url=url,source_sha256=h,release_page_sha256=ph,column_metadata=meta)
                values={}
                for row in table[n+1:]:
                    if not row or len(row)<=j or not isinstance(row[0],(date,datetime)) or row[j] in (None,"",".."):continue
                    d=row[0].strftime("%Y-%m");q=Decimal(str(row[j]));need(d not in values and q.is_finite(),"RBNZ observation uniqueness");values[d]=q
                cmp(s,values,"M",cutoff,r)
            except Exception as e:r.update(status="BLOCKED_SOURCE_REVIEW",reason=str(e)[:250])
            reports.append(r)
    return reports
def review(data,cutoff):
    with ThreadPoolExecutor(max_workers=2) as pool:
        groups=list(pool.map(lambda f:f(data,cutoff),(seco,boe)))
    groups.append([{"currency":"NZD","site_index":i,"label":data["macro"]["NZD"][i]["label"],"source_series_id":data["macro"]["NZD"][i]["source_series_id"],"added":0,"status":"DEFERRED_SOURCE_ACCESS","reason":"Publisher HTTP 403 in run 48107435675; no repeated access attempt"} for i in range(18,24)])
    rows=[r for group in groups for r in group];need(len(rows)==45,"multi-family cohort")
    return {"publication":False,"new_admissions":0,"statuses":dict(Counter(r["status"] for r in rows)),"rows":rows}

def extend(raw,candidate,cutoff):
    data=snapshot(candidate);original=copy.deepcopy(data);registry=json.loads(SHARED_REGISTRY.search(raw).group(1))
    def admit(s,values,r):
        if r["status"] not in ("READ_ONLY_EXACT_MATCH","READ_ONLY_ROUNDING_MATCH"):return
        i=r["site_index"];a=history(s,"Q");hi=max(a)
        need(not s.get("latest_only") and not s.get("engine_series_id"),"SECO row identity")
        need(ending(hi,"Q")<=cutoff,"SECO future stored period")
        # Only the single reviewed index transformation may use the tested floating-point tolerance.
        if r["status"]=="READ_ONLY_ROUNDING_MATCH":need(i==24 and Decimal(r["max_abs_difference"])<=Decimal("1e-10"),"SECO unreviewed rounding")
        tail=sorted((d,v) for d,v in values.items() if d>hi and ending(d,"Q")<=cutoff)
        if not tail:r["status"]="DIRECT_CONTRACT_MATCH_NO_TAIL";return
        need(not any(link["c"]=="CHF" and link["label"]==s["label"] and all(s.get(k)==v for k,v in link["macro_identity"].items()) for link in registry),"SECO linked row needs dependency contract")
        out=copy.deepcopy(s)
        out["dates"] += [format_period(d,"Q",s["last_date"]) for d,v in tail]
        out["values"] += [float(v) for d,v in tail]
        out.update(last_date=out["dates"][-1],last_value=out["values"][-1],observation_count=len(out["dates"]))
        need(history(out,"Q")==a|dict(tail),"SECO roundtrip")
        r.update(status="DIRECT_APPEND_TESTED",added=len(tail),last_date=out["last_date"],first_release_PIT_certified=False,observed_as_of=cutoff.isoformat())
        out["staging_update_receipt"]=copy.deepcopy(r);data["macro"]["CHF"][i]=out
    rows=seco(data,cutoff,admit)
    count=lambda d:sum(len(s["dates"]) for v in d["macro"].values() for s in v)
    need(len(rows)==34 and count(data)-count(original)==sum(r["added"] for r in rows),"SECO conservation")
    need(verify_shared_registry(raw,data)==46,"SECO registry")
    if data!=original:
        m=PAT.search(candidate)
        payload=json.dumps(data,ensure_ascii=False,separators=(",",":"),allow_nan=False).replace("<","\\u003c").encode()
        candidate=candidate[:m.start(1)]+payload+candidate[m.end(1):]
        need(PAT.sub(b"",candidate)==PAT.sub(b"",raw) and snapshot(candidate)==data,"SECO HTML integrity")
    return candidate,rows
