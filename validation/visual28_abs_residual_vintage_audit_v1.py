import json,os,zipfile,io,copy
from pathlib import Path
from datetime import date
from decimal import Decimal,ROUND_HALF_UP
from collections import defaultdict
from openpyxl import load_workbook
from validation.visual28_continuity_v1 import read,sha
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_abs_inventory_v1 import archive,fetch,scan
from validation.visual28_eurostat_direct_bulk_v1 import history
with zipfile.ZipFile(Path(os.environ["RUNNER_TEMP"])/"visual28-verified-shadow-48738513643.zip") as z:raw=z.read("visual28.html")
assert sha(raw)=="ebcf46b48abdabd96d2ce2f59e839382372efbd44ec6e09295a9ee894e58381c"
d=read(raw)
def cmp(a,b):
    common=sorted(set(a)&set(b));diff=[[k,str(a[k]),str(b[k])] for k in common if a[k]!=b[k]]
    return {"overlap":len(common),"missing":sorted(set(a)-set(b)),"different":len(diff),"examples":diff[-8:],"tail":[[k,str(b[k])] for k in sorted(b) if k>max(a)]}
groups=defaultdict(list)
for i in [27,28,39,112,113,114,156,157,158,159]:
    s=d["macro"]["AUD"][i];groups[s["source_url"]].append((i,s))
pages={}
for source,entries in groups.items():
    try:
        root,name=archive(source);oldraw,oh=get(source);ow=load_workbook(io.BytesIO(oldraw),read_only=True,data_only=True);url,h,ph,nw=fetch(root,name,pages)
        fake=[]
        for i,s in entries:
            for c in s["current_vintage_provenance"]["source_series_ids"]:
                fake.append((i,{"source_series_id":c}))
        f1=scan(ow,fake);f2=scan(nw,fake);ow.close();nw.close()
        def series(found,code):
            hits=found[code];assert len(hits)==1
            r=hits[0];b={str(dt.year)+"-Q"+str((dt.month-1)//3+1):Decimal(str(v)) for dt,v in r["values"]}
            return b,{k:v for k,v in r.items() if k!="values"}
        for i,s in entries:
            a=history(s,"Q");p=s["current_vintage_provenance"];ids=p["source_series_ids"];old=[];new=[];meta=[]
            for c in ids:
                b,m=series(f1,c);v,n=series(f2,c);old.append(b);new.append(v);meta.append({"id":c,"old":m,"current":n})
            def calc(xs):
                if i>=156:return xs[0]
                ks=sorted(set.intersection(*(set(x) for x in xs)));b={}
                if i in (27,28):
                    for k,l in zip(ks[1:],ks[:-1]):
                        y,q=k.split("-Q");prev=f"{int(y)-1}-Q4" if q=="1" else y+"-Q"+str(int(q)-1)
                        if prev!=l or not xs[0][l]:continue
                        b[k]=100*(xs[0][k]/xs[0][l]-1)
                    return b
                if i==39:return {k:(100*xs[0][k]/(xs[1][k]-xs[2][k])).quantize(Decimal("0.1"),rounding=ROUND_HALF_UP) for k in ks if xs[1][k]!=xs[2][k]}
                return {k:sum(x[k] for x in xs) for k in ks}
            b,c=calc(old),calc(new)
            if i in (27,28):
                # Compare the exact site decimal representation, and also a separately reported numerical-precision bound.
                precise=sum(abs(a[k]-b[k])<=Decimal("0.00000001") for k in set(a)&set(b))
            else:precise=None
            print("ABS_VINTAGE_RESIDUAL",json.dumps({"i":i,"old_sha":oh,"current_sha":h,"page_sha":ph,"old_url":source,"current_url":url,"meta":meta,"old_comparison":cmp(a,b),"current_comparison":cmp(a,c),"old_precision_1e8":precise},ensure_ascii=False),flush=True)
    except Exception as e:print("ABS_VINTAGE_RESIDUAL_ERROR",source,str(e)[:300],flush=True)
