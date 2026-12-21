import re, subprocess, tempfile
from pathlib import Path
from tools.visual28_fx_narrative_v1 import JS,integrate_fx_narrative
def main():
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--html',type=Path);p.add_argument('--unit-only',action='store_true');a=p.parse_args()
    if not a.unit_only and a.html is None:p.error('--html or --unit-only is required')
    out=None
    if not a.unit_only:
        base=a.html.read_bytes();out=integrate_fx_narrative(base)
        for pat in [rb'<style[^>]*>.*?</style>',rb'<script[^>]*id="snapshot"[^>]*>.*?</script>',rb'data:image/[^\s"\']+',rb'const fx29Archive=.*?;\n']:
            assert re.findall(pat,base,re.S)==re.findall(pat,out,re.S)
        assert out.count(b'function fxqPairReadV1')==1
        try: integrate_fx_narrative(out)
        except ValueError: pass
        else: raise AssertionError('duplicate insertion accepted')
    test=r"""
const assert=require('node:assert/strict'),signed=(x,n)=>(x>=0?'+':'')+x.toFixed(n),day=x=>x;
const fx11MarketCopy=()=> 'VERIFIED_COMMON_MARKET',fx11COT=()=> 'COT_OK',fx11Forward=()=> 'FORWARD_OK';
const q={a:'AUD',b:'CAD',gap:-20,side:-1,fav:'CAD',A:{speed:-1,accel:2,cot:{date:'2026-12-08'},bank:{want:'Restrizione'}},B:{speed:1,accel:0,cot:{date:'2026-12-08'},bank:{want:'Accomodamento'}},m:{last:['2026-12-16',1],week:-1,month:1}};
const x={validMarket:false,fxOK:true,cotOK:true,forwardOK:false,forwardDate:'2026-12-03'};
const t={two:{status:'AVAILABLE',start:'2026-12-08',end:'2026-12-15',change:-3}};
let r=fxqPairReadV1(q,x,{ok:false},t);
assert.match(r.thesis,/sospeso/);assert.match(r.watch,/vantaggio ciclico di CAD/);assert.match(r.watch,/Attendere un nuovo confronto 2Y/);assert.match(r.watch,/orizzonti di prezzo divergono/);assert.match(r.watch,/nessun orientamento operativo corrente/);assert.match(r.macro,/favorisce CAD/);assert.match(r.macro,/accel.*sfavorevole/);
assert.match(r.price,/non danno una direzione uniforme/);assert.match(r.market,/Non è una conferma del fixing/);assert.match(r.cot,/COT_OK/);assert.match(r.cot,/2026-12-08/);assert.match(r.forward,/non corrente/);
r=fxqPairReadV1({...q,a:'USD',gap:null,side:0,age:7}, {...x,validMarket:true,fxOK:false,forwardOK:true},{ok:false},t);
assert.match(r.macro,/insufficiente/);assert.match(r.market,/VERIFIED_COMMON_MARKET/);assert.match(r.market,/7 giorni prima/);assert.match(r.price,/arretrato/);assert.doesNotMatch(r.cot,/COT_OK/);assert.match(r.forward,/FORWARD_OK/);
r=fxqPairReadV1(q,x,{ok:true,z:{d:-1,stable:true,aligned:true,wrong:false}},t);
assert.match(r.thesis,/coerente/);assert.match(r.watch,/CAD/);
assert.match(fxqPairOverviewReadV1([{x}],false),/1\/1 coppie con fixing recente; 0\/1/);
console.log('21 FOREX NARRATIVE ASSERTIONS PASSED');
"""
    subprocess.run(['node','-e',JS[JS.index('function fxqPairReadV1('):JS.index('function fxqPriceStrengthV1(')]+test],check=True)
    if a.unit_only:return
    with tempfile.TemporaryDirectory() as d:
        for i,x in enumerate(re.findall(rb'<script(?:\s[^>]*)?>(.*?)</script>',out,re.S)):
            if not x.strip() or x.lstrip().startswith(b'{'):continue
            f=Path(d)/f'{i}.js';f.write_bytes(x);subprocess.run(['node','--check',str(f)],check=True)
    print('CSS, snapshot, inline image references and historical FX archive preserved')
if __name__=='__main__':main()
