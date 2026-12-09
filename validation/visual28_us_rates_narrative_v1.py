"""Deterministic USD rates desk research, not a directional trade signal.
No current market prices, OIS or causation are inferred from yield changes.
Only common observations are compared; dates and sample sizes are explicit.
"""
from datetime import date
from math import isfinite
from copy import deepcopy
from validation.visual28_continuity_v1 import read,need,rowcheck

IDS={"2Y":"US_DGS2_history_DGS2","10Y":"US_DGS10_history_DGS10",
     "5Y":"US_DGS5_history_DGS5","30Y":"US_DGS30_history_DGS30",
     "real10":"US_DFII10_history_DFII10","be10":"US_T10YIE_history_T10YIE"}
def series(row):
    rowcheck(row)
    result={}
    for d,v in zip(row["dates"],row["values"]):
        day=date.fromisoformat(d[:10]).isoformat()
        need(day not in result and isfinite(v),"daily observation")
        result[day]=v
    need(list(result)==sorted(result),"daily order")
    return result

def aligned(a,b,n=5):
    days=sorted(a.keys()&b.keys())
    if len(days)<n+1:return {"status":"INSUFFICIENT_COMMON_OBSERVATIONS","count":len(days)}
    start,end=days[-n-1],days[-1]
    delta_a=round((a[end]-a[start])*100,4);delta_b=round((b[end]-b[start])*100,4)
    return {"status":"OK","from":start,"to":end,"intervals":n,
            "latest_a":a[end],"latest_b":b[end],"delta_a_bp":delta_a,"delta_b_bp":delta_b,
            "spread_bp":round((b[end]-a[end])*100,4),"spread_change_bp":round(delta_b-delta_a,4),
            "latest_individual_dates":[max(a),max(b)]}

def curve_comment(a,b,report):
    if report["status"]!="OK":return a+"/"+b+": dati comuni insufficienti."
    x=report["spread_change_bp"]
    direction="si è irripidita" if x>0 else "si è appiattita" if x<0 else "è rimasta invariata"
    return (f"La curva {a}/{b} {direction} di {abs(x):.2f} pb tra il {report['from']} e il {report['to']}. "
            f"Il {a} è variato di {report['delta_a_bp']:+.2f} pb e il {b} di {report['delta_b_bp']:+.2f} pb. "
            "Il movimento non identifica da solo il repricing della Fed.")

def analyze(data):
    rows=data["macro"]["USD"]; sources={}
    for k,i in IDS.items():
        matches=[x for x in rows if x.get("engine_series_id")==i]
        need(len(matches)==1,"rates identity "+i)
        x=matches[0]
        need(str(x.get("unit","")).lower().strip() in {"percent","%","percentuale","% per annum","percent per annum","% annuo"},"rates unit "+i)
        sources[k]=series(x)
    front=aligned(sources["2Y"],sources["10Y"])
    long=aligned(sources["5Y"],sources["30Y"])
    inflation=aligned(sources["real10"],sources["be10"])
    split="Rendimento reale e breakeven: dati comuni insufficienti."
    if inflation["status"]=="OK":
        split=(f"Dal {inflation['from']} al {inflation['to']}, il rendimento reale 10Y è variato di "
          f"{inflation['delta_a_bp']:+.2f} pb e il breakeven 10Y di {inflation['delta_b_bp']:+.2f} pb. "
          "Non sono una misura pura delle aspettative di inflazione o del term premium.")
    return {"status":"RESEARCH_ONLY","scope":"USD rates","latest_by_series":{k:max(v) for k,v in sources.items()},
            "2y10y":front,"5y30y":long,"real_breakeven":inflation,
            "narrative":[curve_comment("2Y","10Y",front),curve_comment("5Y","30Y",long),split,
             "Monitorare futures/OIS e sorprese macro per distinguere politica monetaria, crescita e premio a termine. Nessun dato OIS verificato da questo modello."],
            "ranking_recomputed":False,"publication":False}

def compare_replay(old,incoming,report):
    a,b=read(old),read(incoming); stage=deepcopy(a)
    for r in report["blocked_rows"]:
        if r["currency"]=="USD" and r["source_receipt_verified"] and r["status"] in {
            "ATOMIC_CHART_REPLAY_PASSED_EDITORIAL_PENDING","NO_SHARED_VIEW_EDITORIAL_DEPENDENCY_REQUIRED"}:
            i=r["site_index"];stage["macro"]["USD"][i]=deepcopy(b["macro"]["USD"][i])
    # Shadow research only, not a synchronized or published checkpoint.
    return {"baseline":analyze(a),"candidate":analyze(stage),"production_changed":False}
