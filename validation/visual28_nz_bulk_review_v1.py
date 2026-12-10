"""Inventory and bounded official source access for all 32 remaining NZ rows. Read-only."""
import re
from collections import Counter
from urllib.parse import urlparse,urljoin
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from validation.visual28_guarded_append_v1 import need,digest
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_fso_source_review_v1 import AssetPage
IDX=(1,3,4,5,6,7,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,39,49,50,51)
def official(u):
    p=urlparse(u);h=p.hostname or ""
    return p.scheme=="https" and not p.username and not p.password and any(h==x or h.endswith("."+x) for x in ("rbnz.govt.nz","stats.govt.nz"))
def inspect(url):
    from openpyxl import load_workbook
    need(official(url),"NZ official source")
    raw,h=get(url);r={"url":url,"sha256":h,"size":len(raw)}
    if raw[:2]==b"PK":
        try:wb=load_workbook(BytesIO(raw),read_only=True,data_only=True)
        except Exception:r.update(kind="ZIP_OR_OTHER");return r
        try:
            sheets=[]
            for ws in wb.worksheets[:20]:
                if ws.max_row is None or ws.max_column is None:ws.calculate_dimension(force=True)
                rows=list(ws.iter_rows(min_row=1,max_row=min(ws.max_row or 1,12),max_col=min(ws.max_column or 1,35),values_only=True))
                sheets.append({"sheet":ws.title,"rows":ws.max_row,"columns":ws.max_column,"headers":[[str(x)[:130] if x is not None else None for x in y] for y in rows]})
            r.update(kind="XLSX",sheets=sheets)
        finally:wb.close()
    else:
        text=raw.decode("utf-8-sig",errors="replace")
        if "<html" in text[:3000].lower() or "<!doctype" in text[:3000].lower():
            p=AssetPage();p.feed(text)
            r.update(kind="HTML",page_title=(re.search(r"<title[^>]*>(.*?)</title>",text,re.I|re.S) or [None,""])[1][:250],body_excerpt=" ".join(" ".join(p.words).split())[:700],download_mentions=[m.group(0)[:350] for m in re.finditer(r"[^\s<>\"\']{0,220}(?:\.xlsx|\.csv|\.zip)(?:\?[^\s<>\"\']*)?",text,re.I)][:40],links=[{"url":urljoin(url,u),"label":label} for u,label in p.links if official(urljoin(url,u)) and re.search(r"\.xlsx?(?:\?|$)|\.csv(?:\?|$)|\.zip(?:\?|$)",u,re.I)][:50])
        elif raw.startswith(b"%PDF"):r.update(kind="PDF")
        else:r.update(kind="TEXT",sample=text[:3000])
    return r
