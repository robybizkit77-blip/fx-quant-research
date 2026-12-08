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
            reader=csv.DictReader(io.StringIO(txt),delimiter=",")
            rows=list(reader);r.update(csv_sha256=wh,csv_headers=reader.fieldnames,csv_sample=rows[:12],csv_last=rows[-12:],csv_rows=len(rows))
    except Exception as e:r.update(status="BLOCKED_SOURCE_REVIEW",reason=str(e)[:250])
    return r
def review(data,cutoff):
    with ThreadPoolExecutor(max_workers=3) as pool:rows=list(pool.map(probe,PAGES))
    for r in rows:
        s=data["macro"]["CHF"][r["site_index"]]
        r.update(currency="CHF",label=s["label"],source_series_id=s.get("source_series_id"),unit=s["unit"],frequency=s["frequency"],last_date=s["last_date"],observation_count=len(s["dates"]),provenance_status=(s.get("current_vintage_provenance") or {}).get("status"))
    return {"publication":False,"new_admissions":0,"statuses":dict(Counter(r["status"] for r in rows)),"rows":rows,"exact_source_review":exact_review(data,cutoff),"history_review":compare_all(data,cutoff)}

ASSETS={0:("37030901","Monthly industrial development - seasonally adjusted"),1:("37063394","Indices and variation rates of turnover in retail sector (seasonally adjusted)"),21:("36841137","Empty dwellings; progression")}
def asset_schema(i):
    from openpyxl import load_workbook
    from io import BytesIO
    asset,title=ASSETS[i];page="https://statistik.admin.ch/en/asset/"+asset
    r={"site_index":i,"page":page,"expected_title":title}
    try:
        raw,h=get(page);p=AssetPage();p.feed(raw.decode("utf-8-sig"))
        body=" ".join(" ".join(p.words).split())
        need(title in body and "Federal Statistical Office" in body and digest(h),"FSO exact asset title")
        url="https://dam-api.bfs.admin.ch/hub/api/dam/assets/"+asset+"/master"
        need(any(urljoin(page,u)==url and label.startswith("XLSX") for u,label in p.links),"FSO exact XLSX link")
        rb,wh=get(url);wb=load_workbook(BytesIO(rb),read_only=True,data_only=True)
        try:
            sheets=[]
            for ws in wb.worksheets:
                if ws.max_row is None or ws.max_column is None:ws.calculate_dimension(force=True)
                n=ws.max_row or 1;c=min(ws.max_column or 1,70)
                head=list(ws.iter_rows(min_row=1,max_row=min(n,22),max_col=c,values_only=True))
                tail=list(ws.iter_rows(min_row=max(1,n-7),max_row=n,max_col=c,values_only=True))
                sheets.append({"sheet":ws.title,"rows":n,"cols":ws.max_column,"headers":[[str(v)[:130] if v is not None else None for v in x] for x in head],"last_rows":[[str(v)[:90] if v is not None else None for v in x] for x in tail]})
            r.update(status="WORKBOOK_SCHEMA",source_url=url,source_sha256=wh,page_sha256=h,metadata=body[body.rfind("Breadcrumb Home"):][:5000],sheets=sheets)
        finally:wb.close()
    except Exception as e:r.update(status="BLOCKED_SOURCE_REVIEW",reason=str(e)[:250])
    return r
def wage(data,cutoff):
    from decimal import Decimal
    from datetime import date
    s=data["macro"]["CHF"][23];r={"site_index":23,"label":s["label"]}
    try:
        url="https://dam-api.bfs.admin.ch/hub/api/dam/assets/36506632/master";raw,h=get(url)
        need(h=="3aec163bb2c4f8bb393f342793ea60173ff074551b2335b854fe1f11c7e88951","FSO wage current hash")
        reader=csv.DictReader(io.StringIO(raw.decode("utf-8-sig")),delimiter=",")
        need(reader.fieldnames==["YEAR","SEX","WAGE_TYPE","VALUE","VALUE_P","CPI","OBS_STATUS_VALUE"],"wage CSV schema: "+str(reader.fieldnames))
        v={};flags={}
        for x in reader:
            if x["SEX"]!="T" or x["WAGE_TYPE"]!="N" or not x["VALUE_P"]:continue
            d=x["YEAR"]+"-12";q=Decimal(x["VALUE_P"]);need(re.fullmatch(r"\d{4}-12",d) and q.is_finite() and d not in v and date.fromisoformat(d+"-31")<=cutoff,"wage period and value");v[d]=q;flags[d]=x["OBS_STATUS_VALUE"]
        a=dict(zip(s["dates"],map(lambda v:Decimal(str(v)),s["values"])))
        b={d:q for d,q in v.items() if min(a)<=d<=max(a)};common=set(a)&set(b)
        r.update(status="EXACT_MATCH" if len(common)>=33 and a==b else "HISTORY_REVIEW",overlap=len(common),different=sum(a[d]!=b[d] for d in common),missing_source=len(set(a)-set(b)),extra_source=len(set(b)-set(a)),prospective_new=sum(d>max(a) for d in v),source_sha256=h,source_url=url,flags=sorted(set(flags.values())),last_date=max(v),last_value=str(v[max(v)]))
    except Exception as e:r.update(status="BLOCKED_SOURCE_REVIEW",reason=str(e)[:250])
    return r
