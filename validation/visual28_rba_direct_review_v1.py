"""RBA official grouped CSV review, no canonical writes or admissions."""
import csv,io,re
from collections import Counter,defaultdict
from decimal import Decimal
from datetime import datetime
from validation.visual28_guarded_append_v1 import need,digest
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_eurostat_direct_bulk_v1 import history,ending
from validation.visual28_aunz_family_v1 import norm
URL="https://www.rba.gov.au/statistics/tables/csv/"
def inventory(data):
    groups=defaultdict(list);excluded=[]
    for i,s in enumerate(data["macro"]["AUD"]):
        u=s.get("source_url") or ""
        if s.get("engine_series_id") or not u.startswith(URL):continue
        code=s.get("source_series_id") or ""
        if not re.fullmatch(r"[A-Z0-9]+",code):
            excluded.append({"site_index":i,"label":s["label"],"id":code});continue
        need(re.fullmatch(r"[a-z]\d+-data\.csv",u.removeprefix(URL)) is not None,"RBA exact table route")
        groups[u].append((i,s))
    need(sum(map(len,groups.values()))==38 and len(excluded)==3,"RBA inventory")
    return groups,excluded
def load(url):
    raw,h=get(url);table=list(csv.reader(io.StringIO(raw.decode("utf-8-sig"))))
    heads=[i for i,r in enumerate(table) if r and norm(r[0])=="series id"]
    need(len(heads)==1,"RBA ID row")
    i=heads[0];meta={norm(r[0]):r for r in table[:i] if r and r[0].strip()}
    return h,[x.strip() for x in table[i]],meta,table[i+1:]
def period(s,f):
    d=None
    for fmt in ("%d-%b-%Y","%d/%m/%Y","%Y-%m-%d","%b-%Y","%Y-%m"):
        try:d=datetime.strptime(s,fmt);break
        except ValueError:pass
    need(d is not None,"RBA date format "+s)
    if f=="Q":
        need(d.month in (3,6,9,12),"RBA quarterly anchor")
        return f"{d.year}-Q{(d.month-1)//3+1}"
    return d.strftime("%Y-%m")
def review(data,cutoff):
    groups,excluded=inventory(data);reports=[]
    for url,entries in groups.items():
        try:h,ids,m,rows=load(url);err=None
        except Exception as e:err=str(e)[:250]
        for i,s in entries:
            code=s["source_series_id"];r={"currency":"AUD","site_index":i,"label":s["label"],"source_series_id":code,"source_url":url,"added":0}
            try:
                need(err is None,err or "RBA source unavailable")
                p=s["current_vintage_provenance"]
                need(p["status"]=="CURRENT_ARCHIVE_NOT_POINT_IN_TIME" and p["automatic_sync_approved"] is False and not p.get("derived"),"RBA pinned provenance")
                name=url.rsplit("/",1)[1]
                if "source_files" in p:
                    need(len(p["source_files"])==1 and p["source_files"][0]["file"]==name,"RBA archived file")
                    old_hash=p["source_files"][0]["sha256"]
                else:
                    need(p["source_file"]==name,"RBA archived file")
                    old_hash=p["sha256"]
                need(digest(old_hash) and p.get("source_url",url)==url and (p.get("source_series_id")==code or p.get("source_series_ids")==[code]),"RBA exact provenance")
                r["archived_sha256"]=old_hash
                r["archive_hash_unchanged"]=old_hash==h
                need(ids.count(code)==1,"RBA unique ID")
                j=ids.index(code);title=m["title"][j];unit=m["units"][j];freq=m["frequency"][j]
                kind=m.get("series type",[""]*len(ids))[j]
                description=m.get("description",[""]*len(ids))[j]
                r.update(source_sha256=h,source_title=title,source_unit=unit,source_frequency=freq,source_type=kind,source_description=description,canonical_unit=s["unit"])
                need(norm(freq)==s["frequency"],"RBA frequency")
                expected=p.get("source_title") or p.get("definition")
                need(bool(expected) and norm(expected) in (norm(title),norm(description)),"RBA title or description review")
                if p.get("source_unit"):need(norm(unit)==norm(p["source_unit"]),"RBA source unit")
                if p.get("source_series_type") and kind:need(norm(kind)==norm(p["source_series_type"]),"RBA series type")
                r["adjustment_metadata_available"]=bool(kind)
                r["source_publisher"]=m.get("source",[""]*len(ids))[j]
                r["source_publication_date"]=m.get("publication date",[""]*len(ids))[j]
                f={"monthly":"M","quarterly":"Q"}[s["frequency"]]
                b={}
                for row in rows:
                    if not row or len(row)<=j or not row[0].strip():continue
                    value=row[j].strip()
                    if value.lower() in ("","-","na","n/a",".","..","not available for publication"):continue
                    k=period(row[0].strip(),f);v=Decimal(value.replace(",",""))
                    need(v.is_finite() and k not in b,"RBA numeric identity")
                    b[k]=v
                a=history(s,f);lo,hi=min(a),max(a);v={k:q for k,q in b.items() if lo<=k<=hi};common=set(a)&set(v)
                r.update(overlap=len(common),different=sum(a[k]!=v[k] for k in common),missing_source=len(set(a)-set(v)),extra_source=len(set(v)-set(a)),prospective_new=sum(k>hi and ending(k,f)<=cutoff for k in b))
                r["status"]="READ_ONLY_EXACT_MATCH" if len(common)>=20 and a==v else "HISTORY_REVIEW"
                if r["status"]=="READ_ONLY_EXACT_MATCH" and not kind and p.get("source_series_type") and old_hash!=h:r["status"]="METADATA_REVIEW"
            except Exception as e:r.update(status="BLOCKED_SOURCE_REVIEW",reason=str(e)[:250])
            reports.append(r)
    need(len(reports)==38,"RBA cohort conservation")
    return {"publication":False,"new_admissions":0,"archives":len(groups),"statuses":dict(Counter(r["status"] for r in reports)),"rows":reports,"excluded":excluded}
