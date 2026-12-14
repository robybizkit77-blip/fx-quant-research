"""KOF business survey original reports, with separately identified partial 5-year series."""
import base64,copy,io,re
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from decimal import Decimal
from validation.visual28_continuity_v1 import need,sha
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_eurostat_direct_bulk_v1 import history
ROOT="https://ethz.ch/content/dam/ethz/special-interest/dual/kof-dam/documents/Medienmitteilungen/Konjunkturumfragen/"
SPECS=[{"i":42,"id":"CH_KOF_BTS_INFL_1Y_MEAN","label":"KOF imprese · inflazione attesa 1Y"},{"i":43,"id":"CH_KOF_BTS_INFL_5Y_MEAN","label":"KOF imprese · inflazione attesa 5Y (storico parziale)"}]
# Prefer values in the contemporaneous edition; rolling tables are explicit fallback.
DOCS=[
("2022-Q3","2022/Detailed_Results_BusinessTendencySurvecy_2022_Q3_with_graphs.pdf"),
("2023-Q2","2023/Detailed_results_economic_survey_2023_Q2_with_graphs.pdf"),
("2024-Q3","2024/BTS_2024_07_detailed_results.pdf"),
("2024-Q4","2024/Business_tendency_surveys_detailed_results_october_2024.pdf"),
("2025-Q1","2025/Business_tendency_surveys_detailed_results_january_2025.pdf"),
("2025-Q2","2025/Detailed_results_business_tendency_surveys_avril_2025.pdf"),
("2025-Q4","2025/Detailed_results_BTS_2025_Q4.pdf"),
("2026-Q1","2026/Business_Tendency_Surveys_Detailed_Results-2026_Q1.pdf"),
("2026-Q2","2026/Detailed_results_business_tendency_surveys_2026_Q2.pdf"),
("2026-Q3","2026/Business_tendency_surveys_detailed_results_july_2026.pdf"),
("2026-Q4","2026/Business_Tendency_Surveys_detailed_results_2026_Q4.pdf"),
("2023-Q1","https://kof.ethz.ch/en/news-and-events/media/press-releases/2023/02/business-tendency-surveys.html"),
("2025-Q4","https://kof.ethz.ch/en/news-and-events/media/press-releases/2025/11/kof-business-tendency-surveys-2025-q4.html")]
def url(p):return p if p.startswith("https://") else ROOT+p
INDEX="https://kof.ethz.ch/en/news-and-events/media/press-releases"
def discover(b,u,pattern):
    from html.parser import HTMLParser
    from urllib.parse import urljoin,urlparse
    class P(HTMLParser):
        def __init__(self):super().__init__();self.links=set()
        def handle_starttag(self,tag,attrs):
            if tag!="a":return
            v=urljoin(u,dict(attrs).get("href",""));p=urlparse(v)
            if p.scheme=="https" and p.hostname in ("ethz.ch","www.ethz.ch","kof.ethz.ch") and not p.fragment and re.search(pattern,p.path,re.I):self.links.add(v)
    p=P();p.feed(b.decode("utf-8",errors="replace"));return sorted(p.links)
def acquire(cutoff):
    def fetch(t):
        k,p=t
        try:
            b,h=get(url(p));need(0<len(b)<=8_000_000 and sha(b)==h,"source digest")
            return {"period":k,"path":p,"b64":base64.b64encode(b).decode(),"sha":h}
        except Exception as e:return {"period":k,"path":p,"error":str(e)[:250]}
    # Discover official quarterly releases after the reviewed 2026-Q4 edition.
    # Retain complete index/article bytes for replay of the publisher link chain.
    discovery=[]
    for y in range(2027,cutoff.year+1):
        for q,m in enumerate([2,5,8,11],1):
            if date(y,m,1)>cutoff:continue
            k=f"{y}-Q{q}";u=INDEX+f"/{y}/{m:02d}.html"
            r=fetch((k,u));group={"period":k,"index":r,"articles":[]}
            try:
                b=base64.b64decode(r["b64"],validate=True)
                links=discover(b,u,rf"/press-releases/{y}/{m:02d}/[^/]*business.tendency[^/]*\\.html$")
                need(len(links)<=4,"bounded release discovery")
                for v in links:
                    article=fetch((k,v));item={"article":article,"docs":[]}
                    if "b64" in article:
                        bb=base64.b64decode(article["b64"],validate=True)
                        paths=discover(bb,v,r"/Konjunkturumfragen/20\\d{2}/[^/]*(?:detailed|detail)[^/]*\\.pdf$")
                        need(len(paths)<=4,"bounded detailed release")
                        item["docs"]=[fetch((k,p)) for p in paths]
                    group["articles"].append(item)
            except Exception as e:group["error"]=str(e)[:250]
            discovery.append(group)
    with ThreadPoolExecutor(max_workers=6) as ex:rows=list(ex.map(fetch,DOCS))
    return {"cutoff":cutoff.isoformat(),"rows":rows,"discovery":discovery}
