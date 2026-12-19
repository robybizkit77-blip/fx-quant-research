"""Read-only replay of December 18 final source exceptions; no changes to publication."""
import argparse,importlib,json,sys
from pathlib import Path
from decimal import Decimal
from validation.visual28_continuity_v1 import need,sha
from validation.visual28_persist_v1 import verify_rotation

MODULES=("abs_exact_residual","boc_boj_exact_residual","ca_labour_final","ecb_financial_reviewed",
         "eurostat_core_residual","fred_residual_us","rba_residual","statsnz_gdp")
REASONS={"full exact historical overlap","full exact overlap or explicitly reviewed mortgage edition",
         "complete exact overlap; revised release requires review","active revision requires review",
         "exact append-only history","full exact overlap","unreleased or future observation","GDP invalid growth"}
DIAGNOSTICS=[]
def period_map(v):
    return isinstance(v,dict) and bool(v) and all(isinstance(k,str) and isinstance(q,(Decimal,float,int,str)) for k,q in v.items())
def compare(a,b):
    if not (period_map(a) and period_map(b)):return None
    lo,hi=min(a),max(a)
    delta=[k for k in sorted(set(a)&set(b)) if a[k]!=b[k]]
    missing=sorted(set(a)-set(b))
    extra=sorted(k for k in set(b)-set(a) if lo<=k<=hi)
    return {"previous_periods":len(a),"source_periods":len(b),"previous_last":hi,"source_last":max(b),
            "different":len(delta),"missing":len(missing),"unexpected_inside":len(extra),
            "differences":[[k,str(a[k]),str(b[k])] for k in delta[-12:]],
            "missing_examples":missing[-6:],"extra_examples":extra[-6:],
            "new_periods":sorted(k for k in b if k>hi)[-12:]}
def diagnostic(module,msg,l):
    row={"module":module,"reason":msg,"i":l.get("i"),"currency":l.get("c")}
    row["label"]=next((v.get("label") for k in ("old","r","s","x") if isinstance(v:=l.get(k),dict) and isinstance(v.get("label"),str)),None)
    pairs={"ca_labour_final":("old","z"),"ecb_financial_reviewed":("a","v"),"eurostat_core_residual":("a","v")}
    left,right=pairs.get(module,("a","b"))
    row["comparison"]=compare(l.get(left),l.get(right))
    if module=="rba_residual":
        row["i"]=l["s"]["i"];row["label"]=l["s"]["label"];row["release_date"]=str(l["released"])
        row["excluded_future_periods"]=[[d,str(v)] for d,v in l["b"].items() if not l["eligible"](d)]
    if module=="statsnz_gdp":
        mod=importlib.import_module("validation.visual28_statsnz_gdp_v1")
        z,v=l["z"],l["v"];bad=[]
        from decimal import ROUND_HALF_UP
        for k in sorted(t for t in z if t>="2016-Q1"):
            prev=mod.quarter_add(k,-4)
            if prev not in v or k not in v:continue
            expected=((Decimal(v[k])/Decimal(v[prev])-1)*100).quantize(Decimal("0.1"),rounding=ROUND_HALF_UP)
            if Decimal(z[k])!=expected:bad.append([k,z[k],str(expected),v[k],v[prev]])
        row.update(i=0,currency="NZD",label="PIL reale YoY",growth_mismatch_count=len(bad),growth_mismatches=bad[-12:],
                   direct_source_last=max(z),source_sha=l["ev"]["sha"],source_url=l["ev"]["url"])
    # Hash both numerical vintages at the exact point the original guard
    # failed. Report bounded metadata only; no source files copied into git.
    from validation.visual28_eurostat_full_revision_v1 import fingerprint
    def pin(old,new):
        if not (period_map(old) and period_map(new)):return None
        new={k:q for k,q in new.items() if k>=min(old)}
        if not set(old)<=set(new):return None
        d=[k for k in old if Decimal(str(old[k]))!=Decimal(str(new[k]))]
        tail=sorted(set(new)-set(old))
        return {"old":fingerprint(old),"current":fingerprint(new),"revised":len(d),"added":len(tail),
                "through":max(new),"old_last":max(old),"tail":[[k,str(new[k])] for k in tail[-20:]],
                "first_revision":min(d) if d else None,"last_revision":max(d) if d else None}
    if module!="rba_residual":
        old,new=l.get(left),l.get(right)
        if module=="statsnz_gdp":
            from validation.visual28_eurostat_direct_bulk_v1 import history
            old=history(l["x"],"Q")
            new={k:Decimal(q) for k,q in l["z"].items() if k>=min(old)}
            # Official growth is the stored series, not the rounded quotient.
        row["vintage_pin"]=pin(old,new)
        if module=="ecb_financial_reviewed" and row["vintage_pin"]:
            row["vintage_pin"]["revised"]=len(l["delta"])
        for name in ("ev","r","evidence"):
            value=l.get(name)
            if isinstance(value,dict):
                row[name+"_digests"]={k:q for k,q in value.items() if isinstance(q,str) and len(q)==64 and all(t in "0123456789abcdef" for t in q)}
        if module=="eurostat_core_residual":
            row["source_digests"]={"tsv":l.get("h"),"json":l.get("jh")}
    return row
def install(module):
    mod=importlib.import_module("validation.visual28_"+module+"_v1")
    original=mod.need
    def wrapped(ok,msg):
        if not ok and msg in REASONS:
            try:
                row=diagnostic(module,msg,sys._getframe(1).f_locals)
                DIAGNOSTICS.append(row)
                print("SOURCE_EXCEPTION",json.dumps(row,ensure_ascii=False),flush=True)
            except Exception as exc:
                print("DIAGNOSTIC_ERROR",module,msg,str(exc),flush=True)
        return original(ok,msg)
    mod.need=wrapped
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--prior",type=Path,required=True);p.add_argument("--latest",type=Path,required=True);p.add_argument("--lock",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    prior=a.prior.read_bytes();latest=a.latest.read_bytes();lock=json.loads(a.lock.read_text())
    need(sha(prior)=="191a893cdcd27baf765b418872295a7440f5d19849f339bfbb7552b1ea3f8bdd","prior pinned archive")
    need(lock["run"]==50321651200 and sha(latest)==lock["zip_sha256"],"latest pinned archive")
    previous={"zip_sha256":sha(prior),"html_sha256":"6b67499ffdd3b3952ce5a25a212304848b8d4d2d201ce4fd7b542903295d80dc"}
    for m in MODULES:install(m)
    result=verify_rotation(prior,latest,previous,sha(latest))
    audit={"status":"READ_ONLY_REPLAY_VERIFIED","publication":False,"observations_after":result["observations_after"],"diagnostics":DIAGNOSTICS}
    a.out.write_text(json.dumps(audit,ensure_ascii=False,indent=2))
    print("SOURCE_EXCEPTION_AUDIT",json.dumps(audit,ensure_ascii=False),flush=True)
if __name__=="__main__":main()
