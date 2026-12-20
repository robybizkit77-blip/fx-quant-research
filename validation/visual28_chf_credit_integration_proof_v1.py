"""Isolated integration smoke: real verified checkpoint, append-only receipt, exact snapshot."""
import argparse, datetime as dt, io, json, os, pathlib, shutil, zipfile
from copy import deepcopy
from validation.visual28_checkpoint_v1 import load_lock,checkpoint,acquire as acquire_checkpoint
from validation.visual28_continuity_v1 import sha, read, links
from validation.visual28_chf_credit_persistence_v1 import KEY,acquire,apply_context
from tools.visual28_checkpoint_view import create
from tools.visual28_editorial_v1 import snapshot_hash
from playwright.sync_api import sync_playwright

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=pathlib.Path,required=True)
    a=p.parse_args();a.out.mkdir()
    lock=load_lock(pathlib.Path("validation/visual28_checkpoint_lock_v1.json"))
    raw=acquire_checkpoint(lock["run"],lock["artifact"],lock["zip_sha256"],os.environ["GH_TOKEN"],lock["release_tag"],lock["asset_name"])
    h,previous=checkpoint(raw,lock["zip_sha256"],lock["html_sha256"])
    assert KEY not in previous, "expected pre-integration checkpoint"
    evidence=acquire(previous,dt.date(2026,12,20))
    assert evidence["status"]=="DUAL_FORMAT_VERIFIED",evidence
    incoming={KEY:evidence}
    report=apply_context(previous,incoming,deepcopy(previous))
    assert report==apply_context(previous,incoming,deepcopy(previous))
    assert report["chf_credit_context_result_v1"]["changed"]==1
    state=report[KEY];ctx=state["context"]
    assert ctx["score_eligible"] is False and len(state["protected_observations"])==141
    assert ctx["observation_month"]=="2026-09"
    assert ctx["yoy_pct"]==3.4611
    # Metadata-only poll must not manufacture a new observation.
    nochange=acquire(report,dt.date(2026,12,20))
    assert nochange["status"]=="NO_PUBLISHER_CHANGE",nochange
    rep=apply_context(report,{KEY:nochange},deepcopy(report))
    assert rep[KEY]==state and rep["chf_credit_context_result_v1"]["changed"]==0
    fail=apply_context(report,{KEY:{"status":"SOURCE_UNAVAILABLE"}},deepcopy(report))
    assert fail[KEY]==state
    # Synthetic revision/gap cases only; no fabricated data can reach production.
    bad=deepcopy(evidence);bad["observations"]["2015-01"]="1"
    r=apply_context(report,{KEY:bad},deepcopy(report))
    assert r[KEY]==state and r["chf_credit_context_result_v1"]["state"]=="BLOCKED_REVISION"
    bad=deepcopy(evidence);bad["observations"].pop("2015-01");bad["source"]["two_format_observations"]-=1
    r=apply_context(report,{KEY:bad},deepcopy(report))
    assert r[KEY]==state and r["chf_credit_context_result_v1"]["state"]=="BLOCKED_HISTORY_CONTRACT"
    # Isolated receipt replacement in memory; canonical snapshot bytes are identical.
    b=io.BytesIO()
    with zipfile.ZipFile(b,"w",zipfile.ZIP_DEFLATED) as z:
        z.writestr("visual28.html",h)
        z.writestr("receipt.json",json.dumps(report,ensure_ascii=False))
    candidate=b.getvalue();next_lock=dict(lock,zip_sha256=sha(candidate))
    assert checkpoint(candidate,next_lock["zip_sha256"],lock["html_sha256"])[0]==h
    baseline,_=create(raw,lock);rendered,_=create(candidate,next_lock)
    assert snapshot_hash(rendered)==snapshot_hash(baseline)
    old=read(baseline);new=read(rendered)
    assert old==new and sum(map(len,new["macro"].values()))==1240
    assert links(rendered,new)==links(baseline,old)
    assert len(links(rendered,new))>0
    html=a.out/"candidate.html";html.write_bytes(rendered)
    with sync_playwright() as pw:
        exe=shutil.which("google-chrome") or shutil.which("chromium")
        browser=pw.chromium.launch(executable_path=exe,args=["--no-sandbox","--disable-dev-shm-usage"])
        for w,hgt in ((1440,1000),(390,844)):
            page=browser.new_page(viewport={"width":w,"height":hgt})
            errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
            page.goto(html.resolve().as_uri()+"#desk",wait_until="load")
            page.evaluate("()=>{state.ccy='CHF';navigateSection('macro')}")
            copy=page.locator("#macro-editorial .mv02-copy")
            assert copy.is_visible()
            assert ctx["narrative"] in copy.inner_text()
            assert copy.inner_text().count("Credito domestico:")==1
            assert page.evaluate("()=>document.documentElement.scrollWidth<=innerWidth+2")
            page.screenshot(path=str(a.out/f"CHF-{w}.png"),full_page=True)
            page.evaluate("()=>{state.ccy='USD';navigateSection('macro')}")
            assert "Credito domestico:" not in page.locator("#macro-editorial .mv02-copy").inner_text()
            assert not errors,errors
            page.close()
        browser.close()
    info={"context":ctx,"matched_snapshot_sha256":snapshot_hash(rendered),
          "macro_series_count":1240,"unchanged_model_data":True,"desktop_mobile":True,"publication":False,
          "source_metadata_poll":nochange["status"],"initialization":report["chf_credit_context_result_v1"]}
    (a.out/"proof.json").write_text(json.dumps(info,ensure_ascii=False,indent=2))
    print(json.dumps(info,ensure_ascii=False))
if __name__=="__main__":main()
