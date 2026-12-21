import re, subprocess,tempfile
from pathlib import Path
from tools.visual28_liquidity_narrative_v1 import JS,integrate_liquidity_narrative
def main():
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--html',type=Path);p.add_argument('--unit-only',action='store_true');a=p.parse_args()
    if not a.unit_only and a.html is None:p.error('--html or --unit-only is required')
    out=None
    if not a.unit_only:
        base=a.html.read_bytes();out=integrate_liquidity_narrative(base)
        for pat in [rb'<style[^>]*>.*?</style>',rb'<script[^>]*id="snapshot"[^>]*>.*?</script>',rb'data:image/[^\s"\']+']:
            assert re.findall(pat,base,re.S)==re.findall(pat,out,re.S)
        assert out.count(b'function fxqLiqReadV1')==1
        try:integrate_liquidity_narrative(out)
        except ValueError:pass
        else:raise AssertionError('duplicate insertion accepted')
    test=r"""
const assert=require('node:assert/strict'),lrPoints=x=>x.p,day=x=>x,signed=(x,n)=>(x>=0?'+':'')+x.toFixed(n),num=(x,n)=>x.toFixed(n),ratesDateAge=(a,b)=>(Date.parse(b)-Date.parse(a))/86400000;
const asOf='2026-12-16',mk=(label,type,values,f='monthly',unit='%')=>({type,item:{label,frequency:f,unit,p:values.map((v,i)=>['2026-'+('0'+(8+i)).slice(-2)+'-01',v])}});
const growth=mk('Credito YoY','rate',[11.2,11.5,11]),reserve=mk('Riserve','stock',[100,95,90],'monthly','million'),cost=mk('Tasso nuovi prestiti','rate',[4,4.2,4.5]),std=mk('SLOOS — standard credito','survey',[0,1,2]),dem=mk('Domanda','survey',[1,0,-1]);
assert.match(fxqLiqTrendV1(growth,asOf).text,/resta positivo ma rallenta/);
assert.match(fxqLiqTrendV1(growth,asOf).text,/direzione.*invertita/);
assert.match(fxqLiqTrendV1(reserve,asOf).text,/stock, non flusso/);
assert.match(fxqLiqTrendV1(cost,asOf).text,/possibile freno/);
assert.match(fxqLiqTrendV1(std,asOf).text,/irrigidimento/);
assert.match(fxqLiqTrendV1(dem,asOf).text,/convenzione/);
assert.match(fxqLiqTrendV1(growth,'2027-06-01').text,/Dato storico/);
assert.equal(fxqLiqTrendV1({...growth,item:{...growth.item,p:[['2026-10-01',1],['2026-10-01',2]]}},asOf).ok,false);
const ds=Array.from({length:11},(_,i)=>'2026-12-'+('0'+(i+5)).slice(-2)),mkRisk=(n)=>({item:{p:ds.map((d,i)=>[d,1+n*i])}});
const D={cross:{SP500:{history:ds.map((d,i)=>[d,100-i])},VIX:{history:ds.map((d,i)=>[d,20+i])}}};
assert.match(fxqLiqRiskV1([mkRisk(.01),mkRisk(.03)],asOf),/maggiore cautela/);
assert.match(fxqLiqRiskV1([mkRisk(-.01),mkRisk(-.03)],asOf),/non è uniforme/);
assert.match(fxqLiqRiskV1([mkRisk(.01),mkRisk(.03)],'2027-01-01'),/non deduco/);
const lrRows=(c,a)=>a==='system'?[reserve]:a==='economy'?[growth,cost,std,dem]:[],lrText=()=> 'VERIFIED_TEXT';
const r=fxqLiqReadV1('USD','economy',asOf);
assert.match(r.body,/VERIFIED_TEXT/);assert.match(r.body,/non basta per concludere/);assert.match(r.body,/Costo|Tasso/);assert.match(r.watch,/attività reale/);
const gap={...growth,item:{...growth.item,p:[['2026-08-01',11],['2026-10-01',12]]}};
assert.equal(fxqLiqTrendV1(gap,asOf).ok,false);
assert.match(fxqLiqTrendV1(gap,asOf).text,/Intervallo non confrontabile/);
const duplicate=mkRisk(.01);duplicate.item.p.push(duplicate.item.p.at(-1));
assert.match(fxqLiqRiskV1([duplicate,mkRisk(.03)],asOf),/duplicate/);
console.log('18 LIQUIDITY NARRATIVE ASSERTIONS PASSED');
"""
    subprocess.run(['node','-e',JS+test],check=True)
    if a.unit_only:return
    with tempfile.TemporaryDirectory() as d:
        for i,x in enumerate(re.findall(rb'<script(?:\s[^>]*)?>(.*?)</script>',out,re.S)):
            if not x.strip() or x.lstrip().startswith(b'{'):continue
            f=Path(d)/f'{i}.js';f.write_bytes(x);subprocess.run(['node','--check',str(f)],check=True)
    print('CSS, snapshot, inline image references and script syntax preserved')
if __name__=='__main__':main()