def extract(b,k,p):
    from html.parser import HTMLParser
    from pypdf import PdfReader
    out=[]
    if p.startswith("https://") and not p.lower().endswith(".pdf"):
        class P(HTMLParser):
            def __init__(self):super().__init__();self.t=[]
            def handle_data(self,t):self.t.append(t.strip())
        x=P();x.feed(b.decode("utf-8",errors="replace"));t=" ".join(x.t)
        if k=="2023-Q1":
            m=re.search(r"inflation rate of (\d+(?:\.\d+)?) per cent over the next twelve months, they now expect prices to rise by (\d+(?:\.\d+)?) per cent.*?forecast of (\d+(?:\.\d+)?) per cent.*?around (\d+(?:\.\d+)?) per cent",t,re.I)
            need(m,"two horizon historical paragraph")
            out.extend([(0,"2022-Q4",Decimal(m[1])),(0,k,Decimal(m[2])),(1,"2022-Q4",Decimal(m[3])),(1,k,Decimal(m[4]))])
        else:
            m=re.search(r"average inflation rate of (\d+(?:\.\d+)?) per cent \(July: (\d+(?:\.\d+)?) per cent\).*?inflation rate of (\d+(?:\.\d+)?) per cent in five years’ time \(July: (\d+(?:\.\d+)?) per cent\)",t,re.I)
            need(m,"two horizon historical paragraph")
            out.extend([(0,k,Decimal(m[1])),(0,"2025-Q3",Decimal(m[2])),(1,k,Decimal(m[3])),(1,"2025-Q3",Decimal(m[4]))])
        return out
    need(b.startswith(b"%PDF-"),"PDF identity")
    pdf=PdfReader(io.BytesIO(b));need(0<len(pdf.pages)<=60,"page count")
    for page in pdf.pages:
        lines=(page.extract_text(extraction_mode="layout") or "").splitlines()
        for j,l in enumerate(lines):
            m=re.match(r"\s*Private sector(?:\s*\(\s*(?:total|overall)\s*\))?\s+((?:\d+(?:\.\d+)?\s+)*\d+(?:\.\d+)?)\s*$",l,re.I)
            if not m:continue
            nums=[Decimal(v) for v in m[1].split()]
            ctx=" ".join(" ".join(lines[max(0,j-8):j]).split())
            if not (re.search(r"inflation rate",ctx,re.I) and re.search(r"consumer price index|consumer.*price index|consumer.*price.*index",ctx,re.I)):continue
            months=re.findall(r"\b(Jan|Apr|Jul|Oct)\s+(\d\d)\b",ctx)
            if len(months)==len(nums)==5:
                h=1 if re.search(r"in five years",ctx,re.I) else 0
                for (mon,y),v in zip(months,nums):out.append((h,f"20{y}-Q{['Jan','Apr','Jul','Oct'].index(mon)+1}",v))
            elif all(re.search(pattern,ctx,re.I) for pattern in (r"\bgross\b",r"\bwages\b",r"\btwelve\b",r"\bmonths\b")) and re.search(r"expectations|forecasts|expected|development",ctx,re.I):
                if len(nums)==2:out.append((0,k,nums[1]))
                if len(nums)==3 and re.search(r"\bfive\b",ctx,re.I) and re.search(r"\byears\b",ctx,re.I):out.extend([(0,k,nums[1]),(1,k,nums[2])])
    need(out,"named table");return out
