"""Read-only final Canadian rounding and blocked-row diagnostics. No admissions."""
from collections import Counter
from decimal import ROUND_HALF_EVEN
from validation.visual28_statcan_recovery_v1 import cpi
from validation.visual28_guarded_append_v1 import need
from validation.visual28_eurostat_direct_bulk_v1 import history,ending

def review(data,cutoff):
    rows=cpi(data,cutoff,rounding=ROUND_HALF_EVEN,indices=(101,104,105))
    need(len(rows)==3,"rounding cohort")
    s=data["macro"]["CAD"][24]
    a=history(s,"M")
    blocker={"site_index":24,"label":s["label"],"latest_only":s.get("latest_only"),"last_date":s["last_date"],"normalized_last_period":max(a),"period_end":ending(max(a),"M").isoformat(),"observations":len(a),"source_series_id":s.get("source_series_id"),"status":"DIAGNOSTIC_ONLY"}
    return {"publication":False,"new_admissions":0,"statuses":dict(Counter(r["status"] for r in rows)),"rows":rows,"blocked_residential_permits":blocker}
