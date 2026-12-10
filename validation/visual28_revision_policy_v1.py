"""Common revision policy: immutable seed, verified publisher vintage, private candidate.
Revisions are distinct from point-in-time data. Preserve old and new values in receipt.
Do not infer provenance, accept incomplete overlap, or touch dependent rows."""
import copy,json
from collections import Counter
from decimal import Decimal
from validation.visual28_guarded_append_v1 import PAT,SHARED_REGISTRY,need,digest,snapshot,verify_shared_registry,sha
from validation.visual28_eurostat_direct_bulk_v1 import history,ending
def apply(raw,candidate,overlays,cutoff):
    seed=snapshot(raw);data=snapshot(candidate);before=copy.deepcopy(data)
    registry=json.loads(SHARED_REGISTRY.search(raw).group(1))
    records=[];seen=set()
    for x in overlays:
        c,i=x["currency"],x["site_index"];key=(c,i)
        need(key not in seen,"duplicate revision key");seen.add(key)
        r={"currency":c,"site_index":i,"source_series_id":x["source_series_id"],"label":x["label"],"added":0}
        try:
            a=seed["macro"][c][i];s=data["macro"][c][i]
            need(a==s,"revision conflicts with earlier connector")
            need(s["source_series_id"]==x["source_series_id"] and s["label"]==x["label"] and s["unit"]==x["unit"] and s["frequency"]==x["frequency"],"revision row identity")
            need(s.get("context_only") is True and not s.get("latest_only"),"revision context row")
            need(not any(link["c"]==c and all(s.get(k)==v for k,v in link["macro_identity"].items()) for link in registry),"revision dependent row")
            need(digest(x["original_source_sha256"]) and digest(x["current_source_sha256"]) and x["observed_as_of"]==cutoff.isoformat() and x["first_release_PIT_certified"] is False,"revision source receipt")
            need(s["dates"]==x["original_dates"] and s["values"]==x["original_values"],"revision original preservation")
            dates=x["revised_dates"];values=x["revised_values"];n=len(s["dates"])
            need(dates[:n]==s["dates"] and len(dates)==len(values)==n+x["added"],"revision period conservation")
            f={"monthly":"M","quarterly":"Q"}[s["frequency"]]
            out=copy.deepcopy(s)
            out.update(dates=dates,values=values,last_date=dates[-1],last_value=values[-1],observation_count=len(dates))
            old,new=history(s,f),history(out,f)
            need(set(old)<=set(new) and all(ending(k,f)<=cutoff for k in new),"revision period validity")
            delta={k:(old[k],new[k]) for k in old if old[k]!=new[k]}
            declared={v["period"]:(Decimal(v["old"]),Decimal(v["current"])) for v in x["revisions"]}
            need(delta==declared and len(declared)==len(x["revisions"]),"revision delta reconciliation")
            r.update(status="REVISION_VINTAGE_TESTED",added=len(dates)-n,revised=len(delta),observed_as_of=x["observed_as_of"],first_release_PIT_certified=False,original_source_sha256=x["original_source_sha256"],current_source_sha256=x["current_source_sha256"],current_source_url=x["current_source_url"],seed_sha256=sha(raw),last_date=dates[-1])
            from validation.visual28_abs_reviewed_production_v1 import history_sha
            r.update(original_history_sha256=history_sha(s),revised_history_sha256=history_sha(out))
            out["staging_update_receipt"]=copy.deepcopy(r)
            data["macro"][c][i]=out
        except Exception as e:r.update(status="BLOCKED_REVISION_POLICY",reason=str(e)[:250])
        records.append(r)
    count=lambda d:sum(len(s["dates"]) for v in d["macro"].values() for s in v)
    need(count(data)-count(before)==sum(r["added"] for r in records),"revision observation conservation")
    need(verify_shared_registry(raw,data)==46,"revision shared registry")
    active={(r["currency"],r["site_index"]) for r in records if r["status"]=="REVISION_VINTAGE_TESTED"}
    need(all(s==before["macro"][c][i] for c,rows in data["macro"].items() for i,s in enumerate(rows) if (c,i) not in active),"revision scope")
    if data!=before:
        m=PAT.search(candidate)
        payload=json.dumps(data,ensure_ascii=False,separators=(",",":"),allow_nan=False).replace("<","\\u003c").encode()
        candidate=candidate[:m.start(1)]+payload+candidate[m.end(1):]
        need(PAT.sub(b"",candidate)==PAT.sub(b"",raw) and snapshot(candidate)==data,"revision HTML integrity")
    return candidate,records