def promote(d,current,receipt,linked):
    ev=receipt.get("kof_expectations_v1") or {};reports=[];rows=[]
    if not ev:return rows,{"verified":0,"added":0,"rows":[]}
    z=[{},{}];errors={}
    for r in ev["rows"]:
        try:
            need((r["period"],r["path"]) in DOCS,"reviewed document")
            b=base64.b64decode(r["b64"],validate=True);need(0<len(b)<=8_000_000 and sha(b)==r["sha"],"receipt digest")
            for h,k,v in extract(b,r["period"],r["path"]):
                # Multiple vintages remain separate; archived value must occur in a named table.
                z[h].setdefault(k,[]).append((v,r["period"],r["sha"]))
        except Exception as e:errors[r["path"]]=r.get("error",str(e))[:250]
    from urllib.parse import urlparse
    def raw(r):
        b=base64.b64decode(r["b64"],validate=True);need(0<len(b)<=8_000_000 and sha(b)==r["sha"],"source digest");return b
    for g in ev.get("discovery",[]):
        k=g["period"];y,q=int(k[:4]),int(k[-1]);m=[2,5,8,11][q-1]
        try:
            u=INDEX+f"/{y}/{m:02d}.html";need(g["index"]["path"]==u and y>=2027 and date(y,m,1)<=date.fromisoformat(ev["cutoff"]),"index period")
            permitted=discover(raw(g["index"]),u,rf"/press-releases/{y}/{m:02d}/[^/]*business.tendency[^/]*\\.html$")
            for item in g["articles"]:
                ar=item["article"];v=ar["path"];need(v in permitted,"publisher article link")
                allowed=discover(raw(ar),v,r"/Konjunkturumfragen/20\\d{2}/[^/]*(?:detailed|detail)[^/]*\\.pdf$")
                for r in item["docs"]:
                    need(r["path"] in allowed and r["period"]==k,"publisher detailed release link")
                    for h,t,value in extract(raw(r),k,r["path"]):
                        z[h].setdefault(t,[]).append((value,k,r["sha"]))
        except Exception as e:errors[k]=str(e)[:250]
    for h,p in enumerate(SPECS):
        try:
            i=p["i"];s=current["macro"]["CHF"][i]
            need(d["macro"]["CHF"][i]==s and ("CHF",i) not in linked,"independent scope")
            need((s["source_series_id"],s["label"],s["frequency"],s["unit"])==(p["id"],p["label"],"quarterly","% a/a"),"identity")
            a=history(s,"Q")
            missing=[(k,str(v),[str(x[0]) for x in z[h].get(k,[])]) for k,v in a.items() if not any(x[0]==v for x in z[h].get(k,[]))]
            need(not missing,"historical vintage coverage: "+str(missing))
            tail=sorted(k for k in z[h] if k>max(a))
            # The five-year measure is explicitly partial; never bridge an absent quarter.
            ordinal=lambda k:int(k[:4])*4+int(k[-1])
            if tail:need(all(ordinal(v)==ordinal(u)+1 for u,v in zip([max(a)]+tail,tail)),"quarter continuity; missing survey horizon")
            additions={}
            for k in tail:
                vv={v for v,edition,_ in z[h][k] if edition==k}
                need(len(vv)==1,"unique contemporaneous release")
                additions[k]=vv.pop()
            if additions:
                out=copy.deepcopy(s);out["dates"] += [f"{k[:4]}-{1+3*(int(k[-1])-1):02d}" for k in tail];out["values"] += [float(additions[k]) for k in tail]
                out.update(observation_count=len(out["dates"]),last_date=out["dates"][-1],last_value=out["values"][-1])
                need(history(out,"Q")==a|additions,"roundtrip")
                out["staging_update_receipt"]={"status":"KOF_ORIGINAL_RELEASE","as_of":ev["cutoff"],"source_sha256":{k:sorted({v[2] for v in z[h][k] if v[1]==k}) for k in tail}}
                d["macro"]["CHF"][i]=out;rows.append({"currency":"CHF","site_index":i,"label":p["label"],"state":"APPENDED","reason":"KOF_ORIGINAL_RELEASE","added":len(tail)})
            reports.append({"i":i,"status":"VERIFIED" if tail else "VERIFIED_NO_NEW_PERIOD","overlap":len(a),"latest":max(a|additions),"added":len(tail),"coverage":"PARTIAL_HISTORICAL_HORIZON" if h else "CONTIGUOUS"})
        except Exception as e:reports.append({"i":p["i"],"status":"BLOCKED_REVIEW","reason":str(e)[:500],"added":0})
    return rows,{"verified":sum(r["status"].startswith("VERIFIED") for r in reports),"added":sum(r["added"] for r in reports),"rows":reports,"source_errors":errors}