def review(data,cutoff):
    rows=[];urls=set();rbnz=set()
    for i in IDX:
        s=data["macro"]["NZD"][i];p=s.get("current_vintage_provenance") or {};route=s.get("external_sync_route") or {}
        if not isinstance(p,dict):p={"legacy_value":str(p)}
        if not isinstance(route,dict):route={"legacy_value":str(route)}
        candidates={u for u in [s.get("source_url"),p.get("source_url"),route.get("source_url")] if isinstance(u,str) and u and official(u)}
        urls.update(u for u in candidates if "stats.govt.nz" in urlparse(u).hostname)
        rbnz.update(u for u in candidates if "rbnz.govt.nz" in urlparse(u).hostname)
        rows.append({"currency":"NZD","site_index":i,"label":s["label"],"source_series_id":s.get("source_series_id"),"engine_series_id":s.get("engine_series_id"),"unit":s["unit"],"frequency":s["frequency"],"count":len(s["dates"]),"last_date":s["last_date"],"provenance":{k:v for k,v in p.items() if isinstance(v,(str,int,float,bool))},"route":{k:v for k,v in route.items() if isinstance(v,(str,int,float,bool))},"official_candidates":sorted(candidates),"status":"SCHEMA_REVIEW"})
    def safe(url):
        try:return inspect(url)
        except Exception as e:return {"url":url,"kind":"BLOCKED_SOURCE_ACCESS","reason":str(e)[:250]}
    urls.add("https://www.stats.govt.nz/information-releases/retail-trade-survey-september-2026-quarter/")
    urls.add("https://www.stats.govt.nz/large-datasets/csv-files-for-download/")
    # RBNZ previously returned 403. A single representative probe, no repeated requests.
    assets=[]
    if rbnz:
        a=safe(sorted(rbnz)[0]);assets.append(a)
        if a["kind"]!="BLOCKED_SOURCE_ACCESS":
            with ThreadPoolExecutor(max_workers=2) as pool:assets.extend(pool.map(safe,sorted(rbnz)[1:]))
    with ThreadPoolExecutor(max_workers=2) as pool:assets.extend(pool.map(safe,sorted(urls)))
    # Smaller release workbooks are preferable to lifting the archive expansion limit.
    for key in ("building","labour"):
        slug,_=RELEASES[key]
        try:
            page="https://www.stats.govt.nz/information-releases/"+slug+"/"
            raw,_=get(page)
            import html
            body=html.unescape(raw.decode("utf-8-sig")).replace("\\/","/")
            links=sorted({urljoin(page,x) for x in re.findall(r'"DocumentLink"\s*:\s*"([^"]+)"',body) if x.lower().endswith(".xlsx")})
            for url in links[:3]:
                if official(url):
                    # Only inspect workbook schema; no value is admitted.
                    item=safe(url)
                    assets.append({"url":url,"kind":item.get("kind"),"reason":item.get("reason"),"sheets":[{"sheet":x["sheet"],"rows":x["rows"],"columns":x["columns"]} for x in item.get("sheets",[])]})
        except Exception as e:assets.append({"url":page,"kind":"BLOCKED_SOURCE_ACCESS","reason":str(e)[:250]})
    return {"publication":False,"new_admissions":0,"statuses":dict(Counter(r["status"] for r in rows)),"rows":rows,"assets":assets,"statsnz_archives":archive_review(data,cutoff),"statsnz_targeted":targeted_stats(data,cutoff),"workbook_review":workbook_review(data,cutoff)}

RELEASES={
 "building":("building-consents-issued-october-2026","building-consents-issued-october-2026.zip"),
 "building_previous":("building-consents-issued-september-2026","building-consents-issued-september-2026.zip"),
 "retail":("retail-trade-survey-september-2026-quarter","retail-trade-survey-september-2026-quarter.zip"),
 "labour":("labour-market-statistics-september-2026-quarter","labour-market-statistics-september-2026-quarter.zip"),
 "cpi":("consumers-price-index-september-2026-quarter","consumers-price-index-september-2026-quarter-tradeables-and-non-tradeables.csv")
}
def release_asset(key):
    import html
    slug,name=RELEASES[key]
    page="https://www.stats.govt.nz/information-releases/"+slug+"/"
    raw,ph=get(page);body=html.unescape(raw.decode("utf-8-sig")).replace("\\/","/")
    links={urljoin(page,x) for x in re.findall(r'"DocumentLink"\s*:\s*"([^"]+)"',body) if x.rsplit("/",1)[-1]==name}
    need(len(links)==1,"Stats NZ exact official release attachment")
    url=next(iter(links));need(official(url) and urlparse(url).path.startswith("/assets/Uploads/"),"Stats NZ download host/path")
    # Keep the global source limit unchanged; larger official Stats NZ release files
    # are read only in this diagnostic, with explicit compressed/expanded limits.
    import hashlib,urllib.request
    req=urllib.request.Request(url,headers={"User-Agent":"FX Quant Research validation/1.0","Accept":"*/*"})
    with urllib.request.urlopen(req,timeout=45) as response:
        need(response.status==200 and urlparse(response.url).hostname==urlparse(url).hostname,"Stats NZ attachment response")
        rb=response.read(64_000_001)
    need(len(rb)<=64_000_000,"Stats NZ compressed attachment limit")
    h=hashlib.sha256(rb).hexdigest()
    need(digest(h) and digest(ph),"Stats NZ receipt hashes")
    return rb,h,url,ph
