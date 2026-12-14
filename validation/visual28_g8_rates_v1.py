"""Research-only G8 rates identity audit and date-aligned descriptive curves.
No automatic identity selection from ambiguous labels. No publication.
"""
import argparse,json,os,re
from pathlib import Path
from validation.visual28_checkpoint_v1 import load_lock,acquire,checkpoint
from validation.visual28_continuity_v1 import read,REG,links,same,need
from validation.visual28_us_rates_narrative_v1 import aligned,series,IDS
from urllib.parse import urlparse
G8=("USD","EUR","GBP","JPY","CHF","CAD","AUD","NZD")
UNIT={"percent","%","percentuale","% per annum","percent per annum","% annuo","% p.a.","percent per annum"}
TENOR=re.compile(r"(?<![0-9])(2|5|10|30)\s*(?:y|anni|year[s]?)(?![a-z0-9])",re.I)
GOV=re.compile(r"rendimento|treasury|government|gilt|sovran|bund|jgb|bond yield",re.I)
EXCLUDE=re.compile(r"real|reale|breakeven|inflaz|mortgage|mutuo|swap|ois|spread|differenziale|corporate|credit|credito|forward|term premium|premio",re.I)
def candidates(rows):
    out={k:[] for k in ("2Y","5Y","10Y","30Y")}
    for i,x in enumerate(rows):
        label=str(x.get("label",""))
        t=TENOR.findall(label)
        if len(t)!=1 or not GOV.search(label) or EXCLUDE.search(label):continue
        out[t[0]+"Y"].append({"index":i,"label":label,"engine_id":x.get("engine_series_id"),"source_id":x.get("source_series_id"),"frequency":x.get("frequency"),"last_date":x.get("last_date"),"unit":x.get("unit"),"unit_verified":str(x.get("unit","")).strip().lower() in UNIT})
    return out
def curve(a,b):
    r=aligned(a,b)
    if r["status"]!="OK":return r
    x=r["delta_a_bp"];y=r["delta_b_bp"];z=r["spread_change_bp"]
    r["shape"]="steepening" if z>0 else "flattening" if z<0 else "unchanged"
    r["direction"]="both_up" if x>0 and y>0 else "both_down" if x<0 and y<0 else "mixed_or_flat"
    # No economic attribution without independent OIS/term premium evidence.
    return r
# Exact archived identities; CAD empty legacy unit is documented in its
# official StatCan vector contract, never inferred from numerical magnitudes.
PINS={
 "AUD":{"2Y":("AU_FCMYGBAG2D_history_FCMYGBAG2D","FCMYGBAG2D"),"10Y":("AU_FCMYGBAG10D_history_FCMYGBAG10D","FCMYGBAG10D")},
 "CHF":{"2Y":("CH_CONFED_SPOT_2Y_history_value_pct","rendeiduebd:CHF:2J"),"10Y":("CH_CONFED_SPOT_10Y_history_value_pct","rendeiduebd:CHF:10J")},
 "JPY":{"2Y":("JPY_RATES_2016_2026_2Y","2Y"),"5Y":("JPY_RATES_2016_2026_5Y","5Y"),"10Y":("JPY_RATES_2016_2026_10Y","10Y"),"30Y":("JPY_RATES_2016_2026_30Y","30Y")},
 "NZD":{"2Y":(None,"INM.DG102.NZZCF"),"10Y":(None,"INM.DG110.NZZCF"),"5Y":("NZD_RATES_2016_2026_RBNZ_B2_5Y","INM.DG105.NZZCF")},
 "CAD":{"2Y":("CAD_RATES_2016_2026_2Y","v39051"),"5Y":("CAD_RATES_2016_2026_5Y","v39053"),"10Y":("CAD_RATES_2016_2026_10Y","v39055")}
}
def select_pins(c,rows):
    chosen={}; evidence={}
    for k,(eid,sid) in PINS.get(c,{}).items():
        hits=[x for x in rows if x.get("engine_series_id")==eid and x.get("source_series_id")==sid and x.get("frequency")=="daily"]
        if len(hits)!=1:continue
        row=hits[0];unit=str(row.get("unit","")).strip().lower()
        reason="ARCHIVED_PERCENT_METADATA"
        if unit not in UNIT:
            if not (c=="CAD" and unit=="" and sid in {"v39051","v39053","v39055"}):continue
            reason="STATCAN_VECTOR_PERCENT_CONTRACT"
        chosen[k]=series(row);evidence[k]={"label":row["label"],"engine_id":eid,"source_id":sid,"unit_evidence":reason,"last_date":max(chosen[k])}
    return chosen,evidence

