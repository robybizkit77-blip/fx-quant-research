"""SECO construction: historical reconciliation and replay guards."""
import copy,datetime as dt,json,os,pathlib
from validation import visual28_chf_seco_construction_v1 as c
from validation.visual28_continuity_v1 import read
from validation.visual28_checkpoint_v1 import load_lock,checkpoint,acquire as checkpoint_acquire

def fixture(extra="",revision=False):
    m={"labels":{"type":{"real":{"en":"Real"}},"seas_adj":{"csa":{"en":"Seasonally and calendar adjusted"}},"structure":{"inv_constr":{"en":"Investment in construction"},"constr":{"en":"Construction"}}}}
    lines=["structure,type,seas_adj,date,value"]
    cur={"macro":{"CHF":[]}}
    for k,label in c.SPECS.items():
        lines += [f"{k},real,csa,2026-04-01,100",f"{k},real,csa,2026-07-01,{101 if not revision else 102}"]
        if extra:lines += [f"{k},real,csa,{extra},103"]
        cur["macro"]["CHF"].append({"label":label,"source_series_id":k+"/real/csa:QoQ","frequency":"quarterly","unit":"% QoQ SA","context_only":True,"dates":["2026-07-01"],"values":[1.0],"observation_count":1,"last_date":"2026-07-01","last_value":1.0})
    raw=("\n".join(lines)+"\n").encode(); meta=json.dumps(m).encode()
    return cur,{c.KEY:{"status":"VERIFIED_SOURCE","cutoff":"2027-03-01","csv_sha256":c.sha(raw),"meta_sha256":c.sha(meta),"csv_b64":c.base64.b64encode(raw).decode(),"meta_b64":c.base64.b64encode(meta).decode()}}

def synthetic():
    for extra,rev,expected in [("2026-10-01",False,2),("2026-10-01",True,0),("2027-01-01",False,0)]:
        a,r=fixture(extra,rev);b=copy.deepcopy(a)
        rows,report=c.promote(b,a,r,set())
        assert report["added"]==expected,report
        if expected:
            assert all(x["dates"]==["2026-07-01","2026-10-01"] and x["values"][0]==1.0 and x["context_only"] for x in b["macro"]["CHF"])
        else:assert a==b
    a,r=fixture("2026-10-01")
    for kind in ("tamper","cutoff","not_due","unavailable","linked"):
        b=copy.deepcopy(a);q=copy.deepcopy(r);linked=set()
        if kind=="tamper":q[c.KEY]["csv_sha256"]="0"*64
        if kind=="cutoff":q[c.KEY]["cutoff"]="2026-12-20"
        if kind=="not_due":q={c.KEY:c.acquire(a,dt.date(2026,12,20))};assert q[c.KEY]["status"]=="NOT_DUE" and q[c.KEY]["next_poll"]=="2027-02-22"
        if kind=="unavailable":q={c.KEY:{"status":"SOURCE_UNAVAILABLE","error":"test"}}
        if kind=="linked":linked={("CHF",0),("CHF",1)}
        rows,report=c.promote(b,a,q,linked);assert not rows and b==a,(kind,report)
    print("SYNTHETIC_GUARDS_PASS append/revision/gap/hash/cutoff/schedule/unavailable/linked")

def main():
    synthetic()
    lock=load_lock(pathlib.Path("validation/visual28_checkpoint_lock_v1.json"))
    raw=checkpoint_acquire(lock["run"],lock["artifact"],lock["zip_sha256"],os.environ["GH_TOKEN"],lock["release_tag"],lock["asset_name"])
    h,_=checkpoint(raw,lock["zip_sha256"],lock["html_sha256"])
    a=read(h);b=copy.deepcopy(a)
    ev=c.acquire(a,dt.date(2026,12,20),force=True)
    assert ev["status"]=="VERIFIED_SOURCE",{k:v for k,v in ev.items() if not k.endswith("_b64")}
    rows,report=c.promote(b,a,{c.KEY:ev},set())
    assert not rows and b==a and report["verified"]==2 and sum(x["overlap"] for x in report["rows"])==332,report
    result={"checkpoint":lock["run"],"source_csv_sha256":ev["csv_sha256"],"source_meta_sha256":ev["meta_sha256"],"report":report,"unchanged":True}
    pathlib.Path("seco-construction-proof.json").write_text(json.dumps(result,indent=2))
    print("SECO_LIVE_PROOF",json.dumps(result))
if __name__=="__main__":main()
