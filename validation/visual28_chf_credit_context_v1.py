"""SNB domestic credit research context, not a feature or deployment.
Exact official KRED utilisation identity; immutable previous vintage, append-only.
Requires a verified baseline; any revisions or loss of history stop promotion.
"""
import argparse, datetime as dt, hashlib, json, pathlib, statistics, zipfile
from decimal import Decimal as D
from validation.visual28_chf_monthly_credit_candidates import source, shift

KEY="EPB@SNB.bakredinausbm{AV1,I,T1,F}"
DIMS={"D0":"AV1","D1":"I","D2":"T1","D3":"F"}
HEADERS={"Bank category":"Banks in Switzerland","Domestic and foreign":"Domestic","Type of loan":"Total loans","Utilisation and credit lines":"Utilisation"}
HISTORY_SHA="32c40f4e19b5f6c45f89f2afd3d9ea5f2fdefd6bdaf776d82ed4caca0ba515bd"
BASELINE_SHA="308740ba166b7b03e975de037a84f507fa1b5ba717bd5e2f97c3274b20f6aa3d"
MONTHS="gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre".split()

def read_artifact(p,digest):
    assert hashlib.sha256(p.read_bytes()).hexdigest()==digest,"unreviewed evidence digest"
    with zipfile.ZipFile(p) as z:
        assert len(z.namelist())==1
        return json.loads(z.read(z.namelist()[0]))

def identity(receipt):
    assert receipt["key"]==KEY and {x["dim"]:x["dimItem"] for x in receipt["dimensions"]}==HEADERS
    m=receipt["metadata"]
    assert m["frequency"]=="P1M" and m["unit"]=="In CHF millions"
    assert receipt["two_format_observations"]>0

def contiguous(s):
    k=sorted(s)
    assert k and all(x.is_finite() and x>0 for x in s.values())
    assert all(shift(a,1)==b for a,b in zip(k,k[1:]))
    return k

def append_only(previous,current,cutoff):
    a=contiguous(previous);b=contiguous(current)
    assert b[-1]<=cutoff,"future observation"
    assert set(previous)<=set(current),"missing historical observation"
    # Direct sources agree to 1e-6 million; preserve original values exactly.
    revisions=[m for m in a if abs(previous[m]-current[m])>D("0.000001")]
    if revisions:
        return {"state":"BLOCKED_REVISION","revised_months":revisions,"added":0},dict(previous)
    new=[m for m in b if m>a[-1]]
    assert all(shift(x,1)==y for x,y in zip([a[-1]]+new,new))
    assert set(b)==set(a)|set(new),"unexpected historical extension"
    out=dict(previous);out.update({m:current[m] for m in new})
    return {"state":"APPENDED" if new else "UNCHANGED","added":len(new),"revised_months":[]},out

def yoy(s,m):
    return float((s[m]/s[shift(m,-12)]-1)*100)
def sign(x,t=0.1):
    return 0 if abs(x)<=t+1e-9 else (1 if x>0 else -1)

def validate(s,history):
    official={m:v["values"][0] for m,v in history["latest"].items() if m>="2024-01" and m in s and shift(m,-12) in s}
    assert len(official)==23
    errors=[yoy(s,m)-q for m,q in official.items()]
    adjacent=[m for m in official if shift(m,-1) in official]
    metrics={}
    for t in (0.05,0.10,0.15):
        agree=sum(sign(official[m]-official[shift(m,-1)],t)==sign(yoy(s,m)-yoy(s,shift(m,-1)),t) for m in adjacent)
        metrics[str(t)]={"matches":agree,"adjacent_pairs":len(adjacent)}
    return {"overlap":len(official),"mae_pp":round(statistics.mean(map(abs,errors)),4),
            "max_error_pp":round(max(map(abs,errors)),4),"bias_pp":round(statistics.mean(errors),4),
            "direction_sensitivity":metrics,"scope":"Descriptive comparison only; small sample, revised data, no out-of-sample or FX predictive claim."}