def reviewed_boe_extension(row,hist,tenor,view):
    # The canonical continuity checkpoint independently verifies source replay,
    # and the macro and registered view must still agree exactly.
    receipt=row.get("staging_update_receipt") or {}
    if not (receipt.get("status")=="UK_NOMINAL_YIELDS_VERIFIED"
            and receipt.get("source_url")=="https://www.bankofengland.co.uk/-/media/boe/files/statistics/yield-curves/glcnominalddata.zip"
            and all(re.fullmatch(r"[a-f0-9]{64}",str(receipt.get(k,""))) for k in ("source_sha256","latest_sha256"))
            and receipt.get("overlap_tolerance")=="0.00005 percentage points; preserve stored values"
            and receipt.get("first_release_PIT_certified") is False
            and type(receipt.get("added")) is int and 0<receipt["added"]<=len(hist)
            and max(hist)<=(receipt.get("as_of") or "")
            and len([k for k in hist if k<="2026-12-03"])==302):
        return False
    h=series(dict(view,observation_count=len(view['dates'])))
    return bool(h) and max(h)==max(hist) and h=={k:v for k,v in hist.items() if k>=min(h)}

def registry_curve(c,data,registry):
    """Use only the exact existing shared graph identities, not arbitrary labels.
    EUR is a spot curve, not a single-country benchmark. GBP legacy empty
    units remain blocked until an independent source contract is found.
    """
    labels={"EUR":{"2Y":"Zc 2Y","10Y":"Zc 10Y"},"GBP":{"2Y":"Rendimento 2Y","10Y":"Rendimento 10Y"}}
    found={};evidence={}
    for tenor,label in labels.get(c,{}).items():
        rr=[r for r in registry if r["c"]==c and r["section"]=="rates" and r["k"]=="history"+tenor[:-1] and r["label"]==label]
        if len(rr)!=1:continue
        r=rr[0];hits=[x for x in data["macro"][c] if x["label"]==label and same(x,r["macro_identity"])]
        if len(hits)!=1:continue
        x=hits[0];u=str(x.get("unit","")).strip().lower()
        source=x.get("source_url") or "";host=urlparse(source).hostname or ""
        evidence[tenor]={"label":label,"unit":x.get("unit"),"source_host":host,"source_id":x.get("source_series_id"),"engine_id":x.get("engine_series_id"),"last_date":x.get("last_date")}
        if c=="GBP" and u=="":
            review=x.get("gbp_nominal_spot_review_v30") or {}
            expected="GBP_RATES_2016_2026_"+tenor
            receipts=review.get("source_receipts",[])
            hist=series(x)
            recent=review.get("new_observations",[])
            # These exact source receipts were already reviewed in Visual 28.
            # Accept historical description only; never authorize acquisition.
            if (x.get("engine_series_id")==expected and x.get("frequency")=="daily"
                and review.get("source")=="Bank of England UK nominal spot curve"
                and review.get("worksheet")=="4. spot curve" and review.get("tenor")==tenor
                and review.get("status")=="REVIEW_CANDIDATE_ONLY"
                and review.get("automatic_sync_approved") is False
                and review.get("overlap")==297 and review.get("rounded_or_exact")==296
                and len(receipts)==2 and len(recent)==5
                and [q.get("sha256") for q in receipts]==["2b39ef220f22c4e13c826098d96b8a0120fde93e1bc9ecd1781315fcac06f95c","cbe8fe71b6f6c91298c4519144454dbd6aa05c826e4eb698fdb9e5fe754ddb16"]
                and receipts[-1].get("coverage_end")=="2026-12-03"
                and (max(hist)=="2026-12-03" or reviewed_boe_extension(x,hist,tenor,data["rates"][c][r["k"]]))
                and all(hist.get(q["date"])==q["value"] for q in recent)
                and all(q["date"]<sorted(k for k in hist if k<="2026-12-03")[-6] for q in review.get("explicit_revision_review",[]))):
                found[tenor]=hist
                evidence[tenor]["unit_evidence"]="ARCHIVED_BOE_NOMINAL_SPOT_REVIEW_PERCENT"
            continue
        if u not in UNIT or x.get("frequency")!="daily":continue
        if c=="EUR" and not (host=="ecb.europa.eu" or host.endswith(".ecb.europa.eu")):continue
        if c=="GBP" and not (host=="bankofengland.co.uk" or host.endswith(".bankofengland.co.uk")):continue
        found[tenor]=series(x)
    return found,evidence

