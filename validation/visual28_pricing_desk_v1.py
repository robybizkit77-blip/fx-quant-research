"""Research-only pricing narratives using dated canonical OIS/futures inputs.
Never infer meeting probabilities, or treat different contracts as one series.
"""
import argparse,json,os,re
from datetime import date
from math import isfinite
from pathlib import Path
from validation.visual28_checkpoint_v1 import load_lock,acquire,checkpoint
from validation.visual28_continuity_v1 import read,need
G8=("USD","EUR","GBP","JPY","CHF","CAD","AUD","NZD")
H=("3m","6m","12m")
KINDS={"OIS":"OIS spot","FUTURES":"futures ufficiali","FUTURES SECONDARI":"futures indicativi","PROXY FUTURES":"proxy futures"}
def number(x):
    return type(x) in (float,int) and isfinite(x)
def day(x):
    try:return date.fromisoformat(x)
    except (ValueError,TypeError):return None
def valid_quote(q):
    return isinstance(q,dict) and number(q.get("rate")) and day(q.get("as_of")) is not None
def secondary_ok(q,base):
    if not valid_quote(q) or not valid_quote(base):return False
    return (q.get("official_ois") is False and q.get("engine_eligible") is False
        and q.get("same_contract") is True and q.get("contract")==base.get("contract")
        and bool(q.get("contract")) and q.get("historical_contract")==base.get("contract")
        and number(q.get("price")) and abs(q["rate"]+q["price"]-100)<1e-7
        and re.fullmatch(r"[a-f0-9]{64}",str(q.get("sha256")))
        and day(q["as_of"])>=day(base["as_of"])
        and str(q.get("quote_timestamp",""))[:10]==q["as_of"])
def analyze(c,base,secondary=None):
    kind=base.get("kind")
    if kind not in KINDS:return {"status":"INSTRUMENT_REVIEW_REQUIRED","currency":c,"narrative":"Strumento non validato."}
    if kind=="OIS" and base.get("official_ois") is not True:
        return {"status":"INSTRUMENT_REVIEW_REQUIRED","currency":c,"narrative":"Curva OIS non certificata."}
    nodes={}; omitted=[]
    for h in H:
        q=base.get("horizons",{}).get(h,{})
        if not valid_quote(q):continue
        sq=(secondary or {}).get(h,{})
        chosen=q
        if kind=="FUTURES SECONDARI" and sq:
            if secondary_ok(sq,q):chosen=sq
            else:omitted.append(h)
        # Repricing is admitted only if the archived source provides
        # an explicit previous date and change on this contract/node.
        weekly=chosen.get("weekly_reference") or (base.get("weekly_reference_date") if chosen is q else None)
        dw=chosen.get("change_1w_bp")
        ok=(day(weekly) is not None and day(chosen["as_of"])>day(weekly) and number(dw)
            and (kind=="OIS" or bool(chosen.get("contract"))))
        nodes[h]={"rate":chosen["rate"],"as_of":chosen["as_of"],"contract":chosen.get("contract"),
                  "weekly_change_bp":dw if ok else None,"weekly_reference":weekly if ok else None}
    dates={n["as_of"] for n in nodes.values()}
    common=len(nodes)==3 and len(dates)==1 and not omitted
    spread=round((nodes["12m"]["rate"]-nodes["3m"]["rate"])*100,4) if common else None
    comparisons=[n for n in nodes.values() if n["weekly_change_bp"] is not None]
    week_ok=common and len(comparisons)==3 and len({n["weekly_reference"] for n in comparisons})==1
    noun=KINDS[kind]
    text=f"{c}: {noun}, dati archiviati."
    if common:
        text+=f" Alla data {next(iter(dates))}, i riferimenti 3, 6 e 12 mesi sono {nodes['3m']['rate']:.3f}%, {nodes['6m']['rate']:.3f}% e {nodes['12m']['rate']:.3f}%."
        if kind=="OIS":text+=" Sono tassi medi spot sulle scadenze, non tassi ufficiali attesi in quelle date."
        else:text+=" Sono tassi impliciti nei contratti, non una curva OIS né una previsione puntuale del tasso ufficiale."
    else:text+=" Nodi incompleti, date diverse o cambio di contratto: confronto tra scadenze sospeso."
    if week_ok:
        x=[nodes[h]["weekly_change_bp"] for h in H]
        text+=f" Dal {comparisons[0]['weekly_reference']}: variazioni dei tre riferimenti {x[0]:+.1f}, {x[1]:+.1f}, {x[2]:+.1f} pb."
        if all(v>0 for v in x):text+=" Rialzo diffuso dei tassi impliciti."
        elif all(v<0 for v in x):text+=" Calo diffuso dei tassi impliciti."
        else:text+=" Movimento non uniforme."
    else:text+=" Repricing settimanale omogeneo non verificato."
    if kind=="PROXY FUTURES":text+=" Il proxy può incorporare rischio di credito e spread rispetto al tasso overnight."
    text+=" Nessuna probabilità della prossima decisione ricavata da questi soli dati."
    return {"currency":c,"status":"ARCHIVED_RESEARCH","instrument":noun,"kind":kind,
            "nodes":nodes,"same_date_curve":common,"cross_maturity_gap_bp":spread,
            "weekly_comparison_verified":week_ok,"secondary_contract_blocks":omitted,
            "narrative":text,"eligible_for_fx_engine":False,"meeting_probability":None}
def audit(data):
    o=data["ois"];sec=o.get("secondary_snapshot_review",{})
    use=sec.get("ui_only") is True and sec.get("official_ois") is False and sec.get("eligible_for_fx_engine") is False
    out={c:analyze(c,o["currencies"][c],sec.get("currencies",{}).get(c) if use else None) for c in G8}
    return {"countries":out,"same_date_curves":sum(x.get("same_date_curve",False) for x in out.values()),
            "weekly_comparisons":sum(x.get("weekly_comparison_verified",False) for x in out.values()),
            "publication":False,"fresh_source_acquisition_verified":False}
def main():
    p=argparse.ArgumentParser();p.add_argument("--lock",type=Path,required=True);a=p.parse_args()
    l=load_lock(a.lock);raw=acquire(l["run"],l["artifact"],l["zip_sha256"],os.environ["GH_TOKEN"],l["release_tag"],l["asset_name"])
    h,_=checkpoint(raw,l["zip_sha256"],l["html_sha256"])
    print("G8_PRICING_DESK "+json.dumps(audit(read(h)),ensure_ascii=False,sort_keys=True))
if __name__=="__main__":main()
