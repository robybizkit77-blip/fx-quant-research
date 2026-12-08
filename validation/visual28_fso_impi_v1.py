"""Inspect official quarterly Swiss IMPI dataset lineage and exact workbook coordinates."""
from collections import Counter
from urllib.parse import urljoin
from io import BytesIO
from openpyxl import load_workbook
from validation.visual28_guarded_append_v1 import need,digest
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_fso_source_review_v1 import AssetPage
PINS={20:("IMPI/T2/column2",2),84:("IMPI/T2/column2:YoY",2),85:("IMPI/T2/column8",8),86:("IMPI/T2/column8:YoY",8),87:("IMPI/T2/column14",14),88:("IMPI/T2/column14:YoY",14)}
def inspect(asset):
    page="https://statistik.admin.ch/en/asset/"+asset
    raw,h=get(page);parser=AssetPage();parser.feed(raw.decode("utf-8-sig"))
    body=" ".join(" ".join(parser.words).split())
    need("su-q-05.06.03.01.02" in body and "Total index and sub-indices" in body and "Quarterly" in body,"IMPI publisher identity")
    url="https://dam-api.bfs.admin.ch/hub/api/dam/assets/"+asset+"/master"
    need(any(urljoin(page,u)==url for u,label in parser.links),"IMPI exact workbook link")
    rb,wh=get(url);wb=load_workbook(BytesIO(rb),read_only=True,data_only=True)
    try:
        sheets=[]
        for ws in wb.worksheets:
            rows=list(ws.iter_rows(min_row=1,max_row=min(ws.max_row or 60,60),max_col=min(ws.max_column or 24,24),values_only=True))
            sheets.append({"sheet":ws.title,"row_count":ws.max_row,"column_count":ws.max_column,"rows":[[str(v)[:180] if v is not None else None for v in r] for r in rows]})
        return {"page":page,"page_hash":h,"url":url,"workbook_hash":wh,"body_tail":body[-4500:],"asset_links":[{"url":urljoin(page,u),"label":label} for u,label in parser.links if "/asset/" in u or "/assets/" in u],"sheets":sheets}
    finally:wb.close()
def review(data,cutoff):
    rows=[]
    for i,(sid,col) in PINS.items():
        s=data["macro"]["CHF"][i];p=s["current_vintage_provenance"]
        need(p["source_series_id"]==sid and s["frequency"]=="quarterly" and digest(p["sha256"]),"IMPI stored provenance")
        rows.append({"currency":"CHF","site_index":i,"label":s["label"],"source_series_id":sid,"source_column":col,"unit":s["unit"],"last_date":s["last_date"],"observation_count":len(s["dates"]),"stored_sha256":p["sha256"],"precision":max((-__import__("decimal").Decimal(str(q)).as_tuple().exponent for q in s["values"]),default=0),"status":"SCHEMA_REVIEW"})
    return {"publication":False,"new_admissions":0,"statuses":dict(Counter(r["status"] for r in rows)),"rows":rows,"current":inspect("36929507"),"previous":inspect("36754186")}

HEADS={2:("Wohneigentum","Total"),8:("Einfamilienhäuser","EFH"),14:("Eigentumswohnungen","EGW")}
ORIGINAL="4e6624cfdd8f63a2a92f97abff865195a3da40419274b2ce1f83c445a4e205a1"
def discover():
    import re
    page="https://statistik.admin.ch/en/asset/36754186";seen=set();chain=[]
    for step in range(24):
        need(re.fullmatch(r"https://statistik\.admin\.ch/en/asset/\d+",page) and page not in seen,"IMPI successor identity")
        seen.add(page);raw,h=get(page);parser=AssetPage();parser.feed(raw.decode("utf-8-sig"))
        body=" ".join(" ".join(parser.words).split())
        need("su-q-05.06.03.01.02" in body and "Swiss Residential Property Price Index, IMPI" in body and "Total index and sub-indices (Base: Q4 2019 = 100)" in body and "Periodicity Quarterly" in body and digest(h),"IMPI dataset identity")
        chain.append({"page":page,"sha256":h})
        nexts={urljoin(page,u) for u,label in parser.links if re.fullmatch(r"Index values, 1st quarter 2017 - [1-4](?:st|nd|rd|th) quarter \d{4}",label) and re.fullmatch(r"https://statistik\.admin\.ch/en/asset/\d+",urljoin(page,u)) and urljoin(page,u)!=page}
        if nexts:
            need(len(nexts)==1,"IMPI ambiguous successor");page=next(iter(nexts));continue
        need("newer version" not in body.lower(),"IMPI successor unresolved")
        url="https://dam-api.bfs.admin.ch/hub/api/dam/assets/"+page.rsplit("/",1)[1]+"/master"
        need(any(urljoin(page,u)==url and label.startswith("XLSX") for u,label in parser.links),"IMPI exact XLSX link")
        need(any(x["page"].endswith("/36929507") for x in chain),"IMPI known lineage")
        return url,chain
    raise ValueError("IMPI successor limit")
