import json,os,zipfile
from pathlib import Path
from datetime import date
from decimal import Decimal
from urllib.parse import urlencode
from validation.visual28_continuity_v1 import read,sha
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_eurostat_direct_bulk_v1 import history
with zipfile.ZipFile(Path(os.environ["RUNNER_TEMP"])/"visual28-verified-shadow-48644647381.zip") as z:raw=z.read("visual28.html")
assert sha(raw)=="e000b41b4e3cbd88a490d5fc2c084031d38db2a1a254137b915f182c8a84978a"
d=read(raw)
for i in [56,57,80,82,83,84,85,86,87,88,89,90,91]:
    s=d["macro"]["JPY"][i];a=history(s,"M");db,code=s["source_series_id"].split("'")
    url="https://www.stat-search.boj.or.jp/api/v1/getDataCode?"+urlencode({"format":"json","lang":"en","db":db,"startDate":min(a).replace("-",""),"endDate":date.today().strftime("%Y%m"),"code":code})
    try:
        raw,h=get(url);j=json.loads(raw);assert str(j["STATUS"])=="200" and j.get("NEXTPOSITION") in (None,"") and len(j["RESULTSET"])==1
        x=j["RESULTSET"][0];assert x["SERIES_CODE"]==code and x["FREQUENCY"]=="MONTHLY"
        factor=Decimal("0.1") if s["current_vintage_provenance"].get("transform")=="100 million yen / 10" else Decimal(1)
        v=x["VALUES"];b={str(k)[:4]+"-"+str(k)[4:]:Decimal(str(q))*factor for k,q in zip(v["SURVEY_DATES"],v["VALUES"]) if q not in (None,"","NA","--")}
        common=sorted(set(a)&set(b));diff=[[k,str(a[k]),str(b[k])] for k in common if a[k]!=b[k]]
        print("BOJ_REVISION_AUDIT",json.dumps({"i":i,"label":s["label"],"id":s["source_series_id"],"name":x["NAME_OF_TIME_SERIES"],"unit":x["UNIT"],"sha":h,"overlap":len(common),"missing":sorted(set(a)-set(b)),"extra":sorted(set(b)-set(a)-{k for k in b if k>max(a)}),"revisions":diff,"tail":[[k,str(b[k])] for k in sorted(b) if k>max(a)],"site_last":max(a),"meta":{k:x[k] for k in x if k!="VALUES"}},ensure_ascii=False),flush=True)
    except Exception as e:print("BOJ_REVISION_ERROR",i,str(e)[:250],flush=True)
