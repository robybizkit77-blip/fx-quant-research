"""Read-only inventory of published checkpoint and historical certification ledger."""
from collections import Counter
import json
from pathlib import Path
from validation.visual28_source_catalog_v1 import catalog
from validation.visual28_continuity_v1 import read,links,count
from validation.visual28_guarded_append_v1 import need
def audit(raw,receipt):
    data=read(raw);need(count(data)==receipt["observations_after"] and len(links(raw,data))==46,"checkpoint conservation")
    old=json.loads(Path("validation/visual28_822_receipt_index_v1.json").read_text())
    c=catalog(data,{k:[] for k in data["macro"]},old)
    pending={(r["currency"],r["site_index"]):r for r in c["pending_inventory"]}
    confirmed={}
    for name,currency,passes in [
        ("eurostat_reviewed_vintage","EUR",{"CURRENT_MATCH_NO_TAIL","APPEND_VERIFIED","REVIEWED_VINTAGE_PROMOTED","REVIEWED_VINTAGE_APPEND_VERIFIED"}),
        ("rbnz_batch","NZD",{"APPEND_VERIFIED","VERIFIED_NO_NEW_PERIOD"}),
        ("statsnz_cpi","NZD",{"APPEND_VERIFIED","VERIFIED_NO_NEW_PERIOD"}),
        ("statsnz_retail","NZD",{"APPEND_VERIFIED","VERIFIED_NO_NEW_PERIOD"}),
        ("statsnz_large","NZD",{"APPEND_VERIFIED","VERIFIED_NO_NEW_PERIOD"}),
        ("statsnz_lci","NZD",{"APPEND_VERIFIED","VERIFIED_NO_NEW_PERIOD"})]:
        r=receipt.get(name) or {};rows=r.get("rows",[])
        accepted=[x for x in rows if x.get("status") in passes]
        need(len(accepted)==r.get("verified",0),"receipt status count "+name)
        for x in accepted:
            key=(currency,x["site_index"]);confirmed[key]=name
    extra=set(pending)&set(confirmed)
    remaining=[r for k,r in pending.items() if k not in extra]
    need(c["configured_currently_matching"]+len(extra)+len(remaining)==1240,"ledger conservation")
    summary={"checkpoint_observations":count(data),"baseline_certified":c["configured_currently_matching"],"additional_verified_nonoverlap":len(extra),"ledger_certified":1240-len(remaining),"remaining":len(remaining),"remaining_by_currency":dict(Counter(r["currency"] for r in remaining)),"remaining_by_source":dict(Counter(r["source_family"] for r in remaining)),"note":"Conservative union of pinned earlier test ledger and current explicit production receipts; not a new verification of every route."}
    return data,summary,remaining