def load(url,cutoff,expected=None):
    import re
    from decimal import Decimal
    from validation.visual28_eurostat_direct_bulk_v1 import ending
    rb,h=get(url);need(expected is None or h==expected,"IMPI original archive hash")
    wb=load_workbook(BytesIO(rb),read_only=True,data_only=True)
    try:
        ws=wb["T2"];it=ws.iter_rows(values_only=True)
        head=[next(it) for _ in range(11)]
        need("Schweizerischer Wohnimmobilienpreisindex, IMPI" in str(head[7][0]) and "Q4 2019 = 100" in str(head[10][0]),"IMPI workbook identity")
        for col,(group,title) in HEADS.items():need(str(head[9][col-1]).strip()==group and str(head[10][col-1]).strip()==title,"IMPI exact column title")
        out={c:{} for c in HEADS}
        for row in it:
            m=re.fullmatch(r"Q([1-4]) (\d{4})",str(row[0]).strip())
            if not m:continue
            d=m[2]+"-Q"+m[1];need(ending(d,"Q")<=cutoff,"IMPI future quarter")
            for c in out:
                q=Decimal(str(row[c-1]));need(q.is_finite() and q>0 and d not in out[c],"IMPI finite unique level");out[c][d]=q
        for c,v in out.items():need(v.get("2019-Q4")==100 and len(v)>=39,"IMPI base and complete archive")
        return out,h
    finally:wb.close()
def transform(v,yoy):
    from decimal import Decimal
    if not yoy:return v
    out={}
    for d,q in v.items():
        prev=str(int(d[:4])-1)+d[4:]
        if prev in v:out[d]=Decimal(str(100*(float(q)/float(v[prev])-1)))
    return out
def extend(raw,candidate,cutoff):
    import copy,json
    from decimal import Decimal
    from validation.visual28_guarded_append_v1 import PAT,snapshot,SHARED_REGISTRY,verify_shared_registry
    from validation.visual28_eurostat_direct_bulk_v1 import history,ending,format_period
    data=snapshot(candidate);original=copy.deepcopy(data);registry=json.loads(SHARED_REGISTRY.search(raw).group(1));rows=[]
    try:
        url,chain=discover();old,oh=load("https://dam-api.bfs.admin.ch/hub/api/dam/assets/36929507/master",cutoff,ORIGINAL);current,h=load(url,cutoff);err=None
    except Exception as e:err=str(e)[:250]
    for i,(sid,col) in PINS.items():
        s=data["macro"]["CHF"][i];r={"currency":"CHF","site_index":i,"label":s["label"],"source_series_id":sid,"added":0}
        try:
            need(err is None,err or "IMPI source unavailable");p=s["current_vintage_provenance"];yoy=sid.endswith(":YoY")
            need(p["source_series_id"]==sid and p["sha256"]==ORIGINAL and p["source_file"]=="su-q-05.06.03.01.02.xlsx" and p["automatic_sync_approved"] is False and p["status"]=="OFFICIAL_CURRENT_ARCHIVE_NOT_POINT_IN_TIME","IMPI provenance")
            need(s["frequency"]=="quarterly" and s["unit"]==("% YoY" if yoy else "Indice Q4 2019=100") and p["transformation"]==("YoY calcolato dai livelli" if yoy else "none"),"IMPI unit/formula")
            a=history(s,"Q");lo,hi=min(a),max(a);tol=Decimal("1e-10") if yoy else Decimal(0)
            ov=transform(old[col],yoy);v=transform(current[col],yoy)
            b={d:q for d,q in ov.items() if lo<=d<=hi};c={d:q for d,q in v.items() if lo<=d<=hi}
            need(len(a)>=(35 if yoy else 39) and set(a)==set(b)==set(c),"IMPI full overlap")
            r.update(overlap=len(a),original_different=sum(abs(a[d]-b[d])>tol for d in a),current_different=sum(abs(a[d]-c[d])>tol for d in a),max_abs_difference=str(max(abs(a[d]-c[d]) for d in a)),tolerance=str(tol),source_url=url,source_sha256=h,original_source_sha256=oh,release_chain=chain,first_release_PIT_certified=False)
            need(r["original_different"]==r["current_different"]==0,"IMPI history revisions or formula mismatch")
            tail=sorted((d,q) for d,q in v.items() if d>hi and ending(d,"Q")<=cutoff)
            if not tail:r["status"]="DIRECT_CONTRACT_MATCH_NO_TAIL";rows.append(r);continue
            need(s.get("context_only") is True and not s.get("latest_only") and not s.get("engine_series_id"),"IMPI append context")
            need(not any(link["c"]=="CHF" and all(s.get(k)==z for k,z in link["macro_identity"].items()) for link in registry),"IMPI linked row")
            out=copy.deepcopy(s);out["dates"] += [format_period(d,"Q",s["last_date"]) for d,q in tail];out["values"] += [float(q) for d,q in tail]
            out.update(last_date=out["dates"][-1],last_value=out["values"][-1],observation_count=len(out["dates"]))
            need(history(out,"Q")==a|dict(tail),"IMPI roundtrip")
            r.update(status="DIRECT_APPEND_TESTED",added=len(tail),observed_as_of=cutoff.isoformat());out["staging_update_receipt"]=copy.deepcopy(r);data["macro"]["CHF"][i]=out
        except Exception as e:r.update(status="BLOCKED_SOURCE_REVIEW",reason=str(e)[:250])
        rows.append(r)
    count=lambda d:sum(len(s["dates"]) for v in d["macro"].values() for s in v)
    need(len(rows)==6 and count(data)-count(original)==sum(r["added"] for r in rows),"IMPI conservation")
    need(verify_shared_registry(raw,data)==46,"IMPI registry")
    if data!=original:
        m=PAT.search(candidate)
        payload=json.dumps(data,ensure_ascii=False,separators=(",",":"),allow_nan=False).replace("<","\\u003c").encode()
        candidate=candidate[:m.start(1)]+payload+candidate[m.end(1):]
        need(PAT.sub(b"",candidate)==PAT.sub(b"",raw) and snapshot(candidate)==data,"IMPI HTML")
    return candidate,rows
