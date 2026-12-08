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
# Explicit read-only identity review from run 48163316319. Engine-backed
# rows still require a separate guarded assembly and registry validation.
REVIEWED_ENGINE_FRED={
    ("USD",0,"PCEC96"):("US_PCEC96_history_value","Consumi reali","Billions of Chained 2017 Dollars SAAR","monthly","Real Personal Consumption Expenditures","U.S. Bureau of Economic Analysis","Billions of Chained 2017 Dollars","Seasonally Adjusted Annual Rate","Monthly",238),
    ("USD",3,"DSPIC96"):("US_DSPIC96_history_DSPIC96","Reddito disponibile reale","Billions of Chained 2017 Dollars SAAR","monthly","Real Disposable Personal Income","U.S. Bureau of Economic Analysis","Billions of Chained 2017 Dollars","Seasonally Adjusted Annual Rate","Monthly",814),
    ("USD",25,"DRTSCILM"):("US_SLOOS_CI_LARGE_MIDDLE_history_value","SLOOS — standard credito imprese","Percent, not seasonally adjusted","quarterly","Net Percentage of Domestic Banks Tightening Standards for Commercial and Industrial Loans to Large and Middle-Market Firms","Board of Governors of the Federal Reserve System (US)","Percent","Not Seasonally Adjusted","Quarterly",147),
    ("USD",39,"UNRATE"):("US_UNRATE_history_value","Disoccupazione","%","monthly","Unemployment Rate","U.S. Bureau of Labor Statistics","Percent","Seasonally Adjusted","Monthly",946),
}
def reviewed_engine_fred(s,r,code,receipt):
    pin=REVIEWED_ENGINE_FRED.get((r["currency"],r["site_index"],code))
    if not pin or receipt["status"]!="DIRECT_REVIEW_ONLY":return False
    engine,label,unit,freq,title,source,live_unit,sa,live_freq,n=pin
    m=receipt["official_metadata"];route=s.get("external_sync_route") or {}
    return (
        (r["engine_id"],s["label"],s["unit"],s["frequency"])==(engine,label,unit,freq)
        and s.get("source_url")=="https://fred.stlouisfed.org/series/"+code
        and route.get("source_series_id")==code
        and route.get("transform") in (None,"","identity","identity candidate")
        and (m["Series ID"],m["Title"],m["Source"],m["Units"],m["Seasonal Adjustment"],m["Frequency"])==(code,title,source,live_unit,sa,live_freq)
        and receipt["overlap"]>=n and not any(receipt[k] for k in ("different","missing_site","missing_official","prospective_new"))
        and receipt["overlap"]==len(s["dates"])
    )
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
                if reviewed_engine_fred(s,r,code,receipt):
                    receipt.update(status="ENGINE_IDENTITY_RECONCILED_REVIEW_ONLY",metadata_contract="EXPLICIT_ENGINE_FRED_48163316319",reason="guarded assembly and shared registry validation still required")
                out.append({"currency":r["currency"],"site_index":r["site_index"],"code":code,"assessment":receipt,"prospective_tail_count":len(tail)})
            except Exception as e:out.append({"currency":r["currency"],"site_index":r["site_index"],"code":code,"reason":str(e)[:250]})
        return out
    # FRED exact-ID only; other producers remain separate, not substituted with proxies.
    with ThreadPoolExecutor(max_workers=2) as pool:checks=[x for group in pool.map(one,sorted(fred)) for x in group]
    return {"publication":False,"new_admissions":0,"cohort":cohort,"pinned_matching":822,"pinned_pending":418,"count":len(rows),"statuses":dict(Counter(r["status"] for r in rows)),"rows":rows,"fred_checks":checks}

def extend_reviewed_engine_fred(raw,candidate,cutoff):
    """Four exact pinned identities; no mutation, no tail or revision approval."""
    from validation.visual28_guarded_append_v1 import snapshot,verify_shared_registry
    data=snapshot(candidate);reports=[]
    for (c,i,code),pin in REVIEWED_ENGINE_FRED.items():
        s=data["macro"][c][i]
        try:
            fetched_code,fetched,error=fetch_safe(code)
            need(fetched_code==code and fetched is not None,error or "FRED retrieval failed")
            receipt,tail=assess(s,c,i,code,fetched,cutoff)
            need(reviewed_engine_fred(s,{"currency":c,"site_index":i,"engine_id":s.get("engine_series_id")},code,receipt) and not tail,"engine FRED exact no-tail contract not confirmed")
            receipt.update(status="DIRECT_CONTRACT_MATCH_NO_TAIL",metadata_contract="EXPLICIT_ENGINE_FRED_48163316319",added=0)
            receipt.pop("reason",None)
            reports.append(receipt)
        except Exception as e:
            reports.append({"currency":c,"site_index":i,"fred_id":code,"status":"BLOCKED_SOURCE_REVIEW","reason":str(e)[:250],"added":0})
    need(len(reports)==4 and verify_shared_registry(raw,data)==46,"engine FRED registry and receipt inventory")
    return candidate,reports