def exact_review(data,cutoff):
    with ThreadPoolExecutor(max_workers=3) as pool:rows=list(pool.map(asset_schema,ASSETS))
    return rows+[wage(data,cutoff)]


def compare_all(data,cutoff):
    from openpyxl import load_workbook
    from io import BytesIO
    from decimal import Decimal
    from datetime import date,datetime
    from validation.visual28_eurostat_direct_bulk_v1 import history,ending
    reports=[]
    for i,(asset,title) in ASSETS.items():
        s=data["macro"]["CHF"][i];r={"site_index":i,"label":s["label"],"count":len(s["dates"])}
        try:
            url="https://dam-api.bfs.admin.ch/hub/api/dam/assets/"+asset+"/master";raw,h=get(url)
            wb=load_workbook(BytesIO(raw),read_only=True,data_only=True)
            try:
                ws=wb["Indices" if i in (0,1) else "T 09.03.04.01"];rows=list(ws.values);v={};found=[]
                if i==0:
                    need(rows[0][0]=="Monthly indices industry (seasonally adjusted)" and rows[1][0]=="Annual average 2021 = 100","industrial definition")
                    cols={j:x[-4:]+"-"+x[:2] for j,x in enumerate(rows[2]) if isinstance(x,str) and re.fullmatch(r"\d{2}\.\d{4}",x)}
                    found=[(n+1,row) for n,row in enumerate(rows) if tuple(row[:3])==("B-E","5-39","Production total (economic activities)")]
                    need(len(found)==1,"industrial total row")
                elif i==1:
                    need("seasonally adjusted" in rows[0][0],"retail adjustment")
                    heads=[(n,row) for n,row in enumerate(rows) if isinstance(row[0],str) and re.search(r"Indices of real turnover.*2021\s*=\s*100",row[0],re.I)]
                    need(len(heads)==1,"retail real index section")
                    n,head=heads[0];cols={j:x.strftime("%Y-%m") for j,x in enumerate(head) if isinstance(x,(date,datetime))}
                    found=[(k+1,row) for k,row in enumerate(rows) if n<k<n+18 and row[1]=="47: Total retail sector"]
                    need(len(found)==1,"retail real total")
                else:
                    need("Empty dwellings" in str(rows[0][0]) and "Proportion of empty" in str(rows[3][12]) and "dwellings" in str(rows[4][12]),"vacancy definition")
                    for row in rows:
                        if not re.fullmatch(r"\d{4}",str(row[0])):continue
                        if not isinstance(row[12],(float,int)):continue
                        d=str(row[0])+"-06-01";q=Decimal(str(row[12]));need(d not in v and q.is_finite(),"vacancy unique year");v[d]=q
                if i in (0,1):
                    need(len(cols)==len(set(cols.values())) and len(cols)>=100,"unique months")
                    row=found[0][1]
                    for j,d in cols.items():
                        if not isinstance(row[j],(float,int)):continue
                        q=Decimal(str(row[j]));need(q.is_finite() and ending(d,"M")<=cutoff,"monthly source value");v[d]=q
                    a=history(s,"M")
                else:a=dict(zip(s["dates"],map(lambda x:Decimal(str(x)),s["values"])))
                b={d:q for d,q in v.items() if min(a)<=d<=max(a)};common=set(a)&set(b)
                delta=[(d,str(a[d]),str(b[d])) for d in sorted(common) if abs(a[d]-b[d])>Decimal("1e-10")]
                r.update(status="EXACT_MATCH" if set(a)==set(b) and not delta else "HISTORY_REVIEW",source_sha256=h,source_url=url,selected_row=found[0][0] if found else None,overlap=len(common),missing=len(set(a)-set(b)),extra=len(set(b)-set(a)),different=len(delta),max_abs_difference=str(max((abs(a[d]-b[d]) for d in common),default=Decimal(0))),examples=delta[-5:],prospective_new=[(d,str(v[d])) for d in sorted(v) if d>max(a)])
            finally:wb.close()
        except Exception as e:r.update(status="BLOCKED_SOURCE_REVIEW",reason=str(e)[:250])
        reports.append(r)
    return reports
