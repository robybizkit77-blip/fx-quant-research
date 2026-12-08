"""Inspect exact Canadian source routes from the authenticated seed, without changing data."""
import re
from collections import Counter
from urllib.parse import urlparse
from validation.visual28_guarded_append_v1 import need
from validation.visual28_source_catalog_v1 import host_family

def inventory(data):
    rows=[]
    for i,s in enumerate(data["macro"]["CAD"]):
        family,u=host_family(s.get("source_url"))
        if family!="STATCAN":continue
        r=s.get("external_sync_route") or {};p=s.get("current_vintage_provenance") or {}
        row={"i":i,"label":s["label"],"unit":s["unit"],"frequency":s["frequency"],"count":len(s["dates"]),"last":s["last_date"],"engine":s.get("engine_series_id"),"source_id":s.get("source_series_id"),"source_url":s.get("source_url"),"route":r,"provenance":{k:v for k,v in p.items() if not isinstance(v,(dict,list))},"proxy":s.get("proxy"),"context_only":s.get("context_only"),"history_note":s.get("history_note")}
        rows.append(row)
    need(len(rows)>0,"Canadian source inventory empty")
    return {"count":len(rows),"route_status":dict(Counter(str(x["route"].get("status")) for x in rows)),"route_keys":dict(Counter(k for x in rows for k in x["route"])),"rows":rows}
