"""Reviewed ECB enterprise loan demand, preserving original vintage and archive quarter convention."""
import base64,copy,csv,io
from datetime import date
from decimal import Decimal
from validation.visual28_continuity_v1 import need,sha
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_eurostat_direct_bulk_v1 import history,format_period
from validation.visual28_eurostat_full_revision_v1 import fingerprint
KEY="BLS.Q.U2.ALL.O.E.Z.B3.ZZ.D.WFNET"
URL="https://data-api.ecb.europa.eu/service/data/BLS/"+KEY[4:]+"?format=csvdata&startPeriod=2014-Q1"
OLD="d17cd02c0ba4243c7e514777a2b2bc63699959b6ed6107c74cee8595d7ccbd80"
CURRENT="c790dbedb28cbac058514f1c610aaa9a7f00bbc7bf2291f706b8150226091a33"
DIGEST="9bac7a5b531f6a0bba854bafbdae8aca6bec38d3b064142c68a379070c78a5c9"
STATUS="ECB_ENTERPRISE_DEMAND_REVIEWED"
SPECS=[{"i":8}]
def acquire(cutoff):
    try:
        b,h=get(URL);need(0<len(b)<=4_000_000 and sha(b)==h,"source digest")
        r={"sha":h,"b64":base64.b64encode(b).decode()}
    except Exception as e:r={"error":str(e)[:250]}
    return {"cutoff":cutoff.isoformat(),"file":r}
def promote(d,current,receipt,linked):
    ev=receipt.get("ecb_enterprise_demand_v1") or {};rows=[]
    if not ev:return rows,{"verified":0,"added":0,"revised":0,"rows":[]}
    try:
        s=current["macro"]["EUR"][8];need(d["macro"]["EUR"][8]==s and ("EUR",8) not in linked,"independent scope")
        need(s["label"]=="BLS — domanda prestiti imprese" and s["frequency"]=="quarterly" and s["unit"]=="Net percentage" and s["engine_series_id"]=="EA_BLS_LOAN_DEMAND_ENTERPRISES_history_value","site identity")
        cutoff=date.fromisoformat(ev["cutoff"]);r=ev["file"];b=base64.b64decode(r["b64"],validate=True)
        need(0<len(b)<=4_000_000 and sha(b)==r["sha"],"receipt digest")
        z={}
        for row in csv.DictReader(io.StringIO(b.decode("utf-8-sig"))):
            need(row["KEY"]==KEY and row["UNIT"]=="PC" and row["UNIT_MULT"]=="0" and row["FREQ"]=="Q" and row["TITLE"]=="Loan demand-Overall-Enterprise" and "Backward looking three months Loan demand" in row["TITLE_COMPL"],"publisher identity")
            if not row["OBS_VALUE"]:continue
            k=row["TIME_PERIOD"];y,q=int(k[:4]),int(k[-1]);need(k==f"{y}-Q{q}" and 1<=q<=4,"quarter identity")
            if date(y,(q-1)*3+1,1)>cutoff:continue
            v=Decimal(row["OBS_VALUE"]);need(k not in z and v.is_finite(),"unique period");z[k]=v
        a=history(s,"Q");z={k:v for k,v in z.items() if k>=min(a)};overlap={k:v for k,v in z.items() if k<=max(a)}
        need(set(a)==set(overlap),"complete coverage")
        delta=[k for k in a if abs(a[k]-overlap[k])>Decimal("1e-12")]
        tail=sorted(k for k in z if k>max(a));ordinal=lambda k:int(k[:4])*4+int(k[-1])
        need(all(ordinal(v)==ordinal(u)+1 for u,v in zip([max(a)]+tail,tail)),"quarter continuity")
        prior=s.get("staging_update_receipt") or {};first=prior.get("status")!=STATUS
        if first:
            need(len(a)==43 and fingerprint(a)==OLD and fingerprint(z)==CURRENT and r["sha"]==DIGEST and delta==["2026-Q3"] and tail==["2026-Q4"],"reviewed edition")
        else:need(fingerprint(history(prior["previous_site_history"],"Q"))==OLD and not delta,"new revision requires review")
        if first or tail:
            out=copy.deepcopy(s);out["dates"] += [format_period(k,"Q",s["last_date"]) for k in tail]
            out["values"]=[float(z[k]) if k in delta or k in tail else v for k,v in zip(list(a)+tail,s["values"]+[None]*len(tail))]
            out.update(observation_count=len(out["dates"]),last_date=out["dates"][-1],last_value=out["values"][-1])
            need(all(abs(v-z[k])<=Decimal("1e-12") for k,v in history(out,"Q").items()),"precision roundtrip")
            rec=copy.deepcopy(prior) if not first else {"status":STATUS,"previous_site_history":{k:copy.deepcopy(s[k]) for k in ("dates","values","observation_count","last_date","last_value")},"prior_staging_update_receipt":s.get("staging_update_receipt"),"first_release_PIT_certified":False,"period_convention":"ECB survey publication quarter, unchanged from site"}
            rec.setdefault("events",[]).append({"as_of":ev["cutoff"],"source_url":URL,"source_sha256":r["sha"],"added":len(tail),"revised":len(delta),"raw_fingerprint":fingerprint(z)})
            out["staging_update_receipt"]=rec;d["macro"]["EUR"][8]=out
            rows.append({"currency":"EUR","site_index":8,"label":s["label"],"state":"REVISED" if delta else "APPENDED","reason":STATUS,"added":len(tail),"revised":len(delta)})
        return rows,{"verified":1,"added":len(tail),"revised":len(delta),"rows":[{"i":8,"status":"VERIFIED" if first or tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"revised":len(delta),"overlap":len(a),"latest":max(z)}]}
    except Exception as e:return [],{"verified":0,"added":0,"revised":0,"rows":[{"i":8,"status":"BLOCKED_REVIEW","reason":str(e)[:250]}]}
