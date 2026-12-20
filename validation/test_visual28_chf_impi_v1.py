"""Authenticate official IMPI archive, successor route, and replay guard."""
import copy,datetime as dt,json,os,pathlib
from validation import visual28_chf_impi_v1 as c
from validation.visual28_continuity_v1 import read
from validation.visual28_checkpoint_v1 import load_lock,checkpoint,acquire as checkpoint_acquire
def main():
    lock=load_lock(pathlib.Path("validation/visual28_checkpoint_lock_v1.json"))
    raw=checkpoint_acquire(lock["run"],lock["artifact"],lock["zip_sha256"],os.environ["GH_TOKEN"],lock["release_tag"],lock["asset_name"])
    h,_=checkpoint(raw,lock["zip_sha256"],lock["html_sha256"]);a=read(h);b=copy.deepcopy(a)
    for kind,old in (("level","36754186"),("yoy","36754185")):
        url,chain=c.discover(kind,c.get,start=old)
        assert url.endswith("/"+c.SOURCES[kind][0]+"/master") and len(chain)>=2,(url,chain)
    ev=c.acquire(a,dt.date(2026,12,20),force=True);assert ev["status"]=="VERIFIED_SOURCE",ev.get("error")
    rows,r=c.promote(b,a,{c.KEY:ev},set())
    assert not rows and b==a and r["verified"]==6 and sum(x["overlap"] for x in r["rows"])==222,r
    # Actual source replay against a trimmed copy: restore last quarter exactly, no fabricated data.
    old=copy.deepcopy(a)
    for i in c.SPECS:
        z=old["macro"]["CHF"][i];z["dates"].pop();z["values"].pop()
        z.update(last_date=z["dates"][-1],last_value=z["values"][-1],observation_count=len(z["dates"]))
    dest=copy.deepcopy(old);rs,rr=c.promote(dest,old,{c.KEY:ev},set())
    assert len(rs)==rr["added"]==6 and rr["verified"]==6,rr
    for i in c.SPECS:
        expected=a["macro"]["CHF"][i];actual=dest["macro"]["CHF"][i]
        assert actual["dates"]==expected["dates"] and all(abs(x-y)<=1e-6 for x,y in zip(actual["values"],expected["values"]))
        assert actual["values"][:-1]==old["macro"]["CHF"][i]["values"]
    for k in ("revision","hash","linked","cutoff","not_due","unavailable"):
        base=copy.deepcopy(a);q=copy.deepcopy(ev);linked=set()
        if k=="revision":base["macro"]["CHF"][84]["values"][0]+=1
        if k=="hash":q["evidence"][q["chains"]["level"]["url"]]["sha256"]="0"*64
        if k=="linked":linked={("CHF",20)}
        if k=="cutoff":q["cutoff"]="2026-09-20"
        if k=="not_due":q=c.acquire(base,dt.date(2026,12,20));assert q["status"]=="NOT_DUE" and q["next_poll"]=="2027-01-20",q
        if k=="unavailable":q={"status":"SOURCE_UNAVAILABLE"}
        d=copy.deepcopy(base);rs,rr=c.promote(d,base,{c.KEY:q},linked);assert not rs and d==base,(k,rr)
    result={"checkpoint":lock["run"],"chains":ev["chains"],"sources":{url:p["sha256"] for url,p in ev["evidence"].items()},"all_six":r,"restore_last_quarter":6,"guards":"revision/hash/linked/cutoff/schedule/unavailable","production_changed":False}
    pathlib.Path("impi-proof.json").write_text(json.dumps(result,indent=2));print("IMPI_PROOF",json.dumps(result))
if __name__=="__main__":main()
