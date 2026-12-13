"""SECO quarterly seasonally adjusted consumer sentiment, exact archived contract."""
import base64,copy,csv,io,re
from datetime import date
from decimal import Decimal
from validation.visual28_continuity_v1 import need,sha
from validation.visual28_liquidity_batch_v1 import get
from validation.visual28_eurostat_direct_bulk_v1 import history,period
SOURCE="https://scheduler.swissdatas.ch/scheduled/ks-seco.csv"
SPECS=[{"i":19}]
ENGINE="CH_SECO_CONSUMER_SENTIMENT_LEAD_history_SECO_Consumer_Sentiment"
def archive(s):
    x=copy.deepcopy(s)
    need(all(re.fullmatch(r"\d{4}-(01|04|07|10)-01T00:00:00Z",k) for k in x["dates"]),"quarterly ISO timestamps")
    x["dates"]=[k[:10] for k in x["dates"]];x["last_date"]=x["last_date"][:10]
    return history(x,"Q")
def acquire(cutoff):
    try:
        b,h=get(SOURCE);need(0<len(b)<=4_000_000 and sha(b)==h,"source digest")
        r={"sha":h,"b64":base64.b64encode(b).decode()}
    except Exception as e:r={"error":str(e)[:250]}
    return {"cutoff":cutoff.isoformat(),"file":r}
def promote(d,current,receipt,linked):
    ev=receipt.get("seco_consumer_v1") or {};rows=[]
    if not ev:return rows,{"verified":0,"added":0,"rows":[]}
    try:
        s=current["macro"]["CHF"][19];need(d["macro"]["CHF"][19]==s and ("CHF",19) not in linked,"independent scope")
        need(s["engine_series_id"]==ENGINE and s["label"]=="SECO — consumer sentiment" and s["frequency"]=="quarterly" and s["unit"]=="","site identity")
        cutoff=date.fromisoformat(ev["cutoff"]);r=ev["file"];b=base64.b64decode(r["b64"],validate=True)
        need(0<len(b)<=4_000_000 and sha(b)==r["sha"],"receipt digest")
        rr=csv.DictReader(io.StringIO(b.decode("utf-8-sig")));need(rr.fieldnames==["structure","type","seas_adj","date","value"],"SECO schema")
        z={}
        for row in rr:
            if (row["structure"],row["type"],row["seas_adj"])!=("ks_i63_index_q","index","csa"):continue
            if row["value"] in ("","NA"):continue
            dt=date.fromisoformat(row["date"]);need(dt.day==1 and dt.month in (1,4,7,10),"quarter anchor")
            if dt>cutoff:continue
            k=period(row["date"],"Q");q=Decimal(row["value"]);need(q.is_finite() and k not in z,"unique finite period");z[k]=q
        a=archive(s);need(len(a)>=44 and a=={k:v for k,v in z.items() if min(a)<=k<=max(a)},"exact historical coverage")
        tail=sorted(k for k in z if k>max(a));ordinal=lambda k:int(k[:4])*4+int(k[-1])
        need(all(ordinal(v)==ordinal(u)+1 for u,v in zip([max(a)]+tail,tail)),"quarter continuity")
        if tail:
            out=copy.deepcopy(s);out["dates"] += [f"{k[:4]}-{(int(k[-1])-1)*3+1:02d}-01T00:00:00Z" for k in tail];out["values"] += [float(z[k]) for k in tail]
            out.update(observation_count=len(out["dates"]),last_date=out["dates"][-1],last_value=out["values"][-1])
            need(archive(out)==a|{k:z[k] for k in tail},"precision roundtrip")
            out["staging_update_receipt"]={"status":"SECO_CONSUMER_EXACT_VERIFIED","source_url":SOURCE,"source_sha256":r["sha"],"source_series_id":"ks_i63_index_q","seasonal_adjustment":"csa","first_release_PIT_certified":False,"added":len(tail),"observed_as_of":ev["cutoff"]}
            d["macro"]["CHF"][19]=out;rows.append({"currency":"CHF","site_index":19,"label":s["label"],"state":"APPENDED","reason":"SECO_CONSUMER_EXACT_VERIFIED","added":len(tail)})
        return rows,{"verified":1,"added":len(tail),"rows":[{"i":19,"status":"VERIFIED" if tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"overlap":len(a),"latest":max(z)}]}
    except Exception as e:return [],{"verified":0,"added":0,"rows":[{"i":19,"status":"BLOCKED_REVIEW","reason":str(e)[:250]}]}
