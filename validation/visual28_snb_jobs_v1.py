"""SNB amarbma S1. Archive the single reviewed seasonal revision in full."""
import base64, copy, json
from datetime import date
from validation.visual28_continuity_v1 import need, sha
from validation.visual28_liquidity_batch_v1 import get

URL="https://data.snb.ch/api/cube/amarbma/data/json/en"
OLD="87574f066c45fe21534c543444552e6c4650963c2ebe5900dfcf97a339f2842b"
NEW="f3a190920f1a9475e395c0d474fdfa02da701f1cc4e109cd8d4096cf3bb8539b"
DOCUMENT="7d0ca7b24f9c513c4db316cc435e82aec60fbf0625c2f691a5d811777f94091e"

def fingerprint(v):
    return sha(json.dumps(v,separators=(',',':'),allow_nan=False).encode())

def acquire(day):
    try:
        raw,h=get(URL)
        return dict(cutoff=day.isoformat(),url=URL,sha=h,b64=base64.b64encode(raw).decode())
    except Exception as exc:
        return dict(error=str(exc)[:160])

def promote(data,current,receipt,linked):
    try:
        x=current["macro"]["CHF"][4]
        need(("CHF",4) not in linked and data["macro"]["CHF"][4]==x,"scope")
        need(x["engine_series_id"]=="CH_UNEMP_RATE_history_value" and x["frequency"]=="monthly" and x["unit"]=="Percent","site")
        ev=receipt["snb_jobs_v1"]
        raw=base64.b64decode(ev["b64"],validate=True)
        need(ev["url"]==URL and sha(raw)==ev["sha"] and 0<len(raw)<4000000,"digest")
        t,=[s for s in json.loads(raw)["timeseries"] if s["metadata"]["key"]=="EPB@SNB.amarbma{S1}"]
        need(t["header"]==[{"dim":"Overview","dimItem":"Jobless rate - Seasonally adjusted"}] and t["metadata"]["frequency"]=="P1M","publisher identity")
        cutoff=date.fromisoformat(ev["cutoff"]).strftime("%Y-%m")
        series={}
        for p in t["values"]:
            k,v=p["date"],p["value"]
            if k<"2019-11" or v is None:continue
            need(k not in series and k<cutoff and type(v) in (float,int) and 0<=v<=100,"period or value")
            series[k]=v
        keys=sorted(series)
        values=[series[k] for k in keys]
        n=x["observation_count"]
        expected=[f"{(2019*12+10+i)//12}-{(10+i)%12+1:02d}" for i in range(len(keys))]
        need(keys==expected and len(keys)>=n>=84 and [k[:7] for k in x["dates"]]==keys[:n] and len(x["values"])==n and x["last_value"]==x["values"][-1] and x["last_date"]==x["dates"][-1],"coverage")
        revised=sum(v!=z for v,z in zip(x["values"],values))
        added=len(keys)-n
        if revised:
            need(ev["sha"]==DOCUMENT and fingerprint(x["values"])==OLD and fingerprint(values)==NEW and revised==83 and not added,"new revision requires review")
        rows=[]
        if revised or added:
            out=copy.deepcopy(x)
            out["dates"].extend(k+"-01" for k in keys[n:])
            out.update(values=values,observation_count=len(keys),last_date=out["dates"][-1],last_value=values[-1])
            rec=dict(status="SNB_JOBS_VERIFIED",source_url=URL,source_sha256=ev["sha"],prior_receipt=x.get("staging_update_receipt"),added=added,revised=revised,first_release_PIT_certified=False)
            if revised:
                rec["previous_site_history"]={k:copy.deepcopy(x[k]) for k in ("dates","values","last_date","last_value","observation_count")}
                rec["reviewed_run"]=49604986011
            out["staging_update_receipt"]=rec
            rows.append(dict(currency="CHF",site_index=4,label=x["label"],state="REVISED" if revised else "APPENDED",reason="SNB_JOBS_VERIFIED",added=added,revised=revised))
            data["macro"]["CHF"][4]=out
        return rows,dict(verified=1,added=added,revised=revised,rows=[dict(currency="CHF",site_index=4,status="VERIFIED",added=added,revised=revised,overlap=n,latest=keys[-1],sha=ev["sha"])])
    except Exception as exc:
        return [],dict(verified=0,added=0,revised=0,rows=[dict(currency="CHF",site_index=4,status="BLOCKED_REVIEW",added=0,reason=str(exc)[:160])])
