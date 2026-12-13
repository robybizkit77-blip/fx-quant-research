"""ECB BLS actual mortgage credit standards, rounded official historical contract."""
import base64,copy,csv,io
from datetime import date
from decimal import Decimal,ROUND_HALF_UP
from validation.visual28_continuity_v1 import need,sha
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_eurostat_direct_bulk_v1 import history,ending,format_period
KEY="BLS.Q.U2.ALL.Z.H.H.B3.ST.S.WFNET"
URL="https://data-api.ecb.europa.eu/service/data/BLS/"+KEY[4:]+"?format=csvdata&startPeriod=2014-Q1"
SPECS=[{"i":32}]
def acquire(cutoff):
    try:
        b,h=get(URL);need(0<len(b)<=4_000_000 and sha(b)==h,"source digest")
        r={"sha":h,"b64":base64.b64encode(b).decode()}
    except Exception as e:r={"error":str(e)[:250]}
    return {"cutoff":cutoff.isoformat(),"file":r}
def promote(d,current,receipt,linked):
    ev=receipt.get("ecb_housing_credit_standards_v1") or {};rows=[]
    if not ev:return rows,{"verified":0,"added":0,"rows":[]}
    try:
        s=current["macro"]["EUR"][32];need(d["macro"]["EUR"][32]==s and ("EUR",32) not in linked,"independent scope")
        need(s["label"]=="BLS · standard di concessione mutui" and s["frequency"]=="quarterly" and s["unit"]=="Net percentage" and s["source_name"]=="BCE · Bank Lending Survey","site identity")
        cutoff=date.fromisoformat(ev["cutoff"]);r=ev["file"];b=base64.b64decode(r["b64"],validate=True)
        need(0<len(b)<=4_000_000 and sha(b)==r["sha"],"receipt digest")
        rr=csv.DictReader(io.StringIO(b.decode("utf-8-sig")));z={}
        for row in rr:
            need(row["KEY"]==KEY and row["UNIT"]=="PC" and row["UNIT_MULT"]=="0" and row["TITLE"]=="Credit standards-Household" and "Loans for house purchase" in row["TITLE_COMPL"] and "Backward looking three months" in row["TITLE_COMPL"],"publisher definition")
            if not row["OBS_VALUE"]:continue
            k=row["TIME_PERIOD"];y,q=int(k[:4]),int(k[-1]);need(k==f"{y}-Q{q}" and 1<=q<=4,"quarter identity")
            # ECB survey observation quarter follows the reference quarter.
            p=f"{y-1 if q==1 else y}-Q{4 if q==1 else q-1}"
            if date(y,(q-1)*3+1,1)>cutoff or ending(p,"Q")>cutoff:continue
            v=Decimal(row["OBS_VALUE"]);need(v.is_finite() and p not in z,"unique finite period")
            z[p]=v.quantize(Decimal("1"),rounding=ROUND_HALF_UP)
        a=history(s,"Q");need(len(a)>=15 and a=={k:v for k,v in z.items() if min(a)<=k<=max(a)},"full exact rounded archive overlap")
        tail=sorted(k for k in z if k>max(a));ordinal=lambda k:int(k[:4])*4+int(k[-1])
        need(all(ordinal(v)==ordinal(u)+1 for u,v in zip([max(a)]+tail,tail)),"quarter continuity")
        if tail:
            out=copy.deepcopy(s);out["dates"] += [format_period(k,"Q",s["last_date"]) for k in tail];out["values"] += [int(z[k]) for k in tail]
            out.update(observation_count=len(out["dates"]),last_date=out["dates"][-1],last_value=out["values"][-1])
            need(history(out,"Q")==a|{k:z[k] for k in tail},"precision roundtrip")
            out["staging_update_receipt"]={"status":"ECB_HOUSING_STANDARDS_EXACT_ROUNDED","source_url":URL,"source_sha256":r["sha"],"source_series_id":KEY,"reference_quarter_offset":-1,"precision":"whole percentage points","first_release_PIT_certified":False,"added":len(tail),"observed_as_of":ev["cutoff"]}
            d["macro"]["EUR"][32]=out;rows.append({"currency":"EUR","site_index":32,"label":s["label"],"state":"APPENDED","reason":"ECB_HOUSING_STANDARDS_EXACT_ROUNDED","added":len(tail)})
        return rows,{"verified":1,"added":len(tail),"rows":[{"i":32,"status":"VERIFIED" if tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"overlap":len(a),"latest":max(z)}]}
    except Exception as e:return [],{"verified":0,"added":0,"rows":[{"i":32,"status":"BLOCKED_REVIEW","reason":str(e)[:250]}]}
