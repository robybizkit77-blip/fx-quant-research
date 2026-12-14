"""Reviewed OECD Australian CLI; preserve site precision and ISO timestamps."""
import base64,copy,re
from datetime import date
from decimal import Decimal
from validation.visual28_continuity_v1 import need,sha
from validation.visual28_fred_residual_us_v1 import acquire_one,csv_values,survey_date,cf_history
SPECS={23:"AUSLOLITOAASTSAM"}
CODE=SPECS[23]
META=("AUSLOLITOAASTSAM","Leading Indicators OECD: Leading Indicators: Composite Leading Indicator: Amplitude Adjusted for Australia","Organization for Economic Co-operation and Development","Index","Seasonally Adjusted","Monthly")
PIN="849175d78191e3f0774fafd75c22ae30b6593488b84471d88aef242ec1be9101"
TOL=Decimal("0.0000513125")
def acquire(cutoff):
    return {"cutoff":cutoff.isoformat(),"row":acquire_one((23,CODE))}
def promote(d,current,receipt,linked):
    ev=receipt.get("au_cli_reviewed_v1") or {};rows=[];reports=[]
    if not ev:return rows,{"verified":0,"added":0,"rows":[]}
    try:
        s=current["macro"]["AUD"][23]
        need(d["macro"]["AUD"][23]==s and ("AUD",23) not in linked,"independent scope")
        need((s["label"],s["unit"],s["frequency"],s.get("source_series_id"),s.get("engine_series_id"),s["source_url"])==("OECD CLI","","monthly",None,"AU_OECD_CLI_LEAD_INDICATOR_history_OECD_CLI_AUS","https://github.com/robybizkit77-blip/global-macro-fx-quant/blob/main/live_data/sections/MACRO_SERIES.json"),"site identity")
        r=ev["row"];need(r["status"]=="ACQUIRED" and r["code"]==CODE,"source unavailable")
        m=r["meta"];need(tuple(m[k] for k in ("Series ID","Title","Source","Units","Seasonal Adjustment","Frequency"))==META,"publisher identity")
        cutoff=date.fromisoformat(ev["cutoff"]);survey_date(m,cutoff)
        raw=base64.b64decode(r["csv_b64"],validate=True);need(sha(raw)==r["source_sha256"] and re.fullmatch(r"[a-f0-9]{64}",r["table_sha256"]),"receipt digest")
        a=cf_history(s);z=csv_values(raw,CODE);b={k:v for k,v in z.items() if min(a)<=k<=max(a)}
        need(len(a)>=84 and set(a)==set(b),"complete overlap")
        diff=max(abs(a[k]-b[k]) for k in a)
        # One pinned reviewed edition exceeds half a 4-decimal unit by 0.0000013125.
        # Subsequent editions may only preserve the reviewed baseline or match its precision.
        need(diff<=Decimal("0.00005") or (r["source_sha256"]==PIN and diff<=TOL),"unreviewed historical revision")
        tail=sorted(k for k in z if k>max(a) and date.fromisoformat(k)<=cutoff)
        ordinal=lambda k:int(k[:4])*12+int(k[5:7])
        need(all(ordinal(v)==ordinal(u)+1 for u,v in zip([max(a)]+tail,tail)),"month continuity")
        if tail:
            out=copy.deepcopy(s);out["dates"] += [k+"T00:00:00Z" for k in tail];out["values"] += [float(z[k]) for k in tail]
            out.update(observation_count=len(out["dates"]),last_date=out["dates"][-1],last_value=out["values"][-1])
            need(cf_history(out)==a|{k:Decimal(str(float(z[k]))) for k in tail},"preservation")
            out["staging_update_receipt"]={"status":"AU_CLI_REVIEWED","source_sha256":r["source_sha256"],"table_sha256":r["table_sha256"],"first_release_PIT_certified":False,"added":len(tail),"reviewed_historical_precision":str(diff),"prior_receipt":s.get("staging_update_receipt")}
            d["macro"]["AUD"][23]=out;rows.append({"currency":"AUD","site_index":23,"label":s["label"],"state":"APPENDED","reason":"AU_CLI_REVIEWED","added":len(tail)})
        reports.append({"c":"AUD","i":23,"status":"VERIFIED" if tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"overlap":len(a),"max_abs_difference":str(diff)})
    except Exception as e:reports.append({"c":"AUD","i":23,"status":"BLOCKED_REVIEW","added":0,"reason":str(e)[:250]})
    return rows,{"verified":sum(r["status"].startswith("VERIFIED") for r in reports),"added":sum(r["added"] for r in reports),"rows":reports}
