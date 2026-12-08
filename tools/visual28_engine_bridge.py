#!/usr/bin/env python3
"""Single read-only bridge from the public data engine to an approved Visual 28.
Run outside Actions or from an explicitly authorized runner. Never publishes.
Reuses existing manifest and append guards; no second data engine.
"""
import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from audit_upstream import audit
from sync_guard import REPO,get,atomic,require
from validation.visual28_guarded_append_v1 import assemble,blob,sha,REVIEWED_CHF_MACRO

def bridge(raw,fetch,commit,cutoff,approved_sha):
    require(bool(re.fullmatch(r"[a-f0-9]{40}",commit)),"invalid commit")
    require(sha(raw)==approved_sha,"approved frontend fingerprint mismatch")
    cache={}
    def cached(url):
        if url not in cache:cache[url]=fetch(url)
        return cache[url]
    rows,_=audit(cached,commit)
    url=f"https://raw.githubusercontent.com/{REPO}/{commit}/live_data/sections/MACRO_SERIES.json"
    upstream=cached(url)
    candidate,receipt=assemble(raw,upstream,blob(upstream),cutoff,approved_sha)
    return candidate,{"status":"UNPUBLISHED_SHADOW","publication":False,
        "upstream_commit":commit,"upstream_sections":rows,
        "macro_scope":"existing explicitly approved upstream contracts only",
        "assembly":receipt}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--site",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--approved-sha",default=REVIEWED_CHF_MACRO)
    p.add_argument("--commit")
    a=p.parse_args()
    require(not a.output.exists(),"new output directory required")
    require(not any((x/".git").exists() for x in (a.output.resolve(),*a.output.resolve().parents)),"output must stay outside Git working trees")
    raw=a.site.read_bytes()
    require(sha(raw)==a.approved_sha,"approved frontend fingerprint mismatch")
    commit=a.commit or json.loads(get("https://api.github.com/repos/"+REPO+"/commits/main"))["sha"]
    cutoff=dt.datetime.now(dt.timezone.utc).date()
    candidate,report=bridge(raw,get,commit,cutoff,a.approved_sha)
    a.output.mkdir(parents=True,exist_ok=False)
    atomic(a.output/"visual28.html",candidate)
    atomic(a.output/"receipt.json",json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False).encode())
    print(json.dumps({"status":report["status"],"commit":commit,
        "manifest_sections":len(report["upstream_sections"]),
        "contracts":len(report["assembly"]["rows"]),
        "observations_after":report["assembly"]["observations_after"],
        "shared_registry":report["assembly"]["shared_registry_passed"],"publication":False}))
if __name__=="__main__":
    main()
