"""Read-only final four Swiss FSO source routes. No admission."""
import csv,io,re
from collections import Counter
from urllib.parse import urljoin
from concurrent.futures import ThreadPoolExecutor
from validation.visual28_guarded_append_v1 import need,digest
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_fso_source_review_v1 import AssetPage,official,inspect
PAGES={0:("https://statistik.admin.ch/en/news/2026-0247","Monthly industrial development - seasonally adjusted"),1:("https://statistik.admin.ch/en/news/2026-0233","Indices and variation rates of turnover in retail sector (seasonally adjusted)"),21:("https://statistik.admin.ch/en/news/2026-0221",""),23:("https://statistik.admin.ch/en/asset/36506632","Evolution of nominal wages, consumer prices and real wages")}
def probe(i):
    url,title=PAGES[i];r={"site_index":i,"page":url}
    try:
        raw,h=get(url);p=AssetPage();p.feed(raw.decode("utf-8-sig"))
        body=" ".join(" ".join(p.words).split())
        need(digest(h) and (not title or title in body),"FSO release identity")
        links=[{"url":urljoin(url,u),"label":label} for u,label in p.links if u and official(urljoin(url,u)) and (re.search(r"/asset/\d+|/assets/\d+/master",u) or title and title in label)]
        r.update(page_sha256=h,release_text=body[-10000:],links=links[:80],status="SOURCE_SCHEMA_REVIEW_REQUIRED")
        if i==23:
            a="https://dam-api.bfs.admin.ch/hub/api/dam/assets/36506632/master"
            need(any(x["url"]==a for x in links),"FSO official wage CSV link")
            rb,wh=get(a);txt=rb.decode("utf-8-sig")
            reader=csv.DictReader(io.StringIO(txt),dialect=csv.Sniffer().sniff(txt[:4096],delimiters=",;\t"))
            rows=list(reader);r.update(csv_sha256=wh,csv_headers=reader.fieldnames,csv_sample=rows[:12],csv_last=rows[-12:],csv_rows=len(rows))
    except Exception as e:r.update(status="BLOCKED_SOURCE_REVIEW",reason=str(e)[:250])
    return r
def review(data,cutoff):
    with ThreadPoolExecutor(max_workers=3) as pool:rows=list(pool.map(probe,PAGES))
    for r in rows:
        s=data["macro"]["CHF"][r["site_index"]]
        r.update(currency="CHF",label=s["label"],source_series_id=s.get("source_series_id"),unit=s["unit"],frequency=s["frequency"],last_date=s["last_date"],observation_count=len(s["dates"]),provenance_status=(s.get("current_vintage_provenance") or {}).get("status"))
    return {"publication":False,"new_admissions":0,"statuses":dict(Counter(r["status"] for r in rows)),"rows":rows}