def narrative(c,r):
    if r["status"]!="OK":return "Dati comuni insufficienti."
    shape={"steepening":"si è irripidita","flattening":"si è appiattita","unchanged":"è rimasta invariata"}[r["shape"]]
    return (f"{c}: curva 2Y–10Y {shape} di {abs(r['spread_change_bp']):.2f} pb "
            f"dal {r['from']} al {r['to']}. Il 2Y varia di {r['delta_a_bp']:+.2f} pb, "
            f"il 10Y di {r['delta_b_bp']:+.2f} pb. "
            "Dato storico; servono OIS e altre evidenze per attribuire il movimento alla politica monetaria.")

def audit(data,registry=()):
    out={}
    for c in G8:
        rows=data["macro"][c]
        cs=candidates(rows)
        report={"candidates":cs,"status":"IDENTITY_REVIEW_REQUIRED","curves":{}}
        if c=="USD":
            # Use only already tested, pinned nominal Treasury identities.
            selected={}
            for k in ("2Y","5Y","10Y","30Y"):
                xs=[x for x in rows if x.get("engine_series_id")==IDS[k]]
                if len(xs)==1 and str(xs[0].get("unit","")).strip().lower() in UNIT:selected[k]=series(xs[0])
            for a,b in (("2Y","10Y"),("5Y","30Y")):
                if a in selected and b in selected:report["curves"][a+b]=curve(selected[a],selected[b])
            report["status"]="PINNED_USD_IDENTITIES"
        elif c in PINS:
            selected,evidence=select_pins(c,rows)
            report["identity_evidence"]=evidence
            for a,b in (("2Y","10Y"),("5Y","30Y")):
                if a in selected and b in selected:report["curves"][a+b]=curve(selected[a],selected[b])
            report["status"]="ARCHIVED_IDENTITY_REPLAY" if report["curves"] else "IDENTITY_REVIEW_REQUIRED"
        elif c in {"EUR","GBP"}:
            selected,evidence=registry_curve(c,data,registry)
            report["identity_evidence"]=evidence
            if {"2Y","10Y"}<=selected.keys():
                report["curves"]["2Y10Y"]=curve(selected["2Y"],selected["10Y"])
                report["status"]="ARCHIVED_SHARED_IDENTITY_REPLAY"
        report["narrative"]=narrative(c,report["curves"]["2Y10Y"]) if "2Y10Y" in report["curves"] else "Curva non validata: nessun giudizio automatico."
        report["shared_rate_views"]=[]
        for r in registry:
            if r["c"]!=c or r["section"]!="rates":continue
            hits=[x for x in rows if x["label"]==r["label"] and same(x,r["macro_identity"])]
            if len(hits)!=1:continue
            row=hits[0];v=data["rates"][c][r["k"]]
            report["shared_rate_views"].append({"view":r["k"],"label":row["label"],"engine_id":row.get("engine_series_id"),"source_id":row.get("source_series_id"),"unit":row.get("unit"),"view_unit":v.get("unit"),"frequency":row.get("frequency"),"last_date":row.get("last_date")})
        out[c]=report
    return {"countries":out,"publication":False,"narrative_scope":"nominal sovereign curves only","countries_with_research_curves":sum(bool(v["curves"]) for v in out.values()),"live_source_freshness_verified":False}
def main():
    p=argparse.ArgumentParser();p.add_argument("--lock",type=Path,required=True);a=p.parse_args()
    l=load_lock(a.lock);raw=acquire(l["run"],l["artifact"],l["zip_sha256"],os.environ["GH_TOKEN"],l["release_tag"],l["asset_name"])
    h,_=checkpoint(raw,l["zip_sha256"],l["html_sha256"])
    data=read(h);need(len(links(h,data))>0,"shared registry")
    registry=json.loads(REG.search(h).group(1))
    print("G8_RATES_IDENTITY_AUDIT "+json.dumps(audit(data,registry),ensure_ascii=False,sort_keys=True))
    # Schema only: identify all sections and editorial containers without
    # logging narrative text, observations, source URLs or secret values.
    def schema(x,depth=0):
        if depth>=3:return type(x).__name__
        if isinstance(x,dict):return {k:schema(v,depth+1) for k,v in x.items() if isinstance(k,str) and len(k)<=100}
        if isinstance(x,list):return {"kind":"list","count":len(x),"item_keys":sorted(x[0]) if x and isinstance(x[0],dict) else []}
        return type(x).__name__
    print("VISUAL28_SECTION_SCHEMA "+json.dumps({k:schema(v) for k,v in data.items() if k!="macro"},ensure_ascii=False,sort_keys=True))
if __name__=="__main__":main()
