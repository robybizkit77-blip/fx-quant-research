"""Read-only inventory and actual workbook schemas for all eight remaining Japanese e-Stat rows."""
import re
from collections import Counter
from urllib.parse import urlparse,parse_qs,urljoin
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from validation.visual28_guarded_append_v1 import need,digest
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_fso_source_review_v1 import AssetPage
TABLES={0:"000040172363",1:"000031387999",2:"000040482953",5:"000031831358"}
def official(u):
    p=urlparse(u);return p.scheme=="https" and p.hostname is not None and (p.hostname=="e-stat.go.jp" or p.hostname.endswith(".e-stat.go.jp") or p.hostname.endswith(".mhlw.go.jp") or p.hostname.endswith(".meti.go.jp") or p.hostname.endswith(".stat.go.jp")) and not p.username and not p.password
def inspect(url):
    from openpyxl import load_workbook
    need(official(url),"Japanese official host")
    raw,h=get(url);r={"url":url,"sha256":h,"size":len(raw)}
    if raw[:2]==b"PK":
        wb=load_workbook(BytesIO(raw),read_only=True,data_only=True)
        try:
            sheets=[]
            for ws in wb.worksheets[:20]:
                if ws.max_row is None or ws.max_column is None:ws.calculate_dimension(force=True)
                rows=list(ws.iter_rows(min_row=1,max_row=min(ws.max_row or 1,22),max_col=min(ws.max_column or 1,20),values_only=True))
                sheets.append({"sheet":ws.title,"rows":ws.max_row,"columns":ws.max_column,"headers":[[str(x)[:140] if x is not None else None for x in y] for y in rows]})
            r.update(kind="XLSX",sheets=sheets)
        finally:wb.close()
    elif raw[:8]==bytes.fromhex("d0cf11e0a1b11ae1"):r.update(kind="LEGACY_XLS")
    elif raw.startswith(b"%PDF"):r.update(kind="PDF")
    else:
        text=None
        for enc in ("utf-8-sig","cp932"):
            try:text=raw.decode(enc);break
            except UnicodeDecodeError:pass
        need(text is not None,"source encoding")
        if "<html" in text[:3000].lower() or "<!doctype" in text[:3000].lower():
            p=AssetPage();p.feed(text)
            r.update(kind="HTML",links=[{"url":urljoin(url,u),"label":label} for u,label in p.links if official(urljoin(url,u)) and re.search(r"statInfId|\.xlsx?(?:\?|$)|\.csv(?:\?|$)",u,re.I)][:50])
        else:r.update(kind="TEXT",sample=text[:8000])
    return r
def review(data,cutoff):
    rows=[];urls=set()
    for i in [0,1,2,5,28,29,72,73]:
        s=data["macro"]["JPY"][i];p=s.get("current_vintage_provenance") or {};route=s.get("external_sync_route") or {}
        candidates={u for u in [s.get("source_url"),p.get("source_url"),route.get("source_url")] if u and official(u)}
        if i in TABLES:candidates.add("https://www.e-stat.go.jp/stat-search/file-download?statInfId="+TABLES[i]+"&fileKind=0")
        urls.update(candidates)
        rows.append({"currency":"JPY","site_index":i,"label":s["label"],"source_series_id":s.get("source_series_id"),"unit":s["unit"],"frequency":s["frequency"],"count":len(s["dates"]),"last_date":s["last_date"],"provenance":{k:v for k,v in p.items() if isinstance(v,(str,int,float,bool))},"route":{k:v for k,v in route.items() if isinstance(v,(str,int,float,bool))},"official_candidates":sorted(candidates),"status":"SCHEMA_REVIEW"})
    def safe(url):
        try:return inspect(url)
        except Exception as e:return {"url":url,"kind":"BLOCKED_SOURCE_ACCESS","reason":str(e)[:250]}
    with ThreadPoolExecutor(max_workers=3) as pool:assets=list(pool.map(safe,sorted(urls)))
    return {"publication":False,"new_admissions":0,"statuses":dict(Counter(r["status"] for r in rows)),"rows":rows,"assets":assets}