def archive_review(data,cutoff):
    import csv,io,zipfile
    from decimal import Decimal
    from collections import defaultdict
    ids={"BLDM.SFTZ1100A1S","LCIQ.SD53Z9"}
    def inspect_archive(key):
        try:
            raw,h,url,ph=release_asset(key)
            r={"key":key,"url":url,"sha256":h,"page_sha256":ph,"size":len(raw)}
            if key=="cpi":
                rd=csv.reader(io.StringIO(raw.decode("utf-8-sig")))
                rows=[]
                for j,row in enumerate(rd):
                    if j<12 or any("tradeable" in str(x).lower() for x in row) and j<35:rows.append(row[:16])
                r.update(kind="CSV",sample=rows)
            else:
                z=zipfile.ZipFile(io.BytesIO(raw));files=z.infolist()
                # Inventory first: never inflate an oversized archive just to identify its members.
                manifest=[{"name":f.filename,"expanded":f.file_size,"compressed":f.compress_size} for f in files]
                if sum(x.file_size for x in files)>=650_000_000:
                    r.update(kind="ZIP_INVENTORY_ONLY",reason="Expanded limit retained; use release workbook or exact smaller CSV",manifest=manifest[:50])
                    return r
                out=[]
                for f in files:
                    if not f.filename.lower().endswith(".csv"):continue
                    with z.open(f) as stream:
                        reader=csv.reader(io.TextIOWrapper(stream,encoding="utf-8-sig",errors="strict"))
                        header=next(reader,[]);sample=[];found=defaultdict(list);counts=Counter();total=0
                        for row in reader:
                            if total<3:sample.append(row[:15])
                            total+=1
                            if not row:continue
                            for field in row[:4]:
                                if field in ids:
                                    counts[field]+=1
                                    sample_rows=found[field]
                                    sample_rows.append(row[:15])
                                    if len(sample_rows)>5:del sample_rows[2]
                            if key=="retail" and len(row)>0 and "total retail" in " ".join(row).lower() and len(sample)<12:sample.append(row[:15])
                        out.append({"file":f.filename,"header":header[:30],"sample":sample,"row_count":total,"exact_id_counts":dict(counts),"exact_id_samples":{k:v for k,v in found.items()}})
                r.update(kind="ZIP",files=out)
            return r
        except Exception as e:return {"key":key,"kind":"BLOCKED_SOURCE_REVIEW","reason":str(e)[:250]}
    with ThreadPoolExecutor(max_workers=2) as pool:return list(pool.map(inspect_archive,RELEASES))

