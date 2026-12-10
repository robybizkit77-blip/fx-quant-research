import json,os,zipfile,collections
from pathlib import Path
from datetime import date,datetime
from decimal import Decimal
from validation.visual28_continuity_v1 import read,sha,links
from validation.visual28_rba_direct_review_v1 import load,period
from validation.visual28_eurostat_direct_bulk_v1 import history
SPECS=json.loads("[{\"i\":3,\"label\":\"CPI headline trimestrale\",\"id\":\"GCPIAGYP\",\"url\":\"https://www.rba.gov.au/statistics/tables/csv/g1-data.csv\",\"f\":\"quarterly\"},{\"i\":5,\"label\":\"CPI trimmed mean trimestrale\",\"id\":\"GCPIOCPMTMYP\",\"url\":\"https://www.rba.gov.au/statistics/tables/csv/g1-data.csv\",\"f\":\"quarterly\"},{\"i\":18,\"label\":\"AUD trade-weighted index\",\"id\":\"FXRTWI\",\"url\":\"https://www.rba.gov.au/statistics/tables/csv/f11-data.csv\",\"f\":\"monthly\"},{\"i\":64,\"label\":\"Tasso nuovi mutui owner-occupier\",\"id\":\"FLRHOFTA\",\"url\":\"https://www.rba.gov.au/statistics/tables/csv/f6-data.csv\",\"f\":\"monthly\"},{\"i\":65,\"label\":\"Tasso nuovi mutui investitori\",\"id\":\"FLRHIFTA\",\"url\":\"https://www.rba.gov.au/statistics/tables/csv/f6-data.csv\",\"f\":\"monthly\"},{\"i\":90,\"label\":\"Aspettative inflazione famiglie 1Y · fine trimestre\",\"id\":\"GCONEXP\",\"url\":\"https://www.rba.gov.au/statistics/tables/csv/g3-data.csv\",\"f\":\"quarterly\"},{\"i\":94,\"label\":\"Aspettative inflazione economisti 1Y\",\"id\":\"GMAREXPY\",\"url\":\"https://www.rba.gov.au/statistics/tables/csv/g3-data.csv\",\"f\":\"quarterly\"},{\"i\":95,\"label\":\"Aspettative inflazione economisti 2Y\",\"id\":\"GMAREXPYY\",\"url\":\"https://www.rba.gov.au/statistics/tables/csv/g3-data.csv\",\"f\":\"quarterly\"}]")
with zipfile.ZipFile(Path(os.environ["RUNNER_TEMP"])/"visual28-verified-shadow-48652837629.zip") as z:raw=z.read("visual28.html")
assert sha(raw)=="418f6eee6648eb0bd775876e341aa3874ca493d243d0ae3afca469e3f21aa7a5"
d=read(raw);linked=links(raw,d)
groups=collections.defaultdict(list)
for s in SPECS:groups[s["url"]].append(s)
for u,ss in groups.items():
    try:h,ids,m,rows=load(u)
    except Exception as e:
        print("RBA_RESIDUAL_ERROR",u,str(e),flush=True);continue
    for s in ss:
        i=s["i"];a=d["macro"]["AUD"][i];f={"monthly":"M","quarterly":"Q"}[s["f"]]
        try:
            assert ids.count(s["id"])==1
            j=ids.index(s["id"]);old=history(a,f);b={}
            for r in rows:
                if not r or len(r)<=j or not r[0].strip():continue
                q=r[j].strip()
                if q.lower() in ("","-","na","n/a",".","..","not available for publication"):continue
                k=period(r[0].strip(),f);v=Decimal(q.replace(",",""));assert k not in b and v.is_finite();b[k]=v
            common=sorted(set(old)&set(b));diff=[[k,str(old[k]),str(b[k])] for k in common if old[k]!=b[k]]
            print("RBA_RESIDUAL_AUDIT",json.dumps({"i":i,"id":s["id"],"sha":h,"meta":{k:r[j] for k,r in m.items() if len(r)>j},"overlap":len(common),"missing":sorted(set(old)-set(b)),"extra":sorted(set(b)-set(old)-{k for k in b if k>max(old) and k>=min(old)}- {k for k in b if k<min(old)}),"revisions":diff,"tail":[[k,str(b[k])] for k in sorted(b) if k>max(old)],"site_last":max(old),"source_last":max(b),"linked":("AUD",i) in linked},ensure_ascii=False),flush=True)
        except Exception as e:print("RBA_RESIDUAL_ERROR",i,str(e),flush=True)
