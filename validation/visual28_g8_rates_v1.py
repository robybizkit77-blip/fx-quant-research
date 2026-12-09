"""Research-only G8 rates identity audit and date-aligned descriptive curves.
No automatic identity selection from ambiguous labels. No publication.
"""
import argparse,json,os,re
from pathlib import Path
from validation.visual28_checkpoint_v1 import load_lock,acquire,checkpoint
from validation.visual28_continuity_v1 import read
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
        if str(x.get("unit","")).strip().lower() not in UNIT:continue
        out[t[0]+"Y"].append({"index":i,"label":label,"engine_id":x.get("engine_series_id"),"source_id":x.get("source_series_id"),"frequency":x.get("frequency"),"last_date":x.get("last_date"),"unit":x.get("unit")})
    return out
def curve(a,b):
    r=aligned(a,b)
    if r["status"]!="OK":return r
    x=r["delta_a_bp"];y=r["delta_b_bp"];z=r["spread_change_bp"]
    r["shape"]="steepening" if z>0 else "flattening" if z<0 else "unchanged"
    r["direction"]="both_up" if x>0 and y>0 else "both_down" if x<0 and y<0 else "mixed_or_flat"
    # No economic attribution without independent OIS/term premium evidence.
    return r
def audit(data):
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
        out[c]=report
    return {"countries":out,"publication":False,"narrative_scope":"nominal sovereign curves only","other_g8_auto_selected":0}
def main():
    p=argparse.ArgumentParser();p.add_argument("--lock",type=Path,required=True);a=p.parse_args()
    l=load_lock(a.lock);raw=acquire(l["run"],l["artifact"],l["zip_sha256"],os.environ["GH_TOKEN"],l["release_tag"],l["asset_name"])
    h,_=checkpoint(raw,l["zip_sha256"],l["html_sha256"])
    print("G8_RATES_IDENTITY_AUDIT "+json.dumps(audit(read(h)),ensure_ascii=False,sort_keys=True))
if __name__=="__main__":main()
