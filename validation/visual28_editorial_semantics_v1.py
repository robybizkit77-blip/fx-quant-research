"""Read-only semantic contract for the reviewed 20 December desk edition.
Not a natural-language model: explicit reviewed directions, horizons and literal
text are bound to authenticated observations. New editions require new review.
"""
import argparse,hashlib,json
from pathlib import Path
G8=set("USD EUR GBP JPY CHF AUD NZD CAD".split())
# Columns: signed change in base-minus-quote 2Y spread; base-currency
# return in shared window; base-currency return in last two fixing intervals.
FX={
"AUDCAD":(1,-1,1),"AUDCHF":(-1,0,1),"AUDJPY":(-1,-1,1),"AUDNZD":(-1,-1,1),"AUDUSD":(-1,-1,1),
"CADCHF":(1,1,-1),"CADJPY":(-1,-1,-1),"CHFJPY":(1,1,0),"EURAUD":(-1,1,-1),"EURCAD":(-1,-1,0),
"EURCHF":(-1,-1,-1),"EURGBP":(1,1,-1),"EURJPY":(-1,-1,-1),"EURNZD":(1,0,-1),"EURUSD":(-1,-1,0),
"GBPAUD":(-1,1,-1),"GBPCAD":(-1,-1,1),"GBPCHF":(-1,-1,0),"GBPJPY":(-1,-1,0),"GBPNZD":(-1,-1,0),
"GBPUSD":(-1,-1,1),"NZDCAD":(1,-1,1),"NZDCHF":(1,-1,0),"NZDJPY":(-1,-1,0),"NZDUSD":(-1,-1,1),
"USDCAD":(1,1,0),"USDCHF":(1,1,-1),"USDJPY":(-1,0,-1)}
# long change, short change, net change, net level.
COT={"USD":(1,1,1,1),"EUR":(-1,-1,-1,-1),"GBP":(-1,-1,1,-1),"JPY":(-1,1,-1,1),
"CHF":(1,1,1,-1),"CAD":(1,1,-1,-1),"AUD":(1,1,-1,-1),"NZD":(1,1,1,-1)}
def sign(x,epsilon=0):
    return 0 if abs(x)<=epsilon else (1 if x>0 else -1)
def literal_claims(e):
    return {"pairs":{p:{k:v[k] for k in ("market","price","window","fixing")} for p,v in e["forex"]["pairs"].items()},
            "cot":e["cot"],"cot_date":e["cot_date"],
            "liquidity":{k:e["liquidity"][k] for k in ("USD","AUD","CHF")},
            "macro":{k:e["scope"][k] for k in ("AUD","CHF","CAD")}}
def digest(e):
    return hashlib.sha256(json.dumps(literal_claims(e),ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()).hexdigest()
REVIEWED_DIGEST="1c2a40f7a5004f3c4312045398d1f0dd8913313027b8a1a80f128e7e0abdb6c1"
def check(e,p):
    assert e["as_of"]=="2026-12-20" and e["snapshot_sha256"]==p["snapshot_sha256"],"reviewed edition and evidence differ"
    assert digest(e)==REVIEWED_DIGEST,"reviewed literal claims changed: reassess the evidence before re-certifying"
    assert set(e["forex"]["pairs"])==set(FX) and len(FX)==28
    prices={x["Date"]:x for x in p["fx"]["prices"]};days=sorted(prices);latest,earlier=days[-1],days[-3]
    assert latest=="2026-12-18"
    rates={c:dict(p["rates"][c]["history2"]["observations"]) for c in G8}
    assert max(rates["CHF"])=="2026-11-30","Swiss short end requires renewed review"
    fx={}
    for pair,exp in FX.items():
        a,b=pair[:3],pair[3:];row=e["forex"]["pairs"][pair];u,v=row["window"]
        assert row["fixing"]==latest and u<v<=latest
        f=lambda t:prices[t][b]/prices[t][a]
        delta=((rates[a][v]-rates[b][v])-(rates[a][u]-rates[b][u]))*100
        ret=(f(v)/f(u)-1)*100;recent=(f(latest)/f(earlier)-1)*100
        actual=(sign(delta,1e-8),sign(ret,.1),sign(recent,.1))
        assert actual==exp,(pair,actual,exp)
        fx[pair]={"window":[u,v],"spread_change_bp":round(delta,4),"base_return_pct":round(ret,4),"last_two_fixing_return_pct":round(recent,4)}
    assert e["cot_date"]==p["cot_latest"]["as_of"]=="2026-12-16"
    cot={}
    for c,exp in COT.items():
        q=p["cot_104w"][c];a,b,n=q["long"],q["short"],q["net"]
        assert q["dates"][-1]==e["cot_date"] and all(x-y==z for x,y,z in zip(a,b,n))
        dl,ds,dn=a[-1]-a[-2],b[-1]-b[-2],n[-1]-n[-2]
        prev=n[-2]-n[-3];assert (sign(dl),sign(ds),sign(dn),sign(n[-1]))==exp
        cot[c]={"delta_long":dl,"delta_short":ds,"delta_net":dn,"prior_delta_net":prev}
    assert cot["CAD"]["prior_delta_net"]<cot["CAD"]["delta_net"]<0,"Canadian net deterioration must be slowing, not steady"
    for c in ("USD","NZD"):assert 0<cot[c]["delta_net"]<cot[c]["prior_delta_net"]
    def obs(c,label):
        hits=[r for r in p["macro"][c] if r["label"]==label];assert len(hits)==1,(c,label)
        return hits[0]["observations"][-3:]
    reserves=obs("USD","Riserve bancarie")
    assert [r[0] for r in reserves]==["2026-12-02","2026-12-09","2026-12-16"]
    a,b,c=[r[1] for r in reserves];assert 0<c-b<b-a
    employment=obs("AUD","Occupazione");unemployment=obs("AUD","Disoccupazione")
    a,b,c=[r[1] for r in employment];assert b<c<a
    a,b,c=[r[1] for r in unemployment];assert a<c<b
    balances=p["liquidity"]["AUD"]["liquidity"]["observations"][-3:]
    a,b,c=[r[1] for r in balances];assert a<b<c
    cot_day=e["cot_date"];prior=p["cot_104w"]["AUD"]["dates"][-2]
    aud=lambda t:prices[t]["USD"]/prices[t]["AUD"]
    assert aud(cot_day)<aud(prior) and aud(latest)>aud(cot_day),"AUD weekly COT and subsequent price windows must differ"
    return {"status":"REVIEWED_SEMANTIC_CONTRACT_PASS","edition":e["as_of"],"snapshot_sha256":p["snapshot_sha256"],"fx_pairs":len(fx),"cot_currencies":len(cot),"literal_claims_sha256":digest(e),"fx":fx,"cot":cot,"usd_reserves":reserves,"aud_employment":employment,"aud_unemployment":unemployment,"aud_settlement_balances":balances,"not_a_general_nlp_validator":True}
def main():
    q=argparse.ArgumentParser();q.add_argument("--edition",type=Path,required=True);q.add_argument("--packet",type=Path,required=True);q.add_argument("--output",type=Path,required=True);a=q.parse_args()
    result=check(json.loads(a.edition.read_text()),json.loads(a.packet.read_text()))
    a.output.write_text(json.dumps(result,ensure_ascii=False,indent=2));print(json.dumps({k:v for k,v in result.items() if k not in ("fx","cot")},ensure_ascii=False))
if __name__=="__main__":main()
