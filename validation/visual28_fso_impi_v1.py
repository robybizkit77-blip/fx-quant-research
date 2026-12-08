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
