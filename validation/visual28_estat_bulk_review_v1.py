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
        if i==2:candidates.add("https://www.e-stat.go.jp/stat-search/file-download?statInfId="+TABLES[i]+"&fileKind=1")
        urls.update(candidates)
        rows.append({"currency":"JPY","site_index":i,"label":s["label"],"source_series_id":s.get("source_series_id"),"unit":s["unit"],"frequency":s["frequency"],"count":len(s["dates"]),"last_date":s["last_date"],"provenance":{k:v for k,v in p.items() if isinstance(v,(str,int,float,bool))},"route":{k:v for k,v in route.items() if isinstance(v,(str,int,float,bool))},"official_candidates":sorted(candidates),"status":"SCHEMA_REVIEW"})
    def safe(url):
        try:return inspect(url)
        except Exception as e:return {"url":url,"kind":"BLOCKED_SOURCE_ACCESS","reason":str(e)[:250]}
    with ThreadPoolExecutor(max_workers=3) as pool:assets=list(pool.map(safe,sorted(urls)))
    return {"publication":False,"new_admissions":0,"statuses":dict(Counter(r["status"] for r in rows)),"rows":rows,"assets":assets,"history_review":compare_all(data,cutoff)}

def compare_all(data,cutoff,admit=None):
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
        r={"site_index":i,"label":s["label"],"status":"EXACT_MATCH" if len(common)>=20 and a==b else "HISTORY_REVIEW","overlap":len(common),"missing":len(set(a)-set(b)),"extra":len(set(b)-set(a)),"different":len(dif),"max_abs_difference":str(max((abs(a[d]-b[d]) for d in common),default=Decimal(0))),"examples":[[d,str(a[d]),str(b[d])] for d in sorted(dif)[-5:]],"prospective_new":[[d,str(v[d])] for d in sorted(v) if d>max(a)],"source_sha256":sha,"source_url":url,"definition":definition}
        if admit is not None:admit(s,r,a,v)
        return r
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
        raw,h=get(url);need(digest(h),"MHLW source hash")
        txt=raw.decode("cp932")
        reader=csv.DictReader(io.StringIO(txt));fields={28:"現金給与総額",29:"実質賃金指数（現金給与総額）",72:"所定内給与",73:"所定外労働時間"}
        need(set(["種別","年","月","産業分類","規模","就業形態",*fields.values()])<=set(reader.fieldnames),"MHLW schema")
        types=Counter();candidates=defaultdict(lambda:{i:{} for i in fields})
        for row in reader:
            if row["産業分類"].strip()!="TL" or row["規模"].strip()!="T" or row["就業形態"].strip()!="0" or not re.fullmatch(r"\d{1,2}",row["月"]):continue
            t=row["種別"];types[t]+=1
            if t!="伸び率、日数差、ポイント差":continue
            d=f'{row["年"]}-{int(row["月"]):02d}'
            for i,k in fields.items():add(candidates[t][i],d,row[k])
        need(len(candidates)==1,"MHLW annual change types "+str(types))
        t,vals=next(iter(candidates.items()))
        for i,k in fields.items():reports.append(report(i,vals[i],h,url,{"type":t,"industry":"TL","size":"T","employment":"0","column":k}))
    except Exception as e:
        for i in [28,29,72,73]:reports.append({"site_index":i,"status":"BLOCKED_SOURCE_REVIEW","reason":str(e)[:250]})
    try:
        v,h,url=cpi_history(cutoff)
        reports.append(report(2,v,h,url,"Japan national CPI: all items less fresh food / group 0161 / official annual percentage change"))
    except Exception as e:reports.append({"site_index":2,"status":"BLOCKED_SOURCE_REVIEW","reason":str(e)[:250]})
    return reports

