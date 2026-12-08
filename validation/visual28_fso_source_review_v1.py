"""FSO grouped official source inventory and archive check; no automatic admissions."""
import re
from collections import Counter,defaultdict
from urllib.parse import urlparse,urljoin
from html.parser import HTMLParser
from concurrent.futures import ThreadPoolExecutor
from validation.visual28_guarded_append_v1 import need
from validation.visual28_source_catalog_v1 import host_family
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_swiss_derived_v1 import fso
class Links(HTMLParser):
    def __init__(self):super().__init__(convert_charrefs=True);self.links=[]
    def handle_starttag(self,tag,attrs):
        if tag=="a" and dict(attrs).get("href"):self.links.append(dict(attrs)["href"])
def official(url):
    u=urlparse(url);host=u.hostname or ""
    return u.scheme=="https" and not u.username and not u.password and any(host==d or host.endswith("."+d) for d in ("bfs.admin.ch","statistik.admin.ch"))
def inspect(url):
    try:
        need(official(url),"FSO official HTTPS source")
        raw,h=get(url)
        if raw.startswith(b"PK"):
            from openpyxl import load_workbook
            from io import BytesIO
            wb=load_workbook(BytesIO(raw),read_only=True,data_only=True)
            try:
                sheets=[]
                for ws in wb.worksheets:
                    rows=list(ws.iter_rows(min_row=1,max_row=8,max_col=min(ws.max_column or 20,30),values_only=True))
                    sheets.append({"sheet":ws.title,"rows":ws.max_row,"columns":ws.max_column,"headers":[[str(v)[:150] if v is not None else None for v in row] for row in rows]})
                return {"kind":"WORKBOOK","sha256":h,"sheets":sheets[:15]}
            finally:wb.close()
        if raw.startswith(b"%PDF"):return {"kind":"PDF_NOT_MACHINE_READABLE","sha256":h}
        p=Links();p.feed(raw.decode("utf-8-sig",errors="replace"))
        links=sorted(set(urljoin(url,x) for x in p.links if official(urljoin(url,x)) and (re.search(r"\.xlsx?(?:\?|$)|\.csv(?:\?|$)|/assets/\d+/master|/assetdetail/",x,re.I))))
        return {"kind":"OFFICIAL_PAGE" if p.links else "ARCHIVE_OR_DATA","sha256":h,"candidate_download_links":links[:35],"prefix":raw[:160].decode("utf-8",errors="replace") if not p.links else None}
    except Exception as e:return {"kind":"BLOCKED_SOURCE_ACCESS","reason":str(e)[:250]}
def review(data,cutoff):
    # Explicit reviewed candidate cohort; the immutable seed can have older routes.
    indices=[0,1,2,3,20,21,23,36,37,38,39,84,85,86,87,88]+list(range(161,172))
    entries=[(i,data["macro"]["CHF"][i]) for i in indices]
    need(len(entries)==27,"FSO cohort inventory")
    archive_rows={r["site_index"]:r for r in fso(data,cutoff)}
    urls=sorted(set(s["source_url"] for _,s in entries if s.get("source_url") and official(s["source_url"])))
    with ThreadPoolExecutor(max_workers=3) as pool:
        routes=dict(zip(urls,pool.map(inspect,urls)))
    rows=[]
    for i,s in entries:
        r={"currency":"CHF","site_index":i,"label":s["label"],"source_series_id":s.get("source_series_id"),"source_url":s.get("source_url"),"frequency":s["frequency"],"unit":s["unit"],"last_date":s["last_date"],"engine_id":s.get("engine_series_id"),"seed_source_family":host_family(s.get("source_url"))[0],"route":s.get("external_sync_route"),"provenance":{k:v for k,v in (s.get("current_vintage_provenance") or {}).items() if k not in ("flags_by_period","dates","values","archive_differences")}}
        if i in archive_rows:
            a=archive_rows[i];r.update(status=a["status"],archive_overlap=a.get("overlap"),archive_different=a.get("different"),archive_reason=a.get("reason"),future_release_discovery_required=True)
        else:r["status"]="SOURCE_SCHEMA_REVIEW_REQUIRED"
        rows.append(r)
    return {"publication":False,"new_admissions":0,"statuses":dict(Counter(r["status"] for r in rows)),"rows":rows,"distinct_source_routes":len(urls),"route_diagnostics":routes,"cpi_review":cpi_review(data,cutoff)}