def month(m):return MONTHS[int(m[5:])-1]+" "+m[:4]
def pct(v):return f"{v:.2f}".replace(".",",")+"%"
def context(s,history,receipt,as_of):
    last=max(s);prev=shift(last,-1);q=yoy(s,last);p=yoy(s,prev);delta=q-p
    direction="accelera" if sign(delta)>0 else ("rallenta" if sign(delta)<0 else "rimane sostanzialmente stabile")
    level="cresce" if q>0 else ("si riduce" if q<0 else "è invariato")
    r=max(history["latest"]);official=history["latest"][r]["values"][0];pr=shift(r,-1)
    if pr in history["latest"]:
        prval=history["latest"][pr]["values"][0]
        official_direction="in rallentamento" if sign(official-prval)<0 else ("in accelerazione" if sign(official-prval)>0 else "stabile")
        official_read=f"Il totale bancario corretto dalla SNB risulta {official_direction} a {month(r)} ({pct(official)}, da {pct(prval)})."
    else:
        official_read=f"Il totale bancario corretto dalla SNB è pari a {pct(official)} a {month(r)}."
    text=(f"Il credito domestico utilizzato {level} su base annua e {direction} a {month(last)} "
          f"({pct(q)}, da {pct(p)} a {month(prev)}). {official_read} "
          "I due dati hanno perimetri e date differenti: l'indagine non dimostra da sola un allentamento dei criteri di prestito. "
          "Da osservare la persistenza del credito e la risposta dei consumi e degli investimenti.")
    return {"currency":"CHF","label":"Credito domestico utilizzato · indagine SNB","context_only":True,
            "score_eligible":False,"first_release_pit_certified":False,"as_of":as_of,"observation_month":last,
            "official_publication":receipt["publishing_date"],"yoy_pct":round(q,4),"previous_yoy_pct":round(p,4),
            "change_pp":round(delta,4),"narrative":text,"source":receipt,"benchmark_month":r}

def selftest():
    a={"2026-01":D(100),"2026-02":D(101)}
    assert append_only(a,dict(a),"2026-03")[0]["state"]=="UNCHANGED"
    b=dict(a,**{"2026-03":D(102)})
    x,y=append_only(a,b,"2026-03");assert x["state"]=="APPENDED" and x["added"]==1 and y==b and len(a)==2
    b["2026-01"]=D(99)
    x,y=append_only(a,b,"2026-03");assert x["state"]=="BLOCKED_REVISION" and y==a
    for z,cutoff in [({"2026-02":D(101)},"2026-03"),({"2026-01":D(100),"2026-03":D(102)},"2026-03"),(dict(a,**{"2026-03":D(102)}),"2026-02")]:
        try:append_only(a,z,cutoff)
        except AssertionError:continue
        raise AssertionError("invalid input accepted")

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--baseline",type=pathlib.Path,required=True)
    p.add_argument("--history",type=pathlib.Path,required=True)
    p.add_argument("--as-of",required=True)
    p.add_argument("--output",type=pathlib.Path,required=True)
    args=p.parse_args()
    as_of=dt.date.fromisoformat(args.as_of)
    cutoff=shift(as_of.isoformat()[:7],-1)
    selftest()
    old=read_artifact(args.baseline,BASELINE_SHA);history=read_artifact(args.history,HISTORY_SHA)
    identity(old["source_evidence"]["survey_total"])
    baseline={m:D(v) for m,v in old["candidates"]["survey_total"]["observations"].items()}
    assert len(baseline)==141 and min(baseline)=="2015-01" and max(baseline)=="2026-09"
    metrics=validate(baseline,history)
    current,receipt=source("bakredinausbm",DIMS,cutoff)
    identity(receipt)
    status,active=append_only(baseline,current,cutoff)
    active_receipt=old["source_evidence"]["survey_total"] if status["state"]=="BLOCKED_REVISION" else receipt
    result={"research_only":True,"production_changed":False,"model_changed":False,"refresh":status,
            "validation":metrics,"context":context(active,history,active_receipt,args.as_of),
            "protected_observations":{m:str(v) for m,v in active.items()}}
    args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2,default=str))
    print(json.dumps({k:v for k,v in result.items() if k!="protected_observations"},ensure_ascii=False,indent=2,default=str))

if __name__=="__main__":
    main()
