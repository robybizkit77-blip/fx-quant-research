import json,os,zipfile,re
from pathlib import Path
from datetime import date
from collections import defaultdict
from decimal import Decimal
from validation.visual28_continuity_v1 import read,links,sha
from validation.visual28_abs_inventory_v1 import archive,fetch,scan
from validation.visual28_eurostat_direct_bulk_v1 import history,period
with zipfile.ZipFile(Path(os.environ["RUNNER_TEMP"])/"visual28-verified-shadow-48738513643.zip") as z:raw=z.read("visual28.html")
assert sha(raw)=="ebcf46b48abdabd96d2ce2f59e839382372efbd44ec6e09295a9ee894e58381c"
d=read(raw);linked=links(raw,d)
indices=[0,1,6,7,8,24,27,28,34,35,38,39,112,113,114,156,157,158,159]
groups=defaultdict(list)
for i in indices:
    s=d["macro"]["AUD"][i];p=s.get("current_vintage_provenance") or {};r=s.get("external_sync_route") or {}
    print("ABS_RESIDUAL_ROW",json.dumps({"i":i,"label":s["label"],"id":s.get("source_series_id"),"engine":s.get("engine_series_id"),"source":s.get("source_url"),"frequency":s["frequency"],"unit":s["unit"],"n":len(s["dates"]),"last":s["last_date"],"last_value":s["last_value"],"p":p,"route":r,"linked":("AUD",i) in linked},ensure_ascii=False),flush=True)
    code=s.get("source_series_id") or ""
    if not re.fullmatch(r"A\d+[A-Z]",code):continue
    try:groups[archive(s["source_url"])].append((i,s))
    except Exception as e:print("ABS_RESIDUAL_ROUTE",i,str(e),flush=True)
pages={}
for (root,name),entries in groups.items():
    try:
        url,h,ph,wb=fetch(root,name,pages);found=scan(wb,entries)
        for i,s in entries:
            code=s["source_series_id"];f={"monthly":"M","quarterly":"Q"}[s["frequency"]];a=history(s,f)
            hits=found[code];assert len(hits)==1;item=hits[0]
            b={}
            for dt,v in item["values"]:
                k=dt.strftime("%Y-%m") if f=="M" else str(dt.year)+"-Q"+str((dt.month-1)//3+1)
                b[k]=Decimal(str(v))
            common=sorted(set(a)&set(b));diff=[[k,str(a[k]),str(b[k])] for k in common if a[k]!=b[k]]
            print("ABS_RESIDUAL_DIRECT",json.dumps({"i":i,"id":code,"url":url,"sha":h,"page_sha":ph,"meta":{k:v for k,v in item.items() if k!="values"},"overlap":len(common),"missing":sorted(set(a)-set(b)),"different":len(diff),"examples":diff[-10:],"tail":[[k,str(b[k])] for k in sorted(b) if k>max(a)]},ensure_ascii=False),flush=True)
        wb.close()
    except Exception as e:print("ABS_RESIDUAL_ERROR",name,str(e)[:250],flush=True)
