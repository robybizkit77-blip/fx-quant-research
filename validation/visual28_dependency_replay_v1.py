"""Read-only replay of the actual 9 Dec production trial.
Construct an atomic macro/shared-chart candidate, never publish or recalculate
editorial judgments implicitly. Existing history and unrelated data are immutable.
"""
import argparse, copy, io, json, os, re, zipfile
from pathlib import Path
from validation.visual28_checkpoint_v1 import acquire, checkpoint, load_lock, MAX_HTML, MAX_RECEIPT
from validation.visual28_continuity_v1 import PAT, REG, PASS, read, sha, need, count, links, meta, same, rowcheck, merge

RUN=48286485295
ART=16273739072
ZIP_SHA="eb58781e324e4140513d900be2f87833fe3604367544ae4dd18118a2cb8b6e2e"
OLD_SHA="5cf52ce95ad0c8b9f12c43ce4c53854044e550f30d874ffbbefeaa01e218c287"

def tail_ok(x,y):
    # Existing chart metadata and all existing observations must be identical.
    n=len(x["dates"])
    return (len(y["dates"])>n and y["dates"][:n]==x["dates"]
            and y["values"][:n]==x["values"] and meta(x)==meta(y))

def replay(old,incoming,receipt,lock):
    need(sha(old)==lock["html_sha256"]==OLD_SHA,"original checkpoint pin")
    _,baseline=merge(old,incoming,receipt,OLD_SHA,receipt["candidate_sha256"])
    a,b=read(old),read(incoming)
    reg=json.loads(REG.search(old).group(1))
    out=copy.deepcopy(a)
    report=[]
    for row in baseline["rows"]:
        if row["reason"]!="DEPENDENCY_REVIEW_REQUIRED":continue
        c,i=row["currency"],row["site_index"]; x,y=a["macro"][c][i],b["macro"][c][i]
        need(tail_ok(x,y),"macro append prefix")
        rowcheck(y)
        rr=y.get("staging_update_receipt") or {}
        backed=rr.get("status") in PASS and any(re.fullmatch(r"[a-f0-9]{64}",str(v)) for k,v in rr.items() if k.startswith("source") and k.endswith("sha256"))
        refs=[r for r in reg if r["c"]==c and r["label"]==x["label"] and same(x,r["macro_identity"])]
        item={"currency":c,"site_index":i,"label":x["label"],"old_period":x["last_date"],"new_period":y["last_date"],"new_observations":len(y["dates"])-len(x["dates"]),"source_receipt_verified":backed,"shared_views":[r["section"]+"."+r["c"]+"."+r["k"] for r in refs],"status":"DEPENDENCY_REVIEW_REQUIRED"}
        if not backed:
            item["status"]="SOURCE_RECEIPT_REQUIRED"
        elif not refs:
            item["status"]="NO_SHARED_VIEW_EDITORIAL_DEPENDENCY_REQUIRED"
        else:
            staged=copy.deepcopy(out)
            staged["macro"][c][i]=copy.deepcopy(y)
            ok=True
            for r in refs:
                s,k=r["section"],r["k"]
                before,after=a[s][c][k],b[s][c][k]
                if not tail_ok(before,after):
                    ok=False;item["status"]="SHARED_VIEW_PREFIX_OR_METADATA_CONFLICT";break
                staged[s][c][k]=copy.deepcopy(after)
            if ok:
                try:
                    need(links(old,staged)==links(old,a),"46 shared links")
                    out=staged
                    item["status"]="ATOMIC_CHART_REPLAY_PASSED_EDITORIAL_PENDING"
                except (ValueError,KeyError,TypeError):
                    item["status"]="SHARED_REGISTRY_VALIDATION_FAILED"
        report.append(item)
    need(links(old,out)==links(old,a),"all shared links preserved")
    added=count(out)-count(a)
    need(added==sum(r["new_observations"] for r in report if r["status"]=="ATOMIC_CHART_REPLAY_PASSED_EDITORIAL_PENDING"),"observation conservation")
    return {"source_trial":RUN,"macro_observations_before":count(a),"shadow_observations":count(out),"shadow_added":added,"shared_registry_passed":46,"blocked_rows":report,"nonmacro_sections_changed_in_shadow":[k for k in a if k!="macro" and a[k]!=out[k]],"editorial_recomputed":False,"publication":False}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--lock",type=Path,required=True);a=p.parse_args()
    lock=load_lock(a.lock);need(lock["html_sha256"]==OLD_SHA,"trial must use exact predecessor")
    token=os.environ["GH_TOKEN"]
    oldzip=acquire(lock["run"],lock["artifact"],lock["zip_sha256"],token,lock["release_tag"],lock["asset_name"])
    old,_=checkpoint(oldzip,lock["zip_sha256"],lock["html_sha256"])
    raw=acquire(RUN,ART,ZIP_SHA,token,"visual28-checkpoint-20261209-"+str(RUN),"visual28-verified-shadow-"+str(RUN)+".zip")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        def member(name,limit):
            i=z.getinfo(name);need(0<i.file_size<=limit,"member size");return z.read(i)
        incoming=member("acquisition_evidence/visual28.html",MAX_HTML)
        receipt=json.loads(member("acquisition_evidence/receipt.json",MAX_RECEIPT))
    result=replay(old,incoming,receipt,lock)
    from validation.visual28_us_rates_narrative_v1 import compare_replay
    print('US_RATES_NARRATIVE_REPLAY '+json.dumps(compare_replay(old,incoming,result),ensure_ascii=False,sort_keys=True))
    print("DEPENDENCY_REPLAY_RESULT "+json.dumps(result,ensure_ascii=False,sort_keys=True))
    with open(os.environ["GITHUB_STEP_SUMMARY"],"a") as f:f.write("### Shared indicator replay — no publication\n\n"+json.dumps(result,ensure_ascii=False)+"\n")
if __name__=="__main__":main()