PINS={
 0:("JP_IIP_history_value","Index 2020=100",84),
 1:("JP_RETAIL_history_value","Index 2020=100",84),
 5:("JP_EMPLOYED_history_value","10k persons",85),
 2:("JP_CPI_CORE_YOY_history_value","Percent YoY",670),
 28:(None,"% YoY",429),29:(None,"% YoY",429),
 72:("MHLW_TL_T_0_所定内給与","% YoY",429),
 73:("MHLW_TL_T_0_所定外労働時間","% YoY",429)
}
MHLW_IDS={28:"TL/T/0/現金給与総額",29:"TL/T/0/実質賃金指数（現金給与総額）",72:"MHLW_TL_T_0_所定内給与",73:"MHLW_TL_T_0_所定外労働時間"}
def extend(raw,candidate,cutoff):
    import copy,json
    from validation.visual28_guarded_append_v1 import PAT,snapshot,SHARED_REGISTRY,verify_shared_registry
    from validation.visual28_eurostat_direct_bulk_v1 import format_period,history
    data=snapshot(candidate);original=copy.deepcopy(data);registry=json.loads(SHARED_REGISTRY.search(raw).group(1))
    def admit(s,r,a,v):
        i=r["site_index"];sid,unit,n=PINS[i]
        need(s.get("source_series_id")==sid and s["unit"]==unit and s["frequency"]=="monthly","e-Stat canonical definition")
        if i in MHLW_IDS:
            route=s["external_sync_route"]
            need(route["source_series_id"]==MHLW_IDS[i] and route["source_url"]==r["source_url"],"MHLW exact source contract")
        need(len(a)>=n and a=={d:q for d,q in v.items() if min(a)<=d<=max(a)},"e-Stat full overlap or revision")
        r.update(currency="JPY",added=0,first_release_PIT_certified=False,observed_as_of=cutoff.isoformat())
        tail=sorted((d,q) for d,q in v.items() if d>max(a))
        if not tail:r["status"]="DIRECT_CONTRACT_MATCH_NO_TAIL";return
        need(s.get("context_only") is True and not s.get("latest_only") and not s.get("engine_series_id"),"e-Stat tail requires coordinated update")
        need(not any(link["c"]=="JPY" and all(s.get(k)==z for k,z in link["macro_identity"].items()) for link in registry),"e-Stat linked row requires coordinated update")
        out=copy.deepcopy(s);out["dates"] += [format_period(d,"M",s["last_date"]) for d,q in tail];out["values"] += [float(q) for d,q in tail]
        out.update(last_date=out["dates"][-1],last_value=out["values"][-1],observation_count=len(out["dates"]))
        need(history(out,"M")==a|dict(tail),"e-Stat roundtrip")
        r.update(status="DIRECT_APPEND_TESTED",added=len(tail));out["staging_update_receipt"]=copy.deepcopy(r);data["macro"]["JPY"][i]=out
    rows=compare_all(data,cutoff,admit)
    for r in rows:r.setdefault("currency","JPY");r.setdefault("added",0)
    count=lambda d:sum(len(s["dates"]) for v in d["macro"].values() for s in v)
    need(len(rows)==8 and count(data)-count(original)==sum(r["added"] for r in rows),"e-Stat conservation")
    need(verify_shared_registry(raw,data)==46,"e-Stat registry")
    if data!=original:
        m=PAT.search(candidate)
        payload=json.dumps(data,ensure_ascii=False,separators=(",",":"),allow_nan=False).replace("<","\\u003c").encode()
        candidate=candidate[:m.start(1)]+payload+candidate[m.end(1):]
        need(PAT.sub(b"",candidate)==PAT.sub(b"",raw) and snapshot(candidate)==data,"e-Stat HTML")
    return candidate,rows

def cpi_history(cutoff):
    import csv,io
    from decimal import Decimal
    from validation.visual28_eurostat_direct_bulk_v1 import ending
    url="https://www.e-stat.go.jp/stat-search/file-download?statInfId=000040482953&fileKind=1"
    raw,h=get(url);need(digest(h),"CPI source hash")
    try:text=raw.decode("utf-8-sig")
    except UnicodeDecodeError:text=raw.decode("cp932")
    rows=list(csv.reader(io.StringIO(text)))
    need(len(rows)>670 and rows[0][0]=="類・品目" and rows[1][0]=="Group/Item" and rows[2][0]=="類・品目符号(Group/Item code)","CPI header identity")
    cols=[j for j,x in enumerate(rows[2]) if x=="0161"]
    need(len(cols)==1,"CPI unique code")
    j=cols[0]
    need(rows[0][j]=="生鮮食品を除く総合" and rows[1][j]=="All items, less fresh food","CPI exact item")
    v={}
    for row in rows[6:]:
        if not row or not re.fullmatch(r"\d{6}",row[0]):continue
        need(len(row)>j,"CPI row width")
        q=row[j].strip()
        if q in ("","-","－","…","...","***"):continue
        d=row[0][:4]+"-"+row[0][4:]
        need(ending(d,"M")<=cutoff and d not in v,"CPI unique completed month")
        x=Decimal(q);need(x.is_finite(),"CPI finite value");v[d]=x
    need(len(v)>=670,"CPI history coverage")
    return v,h,url
