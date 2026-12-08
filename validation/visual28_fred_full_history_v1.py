"""Targeted independent full CSV and metadata reconciliation for three FRED series."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from validation.visual28_fred_direct_bulk_v1 import fetch_safe,assess
from validation.visual28_guarded_append_v1 import need

SPECS=((63,"T5YIE"),(64,"T5YIFR"),(65,"WDTGAL"))
def review(data,cutoff):
    with ThreadPoolExecutor(max_workers=3) as pool:
        results={code:(value,error) for code,value,error in pool.map(fetch_safe,[code for i,code in SPECS])}
    rows=[]
    for i,code in SPECS:
        s=data["macro"]["USD"][i]
        try:
            result,error=results[code];need(result is not None,error or "FRED full CSV unavailable")
            r,tail=assess(s,"USD",i,code,result,cutoff)
            need("Metadata Table SHA256" in r["official_metadata"],"independent FRED metadata and CSV")
            r["proposed_tail"]=[{"period":d,"value":str(v)} for d,v in tail]
            rows.append(r)
        except Exception as e:
            rows.append({"currency":"USD","site_index":i,"label":s["label"],"fred_id":code,"status":"BLOCKED_SOURCE_REVIEW","reason":str(e)[:250],"added":0})
    return {"publication":False,"new_admissions":0,"statuses":dict(Counter(r["status"] for r in rows)),"rows":rows}
