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
    return {"publication":False,"new_admissions":0,"statuses":dict(Counter(r["status"] for r in rows)),"rows":rows,"assets":assets,"history_review":compare_all(data,cutoff)}

def compare_all(data,cutoff):
    import csv,io
    from decimal import Decimal
    from collections import defaultdict
    from datetime import date
    from openpyxl import load_workbook
    from validation.visual28_eurostat_direct_bulk_v1 import history,ending
    reports=[]
    def report(i,v,sha,url,definition):
        s=data["macro"]["JPY"][i];a=history(s,"M");b={d:q for d,q in v.items() if min(a)<=d<=max(a)};common=set(a)&set(b)
        dif=[d for d in common if a[d]!=b[d]]
        return {"site_index":i,"label":s["label"],"status":"EXACT_MATCH" if len(common)>=20 and a==b else "HISTORY_REVIEW","overlap":len(common),"missing":len(set(a)-set(b)),"extra":len(set(b)-set(a)),"different":len(dif),"max_abs_difference":str(max((abs(a[d]-b[d]) for d in common),default=Decimal(0))),"examples":[[d,str(a[d]),str(b[d])] for d in sorted(dif)[-5:]],"prospective_new":[[d,str(v[d])] for d in sorted(v) if d>max(a)],"source_sha256":sha,"source_url":url,"definition":definition}
    def add(v,d,q):
        if q is None or str(q).strip() in ("","***","-","－","…","...","X","x"):return
        need(re.fullmatch(r"\d{4}-\d{2}",d) and ending(d,"M")<=cutoff and d not in v,"e-Stat unique complete period")
        x=Decimal(str(q));need(x.is_finite(),"e-Stat finite value");v[d]=x
    for i in [0,1,5]:
        url="https://www.e-stat.go.jp/stat-search/file-download?statInfId="+TABLES[i]+"&fileKind=0"
        try:
            raw,h=get(url);wb=load_workbook(BytesIO(raw),read_only=True,data_only=True)
            try:
                v={}
                if i==0:
                    ws=wb["生産"];rows=list(ws.values);need(rows[0][0]=="項目：総合季節調整済指数【月次】付加価値額生産（2020＝100.0）","IIP title")
                    matches=[r for r in rows[3:] if str(r[0])=="1000000000" and r[1]=="鉱工業"];need(len(matches)==1,"IIP identity")
                    for j,d in enumerate(rows[2]):
                        if re.fullmatch(r"\d{6}",str(d)):add(v,str(d)[:4]+"-"+str(d)[4:],matches[0][j])
                    definition="METI IIP / 生産 / 1000000000 / SA 2020=100"
                elif i==1:
                    ws=wb["季調済指数(Seasonaly adjusted)（月次M）"];rows=list(ws.values)
                    need(rows[2][1]=="(2) Seasonal adjustment indices" and rows[3][0]=="月(Monthly)","retail SA monthly")
                    cols=[j for j,x in enumerate(rows[6]) if x=="小売業計" and str(rows[7][j]).strip()=="Retail"]
                    need(len(cols)==1 and rows[5][cols[0]]=="C.Y.2020=100","retail total identity")
                    for row in rows[8:]:
                        m=re.fullmatch(r"(\d{4})年(\d{1,2})月",str(row[1]))
                        if m:add(v,f"{m[1]}-{int(m[2]):02d}",row[cols[0]])
                    definition="METI total retail sales value SA / 2020=100"
                else:
                    ws=wb["季節調整値"];rows=list(ws.values)
                    need(rows[6][7]=="Employed person" and rows[8][7]=="Both sexes" and rows[3][5]=="(ten thousand persons)" and "Seasonally adjusted series" in rows[4][4],"employment definition")
                    yr=None;pending=None
                    for row in rows[10:]:
                        m=re.fullmatch(r"(\d{1,2})月",str(row[1]).strip())
                        if not m:continue
                        if re.fullmatch(r"\d{4}",str(row[0])):yr=int(row[0])
                        if int(m[1])==1:
                            if yr is not None:yr+=1
                            pending=(row[7],yr)
                            continue
                        if int(m[1])==2 and pending is not None:
                            if yr is not None:add(v,f"{yr}-01",pending[0])
                            pending=None
                        if yr is not None:add(v,f"{yr}-{int(m[1]):02d}",row[7])
                    definition="LFS 1 a-1 / employed person / both sexes / SA / 10k persons"
                reports.append(report(i,v,h,url,definition))
            finally:wb.close()
        except Exception as e:reports.append({"site_index":i,"status":"BLOCKED_SOURCE_REVIEW","reason":str(e)[:250]})
    url="https://www.e-stat.go.jp/stat-search/file-download?fileKind=1&statInfId=000032189777"
    try:
        raw,h=get(url);need(h=="6b3c6cf3dc54df118b56e67766a3511dbad0cfdc9d3735559d4f6af84ae5e5cd","MHLW original archive hash")
        txt=raw.decode("cp932")
        reader=csv.DictReader(io.StringIO(txt));fields={28:"現金給与総額",29:"実質賃金指数（現金給与総額）",72:"所定内給与",73:"所定外労働時間"}
        need(set(["種別","年","月","産業分類","規模","就業形態",*fields.values()])<=set(reader.fieldnames),"MHLW schema")
        types=Counter();candidates=defaultdict(lambda:{i:{} for i in fields})
        for row in reader:
            if row["産業分類"].strip()!="TL" or row["規模"].strip()!="T" or row["就業形態"].strip()!="0" or not re.fullmatch(r"\d{1,2}",row["月"]):continue
            t=row["種別"];types[t]+=1
            if "前年比" not in t and "前年同月比" not in t and "前年" not in t:continue
            d=f'{row["年"]}-{int(row["月"]):02d}'
            for i,k in fields.items():add(candidates[t][i],d,row[k])
        need(len(candidates)==1,"MHLW annual change types "+str(types))
        t,vals=next(iter(candidates.items()))
        for i,k in fields.items():reports.append(report(i,vals[i],h,url,{"type":t,"industry":"TL","size":"T","employment":"0","column":k}))
    except Exception as e:
        for i in [28,29,72,73]:reports.append({"site_index":i,"status":"BLOCKED_SOURCE_REVIEW","reason":str(e)[:250]})
    return reports
