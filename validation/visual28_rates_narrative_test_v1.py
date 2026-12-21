import re, subprocess, tempfile
from pathlib import Path
from tools.visual28_rates_narrative_v1 import JS,integrate_rates_narrative
def main():
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--html',type=Path);p.add_argument('--unit-only',action='store_true');a=p.parse_args()
    if not a.unit_only and a.html is None:p.error('--html or --unit-only is required')
    out=None
    if not a.unit_only:
        base=a.html.read_bytes();out=integrate_rates_narrative(base)
        for pat in [rb'<style[^>]*>.*?</style>',rb'<script[^>]*id="snapshot"[^>]*>.*?</script>',rb'data:image/[^\s"\']+']:
            assert re.findall(pat,base,re.S)==re.findall(pat,out,re.S)
        assert out.count(b'function fxqRatesCurveReadV1')==1
        try: integrate_rates_narrative(out)
        except ValueError: pass
        else: raise AssertionError('duplicate insertion accepted')
    test=r"""
const assert=require('node:assert/strict'), signed=(x,n)=>(x>=0?'+':'')+x.toFixed(n),num=(x,n)=>x.toFixed(n),day=x=>x;
const g={status:'OK',from:'2026-12-08',to:'2026-12-15',intervals:5,delta_a_bp:-17,delta_b_bp:-13,spread_bp:48,spread_change_bp:4};
let r=fxqRatesCurveReadV1(g,{});
assert.match(r.text,/bull steepening/);assert.match(r.text,/biennale/);assert.match(r.text,/nessuna attribuzione/);
assert.match(fxqRatesCurveReadV1({...g,delta_a_bp:7,delta_b_bp:10,spread_change_bp:3},{}).text,/bear steepening/);
assert.match(fxqRatesCurveReadV1({...g,delta_a_bp:-2,delta_b_bp:-10,spread_change_bp:-8},{}).text,/bull flattening/);
const series=(x,y)=>({dates:[g.from,g.to],values:[x,y]});
r=fxqRatesCurveReadV1(g,{history10:series(5,4.87),real:series(2,1.9),breakeven:series(3,2.97)});
assert.match(r.text,/componente reale/);
r=fxqRatesCurveReadV1(g,{history10:series(5,4.87),real:series(2,1),breakeven:series(3,2.97)});
assert.match(r.text,/nessuna attribuzione/);
const n={weekly_change_bp:-2,as_of:g.to,weekly_reference:g.from};const q={kind:'FUTURES',weekly_comparison_verified:true,nodes:{'3m':n,'6m':n,'12m':n},narrative:'archivio'};
assert.match(fxqRatesPricingReadV1(q,g).link,/stessa direzione/);
assert.match(fxqRatesPricingReadV1({...q,kind:'PROXY FUTURES'},g).title,/proxy/);
assert.match(fxqRatesPricingReadV1({...q,nodes:{...q.nodes,'6m':{...n,as_of:'2026-12-14'}}},g).link,/senza una finestra comune/);
assert.match(fxqRatesPairReadV1('EURUSD',[[g.from,10,1],[g.to,15,1.02]],false),/a favore di EUR/);
assert.match(fxqRatesPairReadV1('EURUSD',[[g.from,10,1],[g.to,15,.98]],false),/diverge/);
assert.match(fxqRatesPairReadV1('EURUSD',[[g.from,10,1],[g.to,15,1.02]],true),/non conferma corrente/);
assert.match(fxqRatesForwardReadV1([[g.to,3]]),/non disponibili/);
const global=fxqRatesGlobalReadV1({AUD:{...q,kind:'PROXY FUTURES'},USD:{...q,kind:'OIS'},CAD:q},{GBP:g});
assert.match(global.pricing,/Proxy o riferimenti secondari[^.]*AUD calo diffuso/);
assert.match(global.pricing,/OIS[^.]*USD calo diffuso/);
assert.match(global.pricing,/Futures[^.]*CAD calo diffuso/);
assert.match(global.text,/2Y in calo GBP/);assert.match(global.text,/10Y in calo GBP/);assert.match(global.text,/irripidimento: GBP/);
const split=fxqRatesGlobalReadV1({AUD:{...q,nodes:{...q.nodes,'6m':{...n,as_of:'2026-12-14'}}}},{GBP:g});
assert.match(split.pricing,/nessun confronto omogeneo verificato/);
assert.doesNotMatch(split.pricing,/AUD/);
console.log('22 RATE NARRATIVE ASSERTIONS PASSED');
"""
    subprocess.run(['node','-e',JS.split('const fxqPriorRatesPairV1=')[0]+test],check=True)
    if a.unit_only:return
    with tempfile.TemporaryDirectory() as d:
        for i,x in enumerate(re.findall(rb'<script(?:\s[^>]*)?>(.*?)</script>',out,re.S)):
            if not x.strip() or x.lstrip().startswith(b'{'):continue
            f=Path(d)/f'{i}.js';f.write_bytes(x);subprocess.run(['node','--check',str(f)],check=True)
    print('CSS, snapshot, inline image references and script syntax preserved')
if __name__=='__main__':main()
