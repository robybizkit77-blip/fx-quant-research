"""Research-only G8 rates identity audit and date-aligned descriptive curves.
No automatic identity selection from ambiguous labels. No publication.
"""
import argparse,json,os,re
from pathlib import Path
from validation.visual28_checkpoint_v1 import load_lock,acquire,checkpoint
from validation.visual28_continuity_v1 import read,REG,links,same,need
from validation.visual28_us_rates_narrative_v1 import aligned,series,IDS
G8=("USD","EUR","GBP","JPY","CHF","CAD","AUD","NZD")
UNIT={"percent","%","percentuale","% per annum","percent per annum","% annuo"}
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
