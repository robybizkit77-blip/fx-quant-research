#!/usr/bin/env python3
"""P0.10a: verify all upstream sections, never publish or modify the baseline."""
import argparse, datetime as dt, json, os, re
from pathlib import Path
from sync_guard import REPO, get, sha, require, atomic, load_snapshot

DIRECT=set("D CERT53 COUNTRY_CTX WHAT_CHANGED NATIVE_RATES_DATA OIS_DATA MACRO_THERMOMETER_DATA NATIVE_LIQ_DATA NATIVE_CB_DATA V250_COT_CHART_DATA TOP_THEMES MACRO_SERIES".split())
DERIVED={"V247_COT_STORIES","RATES_AUDIT_METADATA"}

def audit(fetch, commit):
    require(re.fullmatch(r"[a-f0-9]{40}",commit),"invalid commit SHA")
    base=f"https://raw.githubusercontent.com/{REPO}/{commit}/live_data/"
    manifest=json.loads(fetch(base+"manifest.v2.json"))
    require(manifest["schema"]=="GMFQ_LIVE_DATA_MANIFEST_V2" and manifest["status"]=="PASS" and not manifest["failures"],"manifest not passed")
    entries=manifest["sections"]
    require(len(entries)==len(DIRECT|DERIVED) and {e["key"] for e in entries}==DIRECT|DERIVED,"manifest section set changed")
    require(manifest["direct_section_count"]==len(DIRECT) and manifest["derived_section_count"]==len(DERIVED),"manifest counts differ")
    rows=[]; payloads={}
    for e in entries:
        k=e["key"]; expected="DIRECT_SINGLE_PART" if k in DIRECT else "DERIVED_BUILDER_REQUIRED"
        require(e["file"]==k+".json" and e["mode"]==expected and e["direct_update_allowed"] is (k in DIRECT),"unexpected path or update policy: "+k)
        require(type(e["bytes"]) is int and 0<e["bytes"]<=30_000_000 and re.fullmatch(r"[a-f0-9]{64}",e["sha256"]),"invalid metadata: "+k)
        raw=fetch(base+"sections/"+e["file"])
        require(len(raw)==e["bytes"] and sha(raw)==e["sha256"],"checksum or length mismatch: "+k)
        payloads[k]=json.loads(raw)
        rows.append({"key":k,"bytes":len(raw),"sha256":e["sha256"],"mode":expected,"status":"VERIFIED","automatic_publication":False})
    return rows,payloads

def compare(local,p):
    # Dates only: not proof of instrument equivalence or freshness at release.
    out={}
    for c,r in local["rates"].items():
        u=p["NATIVE_RATES_DATA"].get(c,{})
        out[c]={"rates_local":r.get("date"),"rates_upstream":u.get("date"),
          "policy_local":local["banks"].get(c,{}).get("last_date"),
          "policy_upstream":p["NATIVE_CB_DATA"].get(c,{}).get("last_date"),
          "pricing_local":local["ois"]["currencies"].get(c,{}).get("as_of"),
          "pricing_upstream":p["OIS_DATA"]["currencies"].get(c,{}).get("as_of"),
          "cot_local":local["cot"]["currencies"].get(c,{}).get("date"),
          "cot_upstream":(p["V250_COT_CHART_DATA"].get(c,{}).get("dates") or [None])[-1],
          "liquidity_credit_local":{k:x.get("last_date") for k,x in local["liq"].get(c,{}).items() if isinstance(x,dict) and "dates" in x},
          "liquidity_credit_upstream":{k:x.get("last_date") for k,x in p["NATIVE_LIQ_DATA"].get(c,{}).items() if isinstance(x,dict) and "dates" in x},
          "macro_series_local":len(local["macro"].get(c,[])),
          "macro_series_upstream":len(p["MACRO_SERIES"].get(c,[]))}
    return out

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("baseline",type=Path);parser.add_argument("report",type=Path)
    args=parser.parse_args()
    report={"status":"FAIL","deployment":False,"utc":dt.datetime.now(dt.timezone.utc).isoformat()}
    try:
        commit=json.loads(get("https://api.github.com/repos/"+REPO+"/commits/main"))["sha"]
        rows,payloads=audit(get,commit)
        raw=args.baseline.read_bytes();_,_,_,local=load_snapshot(raw.decode("utf-8"))
        report.update(status="PASS",commit=commit,sections=rows,baseline_sha256=sha(raw),comparison=compare(local,payloads),
          note="Integrity and date inventory only. Derived sections and all new observations require separate validation. No promotion.")
        if os.environ.get("GITHUB_ENV"):
            with open(os.environ["GITHUB_ENV"],"a",encoding="utf-8") as f:f.write("FXQUANT_UPSTREAM_COMMIT="+commit+"\n")
    except Exception as e:
        report.update(status="FAIL",error=str(e));raise
    finally:
        atomic(args.report,json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False).encode())
if __name__=="__main__":main()