# Exact published annual-change sheet, not a reconstruction from CPI index levels.
def cpi_review(data,cutoff,admit=None,latest=None):
    from datetime import date,datetime
    from decimal import Decimal
    from io import BytesIO
    from openpyxl import load_workbook
    from validation.visual28_eurostat_direct_bulk_v1 import history,ending
    current="https://dam-api.bfs.admin.ch/hub/api/dam/assets/37071038/master"
    original="https://dam-api.bfs.admin.ch/hub/api/dam/assets/36970583/master"
    pins={3:"100_100",36:"1819_118",37:"1819_119",38:"110_101",39:"110_102"}
    def load(url,expected):
        raw,h=get(url);need(expected is None or h==expected,"pinned workbook hash")
        wb=load_workbook(BytesIO(raw),read_only=True,data_only=True)
        try:
            ws=wb["VAR_m-12"];it=ws.iter_rows(values_only=True)
            top=[next(it) for _ in range(4)]
            head=top[-1];need(tuple(head[:5])==("Code","PosNo","PosType","Level","COICOP") and head[12]=="PosTxt_E" and "Vorjahresmonat (%)" in str(top[0][5]),"FSO annual change schema")
            cols={j:d.strftime("%Y-%m") for j,d in enumerate(head) if isinstance(d,(date,datetime))}
            need(len(cols)==len(set(cols.values())),"unique monthly columns")
            out={}
            for row_number,row in enumerate(it,5):
                if not row or not row[0]:continue
                code=str(row[0]);title=str(row[12]).strip()
                if code not in pins.values() and not re.search(r"core inflation|core 1|core inflation 1|core index",title,re.I):continue
                key=(code,row_number)
                values={}
                for j,d in cols.items():
                    v=row[j] if j<len(row) else None
                    if v is None or isinstance(v,str) and v.strip() in ("","-","...","..","x"):continue
                    try:q=Decimal(str(v))
                    except Exception:continue
                    need(q.is_finite(),"finite CPI observation")
                    if ending(d,"M")<=cutoff:values[d]=q
                out[key]=(title,values,{"pos_no":str(row[1]),"pos_type":str(row[2]),"level":str(row[3]),"coicop":str(row[4]),"item":str(row[11]).strip()})
            return out,h
        finally:wb.close()
    try:
        now,h=load(latest or current,None if latest else "e306d59648ccda3e74c037495a4ce7ed1a2bf38b80e29d1408473ceda596bc5e")
        old,oh=load(original,"0add4b699967e71c609dee342bf9c6e5cd04fd0dc7f272026b775f7a43667004")
        err=None
    except Exception as e:err=str(e)[:250];now={};old={}
    reports=[]
    for i in [2,3,36,37,38,39]:
        s=data["macro"]["CHF"][i];r={"site_index":i,"label":s["label"],"unit":s["unit"]}
        try:
            need(err is None,err or "FSO source unavailable")
            codes=[k for k,(title,v,meta) in now.items() if (k[0]==pins[i] if i in pins else re.search(r"core",title,re.I))]
            a=history(s,"M");lo,hi=min(a),max(a);results=[]
            for key in codes:
                code,row_number=key;title,v,meta=now[key];b={d:q for d,q in v.items() if lo<=d<=hi};common=set(a)&set(b)
                prior_rows=[(k,z) for k,z in old.items() if k[0]==code and z[0]==title and z[2]==meta]
                prior=prior_rows[0][1][1] if len(prior_rows)==1 else {};po={d:q for d,q in prior.items() if lo<=d<=hi}
                results.append({"code":code,"row_number":row_number,"title":title,"metadata":meta,"prior_candidate_rows":[k[1] for k,z in prior_rows],"overlap":len(common),"different":sum(a[d]!=b[d] for d in common),"missing_source":len(set(a)-set(b)),"extra_source":len(set(b)-set(a)),"prior_overlap":len(set(a)&set(po)),"prior_different":sum(a[d]!=po[d] for d in set(a)&set(po)),"new_periods":[{"period":d,"value":str(q)} for d,q in sorted(v.items()) if d>hi],"status":"EXACT_MATCH" if len(common)>=20 and a==b else "HISTORY_REVIEW"})
            r.update(status="DIAGNOSTIC",source_sha256=h,original_sha256=oh,rows=results)
            if admit is not None:admit(s,r,now)
        except Exception as e:r.update(status="BLOCKED_SOURCE_REVIEW",reason=str(e)[:250])
        reports.append(r)
    return reports

# Follow only the publisher's same-dataset successor link, not arbitrary asset IDs.
DATASET_TITLE="CPI (december 2025=100), detailed results since 1982, structure of basket 2025, including additional classifications. [LIK25B25]"
class AssetPage(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True);self.links=[];self.words=[];self.anchor=None
    def handle_starttag(self,tag,attrs):
        if tag=="a":self.anchor=[dict(attrs).get("href",""),[]]
    def handle_data(self,d):
        self.words.append(d)
        if self.anchor is not None:self.anchor[1].append(d)
    def handle_endtag(self,tag):
        if tag=="a" and self.anchor is not None:
            self.links.append((self.anchor[0]," ".join(" ".join(self.anchor[1]).split())));self.anchor=None
