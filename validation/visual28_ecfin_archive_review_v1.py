"""Read-only ECFIN survey archive schema review; no automatic admissions."""
import csv,io,re,zipfile
from collections import Counter
from validation.visual28_guarded_append_v1 import need,sha
from validation.visual28_liquidity_batch_v1 import get
BASE="https://ec.europa.eu/economy_finance/db_indicators/surveys/documents/series/"
ARCHIVES={
    "current":BASE+"nace2_ecfin_2611/all_surveys_total_sa_nace2.zip",
    "september_candidate":BASE+"nace2_ecfin_2609/all_surveys_total_sa_nace2.zip",
}
def review(data):
    rows=[]
    for i,s in enumerate(data["macro"]["EUR"]):
        p=s.get("current_vintage_provenance") or {};r=s.get("external_sync_route") or {}
        if not isinstance(p,dict) or not isinstance(r,dict):continue
        k=p.get("dimension_key","")
        if not isinstance(k,str) or not re.fullmatch(r"(CONS|INDU|BUIL|RETA|SERV)\.EA\.TOT\.\d+\.(BS|QPS)\.[MQ]",k):continue
        need(k==r.get("dimension_key")==s.get("source_series_id"),"ECFIN archived identity")
        rows.append({"site_index":i,"key":k,"label":s["label"],"unit":s["unit"],"frequency":s["frequency"],"count":len(s["dates"]),"last_date":s["last_date"],"archive_hash":p.get("file_sha256")})
    need(len(rows)==35,"ECFIN archived cohort")
    hashes={r["archive_hash"] for r in rows};reports=[]
    for name,url in ARCHIVES.items():
        try:
            raw,h=get(url)
            z=zipfile.ZipFile(io.BytesIO(raw))
            infos=z.infolist()
            need(len(infos)<=200 and sum(x.file_size for x in infos)<=200_000_000,"ECFIN ZIP expanded limit")
            members=[]
            for x in infos:
                if x.is_dir():continue
                q={"name":x.filename,"size":x.file_size}
                if x.file_size<=40_000_000:
                    b=z.read(x);q["sha256"]=sha(b);q["matches_archived_hash"]=q["sha256"] in hashes
                    if x.filename.lower().endswith((".csv",".txt",".tsv")):
                        for enc in ("utf-8-sig","cp1252"):
                            try: t=b.decode(enc);break
                            except UnicodeDecodeError:continue
                        q["header_sample"]=[line[:600] for line in t.splitlines()[:5]]
                        q["exact_keys_found"]=[r["key"] for r in rows if r["key"] in t]
                    elif x.filename.lower().endswith(".xlsx"):
                        from openpyxl import load_workbook
                        wb=load_workbook(io.BytesIO(b),read_only=True,data_only=True)
                        try:q["sheets"]=[{"name":ws.title,"rows":ws.max_row,"columns":ws.max_column,"headers":[[str(v)[:100] if v is not None else None for v in row] for row in ws.iter_rows(min_row=1,max_row=4,max_col=14,values_only=True)]} for ws in wb.worksheets[:20]]
                        finally:wb.close()
                members.append(q)
            reports.append({"name":name,"url":url,"sha256":h,"matches_archived_hash":h in hashes,"members":members,"status":"SCHEMA_REVIEW"})
        except Exception as e:reports.append({"name":name,"url":url,"status":"BLOCKED_SOURCE_ACCESS","reason":str(e)[:250]})
    return {"publication":False,"new_admissions":0,"count":len(rows),"rows":rows,"archives":reports}
