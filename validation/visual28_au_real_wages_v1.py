"""Derived Australian real wages using the two existing official acquisition receipts."""
import copy
from datetime import date
from decimal import Decimal,ROUND_HALF_UP
from validation.visual28_continuity_v1 import need
from validation.visual28_abs_exact_residual_v1 import SPECS as ABS,workbook,scan
from validation.visual28_rba_residual_v1 import SPECS as RBA,values
from validation.visual28_eurostat_direct_bulk_v1 import history,ending,format_period
SPECS={121:"DERIVED_A83895396W_GCPIAGYP"}
def promote(d,current,receipt,linked):
    rows=[];reports=[]
    try:
        s=current["macro"]["AUD"][121]
        need(d["macro"]["AUD"][121]==s and ("AUD",121) not in linked,"independent derived series")
        need((s["source_series_id"],s["label"],s["unit"],s["frequency"])==(SPECS[121],"Salari reali · WPI deflazionato YoY","% YoY, calcolo","quarterly"),"canonical identity")
        ae=receipt["abs_exact_residual_v1"];re=receipt["rba_residual_v1"]
        need(ae["cutoff"]==re["cutoff"],"same acquisition cutoff");cutoff=date.fromisoformat(ae["cutoff"])
        p=next(x for x in ABS if x["i"]==8);q=next(x for x in RBA if x["i"]==3)
        wb=workbook(ae["rows"][p["source"]],p["source"])
        try:found=scan(wb,[(8,current["macro"]["AUD"][8])])
        finally:wb.close()
        hits=found[p["id"]];need(len(hits)==1,"unique WPI series");x=hits[0]
        need(all(x[k]==v for k,v in p["meta"].items() if k not in ("sheet","column")),"WPI publisher identity")
        w={}
        for dt,v in x["values"]:
            k=f"{dt.year}-Q{(dt.month-1)//3+1}"
            need(k not in w,"unique quarter");w[k]=Decimal(str(v))
        cpi,release=values(re["rows"][q["source"]],q,cutoff)
        z={k:(((100+w[k])/(100+cpi[k])-1)*100).quantize(Decimal("0.000001"),rounding=ROUND_HALF_UP) for k in w.keys()&cpi.keys() if ending(k,"Q")<=cutoff}
        a=history(s,"Q");need(len(a)>=113 and a=={k:v for k,v in z.items() if min(a)<=k<=max(a)},"full exact derived history")
        tail=sorted(k for k in z if k>max(a));ordinal=lambda k:int(k[:4])*4+int(k[-1])
        need(all(ordinal(v)==ordinal(u)+1 for u,v in zip([max(a)]+tail,tail)),"quarter continuity")
        if tail:
            out=copy.deepcopy(s);out["dates"] += [format_period(k,"Q",s["last_date"]) for k in tail];out["values"] += [float(z[k]) for k in tail]
            out.update(observation_count=len(out["dates"]),last_date=out["dates"][-1],last_value=out["values"][-1]);need(history(out,"Q")==a|{k:z[k] for k in tail},"roundtrip")
            out["staging_update_receipt"]={"status":"AU_REAL_WAGES_VERIFIED","wpi_sha":ae["rows"][p["source"]]["sha"],"cpi_sha":re["rows"][q["source"]]["sha"],"derived":True,"first_release_PIT_certified":False,"added":len(tail),"as_of":ae["cutoff"]}
            d["macro"]["AUD"][121]=out;rows.append({"currency":"AUD","site_index":121,"label":s["label"],"state":"APPENDED","reason":"AU_REAL_WAGES_VERIFIED","added":len(tail)})
        reports.append({"c":"AUD","i":121,"status":"VERIFIED" if tail else "VERIFIED_NO_NEW_PERIOD","added":len(tail),"overlap":len(a)})
    except Exception as e:reports.append({"c":"AUD","i":121,"status":"BLOCKED_REVIEW","added":0,"reason":str(e)[:250]})
    return rows,{"verified":sum(r["status"].startswith("VERIFIED") for r in reports),"added":sum(r["added"] for r in reports),"rows":reports}
