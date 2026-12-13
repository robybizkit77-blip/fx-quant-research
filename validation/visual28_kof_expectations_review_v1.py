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
def acquire(cutoff):
    def fetch(t):
        k,p=t
        try:
            b,h=get(url(p));need(0<len(b)<=8_000_000 and sha(b)==h,"source digest")
            return {"period":k,"path":p,"b64":base64.b64encode(b).decode(),"sha":h}
        except Exception as e:return {"period":k,"path":p,"error":str(e)[:250]}
    with ThreadPoolExecutor(max_workers=6) as ex:rows=list(ex.map(fetch,DOCS))
    return {"cutoff":cutoff.isoformat(),"rows":rows}
def extract(b,k,p):
    from html.parser import HTMLParser
    from pypdf import PdfReader
    out=[]
    if p.startswith("https://"):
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
            elif re.search(r"(?:next|coming)\s+(?:consumer price index\)?\s+in five\s+)?twelve\s+(?:(?:consumer price index\)? in five|price index\)? in five years’ time)\s+)?months|next twelve|twelve months",ctx,re.I) and re.search(r"gross wages",ctx,re.I):
                if len(nums)==2:out.append((0,k,nums[1]))
                if len(nums)==3 and re.search(r"five years",ctx,re.I):out.extend([(0,k,nums[1]),(1,k,nums[2])])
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
    for h,p in enumerate(SPECS):
        try:
            i=p["i"];s=current["macro"]["CHF"][i]
            need(d["macro"]["CHF"][i]==s and ("CHF",i) not in linked,"independent scope")
            need((s["source_series_id"],s["label"],s["frequency"],s["unit"])==(p["id"],p["label"],"quarterly","% a/a"),"identity")
            a=history(s,"Q")
            missing=[(k,str(v),[str(x[0]) for x in z[h].get(k,[])]) for k,v in a.items() if not any(x[0]==v for x in z[h].get(k,[]))]
            need(not missing,"historical vintage coverage: "+str(missing))
            reports.append({"i":i,"status":"VERIFIED_HISTORICAL_ONLY","overlap":len(a),"latest":max(a),"added":0,"future_release_discovery_required":True})
        except Exception as e:reports.append({"i":p["i"],"status":"BLOCKED_REVIEW","reason":str(e)[:500],"added":0})
    return rows,{"verified":sum(r["status"].startswith("VERIFIED") for r in reports),"added":0,"rows":reports,"source_errors":errors}
