"""Six independent read-only cohorts based on the last verified 822-series receipt.
No automatic admissions, no revision or publication. Exact direct routes only.
"""
import json,os,re
from pathlib import Path
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse,urlencode
from validation.visual28_source_catalog_v1 import catalog,host_family,exact_fred_id
from validation.visual28_guarded_append_v1 import need
from validation.visual28_fred_direct_bulk_v1 import fetch_safe,assess
COHORTS={"USD":{"USD"},"EUR":{"EUR"},"GBP":{"GBP"},"JPY_CHF":{"JPY","CHF"},"AUD_CAD":{"AUD","CAD"},"NZD":{"NZD"}}
def review(data,cutoff):
    receipt=json.loads(Path("validation/visual28_822_receipt_index_v1.json").read_text())
    c=catalog(data,{k:[] for k in data["macro"]},receipt)
    need(c["configured_currently_matching"]==822 and len(c["pending_inventory"])==418,"pinned coverage inventory")
    cohort=os.environ["REVIEW_COHORT"];wanted=COHORTS[cohort]
    pending=[r for r in c["pending_inventory"] if r["currency"] in wanted]
    rows=[];fred=defaultdict(list)
    for p in pending:
        k,i=p["currency"],p["site_index"];s=data["macro"][k][i]
        prov=s.get("current_vintage_provenance") or {};route=s.get("external_sync_route") or {}
        if not isinstance(prov,dict):prov={"legacy_value":str(prov)}
        if not isinstance(route,dict):route={"legacy_value":str(route)}
        sources=[u for u in (s.get("source_url"),prov.get("source_url"),route.get("source_url")) if isinstance(u,str)]
        family,parsed=host_family(s.get("source_url"))
        code=exact_fred_id(s,parsed)
        result={**p,"sources":sources,"stored_count":len(s["dates"]),"provenance":{k:v for k,v in prov.items() if isinstance(v,(str,int,float,bool))},"route":{k:v for k,v in route.items() if isinstance(v,(str,int,float,bool))},"status":"METADATA_REVIEW"}
        if code and family=="FRED" and s.get("fred_series_id") in (None,"",code):fred[code].append((s,result))
        rows.append(result)
    def one(code):
        fetched_code,fetched,error=fetch_safe(code)
        out=[]
        for s,r in fred[code]:
            try:
                need(fetched_code==code and fetched is not None,error or "FRED retrieval failed")
                receipt,tail=assess(s,r["currency"],r["site_index"],code,fetched,cutoff)
                out.append({"currency":r["currency"],"site_index":r["site_index"],"code":code,"assessment":receipt,"prospective_tail_count":len(tail)})
            except Exception as e:out.append({"currency":r["currency"],"site_index":r["site_index"],"code":code,"reason":str(e)[:250]})
        return out
    # FRED exact-ID only; other producers remain separate, not substituted with proxies.
    with ThreadPoolExecutor(max_workers=2) as pool:checks=[x for group in pool.map(one,sorted(fred)) for x in group]
    return {"publication":False,"new_admissions":0,"cohort":cohort,"pinned_matching":822,"pinned_pending":418,"count":len(rows),"statuses":dict(Counter(r["status"] for r in rows)),"rows":rows,"fred_checks":checks}