def discover_cpi():
    from validation.visual28_guarded_append_v1 import digest
    page="https://statistik.admin.ch/en/asset/36970583";seen=set();chain=[]
    for step in range(24):
        need(re.fullmatch(r"https://statistik\.admin\.ch/en/asset/\d+",page) and page not in seen,"FSO successor identity")
        seen.add(page);raw,h=get(page);parser=AssetPage();parser.feed(raw.decode("utf-8-sig"))
        body=" ".join(" ".join(parser.words).split())
        need(DATASET_TITLE in body and "su-e-05.02.66" in body and digest(h),"FSO dataset identity")
        chain.append({"page":page,"sha256":h})
        nexts={urljoin(page,u) for u,label in parser.links if label==DATASET_TITLE and re.fullmatch(r"https://statistik\.admin\.ch/en/asset/\d+",urljoin(page,u)) and urljoin(page,u)!=page}
        if nexts:
            need(len(nexts)==1,"FSO ambiguous successor");page=next(iter(nexts));continue
        need("newer version" not in body.lower(),"FSO successor not resolved")
        asset=page.rsplit("/",1)[1];url="https://dam-api.bfs.admin.ch/hub/api/dam/assets/"+asset+"/master"
        need(any(urljoin(page,u)==url for u,label in parser.links),"FSO exact download link")
        need(len(chain)>=2,"FSO successor discovery not reproduced")
        return url,chain
    raise ValueError("FSO successor limit")
CPI_PINS={
 2:("1170_103","Core inflation 1","103","None","None","*",85,"CH_CPI_CORE1_YOY_history_value","Percent YoY"),
 3:("100_100","Total","100","1","1","'00",323,"CH_CPI_HEADLINE_YOY_history_value","Percent YoY"),
 36:("1819_118","Domestic products","118","None","None","None",95,"CH_FSO_CPI_DOMESTIC_YOY","% YoY"),
 37:("1819_119","Imported products","119","None","None","None",95,"CH_FSO_CPI_IMPORTED_YOY","% YoY"),
 38:("110_101","Goods","101","None","None","None",94,"CH_FSO_CPI_GOODS_YOY","% YoY"),
 39:("110_102","Services","102","None","None","None",95,"CH_FSO_CPI_SERVICES_YOY","% YoY")
}
def extend(raw,candidate,cutoff):
    import copy,json
    from validation.visual28_guarded_append_v1 import PAT,snapshot,SHARED_REGISTRY,verify_shared_registry,digest
    from validation.visual28_eurostat_direct_bulk_v1 import history,ending,format_period
    data=snapshot(candidate);original=copy.deepcopy(data);registry=json.loads(SHARED_REGISTRY.search(raw).group(1))
    try:url,chain=discover_cpi()
    except Exception as e:return candidate,[{"currency":"CHF","site_index":i,"status":"BLOCKED_SOURCE_REVIEW","reason":str(e)[:250],"added":0} for i in CPI_PINS]
    def admit(s,r,now):
        i=r["site_index"];code,title,pos,typ,lev,coicop,n,sid,unit=CPI_PINS[i]
        need(s["source_series_id"]==sid and s["unit"]==unit and s["frequency"]=="monthly","FSO canonical identity")
        matches=[x for x in r["rows"] if x["code"]==code and x["title"]==title and x["metadata"]=={"pos_no":pos,"pos_type":typ,"level":lev,"coicop":coicop,"item":title}]
        need(len(matches)==1,"FSO pinned metadata")
        x=matches[0];a=history(s,"M");values=now[(code,x["row_number"])][1];hi=max(a)
        need(len(a)>=n and a=={d:q for d,q in values.items() if min(a)<=d<=hi} and ending(hi,"M")<=cutoff,"FSO exact complete overlap")
        r.update(currency="CHF",added=0,source_url=url,release_chain=chain,source_definition=x["metadata"],source_code=code,first_release_PIT_certified=False)
        tail=sorted((d,q) for d,q in values.items() if d>hi and ending(d,"M")<=cutoff)
        if not tail:r["status"]="DIRECT_CONTRACT_MATCH_NO_TAIL";return
        need(s.get("context_only") is True and not s.get("latest_only") and not s.get("engine_series_id"),"FSO append context")
        need(not any(link["c"]=="CHF" and all(s.get(k)==v for k,v in link["macro_identity"].items()) for link in registry),"FSO linked row")
        out=copy.deepcopy(s);out["dates"] += [format_period(d,"M",s["last_date"]) for d,q in tail];out["values"] += [float(q) for d,q in tail]
        out.update(last_date=out["dates"][-1],last_value=out["values"][-1],observation_count=len(out["dates"]))
        need(history(out,"M")==a|dict(tail),"FSO roundtrip")
        r.update(status="DIRECT_APPEND_TESTED",added=len(tail),observed_as_of=cutoff.isoformat());out["staging_update_receipt"]=copy.deepcopy(r);data["macro"]["CHF"][i]=out
    rows=cpi_review(data,cutoff,admit,url)
    for r in rows:r.setdefault("currency","CHF");r.setdefault("added",0)
    count=lambda d:sum(len(s["dates"]) for v in d["macro"].values() for s in v)
    need(count(data)-count(original)==sum(r["added"] for r in rows),"FSO conservation")
    need(verify_shared_registry(raw,data)==46,"FSO registry")
    if data!=original:
        m=PAT.search(candidate)
        payload=json.dumps(data,ensure_ascii=False,separators=(",",":"),allow_nan=False).replace("<","\\u003c").encode()
        candidate=candidate[:m.start(1)]+payload+candidate[m.end(1):]
        need(PAT.sub(b"",candidate)==PAT.sub(b"",raw) and snapshot(candidate)==data,"FSO HTML")
    return candidate,rows
