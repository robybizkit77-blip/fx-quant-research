"""Exact one-edition migration of 48 reviewed Eurostat series.
The previous site histories are authenticated by the checkpoint and retained.
Original publisher archive bytes were NOT recovered; neither edition is PIT.
A changed cohort requires another review. No automatic revision waiver.
"""
import copy,hashlib,json
from decimal import Decimal
from urllib.parse import urlsplit
from validation.visual28_eurostat_direct_bulk_v1 import history,format_period,period,identity,ending
from validation.visual28_guarded_append_v1 import need,digest
from datetime import date
INDICES={50,51,52,54,57,64,65,66,69,72,73,75,76,77,78,79,80,93,94,95,96,97,98,120,121,122,123,124,132,133,134,135,149,150,151,152,153,154,155,156,157,158,159,171,172,173,174,175}
COHORT_SHA="0fcfdc5deae8b9317532d8ceb8a29a3b2642ea2eea784867a850092e36d64fe0"
def hash_obj(x):
    return hashlib.sha256(json.dumps(x,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()).hexdigest()
def history_sha(x):
    return hash_obj([x["dates"],x["values"]])
def exact_index(rows):
    need(len(rows)==len(INDICES) and {x["site_index"] for x in rows}==INDICES,"reviewed cohort index")
    return {x["site_index"]:x for x in rows}
def one(old,e,j):
    i=e["site_index"]
    need(e["currency"]==j["currency"]=="EUR" and j["site_index"]==i and j["dataset"]==e["dataset"] and j["dimension_key"]==e["dimension_key"],"source review identity")
    need(old.get("context_only") is True and not old.get("latest_only") and not old.get("proxy"),"context row only")
    need((old["source_series_id"],old["label"],old["unit"],old["frequency"])==(e["source_series_id"],e["label"],e["unit"],e["frequency"]),"site definition")
    key,f,factor=identity(old,"EUR",e["dataset"])
    need(",".join(key)==e["dimension_key"] and old["current_vintage_provenance"]["file_sha256"]==e["archived_source_sha256"],"archive identity")
    need(e["review_class"]=="PARTIAL_REVISION_ORIGINAL_ARCHIVE_REQUIRED" and e["original_archive_bytes_verified"] is False and e["first_release_PIT_certified"] is False,"revision classification")
    need(j["status"]=="CURRENT_FORMATS_MATCH" and j["different"]==j["missing_json"]==j["extra_json"]==0 and j["tsv_sha256"]==e["current_source_sha256"] and digest(j["tsv_sha256"]) and digest(j["json_sha256"]) and j["first_release_PIT_certified"] is False and j["original_archive_bytes_verified"] is False,"two current format comparison")
    need(all(urlsplit(u).scheme=="https" and urlsplit(u).hostname=="ec.europa.eu" for u in (e["current_source_url"],j["json_url"])),"official hosts")
    need(old["dates"]==e["original_dates"] and old["values"]==e["original_values"],"authenticated old site history differs")
    a=history(old,f)
    b=dict(zip(e["current_periods"],map(Decimal,e["current_values"])))
    need(len(b)==len(e["current_periods"])==len(e["current_values"]) and set(a)==set(b) and not e["missing_current"] and not e["extra_current"],"complete overlap")
    delta={d:(a[d],b[d]) for d in a if a[d]!=b[d]}
    declared={x["period"]:(Decimal(x["old"]),Decimal(x["current"])) for x in e["revisions"]}
    need(0<len(delta)<len(a) and delta==declared and len(declared)==len(e["revisions"]),"revision delta")
    tail={x["period"]:Decimal(x["value"]) for x in e["new_values"]}
    cutoff=date.fromisoformat(e["observed_as_of"])
    need(len(tail)==len(e["new_values"]) and all(d>max(a) and ending(d,f)<=cutoff for d in tail) and j["overlap"]==len(a)+len(tail) and j["new_values"]==len(tail),"tail and coverage")
    need(not any(set(v.split())&{"b","d","u"} for v in e["current_flags"].values()),"quality or definition flag")
    out=copy.deepcopy(old)
    ds=list(old["dates"])+[format_period(d,f,old["last_date"]) for d in sorted(tail)]
    values=[float(b[period(d,f)]) for d in old["dates"]]+[float(tail[d]) for d in sorted(tail)]
    out.update(dates=ds,values=values,observation_count=len(ds),last_date=ds[-1],last_value=values[-1])
    need(history(out,f)==b|tail,"numeric roundtrip")
    oh,nh=history_sha(old),history_sha(out)
    out["staging_update_receipt"]={"status":"EUROSTAT_REVIEWED_CURRENT_VINTAGE","reviewed_run":48506908204,"original_archive_bytes_verified":False,"first_release_PIT_certified":False,"observed_as_of":e["observed_as_of"],"current_tsv_sha256":j["tsv_sha256"],"current_json_sha256":j["json_sha256"],"current_tsv_url":e["current_source_url"],"current_json_url":j["json_url"],"previous_site_history":{"dates":list(old["dates"]),"values":list(old["values"]),"history_sha256":oh,"publisher_archive_sha256_unreverified":e["archived_source_sha256"],"prior_staging_update_receipt":old.get("staging_update_receipt")},"revised_history_sha256":nh,"flags":e["current_flags"],"revised":len(delta),"added":len(tail)}
    return out,[i,e["source_series_id"],oh,nh,len(delta),len(tail)]
def promote(data,current,receipt,linked):
    # All-or-none, only this reviewed edition. A missing or changed source
    # never aborts unrelated updates, nor is it silently admitted.
    payload=receipt.get("eurostat_reviewed_vintage_v1")
    if not payload:return [],{"status":"NO_EVIDENCE","series":0}
    try:
        er=exact_index(payload["evidence"]);jr=exact_index(payload["second_format"])
        existing=[(current["macro"]["EUR"][i].get("staging_update_receipt") or {}).get("status")=="EUROSTAT_REVIEWED_CURRENT_VINTAGE" for i in INDICES]
        if all(existing):return [],{"status":"ALREADY_PROMOTED","series":48}
        need(not any(existing),"partial previous migration")
        pending={};proof=[]
        for i in sorted(INDICES):
            old=current["macro"]["EUR"][i]
            need(("EUR",i) not in linked and data["macro"]["EUR"][i]==old,"dependent or competing row")
            out,p=one(old,er[i],jr[i]);pending[i]=out;proof.append(p)
        need(hash_obj(proof)==COHORT_SHA and sum(p[4] for p in proof)==598 and sum(p[5] for p in proof)==37,"exact reviewed cohort fingerprint")
        rows=[]
        for i,out in pending.items():
            data["macro"]["EUR"][i]=out
            r=out["staging_update_receipt"]
            rows.append({"currency":"EUR","site_index":i,"label":out["label"],"state":"APPENDED" if r["added"] else "REVISED","reason":"REVIEWED_EUROSTAT_CURRENT_VINTAGE","added":r["added"],"revised":r["revised"]})
        return rows,{"status":"PROMOTED","series":48,"added":37,"revised":598,"original_archive_bytes_verified":False,"first_release_PIT_certified":False}
    except (ValueError,TypeError,KeyError,IndexError,ArithmeticError) as ex:
        return [],{"status":"BLOCKED_REVIEW","series":0,"reason":str(ex)[:250]}