def targeted_stats(data,cutoff):
    import csv,io,html,zipfile,urllib.request,hashlib
    from decimal import Decimal, ROUND_HALF_UP
    from validation.visual28_eurostat_direct_bulk_v1 import history,ending
    def compact(i,values,code,meta,url,h,f):
        s=data["macro"]["NZD"][i];a=history(s,f);b={d:v for d,v in values.items() if min(a)<=d<=max(a)};common=set(a)&set(b)
        return {"site_index":i,"code":code,"metadata":meta,"url":url,"sha256":h,"status":"EXACT_MATCH" if len(common)>=20 and a==b else "HISTORY_REVIEW","overlap":len(common),"different":sum(a[d]!=b[d] for d in common),"missing":len(set(a)-set(b)),"max_difference":str(max((abs(a[d]-b[d]) for d in common),default=Decimal(0))),"tail":[[d,str(values[d])] for d in sorted(values) if d>max(a)]}
    def read_rows(key):
        raw,h,url,ph=release_asset(key)
        if key=="cpi":return list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))),h,url
        z=zipfile.ZipFile(io.BytesIO(raw));fs=[x for x in z.infolist() if x.filename.lower().endswith(".csv")]
        need(len(fs)==1 and fs[0].file_size<100_000_000,"single bounded Stats NZ CSV")
        with z.open(fs[0]) as stream:return list(csv.DictReader(io.TextIOWrapper(stream,encoding="utf-8-sig"))),h,url
    def values(rows,f):
        out={}
        for x in rows:
            d=x["Period"];v=x["Data_value"]
            if v in ("","NA","..",None):continue
            if f=="Q":
                need(re.fullmatch(r"\d{4}\.(03|06|09|12)",d),"quarter format")
                d=d[:4]+"-Q"+str(int(d[5:])//3)
            else:need(re.fullmatch(r"\d{4}\.\d{2}",d),"month format");d=d.replace(".","-")
            q=Decimal(v);need(q.is_finite() and d not in out and ending(d,f)<=cutoff,"Stats NZ unique completed observation")
            out[d]=q
        return out
    reports=[]
    for key in ("retail","cpi"):
        try:
            from collections import defaultdict
            rows,h,url=read_rows(key);groups=defaultdict(list)
            for x in rows:groups[x["Series_reference"]].append(x)
            hits=[]
            for code,rr in groups.items():
                meta={k:v for k,v in rr[0].items() if k not in ("Period","Data_value","STATUS","Suppressed")}
                title=" ".join(str(v) for k,v in meta.items() if k.startswith("Series_title")).lower()
                if key=="retail":
                    # Inspect actual provider metadata, not an assumed code prefix or title wording.
                    quarter_rows=[x for x in rr if re.fullmatch(r"\d{4}\.(03|06|09|12)",x["Period"])]
                    if not quarter_rows or "total" not in title:continue
                    if not ("sales" in title or "sales" in str(meta.get("Group","")).lower()):continue
                    if not ("constant" in title or "volume" in title or "deflated" in title):continue
                    if not ("seasonally adjusted" in title or "seasonal" in title):continue
                    try:result=compact(1,values(rr,"Q"),code,meta,url,h,"Q")
                    except Exception as e:result={"status":"HISTORY_REVIEW","reason":str(e)[:250]}
                    result["provider_titles"]=[str(v) for k,v in meta.items() if k.startswith("Series_title")]
                    result["provider_unit"]=meta.get("UNITS")
                    result["provider_magnitude"]=meta.get("Magnitude")
                    hits.append({"code":code,"meta":meta,"review":result})
                else:
                    spec={"CPIQ.SE9NS6000":(49,"tradable all groups"),"CPIQ.SE9NS6500":(50,"non-tradable all groups")}.get(code)
                    if spec is None:continue
                    i,expected=spec
                    need(meta["Series_title_1"].lower()==expected and meta["UNITS"]=="Index","Stats NZ CPI aggregate identity")
                    levels=values(rr,"Q");rates={}
                    for d,v in levels.items():
                        lag=str(int(d[:4])-1)+d[4:]
                        if lag in levels and levels[lag]>0:
                            rates[d]=((v/levels[lag]-1)*100).quantize(Decimal("0.1"),rounding=ROUND_HALF_UP)
                    result=compact(i,rates,code,meta,url,h,"Q")
                    result["method"]="YoY from published index; diagnostic only, rounding discrepancies require official annual-rate table"
                    hits.append({"code":code,"meta":meta,"review":result})
            if key=="retail" and not hits:
                for code,rr in groups.items():
                    meta=rr[0]
                    title=" ".join(str(v) for k,v in meta.items() if k.startswith("Series_title")).lower()
                    if not ("total" in title and code.startswith("RTTQ")):continue
                    hits.append({"code":code,"review":{"status":"METADATA_ONLY","provider_titles":[str(v) for k,v in meta.items() if k.startswith("Series_title")],"group":meta.get("Group"),"unit":meta.get("UNITS"),"magnitude":meta.get("Magnitude"),"last_period":rr[-1]["Period"]}})
            reports.append({"key":key,"status":"CANDIDATES_REVIEW","hits":hits[:30]})
        except Exception as e:reports.append({"key":key,"status":"BLOCKED_SOURCE_REVIEW","reason":str(e)[:250]})
    return reports

def workbook_review(data,cutoff):
    import html,datetime,calendar
    from decimal import Decimal
    from openpyxl import load_workbook
    from validation.visual28_eurostat_direct_bulk_v1 import history,ending
    cases={
        "building":("building-consents-issued-october-2026.xlsx",(17,)),
        "labour":("household-labour-force-survey-september-2026-quarter.xlsx",(9,)),
        "wages":("labour-cost-index-salary-and-wage-rates-september-2026-quarter.xlsx",(39,)),
    }
    def one(case):
        key,(name,indices)=case
        slug,_=RELEASES["building" if key=="building" else "labour"]
        page="https://www.stats.govt.nz/information-releases/"+slug+"/"
        try:
            raw,ph=get(page);body=html.unescape(raw.decode("utf-8-sig")).replace("\\/","/")
            links={urljoin(page,x) for x in re.findall(r'"DocumentLink"\s*:\s*"([^"]+)"',body) if x.rsplit("/",1)[-1]==name}
            need(len(links)==1,"official exact workbook attachment")
            url=next(iter(links));need(official(url) and urlparse(url).path.startswith("/assets/Uploads/"),"official workbook URL")
            raw,h=get(url)
            wb=load_workbook(BytesIO(raw),read_only=True,data_only=True)
            out=[]
            try:
                for ws in wb.worksheets[:60]:
                    if ws.max_row is None or ws.max_column is None:ws.calculate_dimension(force=True)
                    if ws.max_row>20000 or ws.max_column>250:continue
                    heads=[];hits=[]
                    for rn,row in enumerate(ws.iter_rows(min_row=1,max_row=min(ws.max_row,35),max_col=min(ws.max_column,70),values_only=True),1):
                        cells=[[i+1,str(v)[:180]] for i,v in enumerate(row) if v is not None]
                        if cells:heads.append([rn,cells[:35]])
                    # Discover columns containing dates and compare only against
                    # the complete protected history, without admitting anything.
                    for i in indices:
                        f="M" if i==17 else "Q";a=history(data["macro"]["NZD"][i],f)
                        for col in range(1,min(ws.max_column,5)+1):
                            seq={}
                            for rn,row in enumerate(ws.iter_rows(min_row=1,max_row=ws.max_row,min_col=col,max_col=col,values_only=True),1):
                                v=row[0]
                                if isinstance(v,(datetime.date,datetime.datetime)):
                                    y,m=v.year,v.month
                                elif isinstance(v,str):
                                    mt=re.fullmatch(r"(\d{4})[-.](\d{2})(?:-\d{2})?",v.strip())
                                    if mt:y,m=map(int,mt.groups())
                                    else:
                                        parsed=None
                                        for fmt in ("%b-%Y","%b %Y","%B %Y","%Y %b","%Y %B","%b-%y","%b %y"):
                                            try:parsed=datetime.datetime.strptime(v.strip(),fmt);break
                                            except ValueError:pass
                                        if parsed is None:continue
                                        y,m=parsed.year,parsed.month
                                else:continue
                                if not 1<=m<=12:continue
                                d=f"{y:04d}-{m:02d}" if f=="M" else f"{y:04d}-Q{(m-1)//3+1}"
                                if d in a:seq[rn]=d
                            if len(set(seq.values()))<min(20,len(a)):continue
                            rows=list(ws.iter_rows(min_row=min(seq),max_row=max(seq),max_col=min(ws.max_column,100),values_only=True))
                            for j in range(min(ws.max_column,100)):
                                if j+1==col:continue
                                pairs={}
                                for rn,d in seq.items():
                                    v=rows[rn-min(seq)][j]
                                    if type(v) not in (int,float):continue
                                    v=Decimal(str(v))
                                    if v.is_finite():pairs[d]=v
                                common=set(a)&set(pairs)
                                if len(common)<20:continue
                                for scale in (Decimal(1),Decimal(1000),Decimal("0.001"),Decimal(100)):
                                    exact=sum(a[d]==pairs[d]*scale for d in common)
                                    if exact>=max(20,len(common)*0.75):
                                        hits.append({"site_index":i,"date_col":col,"value_col":j+1,"scale":str(scale),"overlap":len(common),"exact":exact,"missing":len(set(a)-common),"headers":[[rn,[cell for cell in cells if cell[0] in (col,j+1)]] for rn,cells in heads]})
                    # Inspect representative raw dates for tables with split year/month columns.
                    wanted={"building":{"Table 2"},"labour":{"Table 1","Table 7"},"wages":{"Table 1","Table 4.3","Table 5.3"}}[key]
                    if ws.title.strip() in wanted:
                        # Preserve both header and sample rows, including cell positions.
                        heads=[[rn,[[j+1,str(v)[:180]] for j,v in enumerate(row) if v is not None]] for rn,row in enumerate(ws.iter_rows(min_row=1,max_row=min(ws.max_row,25),max_col=min(ws.max_column,25),values_only=True),1)]
                    out.append({"sheet":ws.title,"rows":ws.max_row,"columns":ws.max_column,"headers":heads[:25],"matches":hits[:30]})
            finally:wb.close()
            return {"key":key,"status":"WORKBOOK_REVIEW","url":url,"sha256":h,"sheets":out}
        except Exception as e:return {"key":key,"status":"BLOCKED","reason":str(e)[:250]}
    with ThreadPoolExecutor(max_workers=3) as pool:return list(pool.map(one,cases.items()))

def split_date_review(data,cutoff):
    """Use printed series codes and split year/month rows; no numeric-only admission."""
    import html,calendar
    from decimal import Decimal
    from openpyxl import load_workbook
    from validation.visual28_eurostat_direct_bulk_v1 import history
    cases={
        "building":("building-consents-issued-october-2026.xlsx",17,"BLDM.SFTZ","1100A1S","M"),
        "employment":("household-labour-force-survey-september-2026-quarter.xlsx",9,"HLFQ",None,"Q"),
        "wages":("labour-cost-index-salary-and-wage-rates-september-2026-quarter.xlsx",39,"LCIQ","SD53Z9","Q"),
    }
    months={m.lower():i for i in range(1,13) for m in (calendar.month_abbr[i],calendar.month_name[i])}
    def run(case):
        key,(name,i,prefix,suffix,f)=case
        row=data["macro"]["NZD"][i];a=history(row,f)
        info={k:row.get(k) for k in ("label","source_series_id","engine_series_id","unit","frequency","last_date","observation_count","context_only")}
        try:
            slug,_=RELEASES["building" if key=="building" else "labour"]
            page="https://www.stats.govt.nz/information-releases/"+slug+"/"
            raw,_=get(page);body=html.unescape(raw.decode("utf-8-sig")).replace("\\/","/")
            urls={urljoin(page,x) for x in re.findall(r'"DocumentLink"\s*:\s*"([^"]+)"',body) if x.rsplit("/",1)[-1]==name}
            need(len(urls)==1,"exact workbook");url=next(iter(urls));need(official(url),"official workbook")
            raw,h=get(url);wb=load_workbook(BytesIO(raw),read_only=True,data_only=True)
            hits=[]
            try:
                for ws in wb.worksheets:
                    if ws.max_row is None or ws.max_column is None:ws.calculate_dimension(force=True)
                    if ws.max_row>20000 or ws.max_column>250:continue
                    rows=list(ws.iter_rows(values_only=True))
                    markers=[]
                    for rn,rr in enumerate(rows):
                        if any(prefix in str(x) and "series ref" in str(x).lower() for x in rr if x is not None):markers.append(rn)
                    for n,rn in enumerate(markers):
                        rr=rows[rn];stop=markers[n+1] if n+1<len(markers) else len(rows)
                        for col,v in enumerate(rr):
                            code=str(v or "").strip()
                            if not re.fullmatch(r"[A-Z0-9]{4,12}",code):continue
                            if suffix and code!=suffix:continue
                            year=None;values={};dupes=set()
                            for q in rows[rn+1:stop]:
                                if not q:continue
                                yr=str(q[0] or "").strip()
                                if re.fullmatch(r"(19|20)\d{2}",yr):year=int(yr)
                                if year is None:continue
                                m=next((months[str(z).strip().lower()] for z in q[1:3] if str(z).strip().lower() in months),None)
                                if not m or col>=len(q) or type(q[col]) not in (int,float):continue
                                if f=="Q" and m not in (3,6,9,12):continue
                                d=f"{year:04d}-{m:02d}" if f=="M" else f"{year:04d}-Q{m//3}"
                                val=Decimal(str(q[col]))
                                if not val.is_finite():continue
                                if d in values and values[d]!=val:dupes.add(d)
                                values[d]=val
                            for d in dupes:values.pop(d,None)
                            common=set(a)&set(values)
                            if not common:continue
                            for scale in (Decimal(1),Decimal(1000),Decimal("0.001")):
                                exact=sum(a[d]==values[d]*scale for d in common)
                                if exact>=max(3,len(common)*0.7) or suffix and scale==1:
                                    hits.append({"sheet":ws.title,"code":prefix+("." if not prefix.endswith(".") else "")+code,"row":rn+1,"column":col+1,"scale":str(scale),"overlap":len(common),"exact":exact,"missing":len(set(a)-common),"different":len(common)-exact,"latest":max(values),"last_value":str(values[max(values)]),"status":"EXACT_MATCH" if len(common)==len(a)==exact else "PARTIAL_OR_REVISED","examples":[[d,str(a[d]),str(values[d]*scale)] for d in sorted(common) if a[d]!=values[d]*scale][:5]})
                    # Record horizontal code cells too, even if not a time series.
                    if suffix:
                        for rn,rr in enumerate(rows):
                            for j,v in enumerate(rr):
                                if str(v or "").strip()==suffix:
                                    hits.append({"sheet":ws.title,"code":prefix+"."+suffix,"row":rn+1,"column":j+1,"status":"EXACT_CODE_LOCATION","cells":[str(x)[:120] for x in rr[:25]]})
            finally:wb.close()
            return {"key":key,"site":info,"url":url,"sha256":h,"matches":sorted(hits,key=lambda x:(x.get("exact",0),x.get("overlap",0)),reverse=True)[:30]}
        except Exception as e:return {"key":key,"site":info,"reason":str(e)[:250]}
    with ThreadPoolExecutor(max_workers=3) as pool:return list(pool.map(run,cases.items()))
